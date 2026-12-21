from copy import deepcopy
from datetime import date, timedelta

import pytest

from backend import examples, notebook
from backend import learning as L

DAY = date(2026, 12, 5)


@pytest.fixture
def lesson():
    book = L.workspace()
    item = L.add_lesson(
        book, "Search", "Inbox", "Learn Mode", "Beginner", examples.material("Binary search"), day=DAY
    )
    return book, item


def test_legacy_read_is_pure_and_recovery_preserves_only_known_misses(lesson):
    book, item = lesson
    item["results"] = {"0": "incorrect", "1": "correct"}
    snapshot = deepcopy(book)
    (old,) = notebook.entries(book)
    assert old.ref == (item["id"], 0) and not old.recovered
    assert book == snapshot
    L.record_answer(book, item, 0, "correct", DAY)
    L.record_answer(book, item, 0, "correct", DAY + timedelta(days=1))
    (row,) = notebook.entries(book)
    assert row.recovered and row.record == {"misses": 1, "recovered": DAY.isoformat()}
    L.record_answer(book, item, 0, "partial", DAY + timedelta(days=2))
    (row,) = notebook.entries(book)
    assert not row.recovered and row.record["misses"] == 2 and "recovered" not in row.record


def test_notes_and_ratings_do_not_change_grade(lesson):
    book, item = lesson
    L.record_answer(book, item, 0, "incorrect", DAY)
    (row,) = notebook.entries(book)
    snapshot = deepcopy(book["activity"])
    notebook.annotate(row, "Concept gap", "  Prüfe die Sortierung.  ")
    L.rate(item, 0, "easy", DAY)
    (row,) = notebook.entries(book)
    assert not row.recovered and row.matches("PRÜFE") and row.matches("search")
    assert book["activity"] == snapshot
    content = notebook.export_notes([row])
    assert "Prüfe die Sortierung." in content and "The array is sorted" in content
    with pytest.raises(ValueError):
        notebook.annotate(row, "Other", "x" * (notebook.MAX_NOTE + 1))
    notebook.annotate(row, "Other", " ")
    assert not row.note
    book["lessons"].remove(item)
    assert notebook.entries(book) == [] and "Sortierung" not in str(book)


def test_repeat_priority_and_matching(lesson):
    book, item = lesson
    for i in (0, 1, 1, 2):
        L.record_answer(book, item, i, "incorrect", DAY)
    rows = notebook.entries(book)
    assert rows[0].index == 1
    sorted_question = next(row for row in rows if row.index == 0)
    index, chapter = notebook.related_section(sorted_question)
    assert index == 0 and "sorted" in chapter.body
    item["material"]["explanation"] = "A different topic."
    assert notebook.related_section(sorted_question) is None
