"""Small workspace-local counters. Only today's credited references are retained."""

from datetime import timedelta

DAILY_LIMIT = 20
LEVEL_SIZE = 100
BONUS = 25
MISSIONS = (
    ("weekly_items", 5, "Launch sequence", "items practiced", "✦"),
    ("weekly_correct", 5, "On target", "correct answers", "◎"),
    ("weekly_days", 3, "Return flight", "study days", "☄"),
)
BADGES = (
    ("items", 1, "First light", "item practiced", "✧"),
    ("fixes", 1, "Comeback", "miss corrected", "↗"),
    ("correct", 10, "Sharpshooter", "correct answers", "◎"),
    ("days", 7, "Pathfinder", "study days", "✵"),
    ("missions", 6, "Voyager", "missions complete", "◇"),
    ("items", 100, "Supernova", "items practiced", "✷"),
)


def earned(state):
    return [name for key, target, name, *_ in BADGES if state.get(key, 0) >= target]


def level(xp):
    return 1 + xp // LEVEL_SIZE


def snapshot(book, day):
    """Reading a new UTC week must never dirty a workspace."""
    state = dict.fromkeys(("xp", "days", "items", "correct", "fixes", "missions"), 0)
    state.update(book.get("rewards", {}))
    monday = (day - timedelta(days=day.weekday())).isoformat()
    if state.get("week") != monday:
        state.update(week=monday, weekly_items=0, weekly_correct=0, weekly_days=0)
    if state.get("day") != day.isoformat():
        state.update(day=day.isoformat(), seen=[], solved=[])
    return state


def award(book, lesson_id, index, day, *, correct=False, recovered=False):
    state = snapshot(book, day)
    ref = f"{lesson_id}/{index}"
    first = ref not in state["seen"]
    if first and len(state["seen"]) >= DAILY_LIMIT:
        return
    if not first and (not correct or ref in state["solved"]):
        return
    before = state.copy()
    if first:
        if not state["seen"]:
            state["days"] += 1
            state["weekly_days"] += 1
        state["seen"] = [*state["seen"], ref]
        state["items"] += 1
        state["weekly_items"] += 1
        state["xp"] += 10
    if correct:
        state["solved"] = [*state["solved"], ref]
        state["correct"] += 1
        state["weekly_correct"] += 1
        if recovered:
            state["fixes"] += 1
    for key, target, *_ in MISSIONS:
        if before[key] < target <= state[key]:
            state["xp"] += BONUS
            state["missions"] += 1
    book["rewards"] = state
