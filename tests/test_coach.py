"""Personalized session contracts, including older and resumed workspaces."""

import json
from copy import deepcopy
from datetime import date, timedelta

import pytest

from backend import coach, examples, exams, planner
from backend import learning as L

DAY = date(2026, 12, 21)


@pytest.fixture
def book():
    b = L.workspace()
    for title, (subject, *_) in examples.LESSONS.items():
        L.set_subject(b, subject)
        L.add_lesson(b, title, subject, "Learn Mode", "Beginner", examples.material(title), day=DAY)
    return b


def test_explains_order_and_preserves_data(book):
    a, b, c = book["lessons"]
    L.record_answer(book, a, 1, "partial", DAY)
    L.record_answer(book, a, 1, "incorrect", DAY)
    L.record_answer(book, b, 0, "incorrect", DAY, confidence="Sure")
    book["subjects"][c["subject"]] = (DAY + timedelta(days=5)).isoformat()
    original = deepcopy(book)
    session = coach.plan(book, DAY)
    assert session.check[0] == (b["id"], 0) and "Sure" in session.message
    assert session.check[1] == (a["id"], 1)
    assert book == original
    book["subjects"][c["subject"]] = (DAY + timedelta(days=1)).isoformat()
    session = coach.plan(book, DAY)
    assert session.check[0][0] == c["id"] and "tomorrow" in session.message
    book["subjects"][c["subject"]] = ""
    b.pop("confidence")
    assert "2 times" in coach.plan(book, DAY).message


def test_guesses_wait_and_recovery_is_real(book):
    a, b, _ = book["lessons"]
    L.record_answer(book, b, 0, "correct", DAY, confidence="Guess")
    L.record_answer(book, a, 1, "incorrect", DAY)
    L.record_answer(book, a, 1, "correct", DAY)
    assert coach.evidence(a).recovered == 1
    assert coach.evidence(b).guesses == 1
    assert coach.insights(book)[0].lesson == b
    today = coach.plan(book, DAY)
    for r in [(b["id"], 0), (a["id"], 1)]:
        assert r not in today.check + today.warmup
    tomorrow = coach.plan(book, DAY + timedelta(days=1))
    assert tomorrow.check[0] == (b["id"], 0)
    assert "guessed" in tomorrow.message


@pytest.mark.parametrize("minutes", [5, 10, 20])
def test_budget_and_deduplication(book, minutes):
    book["target"] = 20
    session = coach.plan(book, DAY, minutes)
    refs = session.check + session.warmup
    assert 1 <= len(session.check) <= coach.BUDGETS[minutes][0]
    assert 1 <= len(session.warmup) <= coach.BUDGETS[minutes][1]
    assert len(refs) == len(set(refs)) <= 10
    assert all(ref[0] == session.check[0][0] for ref in session.warmup)


def test_constraints_do_not_override_manual_practice(book):
    assert not coach.plan(L.workspace(), DAY).check
    book["planner"] = {"capacity": 2, "rest": [planner.WEEKDAYS[DAY.weekday()]]}
    assert "rest day" in coach.plan(book, DAY).message
    with pytest.raises(ValueError):
        coach.start(book, DAY, 10)
    book["planner"]["rest"] = []
    L.record_activity(book, "reviews", DAY)
    session = coach.plan(book, DAY)
    assert len(session.check) == 1 and not session.warmup
    L.record_activity(book, "answers", DAY)
    assert not coach.plan(book, DAY).check
    book["planner"]["capacity"] = 10
    book["target"] = 2
    assert "goal" in coach.plan(book, DAY).message
    exams.start(book, exams.daily(book, DAY), "Daily mix")
    old = deepcopy(book)
    with pytest.raises(ValueError):
        coach.start(book, DAY, 10)
    assert book == old


def test_resume_and_grade_once(book):
    item = book["lessons"][0]
    L.record_answer(book, item, 0, "incorrect", DAY)
    before = deepcopy(book)
    coach.start(book, DAY, 5)
    coach.advance(book["paper"])
    book = json.loads(json.dumps(book))
    paper = book["paper"]
    assert paper["guide"]["step"] == 0
    with pytest.raises(ValueError):
        exams.respond(book, "A", False)
    coach.advance(paper)
    with pytest.raises(ValueError):
        coach.advance(paper)
    bank = exams.bank(book)
    for c in paper["cards"]:
        exams.respond(book, bank[exams.reference(c)][1]["answer"], False)
    assert book["activity"] == before["activity"]
    exams.submit(book)
    exams.finish(book, DAY)
    assert coach.recap(paper)[0] == 1
    assert book["activity"][DAY.isoformat()]["answers"] == 3
    with pytest.raises(ValueError):
        exams.finish(book, DAY)


@pytest.mark.parametrize("lead", [False, True])
def test_deletion_during_guidance(book, lead):
    coach.start(book, DAY, 10)
    paper = book["paper"]
    lesson_id = paper["cards"][0 if lead else -1]["lesson"]
    book["lessons"] = [x for x in book["lessons"] if x["id"] != lesson_id]
    exams.forget_lesson(book, lesson_id)
    assert ("guide" not in paper) == lead
    assert lesson_id not in json.dumps(paper)
    assert paper["phase"] == ("check" if lead else "answer")


def test_focused_practice_starts_with_confident_misses(book):
    item = book["lessons"][0]
    L.record_answer(book, item, 0, "correct", DAY, confidence="Guess")
    L.record_answer(book, item, 1, "partial", DAY)
    L.record_answer(book, item, 2, "incorrect", DAY, confidence="Sure")
    assert coach.retry_refs(item) == [(item["id"], i) for i in (2, 1, 0)]


def test_single_question_and_caught_up(book):
    for item in book["lessons"]:
        for i in range(len(item["material"]["quiz"])):
            L.rate(item, i, "good", DAY)
    assert not coach.plan(book, DAY).check
    item["cards"].pop("0")
    coach.start(book, DAY, 5)
    paper = book["paper"]
    assert not paper["guide"]["warmup"]
    coach.advance(paper)
    exams.respond(book, "A", False)
    assert paper["phase"] == "check"
