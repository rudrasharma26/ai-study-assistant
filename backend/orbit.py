"""Matching rounds and compact daily records over stable library references."""

from datetime import timedelta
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


def daily(bank, day):
    """A repeatable draw across lessons for a given UTC date and library."""
    refs = pool(dict(sorted(bank.items())))
    if len(refs) < MIN_PAIRS:
        return None
    game = start(refs, min(5, len(refs)), Random(day.isoformat()))
    game["daily"] = day.isoformat()
    return game


def streak(book, day):
    stats = book.get("daily_orbit", {})
    yesterday = (day - timedelta(days=1)).isoformat()
    if stats.get("last") in (day.isoformat(), yesterday):
        return stats["run"]
    return 0


def record_daily(book, game, day):
    """The first finish wins. Never store card text, references or unfinished games."""
    today = day.isoformat()
    stats = book.get("daily_orbit", {})
    if game.get("daily") != today or game["queue"] or stats.get("last", "") >= today:
        return False
    total = len(game["choices"])
    result = {
        "first": total - len(game["missed"]),
        "size": total,
        "combo": game["best"],
        "picks": game["turn"],
    }
    run = streak(book, day) + 1
    cutoff = (day - timedelta(days=6)).isoformat()
    recent = {d: r for d, r in stats.get("recent", {}).items() if d >= cutoff}
    book["daily_orbit"] = {
        "last": today,
        "run": run,
        "longest": max(run, stats.get("longest", 0)),
        "combo": max(game["best"], stats.get("combo", 0)),
        "perfect": stats.get("perfect", 0) + int(not game["missed"]),
        "recent": {**recent, today: result},
    }
    return True


def scorecard(day, result):
    """Plain text ready to copy, with no personal or study content."""
    stars = "★" * result["first"] + "☆" * (result["size"] - result["first"])
    return (
        f"StudyVerse · Daily Orbit · {day.isoformat()}\n"
        f"{stars}  {result['first']}/{result['size']} first try\n"
        f"Best combo {result['combo']}× · {result['picks']} picks"
    )


def score_image(day, result):
    """A standalone SVG built only from dates and numeric counters."""
    first, size, combo, picks = (int(result[k]) for k in ("first", "size", "combo", "picks"))
    stars = "".join(
        f'<path transform="translate({85 + i * 78} 288)" fill="{"#ffe39d" if i < first else "#514886"}" '
        'd="M0 -29 Q5 -5 29 0 Q5 5 0 29 Q-5 5 -29 0 Q-5 -5 0 -29"/>'
        for i in range(size)
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="960" height="500" viewBox="0 0 960 500">
<title>Daily Orbit · {first} of {size} on the first try</title>
<defs>
<linearGradient id="sky" x2="1" y2="1"><stop stop-color="#10102e"/><stop offset="1" stop-color="#49308c"/></linearGradient>
<linearGradient id="planet" x2=".3" y2="1"><stop stop-color="#ffdd90"/><stop offset=".5" stop-color="#fe839a"/><stop offset="1" stop-color="#713dc3"/></linearGradient>
</defs>
<rect width="960" height="500" rx="36" fill="url(#sky)"/>
<g transform="translate(738 208) rotate(-23)">
<ellipse rx="185" ry="38" fill="none" stroke="#f5c5ff" stroke-width="9"/>
<circle r="117" fill="url(#planet)"/>
<path d="M-185 0a185 38 0 0 0 370 0" fill="none" stroke="#f5c5ff" stroke-width="9"/>
<circle cx="125" cy="-80" r="12" fill="#78dfd5"/><circle cx="-162" cy="-120" r="5" fill="white"/>
</g>
<g font-family="Arial,sans-serif" fill="#fff" font-weight="bold">
<text x="60" y="75" fill="#88f0dc" font-size="24">STUDYVERSE   ·   {day.isoformat()}</text>
<text x="56" y="165" font-size="76">Daily Orbit</text>
<text x="60" y="224" font-size="34">{first} of {size} on the first try</text>
{stars}
<path d="M60 370H900" stroke="#9e94d8"/>
<text x="60" y="440" font-size="30">Best combo {combo}×   ·   {picks} picks</text>
<text x="900" y="440" font-size="23" fill="#c5bbff" text-anchor="end">studyverse.streamlit.app</text>
</g></svg>""".encode()
