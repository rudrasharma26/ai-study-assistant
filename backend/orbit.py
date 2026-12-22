"""Session-only matching game over stable library references."""

from random import Random
from uuid import uuid4

from backend import exams, learning

MIN_PAIRS = 2
MAX_PAIRS = 6


def pool(bank, subject=None):
    """Use short, standalone pairs. Avoid ambiguous repeated prompts and answers."""
    questions, answers = set(), set()
    refs = []
    for ref, (lesson, card) in bank.items():
        if subject and lesson["subject"] != subject:
            continue
        question, answer = (
            " ".join(value.split()).casefold()
            for value in (card["question"], learning.answer_text(card))
        )
        if not question or not answer or len(question) > 260 or len(answer) > 120:
            continue
        if question in questions or answer in answers:
            continue
        questions.add(question)
        answers.add(answer)
        refs.append(ref)
    return refs


def start(refs, count, rng=None):
    if not MIN_PAIRS <= count <= MAX_PAIRS:
        raise ValueError("Choose two to six pairs.")
    rng = rng or Random()
    order = exams.shuffled(refs, count, rng)
    return {
        "id": uuid4().hex,
        "queue": order,
        "choices": rng.sample(order, count),
        "missed": [],
        "combo": 0,
        "best": 0,
        "turn": 0,
        "feedback": None,
    }


def choose(game, turn, ref):
    """Reject stale button presses and wait for explicit feedback dismissal."""
    if game["turn"] != turn or not game["queue"] or game["feedback"] or ref not in game["choices"]:
        return
    expected = game["queue"].pop(0)
    game["turn"] += 1
    if ref == expected:
        game["combo"] += 1
        game["best"] = max(game["best"], game["combo"])
    else:
        game["combo"] = 0
        if expected not in game["missed"]:
            game["missed"].append(expected)
        game["queue"].append(expected)
    game["feedback"] = (expected, ref)
