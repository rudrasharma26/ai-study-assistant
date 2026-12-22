"""Orbit Match uses a private session and never writes grades."""

from datetime import timedelta
from html import escape

import streamlit as st

from backend import exams, learning, orbit
from frontend.session import changed, navigate, s, start_paper
from frontend.styles import NOVA, hero, label


def _share(day, result):
    st.code(orbit.scorecard(day, result), language=None)
    st.download_button(
        "Download scorecard",
        orbit.score_image(day, result),
        f"daily-orbit-{day.isoformat()}.svg",
        "image/svg+xml",
        icon=":material/download:",
        on_click="ignore",
    )


def _daily_panel(bank, day):
    stats = s.book.get("daily_orbit", {})
    recent = stats.get("recent", {})
    result = recent.get(day.isoformat())
    days = []
    for offset in range(6, -1, -1):
        d = day - timedelta(days=offset)
        entry = recent.get(d.isoformat())
        mark = "★" if entry and entry["first"] == entry["size"] else "✦" if entry else "·"
        status = f"{entry['first']}/{entry['size']}" if entry else "—"
        days.append(
            f'<div class="{"today" if d == day else ""}"><small>{d:%a}</small><b aria-hidden="true">{mark}</b><span>{status}</span></div>'
        )
    with st.container(key="dailyOrbit", border=True):
        label(f"Daily Orbit · {day:%d %B}")
        st.subheader("Today’s orbit is complete!" if result else "Light up today’s star", anchor=False)
        st.html('<div class="sv-week-stars">' + "".join(days) + "</div>")
        st.caption(
            f"Current run {orbit.streak(s.book, day)} · Longest run {stats.get('longest', 0)} · Best combo {stats.get('combo', 0)}× · Perfect days {stats.get('perfect', 0)}"
        )
        if result:
            _share(day, result)
            st.caption(
                "Copy your score above. It leaves out your name and cards. A new round opens at midnight UTC."
            )
        elif game := orbit.daily(bank, day):
            st.caption(
                "One result per UTC day. Your first completed round counts. Grades, XP and review dates stay unchanged."
            )
            if st.button(
                f"Play Daily Orbit · {len(game['choices'])} pairs",
                type="primary",
                icon=":material/auto_awesome:",
            ):
                s.orbit = game
                st.rerun()


def _setup(bank):
    hero(
        "Study arcade",
        "Orbit Match",
        "Match each prompt to an answer. Build a combo and bring every star home.",
        quiz=True,
    )
    _daily_panel(bank, learning.today())
    if len(orbit.pool(bank)) < orbit.MIN_PAIRS:
        st.info("Add at least two different short cards to play. Try a starter lesson or build a deck.")
        if st.button("Open library"):
            navigate("Library")
        return
    with st.container(border=True):
        label("Free play")
        subject = st.selectbox(
            "Play with", [None, *s.book["subjects"]], format_func=lambda x: x or "All subjects"
        )
        refs = orbit.pool(bank, subject)
        limit = min(orbit.MAX_PAIRS, len(refs))
        if limit >= orbit.MIN_PAIRS:
            size = (
                st.slider("Pairs per round", orbit.MIN_PAIRS, limit, min(4, limit))
                if limit > orbit.MIN_PAIRS
                else limit
            )
            st.caption(
                f"{len(refs)} pairs available · Misses come back for another try. All answers stay in play."
            )
            if st.button(f"Start round · {size} pairs", icon=":material/rocket_launch:", type="primary"):
                s.orbit = orbit.start(refs, size)
                st.rerun()
        else:
            st.info("Try another subject or choose All subjects.")
        st.caption(
            "Uses unique prompts up to 260 characters and answers up to 120. No timer, grades or XP. Rounds stay in this tab."
        )


