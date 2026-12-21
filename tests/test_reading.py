"""Guided reading and goals operate on existing, unmodified lesson text."""

from datetime import date, timedelta

from backend import learning, reading


def test_formatted_material_stays_together():
    code = "```python\n# Title inside code\n\nprint('test')\n```"
    math = "$$\nx = 1\n\n+ 2\n$$"
    table = "| A | B |\n| --- | --- |\n" + "| 1 | 2 |\n" * 30
    text = ("First idea. " * 30) + "\n\n**Example**\n" + "\n\n".join((code, math, table))
    pages = reading.chapters(text)
    assert pages[1].title == "Example"
    for part in (code, math, table.strip()):
        assert sum(part in p.body for p in pages) == 1


def test_prose_and_numbered_sections():
    text = "This is a short sentence about energy. " * 50
    pages = reading.chapters(text)
    assert len(pages) >= 3
    assert " ".join(p.body.strip() for p in pages) == text.strip()
    steps = "\n".join(f"{n}. **Step {n}:** " + "word " * 70 for n in range(1, 5))
    pages = reading.chapters("**Process**\n" + steps)
    assert pages[0].body.startswith("**Process**\n\n1.")
    assert pages[-1].title == "Step 4"
    assert not reading.chapters("")


def test_bookmarks_are_idempotent_and_work_out_of_order():
    item = {}
    assert reading.completion(item, 3) == set()
    for n in (2, 2, 0):
        assert not reading.finish(item, n, 3)
    assert item == {"read": [0, 2], "bookmark": 1}
    assert reading.finish(item, 1, 3)
    assert item["bookmark"] == 0


def test_daily_goal_counts_practice_once_and_resets():
    book = learning.workspace()
    day = date(2026, 5, 3)
    assert reading.goal(book, day) == (0, 5)
    book["target"] = 3
    for action in ("answers", "correct", "reviews"):
        learning.record_activity(book, action, day)
    assert reading.goal(book, day) == (2, 3)
    assert reading.goal(book, day + timedelta(days=1)) == (0, 3)
