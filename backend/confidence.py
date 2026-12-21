"""Compare pre-answer judgments with grades, without changing the review schedule."""

from dataclasses import dataclass

from backend import exams
from backend import learning as L


@dataclass(frozen=True)
class Report:
    # Each row contains the number correct and the number rated.
    rows: dict[str, tuple[int, int]]
    sure_misses: list[tuple[str, int]]
    correct_guesses: list[tuple[str, int]]

    @property
    def total(self):
        return sum(total for _, total in self.rows.values())


def latest(book, subject=None):
    """Build the same card shape as a finished test, one observation per question."""
    return [
        {"lesson": item["id"], "index": int(i), "grade": item["results"][i], "confidence": rating}
        for item in book["lessons"]
        if subject is None or item["subject"] == subject
        for i, rating in item.get("confidence", {}).items()
        if i in item["results"]
    ]


def summarize(cards):
    rows = dict.fromkeys(L.CONFIDENCE, (0, 0))
    misses, guesses = [], []
    for card in cards:
        rating = card.get("confidence")
        if rating not in rows or "grade" not in card:
            continue
        right = card["grade"] == "correct"
        correct, total = rows[rating]
        rows[rating] = (correct + int(right), total + 1)
        if rating == "Sure" and not right:
            misses.append(exams.reference(card))
        if rating == "Guess" and right:
            guesses.append(exams.reference(card))
    return Report(rows, misses, guesses)
