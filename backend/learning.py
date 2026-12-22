"""Study state and scheduling. All dates use the same UTC day across devices."""

from datetime import UTC, datetime, timedelta
from typing import Literal, get_args
from uuid import uuid4

from backend import rewards

MAX_LESSONS = 40
MAX_SUBJECTS = 20
MAX_TURNS = 12
MAX_NOTES = 8000
INTERVALS = (1, 3, 7, 14, 30, 60)
Confidence = Literal["Guess", "Unsure", "Sure"]
CONFIDENCE = get_args(Confidence)


def today():
    return datetime.now(UTC).date()


def workspace():
    return {
        "version": 1,
        "subjects": {"Inbox": ""},
        "lessons": [],
        "history": [],
        "favorites": [],
        "activity": {},
        "streak": 0,
        "last": "",
    }


def visit(book, day):
    if book["last"] == day.isoformat():
        return
    adjacent = book["last"] == (day - timedelta(days=1)).isoformat()
    book["streak"] = book["streak"] + 1 if adjacent else 1
    book["last"] = day.isoformat()


def set_subject(book, name, exam=None):
    name = " ".join(name.split())
    if not name or len(name) > 48:
        raise ValueError("Use a subject name between 1 and 48 characters.")
    existing = next((s for s in book["subjects"] if s.casefold() == name.casefold()), None)
    if not existing and len(book["subjects"]) >= MAX_SUBJECTS:
        raise ValueError("This workspace already has 20 subjects.")
    book["subjects"][existing or name] = exam.isoformat() if exam else ""
    return existing or name


def fresh_lesson(title, subject, mode, level, material, source="", day=None):
    """Construct a lesson without mutating a workspace or recording a search."""
    return {
        "id": uuid4().hex,
        "title": title.strip(),
        "subject": subject,
        "mode": mode,
        "level": level,
        "created": (day or today()).isoformat(),
        "material": {k: v for k, v in material.items() if k != "raw"},
        "source": source,
        "notes": "",
        "turns": [],
        "cards": {},
        "results": {},
        "starred": False,
    }


def add_lesson(book, title, subject, mode, level, material, source="", day=None):
    if len(book["lessons"]) >= MAX_LESSONS:
        raise ValueError("Library full. Export and remove a lesson before creating another.")
    if subject not in book["subjects"] or not title.strip():
        raise ValueError("Choose a subject and enter a topic.")
    lesson = fresh_lesson(title, subject, mode, level, material, source, day)
    lesson["starred"] = any(x["topic"].casefold() == title.strip().casefold() for x in book["favorites"])
    book["lessons"].insert(0, lesson)
    book["history"] = [{"topic": lesson["title"], "study_mode": mode, "difficulty": level}] + [
        h for h in book["history"] if h["topic"].casefold() != lesson["title"].casefold()
    ][:9]
    return lesson


def rate(lesson, index, grade, day):
    """First correct recall is due tomorrow. Misses reset the interval."""
    if grade not in ("again", "good", "easy"):
        raise ValueError("Invalid rating")
    key = str(index)
    old = lesson["cards"].get(key, {})
    # Regrading a question on the same day cannot inflate its interval.
    base = old.get("before", 0) if old.get("rated") == day.isoformat() else old.get("level", 0)
    level = 0 if grade == "again" else min(len(INTERVALS), base + (2 if grade == "easy" else 1))
    delay = INTERVALS[level - 1] if level else 0
    lesson["cards"][key] = {
        "level": level,
        "before": base,
        "rated": day.isoformat(),
        "due": (day + timedelta(days=delay)).isoformat(),
    }


def record_answer(book, lesson, index, verdict, day, *, confidence=None):
    if verdict not in ("correct", "incorrect", "partial"):
        raise ValueError("An answer is required")
    if confidence is not None and confidence not in CONFIDENCE:
        raise ValueError("Unknown confidence rating")
    key = str(index)
    # A confidence judgment belongs to exactly one graded attempt.
    if confidence:
        lesson.setdefault("confidence", {})[key] = confidence
    else:
        lesson.get("confidence", {}).pop(key, None)
    previous = lesson["results"].get(key)
    if verdict != "correct" or previous in ("partial", "incorrect"):
        # Older workspaces only have the latest verdict. Preserve one known
        # miss even if the first action after upgrading is a successful retry.
        record = lesson.setdefault("mistakes", {}).setdefault(
            key, {"misses": int(previous in ("partial", "incorrect"))}
        )
        if verdict == "correct":
            record["recovered"] = day.isoformat()
        else:
            record["misses"] += 1
            record["last_miss"] = day.isoformat()
            record.pop("recovered", None)
    lesson["results"][key] = verdict
    rate(lesson, index, "good" if verdict == "correct" else "again", day)
    record_activity(book, "answers", day)
    if verdict == "correct":
        record_activity(book, "correct", day)
    rewards.award(
        book,
        lesson["id"],
        index,
        day,
        correct=verdict == "correct",
        recovered=previous in ("incorrect", "partial"),
    )


def record_review(book, lesson, index, rating, day):
    rate(lesson, index, rating, day)
    record_activity(book, "reviews", day)
    rewards.award(book, lesson["id"], index, day)


def record_activity(book, key, day):
    counts = book["activity"].setdefault(day.isoformat(), {})
    counts[key] = counts.get(key, 0) + 1
    cutoff = (day - timedelta(days=90)).isoformat()
    book["activity"] = {k: v for k, v in book["activity"].items() if k >= cutoff}


def queue(book, day, subject=None, *, through=None):
    """Prioritize missed questions, then upcoming exams, overdue dates and new cards."""
    horizon = (through or day).isoformat()
    due = []
    for lesson in book["lessons"]:
        if subject and lesson["subject"] != subject:
            continue
        exam = book["subjects"][lesson["subject"]]
        deadline = exam if exam >= day.isoformat() else "9999-12-31"
        for i, item in enumerate(lesson["material"]["quiz"]):
            card = lesson["cards"].get(str(i), {})
            when = card.get("due", lesson["created"])
            if deadline != "9999-12-31" and card.get("rated", "") < deadline:
                when = min(when, deadline)
            if when <= horizon:
                order = (card.get("level") != 0, deadline, when, not bool(card))
                due.append((order, lesson, i, item))
    return sorted(due, key=lambda x: x[0])


def answer_text(item):
    letter = item["answer"]
    return item.get("options", {}).get(letter, letter)


def score(lesson):
    results = list(lesson["results"].values())
    return results.count("correct"), len(results)
