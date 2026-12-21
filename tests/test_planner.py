from copy import deepcopy
from datetime import date, timedelta

from backend import examples, planner
from backend import learning as L

MON = date(2026, 1, 5)


def add(book, name="Inbox", exam=None):
    L.set_subject(book, name, exam)
    return L.add_lesson(
        book, "Search", name, "Learn Mode", "Beginner", examples.material("Binary search"), day=MON
    )


def test_priority_and_saved_capacity():
    book = L.workspace()
    assert planner.preferences(book) == (10, [])
    exam = add(book, "Computing", MON + timedelta(days=1))
    late = add(book)
    L.record_answer(book, late, 0, "partial", MON)
    untouched = deepcopy(book)
    week, over = planner.schedule(book, MON, 3, ["Wed"])
    assert not over
    assert week[0].limit == 2
    assert week[0].refs == [(exam["id"], 0), (exam["id"], 1)]
    assert week[1].refs[-1] == (late["id"], 0)
    assert week[2].rest and not week[2].refs
    assert len({r for day in week for r in day.refs}) == 8
    assert sum(day.topics.total() for day in week) == 8
    assert book == untouched


def test_exam_on_rest_day_and_limit_recommendation():
    book = L.workspace()
    add(book, "English", MON + timedelta(days=1))
    week, missed = planner.schedule(book, MON, 2, ["Tue"])
    assert week[1].exams == ["English"] and not week[1].refs
    assert missed == {"English": 2}
    assert planner.fitting_limit(book, MON, 2, ["Tue"]) == 4
    assert planner.fitting_limit(book, MON, 2, ["Mon", "Tue"]) is None
    assert not planner.schedule(book, MON, 4, ["Tue"])[1]
    assert b"Exam " in planner.calendar(planner.agenda(week))


def test_scheduling_around_review_dates():
    book = L.workspace()
    lesson = add(book, "English", MON + timedelta(days=2))
    L.rate(lesson, 0, "easy", MON)
    ref = (lesson["id"], 0)
    week, missed = planner.schedule(book, MON, 6, ["Wed"])
    assert not missed and ref in week[1].refs
    week, missed = planner.schedule(book, MON, 6, ["Tue", "Wed"])
    assert ref not in week[0].refs and missed["English"] == 1
    L.set_subject(book, "English", MON)
    week, missed = planner.schedule(book, MON, 6)
    assert ref in week[3].refs and not missed
    assert not planner.upcoming(book, MON + timedelta(days=1))


def test_targeted_drill_ranks_misses_across_lessons():
    book = L.workspace()
    older = add(book)
    newer = add(book)
    add(book, "Excluded")
    L.record_answer(book, older, 2, "partial", MON)
    L.record_answer(book, older, 1, "incorrect", MON)
    L.record_answer(book, newer, 0, "incorrect", MON)
    L.record_answer(book, newer, 1, "correct", MON)
    lessons, refs = planner.focus(book, "Inbox")
    assert lessons[0][0] == older
    assert refs[:3] == [(older["id"], 1), (older["id"], 2), (newer["id"], 0)]
    assert len(set(refs)) == 7 and (newer["id"], 1) not in refs


def test_no_schedule_overflow_or_duplicate_questions():
    book = L.workspace()
    for n in range(8):
        add(book, str(n), MON + timedelta(days=n))
    L.record_activity(book, "reviews", MON)
    for limit in (1, 2, 5, 10, 50):
        week, missed = planner.schedule(book, MON, limit, ["Tue", "Fri"])
        refs = [r for d in week for r in d.refs]
        assert len(set(refs)) == len(refs) == 32 - missed.total()
        for d in week:
            assert len(d.refs) == d.topics.total() <= d.limit
            assert all(book["subjects"][subject] >= d.date.isoformat() for subject in d.topics)


def test_completed_exam_does_not_take_tomorrows_exam_slot():
    book = L.workspace()
    next_exam = add(book, "Tomorrow", MON + timedelta(days=1))
    current = add(book, "Today", MON)
    for index in range(4):
        L.rate(current, index, "good", MON)
    week, missed = planner.schedule(book, MON, 2)
    assert not missed
    assert all(ref[0] == next_exam["id"] for day in week[:2] for ref in day.refs)
