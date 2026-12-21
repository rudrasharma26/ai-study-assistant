"""StudyVerse visuals. All dynamic strings in HTML templates are escaped."""

from base64 import b64encode
from html import escape
from pathlib import Path

import streamlit as st

from backend import learning, reading

ROOT = Path(__file__).parent


def asset(path):
    return "data:image/svg+xml;base64," + b64encode((ROOT / path).read_bytes()).decode()


SCENE = asset("horizon.svg")
NOVA = asset("nova.svg")
CSS = (ROOT / "theme.css").read_text(encoding="utf8")
MARK = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36" fill="none">
<path d="M2 10l14 6v16L2 25z" fill="#8874ee"/><path d="M34 10l-14 6v16l14-7z" fill="#b3a3ff"/>
<path d="M18 1q1 8 9 9-8 1-9 9-1-8-9-9 8-1 9-9" fill="#70dfc5"/></svg>"""
LOGO = b64encode(MARK.encode()).decode()


def brand():
    st.html(
        f'<div class="sv-brand"><img width="37" src="data:image/svg+xml;base64,{LOGO}" alt="">StudyVerse</div>'
    )


def hero(kicker, title, subtitle, large=False, tags=()):
    palette = {
        "Review": -35,
        "Progress": 12,
        "Compare topics": 25,
        "Study planner": -55,
        "Library": -15,
    }.get(title, 0)
    pills = "".join(f"<span>{escape(t)}</span>" for t in tags)
    st.html(f"""<section class="sv-hero {"large" if large else ""}">
      <img style="filter:hue-rotate({palette}deg)" src="{SCENE}" alt="">
      <div class="sv-copy"><div class="sv-label">{escape(kicker)}</div>
      <h1>{escape(title)}</h1>
      {f"<p>{escape(subtitle)}</p>" if subtitle else ""}
      {f'<div class="sv-tags">{pills}</div>' if tags else ""}</div>
      <i class="sv-star">✦</i><i class="sv-star two">✧</i>
    </section>""")


def label(text):
    st.html(f'<div class="sv-label">{escape(text)}</div>')


def metrics(items):
    marks = ("✧", "◈", "↗", "◷")
    cells = "".join(
        f'<div><b aria-hidden="true">{marks[i]}</b><strong>{escape(str(n))}</strong><span>{escape(t)}</span></div>'
        for i, (n, t) in enumerate(items)
    )
    st.html(f'<div class="sv-stats">{cells}</div>')


def goal(book):
    count, target = reading.goal(book, learning.today())
    pct = min(100, 100 * count / target)
    remaining = target - count
    caption = "Goal reached. Nicely done!" if remaining <= 0 else "Quiz answers and card reviews"
    st.html(f"""<div class="sv-goal">
    <img alt="" src="{NOVA}"><small>Daily goal</small>
    <strong>{count} <span>/ {target}</span></strong><div class="sv-track"><i style="width:{pct}%"></i></div>
    <span>{caption}</span></div>""")


def status(book, demo, pending):
    state = "Demo · local session" if demo else "Sync paused" if pending else "Cloud synced"
    st.html(f'<div class="sv-status"><span>🔥 {book["streak"]} day streak</span> {state}</div>')


def inject():
    st.html(f"<style>{CSS}</style>")


def milestones(book, week):
    """Display attainable goals using only recorded actions."""
    lessons = book["lessons"]
    answers = sum(day.get("answers", 0) for day in week)
    reviews = sum(day.get("reviews", 0) for day in week)
    days = sum(bool(day.get("reviews") or day.get("answers")) for day in week)
    complete = sum(
        bool(item["results"]) and len(item["results"]) == len(item["material"]["quiz"])
        for item in lessons
    )
    badges = [
        ("✦", "First orbit", complete, 1, "quiz finished"),
        ("◈", "Explorer", answers, 10, "answers"),
        ("✧", "Stargazer", reviews, 15, "reviews"),
        ("☄", "Trailblazer", days, 5, "practice days"),
    ]
    cells = "".join(
        f'<div class="{"earned" if n >= total else ""}"><b aria-hidden="true">{symbol}</b>'
        f"<strong>{name}</strong><small>{min(n, total)} / {total} {description}</small></div>"
        for symbol, name, n, total, description in badges
    )
    st.subheader("Milestones", anchor=False)
    st.html(f'<div class="sv-badges">{cells}</div>')
    st.caption(
        "First orbit counts quizzes in your library. The other milestones use the last seven days."
    )
