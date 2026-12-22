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
