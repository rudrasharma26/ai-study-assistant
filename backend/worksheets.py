"""Printable question sets. Export only prompts, options and the separate answer key."""

from dataclasses import dataclass
from html import escape
from io import BytesIO
from uuid import uuid4

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from backend import exams

SIZES = {"A4": A4, "Letter": LETTER}
SPACING = {"Compact": 2, "Standard": 4, "Extra": 7}


@dataclass(frozen=True)
class Item:
    prompt: str
    options: tuple[tuple[str, str], ...]
    answer: str

    @property
    def solution(self):
        if self.options:
            return f"{self.answer}. {dict(self.options)[self.answer]}"
        return self.answer


@dataclass(frozen=True)
class Paper:
    code: str
    items: tuple[Item, ...]
    size: str
    lines: int


def build(book, refs, size="A4", spacing="Standard"):
    bank = exams.bank(book)
    if not 1 <= len(refs) <= exams.LIMIT or len(set(refs)) != len(refs) or not set(refs) <= bank.keys():
        raise ValueError("Choose 1 to 20 different questions from your library.")
    if size not in SIZES or spacing not in SPACING:
        raise ValueError("Choose a supported paper size and writing space.")
    items = []
    for ref in refs:
        q = bank[ref][1]
        options = tuple(q["options"].items()) if q["type"] == "mcq" else ()
        items.append(Item(q["question"], options, q["answer"]))
    return Paper(uuid4().hex[:8].upper(), tuple(items), size, SPACING[spacing])


def pdf_supported(paper):
    """Avoid silently losing characters or producing an excessively long PDF."""
    length = 0
    for q in paper.items:
        for value in (q.prompt, q.answer, *(v for _, v in q.options)):
            if not value.isascii() and not _winansi(value):
                return False
            if any((ord(c) < 32 or ord(c) == 127) and c not in "\n\r\t" for c in value):
                return False
            length += len(value) + 60 * (value.count("\n") + value.count("\r"))
    return length <= 48000


def _winansi(text):
    try:
        text.encode("cp1252")
        return True
    except UnicodeEncodeError:
        return False


def _wrap(text, width, font, size):
    for paragraph in text.expandtabs(4).splitlines() or [""]:
        # Keep leading spaces and alignment in code and equations.
        start = split = 0
        used = 0
        for i, char in enumerate(paragraph):
            advance = stringWidth(char, font, size)
            if used + advance > width:
                cut = split if split > start else i
                yield paragraph[start:cut]
                start = cut
                used = stringWidth(paragraph[start:i], font, size)
            if char.isspace():
                split = i + 1
            used += advance
        yield paragraph[start:]


