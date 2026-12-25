"""Browser-independent end-to-end widget flows with simulated services."""

from unittest.mock import AsyncMock, Mock

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from backend import ai_handler, examples, learning
from frontend import session


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    monkeypatch.setattr(session, "_connect", lambda *_: pytest.fail("Unexpected database access"))
    monkeypatch.setattr(
        ai_handler.httpx.AsyncClient,
        "post",
        AsyncMock(side_effect=AssertionError("Unexpected model call")),
    )
    monkeypatch.setattr(
        ai_handler.httpx.AsyncClient, "send", AsyncMock(side_effect=AssertionError("Unexpected stream"))
    )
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
    monkeypatch.setattr(ai_handler, "followup", lambda *_, **kwargs: iter(["Sorted ", "values."]))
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
    next(t for t in app.toggle if t.label == "Recall mode").set_value(True).run()
    assert app.text_area[0].label == "What do you remember?"
    app.text_area[0].input("Remove half the search space.")
    next(t for t in app.toggle if t.label == "Compare with the section").set_value(True).run()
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


def test_round_retry_and_shuffle_preserve_schedule():
    app = start()
    for action in ("Explore the demo", "Open", "Test yourself"):
        click(app, action)
    item = app.session_state["book"]["lessons"][0]
    key = "round_" + item["id"]
    app.radio[0].set_value("A")
    click(app, "Check answer")
    assert item["results"] == {"0": "incorrect"}
    assert "Exact match" not in [cap.value for cap in app.caption]
    click(app, "Practice missed (1)")
    assert app.session_state[key]["order"] == [0]
    assert not app.session_state[key]["grades"]
    assert app.radio[0].value is None
    app.radio[0].set_value("B")
    click(app, "Check answer")
    assert item["results"] == {"0": "correct"}
    schedule = item["cards"]["0"].copy()
    app.slider(key="size_" + item["id"]).set_value(2)
    click(app, "Shuffle and start")
    assert len(set(app.session_state[key]["order"])) == 2
    assert item["cards"]["0"] == schedule
    assert item["results"] == {"0": "correct"}


def test_voice_prefill_and_generation_failure(monkeypatch):
    from frontend import voice

    store = Mock()
    store.load.return_value = learning.workspace()
    monkeypatch.setattr(st, "user", User(email="test@example.invalid", name="Casey"))
    monkeypatch.setattr(session, "_connect", lambda *_: store)
    monkeypatch.setattr(
        voice,
        "_microphone",
        Mock(
            side_effect=[
                Mock(transcript="  Quantum    physics "),
                Mock(transcript=None),
                Mock(transcript=None),
            ]
        ),
    )
    fail = Mock(side_effect=ai_handler.ModelError("No free model"))
    monkeypatch.setattr(ai_handler, "generate", fail)
    app = start()
    assert app.text_input(key="topic").value == "Quantum physics"
    assert app.select_slider(key="difficulty").value == "Intermediate"
    app.text_input(key="topic").input("Quantum physics for kids")
    click(app, "Create lesson")
    assert app.text_input(key="topic").value == "Quantum physics for kids"
    assert app.warning[0].value == "No free model"
    assert any(button.label == "Local practice" for button in app.button)
    assert fail.call_count == 1


def test_appearance_and_revision():
    app = start()
    click(app, "Explore the demo")
    app.selectbox(key="sky").select("Lagoon").run()
    app.slider(key="glow").set_value(0).run()
    click(app, "Open")
    click(app, "Test yourself")
    assert app.selectbox(key="sky").value == "Lagoon"
    next(t for t in app.toggle if t.label == "Show answers for revision").set_value(True).run()
    assert len(app.success) == 4
    assert not app.session_state["book"]["lessons"][0]["results"]


def test_word_clues_mask_only_words():
    from frontend.quiz import word_clue

    assert word_clue("The electric force and the strong force") == "e••••••c   ·   s••••g   ·   f•••e"
    assert not word_clue("42")
    assert not word_clue("$f(x) = x$")


def test_mock_exam_flow():
    app = start()
    for action in ("Explore the demo", "Practice"):
        click(app, action)
    app.segmented_control[0].select("Multiple choice").run()
    next(sl for sl in app.slider if sl.label == "Questions in this test").set_value(1).run()
    click(app, "Start test · 1")
    paper = app.session_state["book"]["paper"]
    app.radio[0].set_value("A")
    app.segmented_control[0].select("Unsure")
    next(c for c in app.checkbox if c.label == "Flag for another look").check()
    click(app, "Save and exit")
    assert paper["cards"][0]["flagged"]
    click(app, "Resume test")
    assert app.radio[0].value == "A"
    assert app.segmented_control[0].value == "Unsure"
    app.segmented_control[0].select("Sure")
    click(app, "Save and continue")
    assert not app.session_state["book"]["activity"]
    click(app, "Submit test")
    assert app.session_state["book"]["exam_history"][0]["size"] == 1
    assert app.session_state["book"]["last_paper"]["cards"][0]["confidence"] == "Sure"
    click(app, "New test")
    click(app, "View last result")
    assert any(x.label == "Correction sheet" for x in app.get("download_button"))


