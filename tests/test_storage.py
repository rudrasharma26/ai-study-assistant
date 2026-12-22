"""Exercise the production Supabase client against an in-memory HTTP transport."""

import json
from urllib.parse import unquote

import httpx
import pytest
from cryptography.fernet import InvalidToken
from supabase import create_client

from backend import examples, exams, learning, orbit
from utils.storage import Conflict, WorkspaceStore


@pytest.fixture
def database():
    rows = {}

    def respond(req):
        assert req.url.path == "/rest/v1/devices"
        if req.method == "POST":
            body = json.loads(req.content)
            key = body["user_id"]
            if key in rows:
                return httpx.Response(409, json={"message": "duplicate", "code": "23505"})
            rows[key] = body
            return httpx.Response(201, json=[body])
        key = unquote(req.url.params["user_id"]).removeprefix("eq.")
        row = rows.get(key)
        if req.method == "GET":
            assert req.url.params["limit"] == "1"
            return httpx.Response(200, json=[row] if row else [])
        assert req.method == "PATCH"
        if not row or req.url.params["username"] != "eq." + row["username"]:
            return httpx.Response(200, json=[])
        row.update(json.loads(req.content))
        return httpx.Response(200, json=[row])

    client = create_client("https://test.supabase.co", "sb_secret_test_only")
    client.postgrest.session = httpx.Client(
        transport=httpx.MockTransport(respond), base_url="https://test.supabase.co/rest/v1"
    )
    yield client, rows
    client.postgrest.session.close()


def test_reopen_legacy_and_isolation(database):
    db, rows = database
    email = "one@example.invalid"
    rows[email] = {
        "history": '[{"topic":"Algebra"}]',
        "favourites": [{"topic": "Biology"}],
        "streak_count": 3,
    }
    original = rows[email].copy()
    store = WorkspaceStore(db, email, "testing")
    book = store.load()
    assert book["history"][0]["topic"] == "Algebra"
    assert book["favorites"][0]["topic"] == "Biology" and book["streak"] == 3
    item = learning.add_lesson(
        book, "My topic", "Inbox", "Learn Mode", "Beginner", examples.material("Binary search")
    )
    learning.record_answer(book, item, 0, "correct", learning.today())
    assert book["rewards"]["xp"] == 10
    item["notes"] = "My private notes"
    item["turns"] = [["Question", "Response"]]
    store.save(book)
    assert rows[email] == original
    assert "My private notes" not in str(rows[store.row])
    assert WorkspaceStore(db, email, "testing").load() == book
    second = WorkspaceStore(db, "two@example.invalid", "testing")
    assert second.load() == learning.workspace()
    rows[second.row] = rows[store.row]
    with pytest.raises(InvalidToken):
        second.load()
    with pytest.raises(Conflict):
        second.save(book)


def test_concurrent_tabs(database):
    db, _ = database
    a, b = [WorkspaceStore(db, "a@example.invalid", "testkey") for _ in range(2)]
    book = a.load()
    a.save(book)
    old = b.load()
    book["streak"] = 8
    a.save(book)
    with pytest.raises(Conflict):
        b.save(old)
    assert b.load()["streak"] == 8


def test_bad_secret_never_overwrites(database):
    db, _ = database
    store = WorkspaceStore(db, "user", "key")
    store.save(store.load())
    wrong = WorkspaceStore(db, "user", "wrong")
    with pytest.raises(InvalidToken):
        wrong.load()
    with pytest.raises(Conflict):
        wrong.save(learning.workspace())
    assert store.load() == learning.workspace()


def test_exam_resumes_on_another_session(database):
    from backend import exams

    db, rows = database
    user = "paper@example.invalid"
    store = WorkspaceStore(db, user, "test")
    book = store.load()
    item = learning.add_lesson(
        book, "Search", "Inbox", "Learn Mode", "Beginner", examples.material("Binary search")
    )
    exams.start(book, [(item["id"], 1)], "Daily mix")
    exams.respond(book, "My private response", True, pause=True, confidence="Unsure")
    store.save(book)
    assert "My private response" not in str(rows)
    other = WorkspaceStore(db, user, "test").load()
    assert other["paper"] == book["paper"]
    assert other["paper"]["cards"][0]["confidence"] == "Unsure"
    assert not other["activity"]


