"""Build a daily study session from due questions and observed performance."""

from dataclasses import dataclass
from datetime import date

from backend import exams, learning, planner, reading

# Estimated duration -> maximum checkpoint questions and ungraded recall cards.
BUDGETS = {5: (2, 1), 10: (5, 2), 20: (10, 3)}
MISSES = ("partial", "incorrect")
Ref = tuple[str, int]


@dataclass(frozen=True)
class Plan:
    message: str
    check: tuple[Ref, ...] = ()
    warmup: tuple[Ref, ...] = ()


@dataclass(frozen=True)
class Evidence:
    lesson: dict
    attempted: int
    missed: int
    sure_misses: int
    guesses: int
    recovered: int


def evidence(lesson):
    grades = lesson["results"]
    confidence = lesson.get("confidence", {})
    missed = [k for k, grade in grades.items() if grade in MISSES]
    right = [k for k, grade in grades.items() if grade == "correct"]
    return Evidence(
        lesson,
        len(grades),
        len(missed),
        sum(confidence.get(k) == "Sure" for k in missed),
        sum(confidence.get(k) == "Guess" for k in right),
        sum(k in lesson.get("mistakes", {}) for k in right),
    )


def insights(book):
    rows = [evidence(item) for item in book["lessons"] if item["results"]]
    return sorted(rows, key=lambda r: (-r.sure_misses, -r.missed, -r.guesses, -r.recovered))


def _priority(job, day, stats):
    order, lesson, index, _ = job
    _, deadline, due, _ = order
    days = (date.fromisoformat(deadline) - day).days
    k = str(index)
    result = lesson["results"].get(k)
    confidence = lesson.get("confidence", {}).get(k)
    missed = result in MISSES
    repeats = lesson.get("mistakes", {}).get(k, {}).get("misses", 0) if missed else 0
    # Hard deadlines first. Between equally urgent cards favor actual errors,
    # then uncertain successes, weak lessons and cards waiting longest.
    return (
        days if days <= 1 else 2,
        not missed,
        not (missed and confidence == "Sure"),
        -repeats,
        days if days <= 7 else 8,
        not (result == "correct" and confidence == "Guess"),
        not (lesson["cards"].get(k, {}).get("level") == 0),
        -stats[lesson["id"]].missed,
        due,
    )


def _reason(job, day, row):
    order, lesson, index, _ = job
    deadline = (date.fromisoformat(order[1]) - day).days
    k = str(index)
    result = lesson["results"].get(k)
    confidence = lesson.get("confidence", {}).get(k)
    reasons = []
    if deadline <= 7:
        when = "today" if not deadline else "tomorrow" if deadline == 1 else f"in {deadline} days"
        reasons.append(f"{lesson['subject']} exam {when}.")
    if result in MISSES:
        times = lesson.get("mistakes", {}).get(k, {}).get("misses", 0)
        if confidence == "Sure":
            reasons.append("You marked a missed answer as Sure. Test that idea again.")
        elif times > 1:
            reasons.append(f"One question has tripped you up {times} times.")
        else:
            reasons.append(f"Revisit {row.missed} of your {row.attempted} graded answers.")
    elif result == "correct" and confidence == "Guess":
        reasons.append("You guessed correctly last time. Check if you can explain why.")
    elif k in lesson["cards"]:
        reasons.append("A scheduled review is due.")
    elif not row.attempted:
        reasons.append("Start with a short check to see what you already know.")
    else:
        reasons.append("Try a question you haven’t answered yet.")
    return " ".join(reasons)


def plan(book, day, minutes=10):
    if minutes not in BUDGETS:
        raise ValueError("Choose a supported session length.")
    if book.get("paper"):
        return Plan("Finish your saved practice first.")
    capacity, rest = planner.preferences(book)
    done, goal = reading.goal(book, day)
    if planner.WEEKDAYS[day.weekday()] in rest:
        return Plan("Today is a rest day in your planner. Your next session can wait.")
    if done >= min(goal, capacity):
        return Plan(
            "Daily goal reached. Take a break."
            if done >= goal
            else "You’ve reached today’s planner limit."
        )
    stats = {item["id"]: evidence(item) for item in book["lessons"]}
    due = sorted(learning.queue(book, day), key=lambda row: _priority(row, day, stats))
    if not due:
        return Plan("You’re caught up. Your next session will appear when cards are due.")
    first = due[0][1]
    refs = [(lesson["id"], index) for _, lesson, index, _ in due]
    questions, drills = BUDGETS[minutes]
    pool = refs[: capacity - done]
    # Keep the highest priority item for an independent check. Use other
    # questions from that lesson as scaffolding. Never show a check card early.
    siblings = [r for r in pool[1:] if r[0] == first["id"]]
    warmup = tuple(siblings[-drills:])
    check = tuple(r for r in pool if r not in warmup)[: min(questions, goal - done)]
    return Plan(_reason(due[0], day, stats[first["id"]]), check, warmup)


def start(book, day, minutes):
    session = plan(book, day, minutes)
    if not session.check:
        raise ValueError(session.message)
    exams.start(book, session.check, "Daily checkpoint")
    paper = book["paper"]
    # Only references and progress are stored. Each paper retains the original
    # evidence for its results even if a learner opens a quiz in between.
    paper["guide"] = {
        "step": -1,
        "warmup": [{"lesson": lesson, "index": i} for lesson, i in session.warmup],
    }
    bank = exams.bank(book)
    for card in paper["cards"]:
        lesson, _ = bank[exams.reference(card)]
        card["prior"] = lesson["results"].get(str(card["index"]))


def advance(paper):
    guide = paper["guide"]
    if guide["step"] >= len(guide["warmup"]):
        raise ValueError("The checkpoint has already started.")
    guide["step"] += 1


def recap(paper):
    """Return a recommendation grounded in this attempt, without forecasting a grade."""
    recovered = sum(c["prior"] in MISSES and c["grade"] == "correct" for c in paper["cards"])
    misses = [c for c in paper["cards"] if c["grade"] != "correct"]
    uncertain = [c for c in paper["cards"] if c.get("confidence") == "Guess"]
    if misses:
        advice = "Compare your answer with the key. Note what you missed, then try again."
    elif uncertain:
        advice = "Explain the answers you guessed without looking at the choices."
    else:
        advice = "The next review is scheduled. Give these questions time before trying again."
    return recovered, advice


def reflection(record):
    """Choose a recall prompt from the learner's own mistake category."""
    return {
        "Concept gap": "Explain the idea in plain language. Which part was unclear last time?",
        "Forgot a fact": "Recall the missing fact first. What cue could help you remember it?",
        "Misread question": "Think back to the wording you missed. Which detail changed the answer?",
        "Calculation": "Rebuild the calculation step by step. Where would you check the units or sign?",
    }.get(record.get("reason"), "What went wrong last time? Explain how you would approach it now.")


def retry_refs(item):
    """Use the same confidence signals as the lesson breakdown."""
    grades = item["results"]
    confidence = item.get("confidence", {})
    misses = [k for k, v in grades.items() if v in MISSES]
    misses.sort(key=lambda k: confidence.get(k) != "Sure")
    guesses = [k for k, v in grades.items() if v == "correct" and confidence.get(k) == "Guess"]
    return [(item["id"], int(k)) for k in (misses + guesses)[: exams.LIMIT]]
