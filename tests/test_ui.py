"""Browser-independent end-to-end widget flows with simulated services."""

from unittest.mock import Mock

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from backend import ai_handler, examples, learning
from frontend import session


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    monkeypatch.setattr(session, "_connect", lambda *_: pytest.fail("Unexpected database access"))
    monkeypatch.setattr(
        ai_handler.requests, "post", lambda *_a, **_kw: pytest.fail("Unexpected AI call")
    )


def click(app, name):
    next(b for b in app.button if b.label == name).click().run()
    assert not app.exception


def start():
    a = AppTest.from_file("../app.py", default_timeout=25).run()
    assert not a.exception
    return a


def test_demo_flow():
    a = start()
    click(a, "Explore the demo")
    click(a, "Open")
    click(a, "Favorite")
    a.segmented_control[0].select("Notes").run()
    a.text_area[0].set_value("Important note")
    click(a, "Save notes")
    lesson = a.session_state["book"]["lessons"][0]
    assert lesson["notes"] == "Important note" and lesson["starred"]
    a.segmented_control[0].select("Quiz").run()
    assert not a.exception
    a.radio[0].set_value("B")
    click(a, "Check answer")
    assert a.session_state["book"]["lessons"][0]["results"] == {"0": "correct"}
    click(a, "Review")
    click(a, "Reveal answer")
    click(a, "Good")
    for page in ("Planner", "Progress", "Library", "Compare", "Desk", "Exit demo"):
        click(a, page)
    assert "book" not in a.session_state
    assert a.button[0].label == "Continue with Google"


def test_create_subject():
    a = start()
    click(a, "Explore the demo")
    next(e for e in a.text_input if e.label == "New subject").input("Biology")
    click(a, "Save subject")
    assert a.session_state["subject"] == "Biology"
    assert "Biology" in a.session_state["book"]["subjects"]


class User(dict):
    is_logged_in = True


def test_signed_in(monkeypatch):
    store = Mock()
    store.load.return_value = learning.workspace()
    monkeypatch.setattr(st, "user", User(email="test@example.invalid", name="Casey"))
    monkeypatch.setattr(session, "_connect", lambda *_: store)
    generate = Mock(return_value=examples.material("Binary search"))
    monkeypatch.setattr(ai_handler, "generate", generate)
    a = start()
    a.text_input(key="topic").input("Search")
    click(a, "Create lesson")
    assert a.session_state["page"] == "Lesson"
    assert store.save.call_count == 2
    click(a, "Favorite")
    a.segmented_control[0].select("Discuss").run()
    monkeypatch.setattr(ai_handler, "followup", lambda *_: iter(["Sorted ", "values."]))
    a.chat_input[0].set_value("What order?").run()
    assert not a.exception
    click(a, "Desk")
    assert a.session_state["book"]["lessons"][0]["turns"] == [["What order?", "Sorted values."]]
    generate.assert_called_once()


def test_read_failure(monkeypatch):
    store = Mock()
    store.load.side_effect = OSError("private error content")
    monkeypatch.setattr(st, "user", User(email="fail@example.invalid"))
    monkeypatch.setattr(session, "_connect", lambda *_: store)
    a = start()
    assert "private error" not in a.warning[0].value
    click(a, "Use a temporary workspace")
    assert a.session_state["pending"]
    store.save.assert_not_called()


def test_upload_and_create_card():
    a = start()
    click(a, "Explore the demo")
    a.file_uploader[0].upload(
        "study.txt", b"Producers convert sunlight into stored chemical energy.", "text/plain"
    ).run()
    click(a, "Create local practice")
    assert a.session_state["book"]["lessons"][0]["mode"] == "Local practice"
    a.segmented_control[0].select("Quiz").run()
    next(x for x in a.text_input if x.label == "Question").input("Which energy source?")
    a.text_area[0].input("Sunlight")
    click(a, "Add card")
    assert len(a.session_state["book"]["lessons"][0]["material"]["quiz"]) == 2


def test_failed_sync_retry(monkeypatch):
    store = Mock()
    store.load.return_value = learning.workspace()
    store.save.side_effect = [OSError("network"), None]
    monkeypatch.setattr(st, "user", User(email="case@example.invalid"))
    monkeypatch.setattr(session, "_connect", lambda *_: store)
    a = start()
    assert a.session_state["pending"]
    click(a, "Retry sync")
    assert not a.session_state["pending"]


def test_guided_reader_and_recall():
    app = start()
    for action in ("Explore the demo", "Open", "Next section", "Desk", "Open"):
        click(app, action)
    item = app.session_state["book"]["lessons"][0]
    assert item["bookmark"] == 1 and item["read"] == [0]
    app.toggle[0].set_value(True).run()
    assert app.text_area[0].label == "What do you remember?"
    app.text_area[0].input("Remove half the search space.")
    app.toggle[1].set_value(True).run()
    click(app, "Save to notes")
    assert "Remove half" in item["notes"]
    click(app, "Next section")
    click(app, "Take quiz")
    assert item["read"] == [0, 1, 2]
    assert app.segmented_control[0].value == "Quiz"
    app.radio[0].set_value("B")
    click(app, "Check answer")
    click(app, "Next question")
    assert app.session_state["quiz_idx_" + item["id"]] == 1
