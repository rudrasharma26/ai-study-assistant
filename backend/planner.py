"""Build a one-week plan from outstanding work. No background tasks or API calls."""

from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256

from backend.learning import queue
from backend.reading import goal

WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MAX_CAPACITY = 50


@dataclass
class Day:
    date: date
    limit: int
    rest: bool
    exams: list[str] = field(default_factory=list)
    topics: Counter = field(default_factory=Counter)
    refs: list[tuple[str, int]] = field(default_factory=list)


def preferences(book):
    options = book.get("planner", {})
    return options.get("capacity", 10), options.get("rest", [])


def _deadline(job):
    _, deadline, due, _ = job[0]
    # A review already completed on exam day can have its next
    # ordinary interval after the exam. Don't reserve exam slots for it.
    return deadline if due <= deadline else "9999-12-31"


def schedule(book, start, capacity, rest=()):
    """Allocate each pending card once. Exam deadlines include the exam day."""
    if capacity < 1:
        raise ValueError("Capacity must be positive.")
    done, _ = goal(book, start)
    week = []
    for i in range(7):
        day = start + timedelta(days=i)
        off = WEEKDAYS[day.weekday()] in rest
        limit = 0 if off else max(0, capacity - (done if i == 0 else 0))
        slot = Day(day, limit, off)
        slot.exams = [k for k, exam in book["subjects"].items() if exam == day.isoformat()]
        week.append(slot)

    missed = Counter()
    end = week[-1].date.isoformat()
    # Reserve space for near deadlines before filling it with unrelated misses.
    # Keep the review queue's priority order inside each deadline.
    jobs = queue(book, start, through=week[-1].date)
    for job in sorted(jobs, key=_deadline):
        order, lesson, index, _ = job
        due = order[2]
        deadline = _deadline(job)
        subject = lesson["subject"]
        slots = [d for d in week if d.date.isoformat() <= deadline and len(d.refs) < d.limit]
        slot = next((d for d in slots if d.date.isoformat() >= due), None)
        if not slot and deadline <= end:
            # An exam can justify an earlier recap, but never re-test a
            # successful review on the very day it was completed.
            rated = lesson["cards"].get(str(index), {}).get("rated", "")
            slot = next((d for d in reversed(slots) if d.date.isoformat() > rated), None)
        if slot:
            slot.refs.append((lesson["id"], index))
            slot.topics[subject] += 1
        else:
            missed[subject] += 1
    return week, missed


def agenda(week):
    return [(d.date, d.topics, d.exams) for d in week]


def plan(book, start, capacity):
    """Compatibility view for callers that only need totals."""
    week, missed = schedule(book, start, capacity)
    return agenda(week), missed


def fitting_limit(book, start, capacity, rest):
    """Find a feasible daily limit or report that changing the limit alone won't help."""
    low, high = capacity + 1, MAX_CAPACITY
    if low > high or schedule(book, start, high, rest)[1]:
        return None
    while low < high:
        mid = (low + high) // 2
        if schedule(book, start, mid, rest)[1]:
            low = mid + 1
        else:
            high = mid
    return low


def upcoming(book, start):
    return sorted(
        (date.fromisoformat(value), name)
        for name, value in book["subjects"].items()
        if value and value >= start.isoformat()
    )


def focus(book, subject):
    """Build a targeted drill from the latest graded answers, independent of due dates."""
    lessons = []
    for lesson in book["lessons"]:
        if lesson["subject"] != subject:
            continue
        n = len(lesson["material"]["quiz"])
        if not n:
            continue
        results = lesson["results"]
        misses = [i for i in range(n) if results.get(str(i)) in ("incorrect", "partial")]
        unseen = [i for i in range(n) if str(i) not in results]
        lessons.append((lesson, misses, unseen))
    lessons.sort(key=lambda row: (-len(row[1]), -len(row[2])))
    refs = [(row[0]["id"], i) for group in (1, 2) for row in lessons for i in row[group]]
    return lessons, refs


def _escape(text):
    return (
        text.replace("\\", "\\\\")
        .replace(",", "\\,")
        .replace(";", "\\;")
        .replace("\r", "")
        .replace("\n", "\\n")
    )


def _fold(line):
    """Fold calendar content at 75 octets without splitting UTF-8 characters."""
    part = ""
    for char in line:
        if len((part + char).encode()) > 75:
            yield part
            part = " "
        part += char
    yield part


def calendar(agenda):
    """Portable all-day events. No student identity, notes, or network links."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//StudyVerse//Review Plan//EN"]
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    for day, topics, exams in agenda:
        events = [(f"Exam · {name}", name) for name in exams]
        if topics:
            events.append(
                (
                    f"StudyVerse · {topics.total()} cards",
                    " · ".join(f"{key} ({value})" for key, value in topics.items()),
                )
            )
        for title, detail in events:
            uid = sha256(f"{day}/{title}".encode()).hexdigest()[:24]
            lines.extend(
                [
                    "BEGIN:VEVENT",
                    f"UID:{uid}@studyverse.streamlit.app",
                    f"DTSTAMP:{timestamp}",
                    f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
                    f"DTEND;VALUE=DATE:{day + timedelta(days=1):%Y%m%d}",
                    "SUMMARY:" + _escape(title),
                    "DESCRIPTION:" + _escape(detail),
                    "END:VEVENT",
                ]
            )
    lines.append("END:VCALENDAR")
    return ("\r\n".join(chunk for line in lines for chunk in _fold(line)) + "\r\n").encode()