def test_confidence_filters_mixed_test_and_subjects():
    app = start()
    click(app, "Explore the demo")
    click(app, "Practice")
    app.segmented_control[0].select("Multiple choice").run()
    click(app, "Start test · 3")
    book = app.session_state["book"]
    lessons = {item["id"]: item for item in book["lessons"]}
    cards = book["paper"]["cards"]
    for n, rating in enumerate(["Sure", "Guess", "Unsure"]):
        item = lessons[cards[n]["lesson"]]
        question = item["material"]["quiz"][cards[n]["index"]]
        answer = question["answer"]
        if n == 0:
            answer = next(k for k in question["options"] if k != answer)
        app.radio[0].set_value(answer)
        assert app.segmented_control[0].value is None
        app.segmented_control[0].select(rating)
        if n == 2:
            next(c for c in app.checkbox if c.label == "Flag for another look").check()
        click(app, "Save and continue")
    click(app, "Submit test")
    for name, number in [("Confident misses", 1), ("Correct guesses", 2), ("Flagged", 3)]:
        app.segmented_control[0].select(name).run()
        assert [b.key for b in app.button if b.label == "Study lesson"] == [f"study_{number}"]
    click(app, "Confidence report")
    subject = lessons[cards[1]["lesson"]]["subject"]
    next(box for box in app.selectbox if box.label == "Filter by subject").select(subject).run()
    assert not any(b.label.startswith("Retry confident") for b in app.button)
    click(app, "Check guesses · 1")
    assert book["paper"]["cards"][0]["lesson"] == cards[1]["lesson"]


def test_quiz_confidence_and_targeted_retest():
    app = start()
    for action in ("Explore the demo", "Open", "Test yourself"):
        click(app, action)
    app.radio[0].set_value("A")
    app.segmented_control[1].select("Sure")
    click(app, "Check answer")
    click(app, "Confidence report")
    assert app.segmented_control(key="progress_view").value == "Confidence"
    book = app.session_state["book"]
    assert book["lessons"][0]["confidence"] == {"0": "Sure"}
    click(app, "Retry confident misses · 1")
    assert app.segmented_control[0].value is None
    app.radio[0].set_value("B")
    app.segmented_control[0].select("Guess")
    click(app, "Save and exit")
    click(app, "Progress")
    app.segmented_control(key="progress_view").select("Confidence").run()
    assert not any(b.label.startswith("Retry confident") for b in app.button)
    click(app, "Resume test")
    assert app.segmented_control[0].value == "Guess"
    click(app, "Save and continue")
    click(app, "Submit test")
    assert book["lessons"][0]["confidence"] == {"0": "Guess"}
    app.segmented_control[0].select("Correct guesses").run()
    assert any(x.label == "Study lesson" for x in app.button)
    click(app, "Confidence report")
    click(app, "Check guesses · 1")
    assert book["paper"]["cards"][0]["lesson"] == book["lessons"][0]["id"]
    assert not book["paper"]["cards"][0]["answer"]
    assert app.segmented_control[0].value is None
    app.radio[0].set_value("B")
    click(app, "Save and continue")
    click(app, "Submit test")
    assert not book["lessons"][0]["confidence"]
    click(app, "Progress")
    app.segmented_control(key="progress_view").select("Confidence").run()
    click(app, "Go to practice")
    assert any(x.label == "Start daily mix" for x in app.button)


def test_daily_mix_marking_and_pause():
    app = start()
    for action in ("Explore the demo", "Start daily mix"):
        click(app, action)
    book = app.session_state["book"]
    paper = book["paper"]
    assert len(paper["cards"]) == 5
    for _ in paper["cards"]:
        if app.radio:
            app.radio[0].set_value("B")
        else:
            app.text_area[0].input("My recall")
        click(app, "Save and continue")
    click(app, "Submit test")
    assert paper["phase"] == "mark"
    click(app, "Desk")
    click(app, "Resume test")
    for _ in range(5):
        if paper["phase"] == "complete":
            break
        click(app, "Partial")
    assert book["activity"][learning.today().isoformat()]["answers"] == 5
    click(app, "Retry missed")
    assert 0 < len(book["paper"]["cards"]) < 5
    click(app, "Discard unfinished test")
    assert "paper" not in book


def test_daily_plan_launch_and_resume():
    app = start()
    for action in ("Explore the demo", "Exam plan"):
        click(app, action)
    book = app.session_state["book"]
    next(sl for sl in app.slider if sl.label == "Cards per day").set_value(1)
    click(app, "Save schedule")
    assert book["planner"]["capacity"] == 1
    click(app, "Start plan · 1")
    paper = book["paper"]
    assert len(paper["cards"]) == 1 and paper["title"] == "Study plan"
    click(app, "Planner")
    assert not any(b.label.startswith(("Start plan", "Targeted practice")) for b in app.button)
    click(app, "Resume test")
    app.radio[0].set_value("B")
    click(app, "Save and continue")
    click(app, "Submit test")
    click(app, "Back to plan")
    assert any("Daily limit reached" in x.value for x in app.markdown)
    click(app, "Targeted practice · 3")
    assert book["paper"]["title"] == "Exam prep"
    assert all(c["index"] != 0 for c in book["paper"]["cards"])