def test_planner_settings_reopen(database):
    from backend import planner

    db, _ = database
    store = WorkspaceStore(db, "planner@example.invalid", "test")
    book = store.load()
    assert planner.preferences(book) == (10, [])
    book["planner"] = {"capacity": 12, "rest": ["Wed", "Sun"]}
    store.save(book)
    restored = WorkspaceStore(db, "planner@example.invalid", "test").load()
    assert planner.preferences(restored) == (12, ["Wed", "Sun"])


def test_notebook_annotations_survive_another_session(database):
    from backend import notebook

    db, rows = database
    user = "notes@example.invalid"
    store = WorkspaceStore(db, user, "test")
    book = store.load()
    item = learning.add_lesson(
        book, "Search", "Inbox", "Learn Mode", "Beginner", examples.material("Binary search")
    )
    learning.record_answer(book, item, 0, "partial", learning.today())
    notebook.annotate(notebook.entries(book)[0], "Concept gap", "private correction")
    learning.record_answer(book, item, 0, "correct", learning.today(), confidence="Sure")
    store.save(book)
    assert "private correction" not in str(rows)
    restored = WorkspaceStore(db, user, "test").load()
    entry = notebook.entries(restored)[0]
    assert restored["lessons"][0]["confidence"] == {"0": "Sure"}
    assert entry.recovered and entry.note == "private correction" and entry.reason == "Concept gap"


def test_first_insert_race(database):
    db, _ = database
    first, second = [WorkspaceStore(db, "race@example.invalid", "test") for _ in range(2)]
    a, b = first.load(), second.load()
    a["streak"] = 2
    first.save(a)
    with pytest.raises(Conflict):
        second.save(b)
    assert second.load() == a


def test_note_reopens_in_fresh_ui_session(database, monkeypatch):
    import streamlit as st
    from streamlit.testing.v1 import AppTest

    from frontend import session

    class Student(dict):
        is_logged_in = True

    db, rows = database
    email = "student@example.invalid"

    def connect(owner):
        assert owner == email
        return WorkspaceStore(db, owner, "test")

    store = connect(email)
    book = store.load()
    learning.add_lesson(
        book, "Search", "Inbox", "Learn Mode", "Beginner", examples.material("Binary search")
    )
    store.save(book)
    monkeypatch.setattr(st, "user", Student(email=email))
    monkeypatch.setattr(session, "_connect", connect)
    for fresh in (False, True):
        app = AppTest.from_file("../app.py", default_timeout=25).run()
        next(b for b in app.button if b.label == "Open").click().run()
        app.segmented_control(key="lesson_tab").select("Notes").run()
        assert not app.exception
        if fresh:
            assert app.text_area[0].value == "My saved explanation"
        else:
            app.text_area[0].input("My saved explanation")
            next(b for b in app.button if b.label == "Save notes").click().run()
            assert not app.exception and not app.session_state["pending"]
            assert "My saved explanation" not in str(rows)


def test_encrypted_guided_session_resumes_at_recall(database):
    from backend import coach

    db, rows = database
    account = "guided@example.invalid"
    store = WorkspaceStore(db, account, "testing")
    book = store.load()
    learning.add_lesson(
        book, "My study session", "Inbox", "Learn Mode", "Beginner", examples.material("Binary search")
    )
    coach.start(book, learning.today(), 10)
    coach.advance(book["paper"])
    store.save(book)
    assert "My study session" not in str(rows)
    restored = WorkspaceStore(db, account, "testing").load()
    assert restored == book
    assert restored["paper"]["guide"]["step"] == 0 and not restored["activity"]


def test_daily_orbit_sync(database):
    db, _ = database
    email = "daily@example.invalid"
    store = WorkspaceStore(db, email, "testing")
    book = store.load()
    learning.add_lesson(
        book, "Binary search", "Inbox", "Learn Mode", "Beginner", examples.material("Binary search")
    )
    day = learning.today()
    game = orbit.daily(exams.bank(book), day)
    while game["queue"]:
        orbit.choose(game, game["turn"], game["queue"][0])
        game["feedback"] = None
    assert orbit.record_daily(book, game, day)
    store.save(book)
    restored = WorkspaceStore(db, email, "testing").load()
    assert restored == book and not orbit.record_daily(restored, game, day)
