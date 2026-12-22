"""Practice selection, grading and recovery without external services."""

import json
from datetime import date, timedelta
from random import Random

import pytest

from backend import examples, exams
from backend import learning as L

DAY = date(2026, 12, 4)


@pytest.fixture
def book():
    workspace = L.workspace()
    for title, (subject, *_) in examples.LESSONS.items():
        L.set_subject(workspace, subject)
        L.add_lesson(
            workspace, title, subject, "Learn Mode", "Beginner", examples.material(title), day=DAY
        )
    return workspace


def test_daily_interleaves_and_skips_scheduled_cards(book):
    a, b, c = book["lessons"]
    L.record_answer(book, b, 1, "incorrect", DAY)
    L.record_answer(book, a, 0, "correct", DAY)
    book["subjects"][c["subject"]] = (DAY + timedelta(days=2)).isoformat()
    mix = exams.daily(book, DAY)
    assert mix == [(b["id"], 1), (c["id"], 0), (a["id"], 1)]
    assert len(exams.daily(book, DAY + timedelta(days=1))) == 5
    for item in book["lessons"]:
        for i in range(len(item["material"]["quiz"])):
            L.rate(item, i, "good", DAY)
    assert not exams.daily(book, DAY)


def test_custom_filters_and_unique_rotation(book):
    pool = exams.eligible(book, [])
    ordered = exams.shuffled(pool, len(pool), Random(7))
    assert len({ref[0] for ref in ordered[:3]}) == 3
    assert len(set(ordered)) == len(pool)
    lesson = book["lessons"][-1]
    L.record_answer(book, lesson, 1, "partial", DAY)
    assert exams.eligible(book, [lesson["subject"]], "short", True) == [(lesson["id"], 1)]
    assert exams.eligible(book, [lesson["subject"]], "mcq") == [(lesson["id"], 0)]
    with pytest.raises(ValueError):
        exams.start(book, [pool[0], pool[0]], "Mock exam")


def test_save_resume_skip_and_single_commit(book):
    item = book["lessons"][-1]
    refs = [(item["id"], 0), (item["id"], 1)]
    exams.start(book, refs, "Mock exam")
    exams.respond(book, "B", True, pause=True)
    with pytest.raises(ValueError):
        exams.start(book, refs, "Daily mix")
    book = json.loads(json.dumps(book))
    paper = book["paper"]
    assert paper["cards"][0]["flagged"] and paper["step"] == 0
    exams.respond(book, "B", True)
    exams.respond(book, "", False)
    with pytest.raises(ValueError):
        exams.submit(book)
    paper.update(phase="answer", step=1)
    exams.respond(book, "Not sure", False)
    exams.submit(book)
    with pytest.raises(ValueError):
        exams.finish(book, DAY)
    assert book["activity"] == {}
    assert paper["cards"][0]["grade"] == "correct"
    paper["cards"][1]["grade"] = "partial"
    exams.finish(book, DAY)
    with pytest.raises(ValueError):
        exams.finish(book, DAY)
    assert book["activity"][DAY.isoformat()] == {"answers": 2, "correct": 1}
    assert "Not sure" in exams.correction_sheet(book)
    assert "The array is sorted" in exams.correction_sheet(book)
    assert book["exam_history"][0]["correct"] == 1
    assert book["lessons"][-1]["results"] == {"0": "correct", "1": "partial"}
    assert book["lessons"][-1]["cards"]["1"]["level"] == 0


def test_deleted_lessons_remove_related_drafts_and_responses(book):
    a, b, _ = book["lessons"]
    exams.start(book, [(a["id"], 0)], "Mock exam")
    exams.respond(book, "C", False)
    exams.submit(book)
    exams.finish(book, DAY)
    exams.start(book, [(a["id"], 0), (b["id"], 0)], "Daily mix")
    exams.respond(book, "C", False)
    exams.forget_lesson(book, a["id"])
    assert "last_paper" not in book
    assert len(book["paper"]["cards"]) == 1 and book["paper"]["step"] == 0
    exams.forget_lesson(book, b["id"])
    assert "paper" not in book
    assert book["exam_history"][0]["correct"] == 1


def test_deadline_survives_reload_and_preserves_old_grades(book, monkeypatch):
    now = 1000
    monkeypatch.setattr(exams, "time", lambda: now)
    item = book["lessons"][-1]
    L.record_answer(book, item, 1, "correct", DAY)
    original_xp = book["rewards"]["xp"]
    before = item["cards"]["1"].copy()
    refs = [(item["id"], i) for i in [0, 1]]
    exams.start(book, refs, "Timed exam", minutes=1)
    now += 59
    exams.respond(book, "B", False)
    book = json.loads(json.dumps(book))
    assert exams.remaining(book["paper"]) == 1
    now += 1
    assert not exams.respond(book, "7", True)
    assert not exams.expire(book)
    assert book["paper"]["cards"][1]["grade"] == "unanswered"
    exams.finish(book, DAY)
    assert book["lessons"][-1]["cards"]["1"] == before
    assert book["activity"][DAY.isoformat()]["answers"] == 2
    summary = book["exam_history"][0]
    assert book["rewards"]["xp"] == original_xp + 10
    assert summary["elapsed"] == 60 and summary["unanswered"] == 1
    assert summary["size"] == 2 and summary["correct"] == 1
    assert "Time used" in exams.correction_sheet(book)


def test_marking_outside_timer(book, monkeypatch):
    now = 100
    monkeypatch.setattr(exams, "time", lambda: now)
    lesson = book["lessons"][-1]
    exams.start(book, [(lesson["id"], 1)], "Timed exam", minutes=3)
    exams.respond(book, "in my own words", False)
    now += 20
    exams.submit(book)
    now += 600
    assert not exams.expire(book)
    book["paper"]["cards"][0]["grade"] = "partial"
    exams.finish(book, DAY)
    assert book["exam_history"][0]["elapsed"] == 20
    assert not book["last_paper"]["timer"]["expired"]


def test_expired_sheet_and_invalid_limit(book, monkeypatch):
    now = 90
    monkeypatch.setattr(exams, "time", lambda: now)
    refs = list(exams.bank(book))[:2]
    with pytest.raises(ValueError):
        exams.start(book, refs, "Bad", minutes=-1)
    exams.start(book, refs, "Timed exam", minutes=1)
    exams.respond(book, "", False)
    exams.respond(book, "", False)
    assert book["paper"]["phase"] == "check" and not exams.expire(book)
    now += 75
    assert exams.expire(book)
    exams.finish(book, DAY)
    assert not book["activity"]
    assert "rewards" not in book
    assert book["exam_history"][0]["unanswered"] == 2
    with pytest.raises(ValueError):
        exams.finish(book, DAY)


def test_readiness_buckets_and_due_dates(book):
    item = book["lessons"][-1]
    refs = exams.eligible(book, [item["subject"]])
    L.record_answer(book, item, 0, "correct", DAY)
    L.record_answer(book, item, 1, "correct", DAY, confidence="Guess")
    L.record_answer(book, item, 2, "partial", DAY)
    assert exams.readiness(book, refs, DAY) == {
        "On track": 1,
        "Review": 1,
        "Missed / partial": 1,
        "Untested": 1,
    }
    assert exams.readiness(book, refs, DAY + timedelta(days=1))["Review"] == 2
