"""Desk progress and the personal rewards cabinet."""

from datetime import timedelta

import streamlit as st

from backend import learning, rewards
from frontend.session import changed, navigate, s
from frontend.styles import hero


def _rank(state):
    pinned = state.get("pinned")
    return pinned if pinned in rewards.earned(state) else "Cadet"


def strip():
    state = rewards.snapshot(s.book, learning.today())
    xp = state["xp"]
    fill = xp % rewards.LEVEL_SIZE
    with st.container(key="xpStrip", horizontal=True, vertical_alignment="center"):
        st.html(
            f"""<div class="sv-xp"><b>✦</b><div>
            <strong>Level {rewards.level(xp)} · {_rank(state)}</strong>
            <span>{xp} XP · {rewards.LEVEL_SIZE - fill} to level up</span>
            <div class="sv-fuel"><i style="width:{100 * fill / rewards.LEVEL_SIZE}%"></i></div>
            </div></div>""",
            width="stretch",
        )
        if s.book["lessons"] and not s.book.get("paper"):
            if st.button(
                "Resume Orbit" if s.get("orbit") else "Daily Orbit", icon=":material/auto_awesome:"
            ):
                navigate("Orbit")
        if st.button("View rewards", icon=":material/emoji_events:"):
            navigate("Rewards")


def _tiles(state, goals):
    cards = []
    for key, target, name, detail, symbol in goals:
        count = min(target, state[key])
        done = count == target
        tag = (
            ("Complete" if done else f"+{rewards.BONUS} XP")
            if goals is rewards.MISSIONS
            else ("Unlocked" if done else "Locked")
        )
        cards.append(f"""<div class="{"won" if done else ""}">
            <header><b aria-hidden="true">{symbol}</b><small>{tag}</small></header>
            <strong>{name}</strong><span>{count} / {target} {detail}</span>
            <div class="sv-fuel"><i style="width:{100 * count / target}%"></i></div></div>""")
    st.html('<div class="sv-orbits">' + "".join(cards) + "</div>")


def page():
    day = learning.today()
    state = rewards.snapshot(s.book, day)
    xp = state["xp"]
    left = rewards.LEVEL_SIZE - xp % rewards.LEVEL_SIZE
    unlocked = rewards.earned(state)
    hero(
        "Rewards · " + _rank(state),
        f"Level {rewards.level(xp)}",
        f"{left} XP to the next level. Earn points for trying, even if you miss.",
        tags=(f"{xp} XP", f"{state['days']} study days", f"{state['missions']} missions complete"),
        quiz=True,
    )
    next_monday = day + timedelta(days=7 - day.weekday())
    st.subheader("Weekly missions", anchor=False)
    st.caption(
        f"New missions on Monday, {next_monday:%d %b} at 00:00 UTC. Your XP and badges stay with you."
    )
    _tiles(state, rewards.MISSIONS)
    if all(state[k] >= n for k, n, *_ in rewards.MISSIONS):
        st.success("All three missions complete! Take a breather. Your bonuses are in.")
    with st.container(horizontal=True):
        if not s.book["lessons"]:
            if st.button("Create a lesson", type="primary"):
                navigate("Desk")
        else:
            if st.button("Practice now", icon=":material/quiz:", type="primary"):
                navigate("Practice")
            if not s.book.get("paper") and st.button("Orbit Match", icon=":material/sports_esports:"):
                navigate("Orbit")
            if learning.queue(s.book, day) and st.button("Review cards", icon=":material/style:"):
                navigate("Review")
            if st.button("Revisit mistakes", icon=":material/auto_stories:"):
                navigate("Mistakes")
    st.subheader(f"Badge collection · {len(unlocked)} of {len(rewards.BADGES)}", anchor=False)
    if unlocked:
        choices = ["Cadet", *unlocked]
        with st.container(horizontal=True, vertical_alignment="bottom"):
            title = st.selectbox(
                "Title on your desk", choices, index=choices.index(_rank(state)), width=230
            )
            if st.button("Pin title", disabled=title == _rank(state)):
                s.book["rewards"]["pinned"] = title
                changed("Title updated")
    _tiles(state, rewards.BADGES)
    with st.expander("How do I earn XP?"):
        st.markdown(f"""Earn **10 XP** for each of the first **{rewards.DAILY_LIMIT} distinct questions** you answer or cards you rate each UTC day. A question and its card share one spot. You can practice them again tomorrow.

Retry a miss to earn credit for a correct answer. Each spot counts once toward accuracy missions, even if you retry. Only graded answers count as correct. Additional practice still updates your study history.

Each weekly mission adds **{rewards.BONUS} XP** automatically. Every **{rewards.LEVEL_SIZE} XP** unlocks a level. No points expire. Rewards start with your first practice since 3.3.""")