def test_edit_exam_and_rest_days():
    app = start()
    click(app, "Explore the demo")
    click(app, "Planner")
    next(d for d in app.date_input if d.label == "Exam day").set_value(learning.today())
    click(app, "Save exam date")
    book = app.session_state["book"]
    assert book["subjects"]["Computer science"] == learning.today().isoformat()
    today = learning.today().strftime("%a")
    app.multiselect[0].select(today)
    click(app, "Save schedule")
    assert book["planner"]["rest"] == [today]
    assert not any(b.label.startswith("Start plan") for b in app.button)
    assert any("Outside the schedule" in x.value for x in app.warning)


def test_notebook_retry_and_recovery():
    app = start()
    for action in ("Explore the demo", "Open", "Test yourself"):
        click(app, action)
    app.radio[0].set_value("A")
    click(app, "Check answer")
    click(app, "Review mistake")
    item = app.session_state["book"]["lessons"][0]
    app.text_area[0].input("Check sort order before halving.")
    next(x for x in app.selectbox if x.label == "What tripped you up?").select("Concept gap")
    click(app, "Save correction")
    record = item["mistakes"]["0"]
    assert record["reason"] == "Concept gap" and record["note"].startswith("Check sort")
    learning.record_answer(app.session_state["book"], item, 1, "partial", learning.today())
    click(app, "Retry question")
    click(app, "Mistakes")
    assert not any(b.label == "Retry question" for b in app.button)
    click(app, "Resume test")
    app.radio[0].set_value("B")
    click(app, "Save and continue")
    click(app, "Submit test")
    click(app, "View notebook")
    assert record["misses"] == 1 and record["recovered"] == learning.today().isoformat()
    assert app.segmented_control[0].value == "Recovered"
    assert app.text_area[0].value == record["note"]
    assert any(x.label == "Export notes" for x in app.get("download_button"))
    click(app, "Open lesson")
    assert app.session_state["current"] == item["id"]
    assert app.segmented_control[0].value == "Lesson"


def test_notebook_filters_legacy_pagination_and_test_feedback():
    app = start()
    click(app, "Explore the demo")
    book = app.session_state["book"]
    for lesson in book["lessons"]:
        lesson["results"] = {str(i): "partial" for i in range(len(lesson["material"]["quiz"]))}
    click(app, "Mistakes")
    click(app, "More")
    assert app.session_state["active_entry"][0] != book["lessons"][0]["id"]
    next(t for t in app.text_input if t.label.startswith("Find a question")).input("discard half").run()
    assert app.session_state["active_entry"] == (book["lessons"][0]["id"], 0)
    click(app, "Retry question")
    app.radio[0].set_value("A")
    click(app, "Save and continue")
    click(app, "Submit test")
    click(app, "Review mistakes")
    assert book["lessons"][0]["mistakes"]["0"]["misses"] == 2
    click(app, "Practice this page · 5")
    assert len(book["paper"]["cards"]) == 5


def test_study_pack_demo_and_duplicate_protection():
    app = start()
    for action in ("Explore the demo", "Library", "Study packs"):
        click(app, action)
    app.toggle(key="sample_open").set_value(True).run()
    assert len(app.session_state["book"]["lessons"]) == 3
    click(app, "Add 3 lessons to library")
    assert len(app.session_state["book"]["lessons"]) == 6
    click(app, "Study packs")
    app.toggle(key="sample_open").set_value(True).run()
    assert any("No new lessons" in note.value for note in app.info)
    app.segmented_control(key="packMode").select("Create a pack").run()
    app.multiselect[0].select(0).run()
    assert not app.exception
    assert any(x.label == "Download study pack" for x in app.get("download_button"))


def test_workspace_upload_and_failed_save(monkeypatch):
    import json

    store = Mock()
    initial = learning.workspace()
    learning.visit(initial, learning.today())
    store.load.return_value = initial
    monkeypatch.setattr(st, "user", User(email="transfer@example.invalid"))
    monkeypatch.setattr(session, "_connect", lambda *_: store)
    app = start()
    click(app, "Library")
    click(app, "Study packs")
    app.file_uploader[0].upload("invalid.json", b"bad file", "application/json").run()
    assert app.error and not app.exception
    source = learning.workspace()
    lesson = learning.add_lesson(
        source, "Search", "Inbox", "Learn Mode", "Beginner", examples.material("Binary search")
    )
    lesson["notes"] = "Personal note"
    app.file_uploader[0].upload("workspace.json", json.dumps(source).encode(), "application/json").run()
    store.save.assert_not_called()
    store.save.side_effect = [OSError("PRIVATE"), None]
    click(app, "Add 1 lesson to library")
    assert not app.session_state["book"]["lessons"] and "PRIVATE" not in app.error[0].value
    click(app, "Add 1 lesson to library")
    assert app.session_state["book"]["lessons"][0] == lesson
    assert store.save.call_count == 2


def test_demo_pack_respects_backup_limit(monkeypatch):
    app = start()
    for name in ("Explore the demo", "Library", "Study packs"):
        click(app, name)
    app.toggle(key="sample_open").set_value(True).run()
    monkeypatch.setattr(session, "MAX_FILE", len(session._workspace_download(app.session_state["book"])))
    click(app, "Add 3 lessons to library")
    assert "backup would exceed" in app.error[0].value
    assert len(app.session_state["book"]["lessons"]) == 3


