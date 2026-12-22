"""Orbit Match uses a private session and never writes grades."""

from html import escape

import streamlit as st

from backend import exams, learning, orbit
from frontend.session import navigate, s, start_paper
from frontend.styles import NOVA, hero, label


def _setup(bank):
    hero(
        "Study arcade",
        "Orbit Match",
        "Match each prompt to an answer. Build a combo and bring every star home.",
        quiz=True,
    )
    if len(orbit.pool(bank)) < orbit.MIN_PAIRS:
        st.info("Add at least two different short cards to play. Try a starter lesson or build a deck.")
        if st.button("Open library"):
            navigate("Library")
        return
    with st.container(border=True):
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
    if not game:
        _setup(bank)
        return
    with st.container(key="matchBoard", border=True):
        _board(game, bank)
    if st.button("Change round", icon=":material/restart_alt:", type="tertiary"):
        s.pop("orbit")
        st.rerun()