def pdf(paper, *, key=False):
    """Draw bounded lines on numbered sheets. Keep normal questions on one page."""
    if not pdf_supported(paper):
        raise ValueError("Use printable HTML for this paper.")
    stream = BytesIO()
    width, height = SIZES[paper.size]
    c = Canvas(stream, pagesize=(width, height))
    title = "Answer key" if key else "Practice exam"
    c.setTitle(f"StudyVerse | {title} | {paper.code}")
    c.setAuthor("StudyVerse")
    ink, accent, muted, rule = [colors.HexColor(x) for x in ("#18223c", "#5340ab", "#47576b", "#b7c1d2")]
    left, right, bottom = 44, width - 44, 58

    def text(x, y, value, size=10, color=ink, bold=False, end=False):
        c.setFillColor(color)
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        (c.drawRightString if end else c.drawString)(x, y, value)

    def line(y, x=left):
        c.setStrokeColor(rule)
        c.setLineWidth(0.6)
        c.line(x, y, right, y)

    def page():
        num = c.getPageNumber()
        text(left, height - 45, "STUDYVERSE   /   PRACTICE", 10, accent, True)
        text(right, height - 45, f"SET   {paper.code}", 10, muted, True, True)
        line(height - 56)
        line(44)
        text(left, 29, f"{title}   /   {paper.code}", 9, muted)
        text(right, 29, f"Page {num}", 9, muted, end=True)
        if num > 1:
            return height - 83
        text(left, height - 91, title, 24, ink, True)
        text(
            right,
            height - 89,
            f"{len(paper.items)} question{'s' if len(paper.items) != 1 else ''}",
            11,
            accent,
            True,
            True,
        )
        if key:
            text(
                left,
                height - 114,
                "Check written answers for meaning. Other wording may also be correct.",
                10,
                muted,
            )
            return height - 145
        text(left, height - 112, "Circle one option or write your response on the lines.", 10, muted)
        text(left, height - 143, "Name", 10, muted, True)
        text(right - 144, height - 143, "Date", 10, muted, True)
        c.line(left + 38, height - 145, right - 166, height - 145)
        c.line(right - 110, height - 145, right, height - 145)
        return height - 181

    y = page()
    x = left + 34
    for n, q in enumerate(paper.items, 1):
        rows = [("prompt", "", part, 16) for part in _wrap(q.prompt, right - x, "Helvetica-Bold", 11)]
        if key:
            rows.extend(
                ("key", "", part, 15) for part in _wrap(q.solution, right - x - 13, "Helvetica", 11)
            )
        elif q.options:
            for letter, value in q.options:
                rows.extend(
                    ("option", letter if i == 0 else "", part, 16)
                    for i, part in enumerate(_wrap(value, right - x - 21, "Helvetica", 11))
                )
        else:
            rows.extend(("line", "", "", 23) for _ in range(paper.lines))
        needed = sum(r[3] for r in rows) + 5
        if y - bottom < min(needed, height - 83 - bottom) and y < height - 181:
            c.showPage()
            y = page()
        for i, (kind, prefix, part, step) in enumerate(rows):
            if y - step < bottom:
                c.showPage()
                y = page()
                text(left, y, f"Question {n} continued", 9, accent, True)
                y -= 21
            if not i:
                text(left, y, f"{n:02}", 12, accent, True)
            if kind == "prompt":
                text(x, y, part, 11, bold=True)
                if i + 1 < len(rows) and rows[i + 1][0] != "prompt":
                    y -= 5
            elif kind == "key":
                c.setStrokeColor(accent)
                c.setLineWidth(2)
                c.line(x + 1, y - 4, x + 1, y + 11)
                text(x + 13, y, part, 11)
            elif kind == "option":
                text(x + 2, y, prefix, 10, accent, True)
                text(x + 21, y, part, 11)
            else:
                line(y - 1, x)
            y -= step
        y -= 17
    c.save()
    return stream.getvalue()


def html(paper, *, key=False):
    """Self-contained, selectable Unicode text. No active content or external assets."""
    title = "Answer key" if key else "Practice exam"
    intro = (
        "Check written answers for meaning. Other wording may also be correct."
        if key
        else "Circle one option or write your response on the lines."
    )
    blocks = []
    for n, item in enumerate(paper.items, 1):
        if key:
            body = f'<p class="key" dir="auto">{escape(item.solution)}</p>'
        elif item.options:
            choices = "".join(
                f"<li><b>{escape(k)}.</b> <bdi>{escape(v)}</bdi></li>" for k, v in item.options
            )
            body = f"<ul>{choices}</ul>"
        else:
            body = '<div class="line" aria-hidden="true"></div>' * paper.lines
        blocks.append(f"<section><h2>{n}. <bdi>{escape(item.prompt)}</bdi></h2>{body}</section>")
    fields = "" if key else "<p>Name ____________________________ &nbsp; Date ______________</p>"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{title} | StudyVerse | {paper.code}</title><style>
@page {{ size:{paper.size}; margin:16mm }}
body{{font:11pt/1.55 system-ui,sans-serif;color:#18223c;max-width:48rem;margin:auto;padding:1rem;overflow-wrap:anywhere}}
header{{color:#5340ab;font-weight:bold;border-bottom:1px solid #bbc4d4;padding-bottom:8pt}}
h1{{margin-bottom:.3rem}}h2{{font-size:12pt;break-after:avoid}}section{{margin:18pt 0;break-inside:avoid}}
bdi,.key{{white-space:pre-wrap}}ul{{list-style:none;padding-left:1.5rem}}li{{margin:.3rem 0}}
.line{{height:1.9em;border-bottom:1px solid #a9b2c5}}.key{{border-inline-start:3px solid #5340ab;padding-inline-start:1rem}}
@media print{{body{{padding:0}}}}
</style></head><body><header>STUDYVERSE &nbsp; / &nbsp; SET {paper.code}</header>
<main><h1>{title}</h1><p>{intro}</p>{fields}{"".join(blocks)}</main></body></html>""".encode()
