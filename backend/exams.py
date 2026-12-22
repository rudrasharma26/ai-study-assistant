"""Cross-lesson practice. Keep an unfinished paper separate from recorded grades."""

from collections import Counter
from random import Random
from time import time
from uuid import uuid4

from backend import learning as L

DURATIONS = (1, 3, 5, 10, 15, 20, 30, 45, 60)
LIMIT = 20
HISTORY = 12


def bank(book):
    """Lesson IDs are stable and quiz questions are append-only."""
    return {
        (item["id"], i): (item, q)
        for item in book["lessons"]
        for i, q in enumerate(item["material"]["quiz"])
    }


def daily(book, day):
    """Take a short, interleaved set of due cards. Never bring a future review forward."""
    due = L.queue(book, day)
    remaining = book.get("target", 5)
    activity = book["activity"].get(day.isoformat(), {})
    remaining -= activity.get("answers", 0) + activity.get("reviews", 0)
    size = min(5, remaining if remaining > 0 else 5)
    # Start with misses, then alternate lessons within each priority group.
    # The existing queue breaks ties using exam dates and overdue reviews.
    picked = []
    counts = Counter()
    while due and len(picked) < size:
        index = min(
            range(len(due)),
            key=lambda n: (due[n][0][0], counts[due[n][1]["id"]]),
        )
        _, lesson, i, _ = due.pop(index)
        picked.append((lesson["id"], i))
        counts[lesson["id"]] += 1
    return picked


def eligible(book, subjects, kind="Mixed", missed=False):
    return [
        ref
        for ref, (item, q) in bank(book).items()
        if (not subjects or item["subject"] in subjects)
        and (kind == "Mixed" or kind == q["type"])
        and (not missed or item["results"].get(str(ref[1])) in ("incorrect", "partial"))
    ]


def shuffled(pool, count, rng=None):
    """Sample without replacement, rotating through lessons to avoid long runs."""
    if not 1 <= count <= min(LIMIT, len(pool)):
        raise ValueError("Choose a valid number of questions.")
    rng = rng or Random()
    groups = {}
    for ref in pool:
        groups.setdefault(ref[0], []).append(ref)
    for group in groups.values():
        rng.shuffle(group)
    result = []
    while len(result) < count:
        for key in rng.sample(list(groups), len(groups)):
            result.append(groups[key].pop())
            if not groups[key]:
                del groups[key]
            if len(result) == count:
                break
    return result


def start(book, refs, title, *, minutes=None):
    if minutes is not None and minutes not in DURATIONS:
        raise ValueError("Choose a supported time limit.")
    if book.get("paper"):
        raise ValueError("Finish or discard your current practice first.")
    available = bank(book)
    if not 1 <= len(refs) <= LIMIT or len(set(refs)) != len(refs) or not set(refs) <= available.keys():
        raise ValueError("Choose distinct questions from your library.")
    book["paper"] = {
        "id": uuid4().hex,
        "title": title,
        "step": 0,
        "phase": "answer",
        "cards": [
            {"lesson": lesson, "index": index, "answer": "", "flagged": False} for lesson, index in refs
        ],
    }

    if minutes is not None:
        seconds = minutes * 60
        book["paper"]["timer"] = {"limit": seconds, "deadline": time() + seconds}


def remaining(paper):
    """The browser displays the countdown. Only the server can accept an answer."""
    timer = paper["timer"]
    return max(0, min(timer["limit"], timer["deadline"] - time()))


def expire(book):
    paper = book["paper"]
    if paper["phase"] in ("answer", "check") and "timer" in paper and remaining(paper) == 0:
        submit(book)
        return True
    return False


def reference(card):
    return card["lesson"], card["index"]


def forget_lesson(book, lesson_id):
    """Drop responses along with a deleted lesson. Historical totals contain no text."""
    for name in ("paper", "last_paper"):
        paper = book.get(name)
        if not paper:
            continue
        cards = paper["cards"]
        # Warm-ups reference the lead lesson. Remove the entire guide if that
        # lesson disappears, keeping any unrelated checkpoint responses.
        if paper.get("guide") and cards[0]["lesson"] == lesson_id:
            del paper["guide"]
        if not any(c["lesson"] == lesson_id for c in cards):
            continue
        if name == "last_paper":
            del book[name]
            continue
        paper["cards"] = [c for c in cards if c["lesson"] != lesson_id]
        if not paper["cards"]:
            del book[name]
        else:
            paper["step"] = 0
            if paper["phase"] == "answer" and "guide" not in paper:
                paper["phase"] = "check"


