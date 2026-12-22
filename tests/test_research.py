from io import BytesIO

import pytest
from reportlab.pdfgen.canvas import Canvas

from backend import research, sources


def test_mixed_sources_with_page_and_block_numbers():
    stream = BytesIO()
    c = Canvas(stream)
    c.drawString(40, 600, "Background information about leaves.")
    c.showPage()
    c.drawString(40, 600, "Leaves absorb carbon dioxide through small openings.")
    c.save()
    docs = research.read(
        [
            ("pdf", stream.getvalue()),
            ("md", b" " * 10 + b"A" * 2999 + b".Carbon dioxide enters the leaf through stomata."),
        ]
    )
    rows = research.find(docs, "How do plants absorb carbon dioxide?")
    assert [r.cite for r in rows] == ["D1 · page 2", "D2 · block 2"]
    for row in rows:
        assert row.text in row.context
        assert row.cite in research.digest(rows)
    material = research.material(rows)
    assert len(material["quiz"]) == 2
    assert "D2 · block 2" in material["quiz"][1]["question"]
    assert "D1 · page 2" in material["summary"]


def test_summary_coverage_and_no_match():
    data = b"Every sentence belongs to a unique passage. " * 9
    docs = research.read([("txt", data)] * 4)
    assert len(research.find(docs)) == 4
    assert not research.find(docs, "Why is the sky blue?")
    assert not research.find(docs, "what is the?")
    assert not research.find(docs, "sentence polar bears")
    with pytest.raises(ValueError):
        research.read([("txt", data)] * 5)


def test_reject_partial_upload_and_combined_size(monkeypatch):
    with pytest.raises(ValueError, match="D2"):
        research.read([("txt", b"hello"), ("pdf", b"invalid")])
    monkeypatch.setattr(sources, "MAX_FILE", 10)
    with pytest.raises(ValueError, match="8 MB"):
        research.read([("txt", b"hello!"), ("md", b"world!")])


def test_balances_documents_and_limits_output():
    raw = " ".join(
        f"Lesson {n} discusses the history of language family{n} and subgroup{n}." for n in range(25)
    )
    docs = research.read([("txt", raw.encode())] * 4)
    assert len(research.find(docs)) == 12
    assert len(research.find(docs, "language")) == 8


def test_shared_terms_require_two_documents():
    docs = research.read(
        [("txt", b"Carbon carbon atoms."), ("txt", b"Carbon atoms oxygen oxygen oxygen.")]
    )
    assert research.common_terms(docs) == ["carbon", "atoms"]
