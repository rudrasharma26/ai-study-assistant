from datetime import date, timedelta
from random import Random

import pytest

from backend import orbit


def test_pool_uses_answer_text_and_excludes_ambiguous_pairs():
    def pair(q, a, subject="Art"):
        return ({"subject": subject}, {"question": q, "answer": a})

    bank = {
        0: ({"subject": "Art"}, {"question": "Color?", "answer": "A", "options": {"A": "Blue"}}),
        1: pair("  COLOR?", "Pink"),
        2: pair("Sky?", " blue "),
        3: pair("x" * 261, "y"),
        4: pair("y", "a" * 121),
        5: pair("Sum?", "5", "Math"),
        6: pair(" ", "unknown"),
    }
    assert orbit.pool(bank) == [0, 5]
    assert orbit.pool(bank, "Math") == [5]


def test_round_retries_each_miss_and_ignores_stale_clicks():
    game = orbit.start([("lesson", i) for i in range(4)], 3, Random(4))
    first, second, third = game["queue"]
    orbit.choose(game, 0, ("missing", 0))
    orbit.choose(game, 0, second)
    orbit.choose(game, 1, second)
    assert game["feedback"] == (first, second)
    assert game["queue"] == [second, third, first]
    game["feedback"] = None
    orbit.choose(game, 0, second)
    assert game["turn"] == 1
    for pick in [second, third, third, first]:
        orbit.choose(game, game["turn"], pick)
        game["feedback"] = None
    orbit.choose(game, 5, first)
    assert game["missed"] == [first]
    assert not game["queue"] and game["turn"] == 5
    assert game["best"] == 2 and game["combo"] == 1


@pytest.mark.parametrize("size", [1, 4, 7])
def test_invalid_round(size):
    with pytest.raises(ValueError):
        orbit.start([("a", i) for i in range(3)], size)


DAY = date(2026, 12, 31)
BANK = {
    ("private", i): (
        {"subject": "Private subject"},
        {"question": f"Question {i}", "answer": f"Secret {i}"},
    )
    for i in range(9)
}


def completed(day, miss=False):
    game = orbit.daily(BANK, day)
    if miss:
        orbit.choose(game, 0, game["queue"][1])
        game["feedback"] = None
    while game["queue"]:
        orbit.choose(game, game["turn"], game["queue"][0])
        game["feedback"] = None
    return game


def test_daily_orbit_draw_is_repeatable_and_bounded():
    game = orbit.daily(BANK, DAY)
    same = orbit.daily(dict(reversed(list(BANK.items()))), DAY)
    assert game["choices"] == same["choices"] and game["queue"] == same["queue"]
    assert len(set(game["choices"])) == 5
    assert orbit.daily({}, DAY) is None
    assert len(orbit.daily(dict(list(BANK.items())[:2]), DAY)["queue"]) == 2
    book = {}
    assert not orbit.record_daily(book, game, DAY) and not book


def test_daily_orbit_first_finish_only_and_private_summary():
    book = {}
    game = completed(DAY, True)
    assert orbit.record_daily(book, game, DAY)
    assert not orbit.record_daily(book, completed(DAY), DAY)
    stats = book["daily_orbit"]
    result = stats["recent"][DAY.isoformat()]
    assert result == {"size": 5, "first": 4, "combo": 5, "picks": 6}
    assert stats["perfect"] == 0
    assert orbit.scorecard(DAY, result).splitlines() == [
        "StudyVerse · Daily Orbit · 2026-12-31",
        "★★★★☆  4/5 first try",
        "Best combo 5× · 6 picks",
    ]
    assert "private" not in str(stats) and "Secret" not in str(stats)
    assert not orbit.record_daily({}, game, DAY + timedelta(days=1))


def test_daily_orbit_history_and_streak_across_year_and_gap():
    book = {}
    for i in range(10):
        day = DAY + timedelta(days=i)
        assert orbit.record_daily(book, completed(day), day)
    assert len(book["daily_orbit"]["recent"]) == 7
    assert orbit.streak(book, day + timedelta(days=1)) == 10
    later = day + timedelta(days=2)
    assert orbit.streak(book, later) == 0
    assert orbit.record_daily(book, completed(later, True), later)
    stats = book["daily_orbit"]
    assert stats["longest"] == 10 and stats["run"] == 1 and stats["perfect"] == 10
    assert not orbit.record_daily(book, completed(day), day)


def test_orbit_score_image_is_self_contained():
    from xml.etree import ElementTree

    result = {"first": 3, "size": 4, "combo": 2, "picks": 6, "name": "Private"}
    data = orbit.score_image(DAY, result)
    root = ElementTree.fromstring(data)
    assert root.attrib["viewBox"] == "0 0 960 500"
    assert b"3 of 4" in data and b"Private" not in data
    assert b"href" not in data and b"script" not in data
    assert data.count(b"#ffe39d") == 3