def test_concurrent_update_blocks_pack_import(monkeypatch):
    store = Mock()
    initial = learning.workspace()
    learning.visit(initial, learning.today())
    store.load.return_value = initial
    store.save.side_effect = session.Conflict("Newer copy")
    monkeypatch.setattr(st, "user", User(email="conflict@example.invalid"))
    monkeypatch.setattr(session, "_connect", lambda *_: store)
    app = start()
    click(app, "Library")
    click(app, "Study packs")
    app.toggle(key="sample_open").set_value(True).run()
    click(app, "Add 3 lessons to library")
    assert app.session_state["conflict"] and app.session_state["pending"]
    assert not app.session_state["book"]["lessons"]
    assert not any(b.label == "Add 3 lessons to library" for b in app.button)
    assert any(x.label == "Download workspace" for x in app.get("download_button"))
    store.save.assert_called_once()


def test_builder_sample_and_marked_practice():
    app = start()
    for action in ["Explore the demo", "Library", "Build a deck", "Try a sample deck"]:
        click(app, action)
    assert app.segmented_control(key="deck_format").value == "Multiple choice"
    click(app, "Save deck · 5")
    book = app.session_state["book"]
    item = book["lessons"][0]
    assert item["title"] == "Space vocabulary" and "deck_draft" not in app.session_state
    for n in range(5):
        click(app, "Flip card")
        click(app, "Mark for practice" if n in (0, 3) else "Got it")
    assert not book["activity"] and not item["cards"] and not item["results"]
    click(app, "Practice marked · 2")
    assert [card["index"] for card in book["paper"]["cards"]] == [0, 3]
    click(app, "Library")
    click(app, "Open")
    assert not any(b.label.startswith("Practice marked") for b in app.button)
    click(app, "Resume test")
    for n in (0, 3):
        app.radio[0].set_value(item["material"]["quiz"][n]["answer"])
        click(app, "Save and continue")
    click(app, "Submit test")
    assert item["results"] == {"0": "correct", "3": "correct"}
    click(app, "Library")
    click(app, "Build a deck")
    assert not app.text_area(key="deck_pairs").value


def test_pasted_deck_draft_and_reverse():
    app = start()
    for action in ["Explore the demo", "Library", "Build a deck"]:
        click(app, action)
    app.text_input(key="deck_name").input("Greetings").run()
    app.text_area(key="deck_pairs").input("hola | ").run()
    assert "Line 1" in app.warning[0].value
    assert not any(b.label.startswith("Save deck") for b in app.button)
    app.text_area(key="deck_pairs").input("hola\thello").run()
    app.toggle(key="deck_swap").set_value(True).run()
    click(app, "Back to library")
    click(app, "Build a deck")
    assert app.text_area(key="deck_pairs").value == "hola\thello"
    assert app.toggle(key="deck_swap").value
    click(app, "Save deck · 1")
    q = app.session_state["book"]["lessons"][0]["material"]["quiz"][0]
    assert q == {"question": "hello", "answer": "hola", "type": "short"}
    for action in [
        "Flip card",
        "Mark for practice",
        "Flip marked again",
        "Flip card",
        "Got it",
        "Take quiz",
    ]:
        click(app, action)
    assert app.segmented_control[0].value == "Quiz"


def test_flip_existing_lesson_can_resume_and_shuffle():
    app = start()
    for action in [
        "Explore the demo",
        "Open",
        "Flip cards",
        "Flip card",
        "Mark for practice",
        "Open lesson",
        "Flip cards",
    ]:
        click(app, action)
    key = "flip_" + app.session_state["current"]
    assert app.session_state[key]["marked"] == [0] and app.session_state[key]["step"] == 1
    expected = list(range(len(examples.material("Binary search")["quiz"])))
    click(app, "Shuffle deck")
    assert sorted(app.session_state[key]["order"]) == expected
    assert not app.session_state[key]["marked"]
    click(app, "Restart deck")
    assert app.session_state[key]["order"] == expected
    assert not app.session_state["book"]["activity"]


def test_deck_save_failure_retains_draft(monkeypatch):
    store = Mock()
    book = learning.workspace()
    learning.visit(book, learning.today())
    store.load.return_value = book
    monkeypatch.setattr(st, "user", User(email="decks@example.invalid"))
    monkeypatch.setattr(session, "_connect", lambda *_: store)
    app = start()
    for action in ["Library", "Build a deck", "Try a sample deck"]:
        click(app, action)
    store.save.side_effect = [OSError("PRIVATE"), None]
    click(app, "Save deck · 5")
    assert not app.session_state["book"]["lessons"] and "PRIVATE" not in app.error[0].value
    assert app.session_state["deck_draft"]["deck_name"] == "Space vocabulary"
    click(app, "Save deck · 5")
    assert len(app.session_state["book"]["lessons"]) == 1


def test_full_deck_can_practice_last_batch():
    app = start()
    for action in ["Explore the demo", "Library", "Build a deck"]:
        click(app, action)
    app.text_input(key="deck_name").input("Terms")
    app.text_area(key="deck_pairs").input("\n".join(f"word {i}|meaning {i}" for i in range(30))).run()
    click(app, "Save deck · 30")
    state = app.session_state["flip_" + app.session_state["current"]]
    state.update(step=30, marked=list(range(30)))
    app.run()
    next(box for box in app.selectbox if box.label == "Practice batch").select(20).run()
    click(app, "Practice marked · 10")
    assert [c["index"] for c in app.session_state["book"]["paper"]["cards"]] == list(range(20, 30))


