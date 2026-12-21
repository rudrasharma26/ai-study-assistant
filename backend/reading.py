"""Make navigable reading stops without rewriting source Markdown."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Chapter:
    title: str
    body: str


HEADING = re.compile(r"^#{1,6}\s+(.+)|^\*\*([^*]{2,70})\*\*:?\s*$")
POINT = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\*\*([^*]{2,70})\*\*")


def _blocks(text):
    """Preserve code, display math, tables and multiline list items."""
    pending = []
    fence = None
    for line in text.splitlines():
        stripped = line.strip()
        if fence:
            pending.append(line)
            if stripped.startswith(fence):
                fence = None
            continue
        new = next((mark for mark in ("```", "~~~", "$$") if stripped.startswith(mark)), None)
        if pending and (new or not stripped or HEADING.match(line) or POINT.match(line)):
            yield "\n".join(pending)
            pending = []
        if new and stripped.count(new) == 1:
            fence = new
        if stripped:
            pending.append(line)
    if pending:
        yield "\n".join(pending)


def _paragraphs(text):
    """Give long, unformatted prose a break at sentence boundaries."""
    for block in _blocks(text):
        if (
            len(block.split()) < 130
            or block.startswith(("#", ">", "-", "+"))
            or any(c in block for c in "\n$`*_|[]~")
            or re.match(r"\d+[.)] ", block)
        ):
            yield block
            continue
        start = 0
        for match in re.finditer(r"(?<=[.!?]) +(?=[A-Z])", block):
            if len(block[start : match.start()].split()) >= 85:
                yield block[start : match.start()]
                start = match.end()
        if start < len(block):
            yield block[start:]


def chapters(text):
    """Favor meaningful headings over an exact word count."""
    groups = []
    current = []
    size = 0
    for block in _paragraphs(text):
        weight = len(block.split()) + 4 * block.count("\n")
        heading = HEADING.match(block.splitlines()[0])
        # Keep a title or a lead-in with the material it introduces.
        starts_part = heading and size >= 15
        long = size >= 50 and size + weight > 135
        if (
            current
            and (starts_part or long)
            and not (HEADING.fullmatch(current[-1]) or current[-1].rstrip().endswith(":"))
        ):
            groups.append(current)
            current, size = [], 0
        current.append(block)
        size += weight
    if current:
        groups.append(current)
    result = []
    for i, blocks in enumerate(groups):
        body = "\n\n".join(blocks)
        first = blocks[0].splitlines()[0]
        match = HEADING.match(first) or POINT.match(first)
        title = "The big idea" if i == 0 else f"Part {i + 1}"
        if match:
            title = next(x for x in match.groups() if x).strip("* :")
        result.append(Chapter(title, body))
    return result


def completion(lesson, count):
    return {i for i in lesson.get("read", []) if 0 <= i < count}


def finish(lesson, index, count):
    done = completion(lesson, count)
    done.add(index)
    lesson["read"] = sorted(done)
    lesson["bookmark"] = next(
        (n for n in range(index + 1, count) if n not in done),
        next((n for n in range(count) if n not in done), 0),
    )
    return len(done) == count


def goal(book, day):
    """Give credit for practice even on a difficult day."""
    counts = book["activity"].get(day.isoformat(), {})
    return counts.get("answers", 0) + counts.get("reviews", 0), book.get("target", 5)
