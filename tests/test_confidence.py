"""A rating describes only the attempt on which the learner made it."""

from copy import deepcopy
from datetime import date

import pytest

from backend import confidence, examples, exams
from backend import learning as L

DAY = date(2026, 9, 22)


@pytest.fixture
def book():
    book = L.workspace()
    for title, (subject, *_) in examples.LESSONS.items():
        L.set_subject(book, subject)
        L.add_lesson(book, title, subject, "Learn Mode", "Beginner", examples.material(title), day=DAY)
    return book


def test_current_grades_subjects_and_retries(book):
    a, b, c = book["lessons"]
    assert not confidence.summarize(confidence.latest(book)).total
    L.record_answer(book, a, 0, "incorrect", DAY, confidence="Sure")
    L.record_answer(book, a, 1, "partial", DAY, confidence="Sure")
    L.record_answer(book, b, 0, "correct", DAY, confidence="Guess")
    L.record_answer(book, b, 1, "incorrect", DAY, confidence="Guess")
    L.record_answer(book, c, 0, "correct", DAY, confidence="Unsure")
    L.record_answer(book, c, 1, "correct", DAY)
    report = confidence.summarize(confidence.latest(book))
    assert report.rows == {"Guess": (1, 2), "Unsure": (1, 1), "Sure": (0, 2)}
    assert report.total == 5
    assert report.correct_guesses == [(b["id"], 0)]
    assert report.sure_misses == [(a["id"], 0), (a["id"], 1)]
    assert len(confidence.latest(book, a["subject"])) == 2
    L.rate(a, 0, "easy", DAY)
    assert confidence.summarize(confidence.latest(book)) == report
    L.record_answer(book, a, 0, "correct", DAY, confidence="Sure")
    L.record_answer(book, a, 1, "correct", DAY)
    update = confidence.summarize(confidence.latest(book))
    assert update.total == 4 and not update.sure_misses
    assert update.rows["Sure"] == (1, 1)
    book["lessons"].remove(b)
    assert not confidence.summarize(confidence.latest(book)).correct_guesses


@pytest.mark.parametrize("grade", ["correct", "partial", "incorrect"])
def test_rating_does_not_change_scoring_or_scheduling(book, grade):
    plain = deepcopy(book)
    L.record_answer(plain, plain["lessons"][0], 0, grade, DAY)
    for rating in L.CONFIDENCE:
        trial = deepcopy(book)
        lesson = trial["lessons"][0]
        L.record_answer(trial, lesson, 0, grade, DAY, confidence=rating)
        assert lesson.pop("confidence") == {"0": rating}
        assert trial == plain


def test_ratings_stay_in_draft_until_final_grade(book):
    item = book["lessons"][-1]
    exams.start(book, [(item["id"], 0), (item["id"], 1)], "Mock exam")
    exams.respond(book, "A", False, confidence="Sure", pause=True)
    exams.respond(book, "", False, confidence="Sure", pause=True)
    assert "confidence" not in book["paper"]["cards"][0]
    exams.respond(book, "B", False, confidence="Guess")
    exams.respond(book, "A different explanation", True, confidence="Sure")
    exams.submit(book)
    assert not confidence.latest(book)
    book["paper"]["cards"][1]["grade"] = "partial"
    exams.finish(book, DAY)
    snapshot = confidence.summarize(book["last_paper"]["cards"])
    assert snapshot == confidence.summarize(confidence.latest(book))
    assert "Confidence: Guess" in exams.correction_sheet(book)
    L.record_answer(book, item, 0, "correct", DAY)
    assert confidence.summarize(book["last_paper"]["cards"]) == snapshot
    assert confidence.summarize(confidence.latest(book)).total == 1


def test_invalid_rating_cannot_partially_commit(book):
    item = book["lessons"][-1]
    before = deepcopy(book)
    with pytest.raises(ValueError):
        L.record_answer(book, item, 0, "correct", DAY, confidence="invalid")
    assert before == book
    exams.start(book, [(item["id"], 0), (item["id"], 1)], "Mock exam")
    with pytest.raises(ValueError):
        exams.respond(book, "A", False, confidence="invalid")
    assert not book["paper"]["cards"][0]["answer"]
    for q in item["material"]["quiz"][:2]:
        exams.respond(book, q["answer"], False)
    exams.submit(book)
    book["paper"]["cards"][1]["confidence"] = "invalid"
    with pytest.raises(ValueError):
        exams.finish(book, DAY)
    assert book["activity"] == {} and not item["results"]