def test_print_in_demo():
    from copy import deepcopy

    a = start()
    for page in ("Explore the demo", "Practice", "Printable exam"):
        click(a, page)
    before = deepcopy(a.session_state["book"])
    for key in ("large_text", "contrast", "still"):
        a.toggle(key=key).set_value(True).run()
        assert not a.exception
    click(a, "Prepare paper")
    paper = a.session_state["print_set"]["paper"]
    assert len(paper.items) == 5
    for fmt in ("PDF", "HTML"):
        if fmt == "HTML":
            next(w for w in a.segmented_control if w.label == "Download format").select(fmt).run()
        assert a.session_state["print_set"]["paper"] == paper
        assert {b.label for b in a.get("download_button")} >= {
            f"Worksheet · {fmt}",
            f"Answer key · {fmt}",
        }
    next(w for w in a.segmented_control if w.label == "Include").select("Written").run()
    assert "print_set" not in a.session_state
    click(a, "Prepare paper")
    assert all(not q.options for q in a.session_state["print_set"]["paper"].items)
    click(a, "Back to practice")
    assert "print_set" not in a.session_state and a.session_state["book"] == before


def test_recovery_refuses_stale_comparison(monkeypatch):
    from copy import deepcopy

    from utils.storage import Conflict

    local = Mock(revision="first")
    book = learning.workspace()
    learning.visit(book, learning.today())
    item = learning.add_lesson(
        book, "Search", "Inbox", "Learn Mode", "Beginner", examples.material("Binary search")
    )
    cloud = Mock(revision="second")
    cloud.load.return_value = deepcopy(book)
    local.load.return_value = book
    local.save.side_effect = Conflict()
    monkeypatch.setattr(st, "user", User(email="student@example.invalid"))
    monkeypatch.setattr(session, "_connect", lambda *_: local)
    a = start()
    click(a, "Open")
    click(a, "Favorite")
    assert a.session_state["conflict"] and item["starred"]
    monkeypatch.setattr(session, "_connect", lambda *_: cloud)
    cloud.load.side_effect = OSError()
    click(a, "Compare cloud copy")
    assert "cloud_preview" not in a.session_state
    cloud.load.side_effect = None
    cloud.revision = None
    click(a, "Compare cloud copy")
    assert "cloud_preview" not in a.session_state and a.session_state["pending"]
    cloud.revision = "second"
    click(a, "Compare cloud copy")
    assert a.session_state["cloud_preview"].changed == ("Search",)
    assert next(b for b in a.button if b.label == "Load cloud copy").disabled
    a.checkbox(key="confirm_replace").check().run()
    cloud.revision = "third"
    cloud.load.return_value["lessons"][0]["notes"] = "Latest note"
    click(a, "Load cloud copy")
    assert "cloud_preview" not in a.session_state and a.session_state["pending"]
    assert a.session_state["book"]["lessons"][0]["starred"]
    click(a, "Compare cloud copy")
    assert not a.checkbox(key="confirm_replace").value
    a.checkbox(key="confirm_replace").check().run()
    click(a, "Load cloud copy")
    assert a.session_state["page"] == "Library" and not a.session_state["pending"]
    assert a.session_state["book"]["lessons"][0]["notes"] == "Latest note"
    cloud.save.assert_not_called()


def test_unicode_worksheet_fallback():
    a = start()
    click(a, "Explore the demo")
    a.session_state["book"]["lessons"][0]["material"]["quiz"][0]["question"] = "What is λ?"
    for page in ("Practice", "Printable exam", "Prepare paper"):
        click(a, page)
    assert list(a.session_state["print_set"]["files"]) == ["HTML"]
    assert {b.label for b in a.get("download_button")} >= {"Worksheet · HTML", "Answer key · HTML"}
    next(w for w in a.toggle if w.label == "Missed or partial answers only").set_value(True).run()
    assert not a.exception and "print_set" not in a.session_state


def test_guided_checkpoint_and_focus_retry():
    app = start()
    click(app, "Explore the demo")
    app.segmented_control(key="coachMinutes").select(5).run()
    click(app, "Start session")
    book = app.session_state["book"]
    paper = book["paper"]
    assert len(paper["cards"]) == 2 and len(paper["guide"]["warmup"]) == 1
    click(app, "Start recall")
    click(app, "Save and exit")
    click(app, "Resume test")
    next(t for t in app.toggle if t.label == "Reveal answer").set_value(True).run()
    click(app, "Start checkpoint")
    assert not book["activity"]
    app.radio[0].set_value("A")
    app.segmented_control[0].select("Sure")
    click(app, "Save and continue")
    app.text_area[0].input("7")
    click(app, "Save and continue")
    click(app, "Submit test")
    assert paper["phase"] == "complete"
    assert book["activity"][learning.today().isoformat()]["answers"] == 2
    click(app, "Back to desk")
    assert app.segmented_control(key="coachMinutes").value == 5
    click(app, "Progress")
    app.segmented_control(key="progress_view").select("Focus").run()
    assert not app.exception
    click(app, "Practice weak spots")
    assert len(book["paper"]["cards"]) == 1 and book["paper"]["cards"][0]["index"] == 0
    click(app, "Progress")
    app.segmented_control(key="progress_view").select("Focus").run()
    assert not any(b.label == "Practice weak spots" for b in app.button)