def respond(book, value, flagged, *, pause=False, confidence=None):
    paper = book["paper"]
    guide = paper.get("guide")
    if paper["phase"] != "answer" or (guide and guide["step"] < len(guide["warmup"])):
        raise ValueError("This paper is not accepting answers.")
    if expire(book):
        return False
    cards, i = paper["cards"], paper["step"]
    card = cards[i]
    q = bank(book)[reference(card)][1]
    text = (value or "").strip()
    if len(text) > 800 or (text and q["type"] == "mcq" and text not in q["options"]):
        raise ValueError("Invalid answer.")
    if confidence is not None and confidence not in L.CONFIDENCE:
        raise ValueError("Unknown confidence rating")
    if text and confidence:
        card["confidence"] = confidence
    else:
        card.pop("confidence", None)
    card.update(answer=text, flagged=bool(flagged))
    if not pause:
        following = next((n for n in range(i + 1, len(cards)) if not cards[n]["answer"]), None)
        if following is None:
            paper["phase"] = "check"
        else:
            paper["step"] = following
    return True


def submit(book):
    """Lock answers before revealing any reference material."""
    paper = book["paper"]
    timer = paper.get("timer")
    left = remaining(paper) if timer else None
    expired = left == 0
    if paper["phase"] not in ("check", "answer") or (
        not expired and (paper["phase"] != "check" or not all(c["answer"] for c in paper["cards"]))
    ):
        raise ValueError("Answer every question before submitting.")
    if timer:
        timer.update(elapsed=round(timer["limit"] - left, 2), expired=expired)
    available = bank(book)
    for card in paper["cards"]:
        if not card["answer"]:
            card["grade"] = "unanswered"
            continue
        _, q = available[reference(card)]
        exact = card["answer"].casefold() == q["answer"].strip().casefold()
        if exact or q["type"] == "mcq":
            card["grade"] = "correct" if exact else "incorrect"
    paper["phase"] = "mark"


def finish(book, day):
    """Apply each result once, only after every open response has a verdict."""
    paper = book.get("paper")
    if not paper or paper["phase"] != "mark":
        raise ValueError("No submitted paper to finish.")
    cards = paper["cards"]
    available = bank(book)

    def valid(c):
        if c.get("grade") == "unanswered":
            return paper.get("timer", {}).get("expired") and not c["answer"]
        return c.get("grade") in ("incorrect", "correct", "partial") and bool(c["answer"])

    if any(
        not valid(c)
        or reference(c) not in available
        or ("confidence" in c and c["confidence"] not in L.CONFIDENCE)
        for c in cards
    ):
        raise ValueError("Check every answer before finishing.")
    for card in cards:
        if card["grade"] == "unanswered":
            continue
        item, _ = available[reference(card)]
        L.record_answer(book, item, card["index"], card["grade"], day, confidence=card.get("confidence"))
    paper.update(phase="complete", date=day.isoformat())
    summary = {
        "date": paper["date"],
        "title": paper["title"],
        "size": len(cards),
        "correct": sum(c["grade"] == "correct" for c in cards),
    }
    if timer := paper.get("timer"):
        summary.update(
            limit=timer["limit"],
            elapsed=timer["elapsed"],
            unanswered=sum(not c["answer"] for c in cards),
        )
    book["exam_history"] = [summary, *book.get("exam_history", [])][:HISTORY]
    book["last_paper"] = book.pop("paper")


def correction_sheet(book):
    paper = book["last_paper"]
    available = bank(book)
    lines = [f"StudyVerse | {paper['title']} | {paper['date']}", ""]
    if timer := paper.get("timer"):
        lines.extend([f"Time used {timer['elapsed']:.1f} / {timer['limit']} seconds", ""])
    for n, card in enumerate(paper["cards"], 1):
        lesson, q = available[reference(card)]
        answer = q.get("options", {}).get(card["answer"], card["answer"])
        lines.extend(
            [
                f"{n}. {lesson['title']} ({card['grade']})",
                *([f"Confidence: {card['confidence']}"] if "confidence" in card else []),
                q["question"],
                f"Your answer: {answer}",
                f"Reference: {L.answer_text(q)}",
                "",
            ]
        )
    return "\n".join(lines)


def readiness(book, refs, day):
    """Partition eligible questions without treating an untested topic as a failure."""
    available = bank(book)
    due = {(lesson["id"], i) for _, lesson, i, _ in L.queue(book, day)}
    counts = {"On track": 0, "Review": 0, "Missed / partial": 0, "Untested": 0}
    for ref in refs:
        lesson, _ = available[ref]
        key = str(ref[1])
        grade = lesson["results"].get(key)
        if not grade:
            group = "Untested"
        elif grade != "correct":
            group = "Missed / partial"
        elif ref in due or lesson.get("confidence", {}).get(key) in ("Guess", "Unsure"):
            group = "Review"
        else:
            group = "On track"
        counts[group] += 1
    return counts
