"""Question-level corrections. Never copy submitted responses or call a model."""

import re
from dataclasses import dataclass

from backend import learning, reading

REASONS = ("Unsorted", "Concept gap", "Forgot a fact", "Misread question", "Calculation", "Other")
MAX_NOTE = 400


@dataclass(frozen=True)
class Entry:
    lesson: dict
    index: int
    record: dict

    @property
    def ref(self):
        return self.lesson["id"], self.index

    @property
    def question(self):
        return self.lesson["material"]["quiz"][self.index]

    @property
    def recovered(self):
        return self.lesson["results"][str(self.index)] == "correct"

    @property
    def reason(self):
        return self.record.get("reason", REASONS[0])

    @property
    def note(self):
        return self.record.get("note", "")

    def matches(self, query):
        text = " ".join((self.lesson["title"], self.question["question"], self.note))
        return query.strip().casefold() in text.casefold()


def entries(book):
    """Include legacy misses on read, without changing the workspace."""
    result = []
    for item in book["lessons"]:
        records = item.get("mistakes", {})
        for key, grade in item["results"].items():
            if grade == "correct" and key not in records:
                continue
            result.append(Entry(item, int(key), records.get(key, {"misses": 1})))
    # Repeat misses first, newest known date breaks ties.
    return sorted(
        result, key=lambda e: (e.record["misses"], e.record.get("last_miss", "")), reverse=True
    )


def annotate(entry, reason, note):
    note = note.strip()
    if reason not in REASONS or len(note) > MAX_NOTE:
        raise ValueError("Check the category and note length.")
    record = entry.lesson.setdefault("mistakes", {}).setdefault(str(entry.index), entry.record)
    if note:
        record["note"] = note
    else:
        record.pop("note", None)
    record["reason"] = reason


def related_section(entry):
    """Suggest a reading stop based on shared words, favoring the answer."""
    chapters = reading.chapters(entry.lesson["material"].get("explanation", ""))
    ignore = set(
        "what when which with this that from your these those should would does have about into".split()
    )

    def terms(text):
        return set(re.findall(r"\w{4,}", text.casefold())) - ignore

    prompt = terms(entry.question["question"])
    answer = terms(learning.answer_text(entry.question))
    best = 0
    match = None
    for i, chapter in enumerate(chapters):
        words = terms(chapter.body)
        score = len(words & prompt) + 2 * len(words & answer)
        if score > best:
            best = score
            match = (i, chapter)
    return match


def export_notes(rows):
    lines = ["StudyVerse · Mistake notebook"]
    for i, e in enumerate(rows, 1):
        state = "Recovered" if e.recovered else "To revisit"
        lines.extend(
            [
                "",
                f"{i}. {e.lesson['subject']} / {e.lesson['title']}",
                f"{state} · {e.reason} · Misses: {e.record['misses']}",
                e.question["question"],
                "Reference: " + learning.answer_text(e.question),
                "My correction: " + (e.note or "__________________"),
            ]
        )
    return "\n".join(lines)
