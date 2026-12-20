from datetime import date, timedelta
from io import BytesIO

import pytest
from PIL import Image

from backend import examples, parser, sources
from backend import learning as L
from utils import export

DAY = date(2026, 1, 5)


def lesson(book, title="Binary search", subject="Inbox"):
    return L.add_lesson(
        book, title, subject, "Learn Mode", "Beginner", examples.material(title), day=DAY
    )


def test_streak():
    b = L.workspace()
    for i in (0, 0, 1, 2):
        L.visit(b, DAY + timedelta(days=i))
    assert b["streak"] == 3
    L.visit(b, DAY + timedelta(days=5))
    assert b["streak"] == 1


def test_spaced_review():
    b = L.workspace()
    a = lesson(b)
    L.record_answer(b, a, 0, "correct", DAY)
    assert len(L.queue(b, DAY)) == 3
    L.rate(a, 0, "good", DAY)
    assert a["cards"]["0"]["due"] == "2026-01-06"
    L.rate(a, 0, "good", DAY + timedelta(days=1))
    assert a["cards"]["0"]["due"] == "2026-01-09"
    L.rate(a, 0, "again", DAY + timedelta(days=2))
    assert L.queue(b, DAY + timedelta(days=2))[0][2] == 0


def test_priority():
    b = L.workspace()
    subject = L.set_subject(b, "  Data   structures ", DAY + timedelta(days=2))
    a = lesson(b, subject=subject)
    other = lesson(b, "Opportunity cost")
    assert L.queue(b, DAY)[0][1] is a
    L.record_answer(b, other, 2, "incorrect", DAY)
    assert L.queue(b, DAY)[0][1] is other
    assert L.score(other) == (0, 1)
    assert len(L.queue(b, DAY, subject)) == 4
    assert subject == "Data structures"
    with pytest.raises(ValueError):
        L.set_subject(b, "  ")


def test_document_roundtrip():
    source = examples.material("Binary search")
    source["notes"] = "My sorted array"
    content = export.to_pdf(source, "Binary search")
    assert content.startswith(b"%PDF")
    pages = sources.read_pages(content, "pdf")
    assert any("My sorted array" in p for _, p in pages)
    assert b"My sorted array" in export.to_txt(source, "Binary search")


def test_later_page_retrieved():
    pages = [(1, "word " * 3000), (2, "Enzymes lower the activation energy needed for a reaction.")]
    blocks = sources.select_passages(pages, "activation energy")
    assert blocks[0][0] == 2
    assert len("\n\n".join(p for _, p in blocks)) <= sources.MAX_CONTEXT
    local = sources.local_lesson(blocks)
    assert "[p. 2]" in local["summary"] and local["quiz"]


def test_image_contains_pixels():
    buf = BytesIO()
    Image.new("RGB", (80, 60)).save(buf, "PNG")
    assert sources.image_url(buf.getvalue()).startswith("data:image/jpeg;base64,")
    with pytest.raises(ValueError):
        sources.read_pages(b"", "text")


def test_mixed_quiz():
    raw = """### **Explanation**
Example
### Quiz
**Q1 [MCQ]:** Choose
A) Yes
B) No
C) Sometimes
D) Neither
**Answer:** A
Q2: What comes next?
Answer: Tomorrow"""
    data = parser.parse_study_material(raw)
    assert data["explanation"] == "Example"
    assert [q["answer"] for q in data["quiz"]] == ["A", "Tomorrow"]


def test_exam_plan():
    from backend.planner import calendar, plan

    book = L.workspace()
    name = L.set_subject(book, "Data, logic", DAY + timedelta(days=1))
    first = lesson(book, subject=name)
    L.rate(first, 0, "easy", DAY)
    agenda, over = plan(book, DAY, 1)
    assert over[name] == 2
    assert agenda[0][1][name] == agenda[1][1][name] == 1
    assert len(L.queue(book, DAY + timedelta(days=1))) == 4
    assert len(L.queue(book, DAY)) == 3
    data = calendar(agenda)
    assert b"DTSTART;VALUE=DATE:20260106" in data and data.count(b"BEGIN:VEVENT") == 3
    assert b"Data\\, logic" in data
    assert all(len(line) <= 75 for line in data.splitlines())


def test_future_ratings():
    from backend.planner import plan

    book = L.workspace()
    first = lesson(book)
    L.rate(first, 0, "easy", DAY)
    agenda, over = plan(book, DAY, 8)
    assert not over
    assert agenda[0][1].total() == 3 and agenda[3][1].total() == 1