def test_personalized_recap_uses_saved_correction():
    app = start()
    click(app, "Explore the demo")
    book = app.session_state["book"]
    item = book["lessons"][1]
    learning.record_answer(book, item, 0, "partial", learning.today())
    item["mistakes"]["0"].update(reason="Forgot a fact", note="Recall before checking.")
    app.run()
    click(app, "Start session")
    assert any("missing fact" in e.value for e in app.markdown)
    assert any(e.value == "Recall before checking." for e in app.text)


def test_sources_sample_and_saved_practice():
    from backend import transfer

    app = start()
    for action in ("Explore the demo", "Study multiple documents", "Try sample notes"):
        click(app, action)
    click(app, "carbon")
    assert app.text_input(key="source_question").value == "carbon"
    click(app, "Reset search")
    app.text_input(key="source_question").input("carbon dioxide").run()
    assert not app.exception
    assert any("D2 · block 1" in e.label for e in app.expander)
    app.text_input(key="source_title").input("Carbon cycle")
    click(app, "Save as lesson")
    assert "source_docs" not in app.session_state
    lesson = app.session_state["book"]["lessons"][0]
    assert lesson["title"] == "Carbon cycle" and lesson["material"]["quiz"]
    assert "D1 · block 1" in lesson["material"]["summary"]
    assert b"Plants.txt" not in transfer.export_pack([lesson])
    click(app, "Open")
    assert not app.exception


def test_upload_sources_invalidates_old_results():
    app = start()
    click(app, "Explore the demo")
    click(app, "Sources")
    app.file_uploader[0].upload(
        "Private.txt", b"The sun powers the process of photosynthesis.", "text/plain"
    ).run()
    click(app, "Read documents")
    assert "source_docs" in app.session_state
    app.text_input(key="source_question").input("Neptune").run()
    assert not app.exception and not any(b.label == "Save as lesson" for b in app.button)
    app.file_uploader[0].upload(
        "Other.md", b"Notes from an entirely different chapter.", "text/markdown"
    ).run()
    assert "source_docs" not in app.session_state and not app.exception


def test_timed_exam_saved_and_expired(monkeypatch):
    from backend import exams

    now = 100
    monkeypatch.setattr(exams, "time", lambda: now)
    a = start()
    click(a, "Explore the demo")
    click(a, "Practice")
    a.segmented_control[0].select("Multiple choice").run()
    a.toggle(key="timed_exam").set_value(True).run()
    a.select_slider(key="exam_minutes").set_value(1).run()
    click(a, "Start test · 3")
    book = a.session_state["book"]
    a.radio[0].set_value("A")
    click(a, "Save and exit")
    now += 65
    click(a, "Resume test")
    assert "paper" not in book and book["exam_history"][0]["unanswered"] == 2
    assert book["activity"][learning.today().isoformat()]["answers"] == 1
    click(a, "Retry missed")
    assert "timer" not in book["paper"]


def test_timeout_does_not_give_free_credit(monkeypatch):
    from backend import exams

    now = 100
    monkeypatch.setattr(exams, "time", lambda: now)
    a = start()
    click(a, "Explore the demo")
    click(a, "Practice")
    a.toggle(key="timed_exam").set_value(True).run()
    click(a, "Start test · 5")
    now += 601
    a.run()
    assert not a.exception and not a.session_state["book"]["activity"]
    assert not any(b.label == "Review mistakes" for b in a.button)
    assert a.session_state["book"]["exam_history"][0]["correct"] == 0


def test_rewards_demo_title_and_review():
    a = start()
    click(a, "Explore the demo")
    click(a, "View rewards")
    click(a, "Review cards")
    click(a, "Reveal answer")
    assert "rewards" not in a.session_state["book"]
    click(a, "Good")
    click(a, "Rewards")
    assert a.session_state["book"]["rewards"]["xp"] == 10
    next(w for w in a.selectbox if w.label == "Title on your desk").select("First light").run()
    click(a, "Pin title")
    click(a, "Desk")
    assert a.session_state["book"]["rewards"]["pinned"] == "First light"
    click(a, "View rewards")
    click(a, "Practice now")
    assert a.session_state["book"]["rewards"]["xp"] == 10


def test_orbit_match_to_targeted_practice():
    from copy import deepcopy

    a = start()
    click(a, "Explore the demo")
    original = deepcopy(a.session_state["book"])
    click(a, "Rewards")
    click(a, "Orbit Match")
    click(a, "Start round · 4 pairs")
    missed = a.session_state["orbit"]["queue"][0]
    for turn in range(5):
        game = a.session_state["orbit"]
        ref = game["queue"][1 if turn == 0 else 0]
        click(a, "Choose " + chr(65 + game["choices"].index(ref)))
        click(a, "Next prompt" if turn < 4 else "See results")
    assert a.session_state["book"] == original
    click(a, "Practice tricky cards")
    cards = a.session_state["book"]["paper"]["cards"]
    assert [(c["lesson"], c["index"]) for c in cards] == [missed]
    click(a, "Rewards")
    assert not any(b.label == "Orbit Match" for b in a.button)


