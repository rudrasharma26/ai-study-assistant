from copy import deepcopy
from datetime import date, timedelta

from backend import learning as L
from backend import rewards as r

MON = date(2026, 1, 5)


def test_rewards_review_retry_and_shared_limit():
    b = L.workspace()
    item = {"id": "abc", "results": {}, "cards": {}}
    L.record_review(b, item, 0, "again", MON)
    for grade in ("partial", "correct", "incorrect", "correct"):
        L.record_answer(b, item, 0, grade, MON)
    state = b["rewards"]
    assert (state["xp"], state["correct"], state["fixes"]) == (10, 1, 1)
    assert b["activity"][MON.isoformat()] == {"reviews": 1, "answers": 4, "correct": 2}
    r.award(b, "other", 0, MON)
    assert b["rewards"]["xp"] == 20


def test_rewards_missions_reset_and_level():
    b = L.workspace()
    assert r.snapshot(b, MON)["xp"] == 0 and "rewards" not in b
    for i in range(6):
        r.award(b, "x", i, MON, correct=True)
    assert b["rewards"]["xp"] == 110 and b["rewards"]["missions"] == 2
    assert r.level(99) == 1 and r.level(100) == 2
    for n in (1, 6):
        r.award(b, "x", 0, MON + timedelta(days=n))
    old = deepcopy(b)
    next_week = MON + timedelta(days=7)
    state = r.snapshot(b, next_week)
    assert state["xp"] == 155 and state["missions"] == 3 and state["days"] == 3
    assert (
        state["seen"] == []
        and state["weekly_days"] == state["weekly_items"] == state["weekly_correct"] == 0
    )
    assert old == b
    for i in range(5):
        r.award(b, "x", i, next_week)
    assert b["rewards"]["xp"] == 230 and b["rewards"]["missions"] == 4


def test_rewards_bound_daily_references():
    b = {}
    for i in range(100):
        r.award(b, "x", i, MON)
    for i in reversed(range(100)):
        r.award(b, "x", i, MON, correct=True)
    state = b["rewards"]
    assert len(state["seen"]) == len(state["solved"]) == state["items"] == 20
    assert state["xp"] == 250
    r.award(b, "x", 0, MON + timedelta(days=1))
    assert b["rewards"]["xp"] == 260