def _board(game, bank):
    total = len(game["choices"])
    matched = total - len(game["queue"])
    stars = "".join(f'<i class="{"lit" if i < matched else ""}">✦</i>' for i in range(total))
    st.html(f"""<div class="sv-match"><img src="{NOVA}" alt="">
        <div><strong>{matched} / {total} matched</strong><div aria-hidden="true">{stars}</div></div>
        <b>{game["combo"]}× combo</b></div>""")
    if feedback := game["feedback"]:
        expected, selected = feedback
        st.text(bank[expected][1]["question"])
        if expected == selected:
            st.success("Matched! Keep going." if game["queue"] else "Every star is lit!")
        else:
            st.warning("Almost. Try this one again later in the round.")
            st.caption("Your pick")
            st.text(learning.answer_text(bank[selected][1]))
        label("Correct match")
        st.text(learning.answer_text(bank[expected][1]))
        if st.button(
            "Next prompt" if game["queue"] else "See results",
            type="primary",
            icon=":material/arrow_forward:",
        ):
            game["feedback"] = None
            st.rerun()
        return
    if not game["queue"]:
        _finish(game, bank)
        return
    lesson, card = bank[game["queue"][0]]
    label("Orbit Match · " + lesson["title"])
    st.html(f'<div class="sv-match-question">{escape(card["question"])}</div>')
    with st.container(key="matchChoices"):
        for i, ref in enumerate(game["choices"]):
            if i % 2 == 0:
                columns = st.columns(2)
            with columns[i % 2], st.container(border=True):
                answer = escape(learning.answer_text(bank[ref][1]))
                st.html(f'<div class="sv-match-answer">{answer}</div>')
                st.button(
                    f"Choose {chr(65 + i)}",
                    key=f"pair_{game['id']}_{game['turn']}_{i}",
                    width="stretch",
                    shortcut=str(i + 1),
                    on_click=orbit.choose,
                    args=(game, game["turn"], ref),
                )


def _finish(game, bank):
    total = len(game["choices"])
    misses = game["missed"]
    st.subheader("Perfect orbit!" if not misses else "Orbit complete!", anchor=False)
    st.write(
        f"{total - len(misses)} of {total} on the first try · Best combo {game['best']} · {game['turn']} picks"
    )
    if game.get("daily"):
        day = learning.today()
        result = s.book.get("daily_orbit", {}).get("recent", {}).get(day.isoformat())
        if result and game["daily"] == day.isoformat():
            _share(day, result)
            st.caption(
                "Copy your score or remix the cards in free play. Your daily result is locked in."
            )
    if misses:
        label("Worth revisiting")
        for ref in misses:
            card = bank[ref][1]
            st.text(card["question"] + " → " + learning.answer_text(card))
        if st.button("Practice tricky cards", type="primary", icon=":material/quiz:"):
            start_paper(misses, "Orbit Match · Tricky cards")
    if st.button("Remix same cards", icon=":material/shuffle:"):
        s.orbit = orbit.start(game["choices"], total)
        st.rerun()


def page():
    if st.button("Back to practice", type="tertiary", icon=":material/arrow_back:"):
        navigate("Practice")
    if s.book.get("paper"):
        st.info("Finish your current test in Practice before playing.")
        return
    bank = exams.bank(s.book)
    game = s.get("orbit")
    if game and not set(game["choices"]) <= bank.keys():
        s.pop("orbit")
        st.info("A card was removed. Choose a new round.")
        game = None
    day = learning.today()
    if game and game.get("daily") and game["daily"] != day.isoformat():
        game.pop("daily")
        st.info(
            "A new UTC day started. Finish this round in free play or change rounds for today’s challenge."
        )
    if not game:
        _setup(bank)
        return
    with st.container(key="matchBoard", border=True):
        if game.get("daily"):
            if orbit.record_daily(s.book, game, day):
                changed("Daily Orbit complete!")
            label("Daily Orbit · " + day.strftime("%d %B"))
        _board(game, bank)
    if st.button("Change round", icon=":material/restart_alt:", type="tertiary"):
        s.pop("orbit")
        st.rerun()