def test_orbit_remix_and_deleted_card():
    a = start()
    click(a, "Explore the demo")
    click(a, "Rewards")
    click(a, "Orbit Match")
    click(a, "Start round · 4 pairs")
    refs = a.session_state["orbit"]["choices"]
    for turn in range(4):
        ref = a.session_state["orbit"]["queue"][0]
        click(a, "Choose " + chr(65 + refs.index(ref)))
        click(a, "Next prompt" if turn < 3 else "See results")
    assert not any(b.label == "Practice tricky cards" for b in a.button)
    click(a, "Remix same cards")
    assert set(a.session_state["orbit"]["queue"]) == set(refs)
    a.session_state["book"]["lessons"] = []
    a.run()
    assert not a.exception and "orbit" not in a.session_state


def test_daily_orbit_result_remix_and_midnight(monkeypatch):
    from copy import deepcopy
    from datetime import date

    day = date(2026, 12, 31)
    monkeypatch.setattr(learning, "today", lambda: day)
    a = start()
    click(a, "Explore the demo")
    original = deepcopy(a.session_state["book"])
    click(a, "Daily Orbit")
    click(a, "Play Daily Orbit · 5 pairs")
    click(a, "Desk")
    click(a, "Resume Orbit")
    for turn in range(5):
        game = a.session_state["orbit"]
        click(a, "Choose " + chr(65 + game["choices"].index(game["queue"][0])))
        click(a, "Next prompt" if turn < 4 else "See results")
    saved = deepcopy(a.session_state["book"])
    assert saved["daily_orbit"]["perfect"] == 1
    assert {k: v for k, v in saved.items() if k != "daily_orbit"} == original
    assert "★★★★★" in a.code[0].value
    click(a, "Remix same cards")
    assert "daily" not in a.session_state["orbit"]
    click(a, "Change round")
    assert not any(b.label.startswith("Play Daily Orbit") for b in a.button)
    assert saved == a.session_state["book"]
    day = date(2027, 1, 1)
    a.run()
    click(a, "Play Daily Orbit · 5 pairs")
    day = date(2027, 1, 2)
    a.run()
    assert not a.exception and "daily" not in a.session_state["orbit"]
    assert saved["daily_orbit"] == a.session_state["book"]["daily_orbit"]


def test_mobile_routes_and_session_drafts():
    a = start()
    click(a, "Explore the demo")
    for key, page in (
        ("Books", "Library"),
        ("Revise", "Review"),
        ("Tests", "Practice"),
        ("Home", "Desk"),
    ):
        click(a, key)
        assert a.session_state["page"] == page
    click(a, "Open")
    ref = a.session_state["current"]
    a.segmented_control[0].select("Notes").run()
    a.text_area[0].input("Keep this draft").run()
    click(a, "Home")
    assert not a.session_state["book"]["lessons"][0]["notes"]
    click(a, "Open")
    a.segmented_control[0].select("Notes").run()
    assert a.text_area[0].value == "Keep this draft"
    click(a, "Discard draft")
    assert a.text_area[0].value == ""
    a.text_area[0].input("Save this").run()
    click(a, "Save notes")
    assert a.session_state["book"]["lessons"][0]["notes"] == "Save this"
    assert ref not in a.session_state["note_drafts"]
    a.text_area[0].input("Another draft").run()
    click(a, "Exit demo")
    assert "note_drafts" not in a.session_state


def test_note_draft_requires_explicit_replace_after_recall():
    a = start()
    click(a, "Explore the demo")
    click(a, "Open")
    a.segmented_control[0].select("Notes").run()
    a.text_area[0].input("Draft").run()
    a.segmented_control[0].select("Lesson").run()
    item = a.session_state["book"]["lessons"][0]
    item["notes"] = "New recall"
    a.segmented_control[0].select("Notes").run()
    assert any(b.label == "Replace saved notes" for b in a.button)
    assert item["notes"] == "New recall"
    click(a, "Discard draft")
    assert a.text_area[0].value == "New recall"


def test_saved_appearance_restores_and_rejects_invalid_settings(monkeypatch):
    from copy import deepcopy

    store = Mock()
    store.load.return_value = learning.workspace()
    monkeypatch.setattr(st, "user", User(email="preferences@example.invalid", name="Casey"))
    monkeypatch.setattr(session, "_connect", lambda *_: store)
    a = start()
    a.selectbox(key="sky").select("Sunset").run()
    a.slider(key="glow").set_value(0).run()
    for key in ("compact", "still", "large_text", "contrast"):
        a.toggle(key=key).set_value(True).run()
    assert "appearance" not in a.session_state["book"]
    click(a, "Save appearance")
    book = deepcopy(store.save.call_args.args[0])
    store.load.return_value = book
    b = start()
    assert b.selectbox(key="sky").value == "Sunset"
    assert b.slider(key="glow").value == 0
    assert all(b.toggle(key=k).value for k in ("compact", "still", "large_text", "contrast"))
    book["appearance"] = {"sky": "invalid", "glow": -10, "still": "yes"}
    c = start()
    assert c.selectbox(key="sky").value == "Aurora" and c.slider(key="glow").value == 72
    assert not c.toggle(key="still").value


