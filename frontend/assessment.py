"""Exam readiness and performance views based only on observed answers."""

from html import escape
from pathlib import Path

import streamlit as st

from backend import exams, learning

_clock = st.components.v2.component(
    "studyverse_exam_clock",
    js=Path(__file__).with_name("countdown.js").read_text(encoding="utf-8"),
    html="""<div class="exam-clock"><strong>Time left</strong><output role="timer" aria-label="Time remaining"></output><small></small></div>""",
    css=""" .exam-clock{--ink:#775bd5;position:relative;display:flex;gap:.65rem;flex-wrap:wrap;align-items:center;
    border-radius:15px;background:#9387f41a;overflow:hidden;padding:.75rem 1rem 1rem;font:inherit}
    .exam-clock.urgent{--ink:#fa885b;background:#e280411c}
    .exam-clock:after{content:"";position:absolute;bottom:0;left:0;width:var(--left);background:var(--ink);height:5px}
    output{font-variant-numeric:tabular-nums;font-size:1.5rem;font-weight:750}
    small{margin-left:auto;font-size:.9rem}""",
)


def countdown(paper):
    _clock(
        key="clock_" + paper["id"],
        data={
            "left": exams.remaining(paper),
            "limit": paper["timer"]["limit"],
            "open": sum(not c["answer"] for c in paper["cards"]),
        },
        on_expired_change=lambda: None,
    )
    st.caption("Save each answer before time runs out. Leaving this page keeps the clock running.")


def readiness(book, refs):
    counts = exams.readiness(book, refs, learning.today())
    _strip("Exam readiness", counts)
    st.caption(
        "Latest results across the entire selection. Correct answers marked Guess or Unsure and cards due again need review. These counts don’t predict your exam grade."
    )


def _strip(title, counts):
    items = "".join(
        f"<div><strong>{n}</strong><span>{escape(name)}</span></div>" for name, n in counts.items()
    )
    st.html(f'<section class="sv-assess"><h3>{escape(title)}</h3><div>{items}</div></section>')


def duration(seconds):
    seconds = round(seconds)
    return f"{seconds // 60}:{seconds % 60:02d}"


def report(paper, bank):
    cards = paper["cards"]
    if timer := paper.get("timer"):
        unanswered = sum(not c["answer"] for c in cards)
        answered = len(cards) - unanswered
        avg = f"{timer['elapsed'] / answered:.1f}s" if answered else "—"
        _strip(
            "Time expired" if timer["expired"] else "Submitted early",
            {
                "Time used": duration(timer["elapsed"]),
                "Time limit": duration(timer["limit"]),
                "Per answer": avg,
                "Unanswered": unanswered,
            },
        )
        if unanswered:
            st.caption(
                "Unanswered questions score zero. They leave your review schedule and daily goal unchanged."
            )
        st.caption("Average time includes reading and review. Marking time is excluded.")
    groups = {}
    for card in cards:
        kind = bank[exams.reference(card)][1]["type"]
        groups.setdefault("Multiple choice" if kind == "mcq" else "Written", []).append(card)
    with st.expander("Performance by question type", expanded="timer" in paper):
        for name, group in groups.items():
            correct = sum(c["grade"] == "correct" for c in group)
            skipped = sum(not c["answer"] for c in group)
            partial = sum(c["grade"] == "partial" for c in group)
            st.progress(
                correct / len(group),
                text=f"{name} · {correct}/{len(group)} correct · {partial} partial · {skipped} unanswered",
            )
        if len(groups) > 1:
            weakest = min(
                groups,
                key=lambda name: sum(c["grade"] == "correct" for c in groups[name]) / len(groups[name]),
            )
            if any(c["grade"] != "correct" for c in groups[weakest]):
                st.caption(f"Next drill · Choose {weakest} in the test builder to practice this format.")
