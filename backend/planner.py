"""Build a one-week plan from outstanding work. No background tasks or API calls."""

from collections import Counter
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256

from backend.learning import queue


def plan(book, start, capacity):
    """Pack due reviews into days, respecting availability and upcoming exams.

    Each outstanding question occurs once. Future reviews are rescheduled
    after the learner rates a card. Report work that won't fit separately.
    """
    if capacity < 1:
        raise ValueError("Capacity must be positive.")
    days = [start + timedelta(days=i) for i in range(7)]
    agenda = {day: Counter() for day in days}
    exams = {date.fromisoformat(value): [] for value in book["subjects"].values() if value}
    missed = Counter()
    for subject, value in book["subjects"].items():
        if value:
            exams[date.fromisoformat(value)].append(subject)
    for _, lesson, index, _ in queue(book, start, through=days[-1]):
        subject = lesson["subject"]
        value = book["subjects"][subject]
        deadline = date.fromisoformat(value) if value else None
        card = lesson["cards"].get(str(index), {})
        due = date.fromisoformat(card.get("due", lesson["created"]))
        latest = deadline if deadline and deadline >= start else days[-1]
        # Bring reviews forward when their next due date falls after the exam.
        earliest = min(due, latest)
        for day in days:
            if earliest <= day <= latest and agenda[day].total() < capacity:
                agenda[day][subject] += 1
                break
        else:
            missed[subject] += 1
    return [(d, agenda[d], exams.get(d, [])) for d in days], missed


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
