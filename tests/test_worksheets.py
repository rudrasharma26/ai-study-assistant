"""Check the actual exported files and ensure that printing has no side effects."""

from copy import deepcopy
from io import BytesIO

import pytest
from pypdf import PdfReader

from backend import examples, exams, learning
from backend import worksheets as w


@pytest.fixture
def library():
    book = learning.workspace()
    item = learning.add_lesson(
        book, "Private title", "Inbox", "Learn Mode", "Beginner", examples.material("Binary search")
    )
    item["notes"] = "Private notes"
    item["material"]["quiz"][1]["answer"] = "Written solution"
    return book, list(exams.bank(book))


@pytest.mark.parametrize("size", ["Letter", "A4"])
def test_distinct_files_and_matching_order(library, size):
    book, refs = library
    exams.start(book, refs, "Practice")
    before = deepcopy(book)
    paper = w.build(book, [refs[1], refs[0]], size, "Extra")
    assert paper.lines == 7
    for key in (False, True):
        page = PdfReader(BytesIO(w.pdf(paper, key=key))).pages[0]
        assert float(page.mediabox.height) == pytest.approx(w.SIZES[size][1])
        for text in (page.extract_text(), w.html(paper, key=key).decode()):
            assert paper.code in text and "Private" not in text
            assert ("Written solution" in text) == key
            assert ("B. The array is sorted" in text) == key
            assert ("All values are unique" in text) != key
            assert text.index("How many candidates") < text.index("Which condition")
    assert before == book


def test_unicode_print_and_escape(library):
    book, refs = library
    exams.bank(book)[refs[1]][1]["question"] = "<script>alert(1)</script> λ 中文"
    paper = w.build(book, refs)
    assert not w.pdf_supported(paper)
    with pytest.raises(ValueError):
        w.pdf(paper)
    for key in (False, True):
        text = w.html(paper, key=key).decode()
        assert "<script>" not in text and "&lt;script&gt;" in text and "λ 中文" in text


def test_page_breaks(library):
    book, refs = library
    question = exams.bank(book)[refs[0]][1]
    question["question"] = "W" * 5500 + " End"
    paper = w.build(book, refs)
    pages = PdfReader(BytesIO(w.pdf(paper))).pages
    assert len(pages) >= 2
    text = ""
    for n, page in enumerate(pages, 1):
        body = page.extract_text()
        assert f"Page {n}" in body and paper.code in body
        text += body
    assert "Question 1 continued" in text and "End" in text
    question["question"] = "A" * 48001
    assert not w.pdf_supported(w.build(book, refs))


def test_invalid_selections(library):
    book, refs = library
    for picks in ([], refs + refs, [("missing", 0)], refs * 6):
        with pytest.raises(ValueError):
            w.build(book, picks)
    with pytest.raises(ValueError):
        w.build(book, refs, "unknown")