def test_walkthrough_from_desk_to_review_and_replay():
    a = start()
    click(a, "Explore the demo")
    click(a, "Start walkthrough")
    click(a, "Add Black holes to Library")
    assert len(a.session_state["book"]["lessons"]) == 4
    click(a, "Try the quiz")
    a.radio[0].set_value("B")
    click(a, "Check answer")
    click(a, "Continue to Review")
    assert a.session_state["page"] == "Review"
    click(a, "Desk")
    assert not any(b.label == "Start walkthrough" for b in a.button)
    click(a, "Getting started")
    click(a, "Reopen Black holes")
    assert len(a.session_state["book"]["lessons"]) == 4
    assert a.session_state["book"]["lessons"][0]["results"] == {"0": "correct"}
    click(a, "End walkthrough")


def test_hide_walkthrough_and_jump_to_practice():
    a = start()
    click(a, "Explore the demo")
    click(a, "Hide tips")
    assert a.session_state["book"]["guide_hidden"]
    click(a, "Getting started")
    click(a, "Go to Practice")
    assert a.session_state["page"] == "Practice"


def test_failed_black_holes_lesson_has_no_ai_fallback_cost(monkeypatch):
    store = Mock()
    store.load.return_value = learning.workspace()
    monkeypatch.setattr(st, "user", User(email="student@example.invalid"))
    monkeypatch.setattr(session, "_connect", lambda *_: store)
    post = Mock()
    post.return_value = ai_handler.httpx.Response(
        200, json={"choices": [{"finish_reason": "length", "message": {"content": "A partial answer"}}]}
    )
    monkeypatch.setattr(ai_handler.httpx.AsyncClient, "send", AsyncMock(side_effect=post))
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake")
    monkeypatch.setattr(ai_handler.requests, "post", post)
    monkeypatch.setattr(ai_handler.httpx.AsyncClient, "post", AsyncMock(side_effect=post))
    a = start()
    a.text_input(key="topic").input("Define Black Holes.")
    click(a, "Create lesson")
    assert post.call_count == 2 and not a.session_state["book"]["lessons"]
    assert a.text_input(key="topic").value == "Define Black Holes."
    click(a, "Add Black holes to Library")
    assert post.call_count == 2
    item = a.session_state["book"]["lessons"][0]
    assert len(item["material"]["quiz"]) == 3 and "NASA" in item["material"]["explanation"]


def test_instant_lesson_from_definition_request_and_reopen():
    a = start()
    click(a, "Explore the demo")
    a.text_input(key="topic").input("Define Total Internal Reflection.").run()
    click(a, "Save and open instant lesson")
    item = a.session_state["book"]["lessons"][0]
    assert item["title"] == "Total internal reflection"
    assert len(item["material"]["quiz"]) == 3
    click(a, "Desk")
    a.text_input(key="topic").input("What is total internal reflection?").run()
    click(a, "Open instant lesson")
    assert a.session_state["current"] == item["id"] and len(a.session_state["book"]["lessons"]) == 4
    assert examples.instant_title("Explain total internal reflection in sensors") is None


def test_timed_out_lesson_preserves_input_and_instant_option(monkeypatch):
    store = Mock()
    store.load.return_value = learning.workspace()
    monkeypatch.setattr(st, "user", User(email="student@example.invalid"))
    monkeypatch.setattr(session, "_connect", lambda *_: store)
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake")
    failed = AsyncMock(side_effect=ai_handler.httpx.ReadTimeout("private"))
    monkeypatch.setattr(ai_handler.httpx.AsyncClient, "post", failed)
    monkeypatch.setattr(ai_handler.httpx.AsyncClient, "send", failed)
    a = start()
    a.text_input(key="topic").input("Define Total Internal Reflection.")
    click(a, "Create lesson")
    assert (
        "timed out" in a.warning[0].value
        and a.text_input(key="topic").value == "Define Total Internal Reflection."
    )
    assert not a.session_state["book"]["lessons"]
    click(a, "Save and open instant lesson")
    assert failed.await_count == 2 and len(a.session_state["book"]["lessons"]) == 1


def test_saved_reuse_and_fresh_copy(monkeypatch):
    store = Mock()
    store.load.return_value = learning.workspace()
    monkeypatch.setattr(st, "user", User(email="a@example.invalid"))
    monkeypatch.setattr(session, "_connect", lambda *_: store)
    generate = Mock(return_value=examples.material("Binary search"))
    monkeypatch.setattr(ai_handler, "generate", generate)
    a = start()
    a.text_input(key="topic").input("Search")
    click(a, "Create lesson")
    original = a.session_state["current"]
    click(a, "Desk")
    a.text_input(key="topic").input("Search").run()
    click(a, "Reopen saved lesson")
    assert a.session_state["current"] == original and generate.call_count == 1
    click(a, "Desk")
    a.text_input(key="topic").input("Search").run()
    click(a, "Generate fresh copy")
    assert a.session_state["current"] != original and generate.call_count == 2
    assert len(a.session_state["book"]["lessons"]) == 2
