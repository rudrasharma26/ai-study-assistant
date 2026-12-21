"""Validate portable study packs and recover missing lessons from private exports."""

import json
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, model_validator

from backend import learning as L
from backend import notebook

MAX_FILE = 8 * 1024**2
Name = Annotated[str, StringConstraints(min_length=1, max_length=48, pattern=r"\S")]
Title = Annotated[str, StringConstraints(min_length=1, max_length=160, pattern=r"\S")]
Text = Annotated[str, StringConstraints(min_length=1, max_length=12000, pattern=r"\S")]
Level = Annotated[int, Field(ge=0, le=len(L.INTERVALS))]
Index = Annotated[int, Field(ge=0, le=10000)]
Grade = Literal["correct", "partial", "incorrect"]


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Written(Schema):
    type: Literal["short"]
    question: Text
    answer: Text


class Choice(Schema):
    type: Literal["mcq"]
    question: Text
    answer: str
    options: dict[Literal["A", "B", "C", "D"], Text] = Field(min_length=2)

    @model_validator(mode="after")
    def answer_exists(self):
        if self.answer not in self.options:
            raise ValueError("Unknown option")
        return self


class Material(Schema):
    explanation: str = Field(max_length=120000)
    summary: str = Field(max_length=60000)
    important_points: str = Field(max_length=60000)
    quiz: list[Annotated[Choice | Written, Field(discriminator="type")]] = Field(max_length=30)

    @model_validator(mode="after")
    def has_content(self):
        if not (self.explanation.strip() or self.summary.strip() or self.quiz):
            raise ValueError("Empty lesson")
        return self


class Lesson(Schema):
    title: Title
    subject: Name
    level: Name
    mode: Name
    material: Material


class Card(Schema):
    level: Level
    before: Level
    due: date
    rated: date


class Correction(Schema):
    misses: int = Field(ge=1, le=1_000_000)
    reason: str = "Unsorted"
    note: str = Field(default="", max_length=notebook.MAX_NOTE)
    last_miss: date | None = None
    recovered: date | None = None


class SavedLesson(Lesson):
    id: str = Field(pattern="^[0-9a-f]{32}$")
    created: date
    source: str = Field(max_length=2000)
    notes: str = Field(max_length=L.MAX_NOTES)
    turns: list[tuple[Text, str]] = Field(max_length=L.MAX_TURNS)
    starred: bool
    cards: dict[str, Card] = Field(max_length=30)
    results: dict[str, Grade] = Field(max_length=30)
    confidence: dict[str, L.Confidence] = Field(default_factory=dict, max_length=30)
    mistakes: dict[str, Correction] = Field(default_factory=dict, max_length=30)
    read: list[Index] = Field(default_factory=list, max_length=10000)
    bookmark: Index = 0
    passages: list[tuple[Annotated[int, Field(ge=1, le=40)], Text]] = Field(
        default_factory=list, max_length=100
    )

    @model_validator(mode="after")
    def check_references(self):
        indices = {str(i) for i in range(len(self.material.quiz))}
        if not self.cards.keys() <= indices or not self.results.keys() <= indices:
            raise ValueError("Question index outside this lesson")
        if not self.confidence.keys() <= self.results.keys():
            raise ValueError("Rating without a grade")
        if not self.mistakes.keys() <= self.results.keys() or any(
            m.reason not in notebook.REASONS for m in self.mistakes.values()
        ):
            raise ValueError("Invalid notebook entry")
        return self


class Pack(Schema):
    format: Literal["studyverse-pack"]
    version: Literal[1]
    lessons: list[Lesson] = Field(min_length=1, max_length=L.MAX_LESSONS)


class Backup(Schema):
    # Read only lessons. Account-level state and tests are never imported.
    model_config = ConfigDict(extra="ignore", strict=True)
    version: Literal[1]
    subjects: dict[Name, str] = Field(max_length=L.MAX_SUBJECTS)
    lessons: list[SavedLesson] = Field(max_length=L.MAX_LESSONS)


class TransferError(ValueError):
    """Safe message for the interface. Never print uploaded values or parser errors."""


def _unique(pairs):
    obj = dict(pairs)
    if len(pairs) != len(obj):
        raise TransferError("Unexpected duplicate fields. Choose the original download.")
    return obj


def parse(data: bytes) -> Pack | Backup:
    if not data or len(data) > MAX_FILE:
        raise TransferError("Choose a nonempty StudyVerse JSON file up to 8 MB.")
    try:
        raw = data.decode("utf-8-sig")
        root = json.loads(raw, object_pairs_hook=_unique)
        if not isinstance(root, dict) or type(root.get("version")) is not int or root["version"] != 1:
            raise TransferError("Expected a version 1 StudyVerse pack or workspace download.")
        if "format" in root:
            return Pack.model_validate_json(raw)
        backup = Backup.model_validate_json(raw)
        if any(item.subject not in backup.subjects for item in backup.lessons):
            raise TransferError("A lesson refers to a missing subject.")
        return backup
    except TransferError:
        raise
    except (ValueError, RecursionError):
        raise TransferError(
            "Invalid StudyVerse file. Check the original download and try again."
        ) from None


def export_pack(items):
    """An allowlist keeps private lesson metadata out of portable packs."""
    lessons = [{key: item[key] for key in Lesson.model_fields} for item in items]
    try:
        output = (
            Pack(format="studyverse-pack", version=1, lessons=lessons).model_dump_json(indent=2).encode()
        )
    except ValidationError:
        raise TransferError("This selection cannot be packed. Try fewer or shorter lessons.") from None
    if len(output) > MAX_FILE:
        raise TransferError("This pack is over 8 MB. Choose fewer lessons.")
    return output


def available(book, source):
    """Skip existing IDs in backups and matching material in shareable packs."""
    ids = {item["id"] for item in book["lessons"]}
    materials = [item["material"] for item in book["lessons"]]
    choices = []
    for i, lesson in enumerate(source.lessons):
        if isinstance(lesson, SavedLesson):
            if lesson.id in ids:
                continue
            ids.add(lesson.id)
        else:
            material = lesson.material.model_dump()
            if material in materials:
                continue
            materials.append(material)
        choices.append(i)
    return choices


def merge(book, source, selected):
    """Build a separate candidate before a single save. Existing lessons stay untouched."""
    if (
        not selected
        or len(set(selected)) != len(selected)
        or not set(selected) <= set(available(book, source))
    ):
        raise TransferError("Choose at least one available lesson from the preview.")
    if len(book["lessons"]) + len(selected) > L.MAX_LESSONS:
        raise TransferError("This selection exceeds 40 lessons. Choose fewer lessons.")
    subjects = book["subjects"].copy()
    names = {name.casefold(): name for name in subjects}
    added = []
    for i in selected:
        lesson = source.lessons[i]
        subject = " ".join(lesson.subject.split())
        subject = names.setdefault(subject.casefold(), subject)
        subjects.setdefault(subject, "")
        if len(subjects) > L.MAX_SUBJECTS:
            raise TransferError("This selection exceeds 20 subjects. Choose fewer lessons.")
        if isinstance(lesson, SavedLesson):
            item = lesson.model_dump(mode="json", exclude_none=True, exclude_unset=True)
            item["subject"] = subject
        else:
            item = L.fresh_lesson(
                lesson.title,
                subject,
                lesson.mode,
                lesson.level,
                lesson.material.model_dump(),
                "Study pack",
            )
        added.append(item)
    return {**book, "subjects": subjects, "lessons": [*added, *book["lessons"]]}
