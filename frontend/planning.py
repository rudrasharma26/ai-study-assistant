"""Turn a seven-day forecast into resumable practice sessions."""

from collections import Counter
from datetime import date
from html import escape

import streamlit as st

from backend import exams, planner, reading
from backend import learning as L
from frontend.components import safe
from frontend.session import changed, navigate, s, start_paper
from frontend.styles import hero, label


def _settings(capacity, rest):
    with st.popover("Study days", icon=":material/tune:"):
        with st.form(f"week_settings_{capacity}_{''.join(rest)}"):
            count = st.slider("Cards per day", 1, planner.MAX_CAPACITY, capacity)
            days = st.multiselect("Weekly rest days", planner.WEEKDAYS, default=rest)
            st.caption(
                "Today's quiz answers and reviews count toward this limit. Optional practice is always available."
            )
            if st.form_submit_button("Save schedule", type="primary"):
                if len(days) == 7:
                    st.error("Keep at least one study day.")
                else:
                    s.book["planner"] = {"capacity": count, "rest": days}
                    changed("Schedule updated")


def _exam_editor(today):
    with st.popover("Exam dates", icon=":material/event:"):
        names = list(s.book["subjects"])
        dates = planner.upcoming(s.book, today)
        default = s.get("prep_subject", dates[0][1] if dates else s.subject)
        name = st.selectbox("Edit subject", names, index=names.index(default) if default in names else 0)
        value = s.book["subjects"][name]
        with st.form(f"deadline_{name}_{value}"):
            day = st.date_input("Exam day", date.fromisoformat(value) if value else today)
            st.caption("One exam per subject. Clear the date to remove it.")
            if st.form_submit_button("Save exam date", type="primary"):
                L.set_subject(s.book, name, day)
                s.pop("prep_subject", None)
                changed("Exam date updated")


def _strip(week, capacity):
    # Keep native keyboard and screen reader controls. Only the decorative
    # load bars and exam dots are drawn in CSS.
    rules = []
    labels = []
    for i, slot in enumerate(week):
        count = len(slot.refs)
        summary = "Off" if slot.rest else str(count)
        labels.append(f"{slot.date:%a}\n\n**{slot.date:%d}**\n\n{summary}")
        dot = "#ffb87a" if slot.exams else "transparent"
        rules.append(
            f".st-key-weekDays button[role=radio]:nth-child({i + 1})"
            f"{{--load:{100 * count / capacity:.2f}%;--dot:{dot}}}"
        )
    st.html("<style>" + "".join(rules) + "</style>")
    selection = st.segmented_control(
        "Study day",
        labels,
        default=labels[0],
        required=True,
        key="weekDays",
        width="stretch",
        label_visibility="collapsed",
    )
    return week[labels.index(selection)] if selection in labels else week[0]


def _day(slot, today, capacity):
    now = slot.date == today
    label("Today's plan" if now else "Day preview")
    st.subheader(slot.date.strftime("%A, %d %B"), anchor=False)
    if slot.exams:
        st.html("".join(f'<div class="sv-deadline">Exam · {escape(name)}</div>' for name in slot.exams))
    if now:
        done, _ = reading.goal(s.book, today)
        st.caption(f"{done} completed today · {capacity} daily limit")
    if slot.rest:
        st.write("Rest day. Your schedule leaves this day free.")
    elif not slot.refs:
        st.write("Daily limit reached." if not slot.limit else "No cards scheduled.")
    else:
        items = {item["id"]: item for item in s.book["lessons"]}
        counts = Counter(ref[0] for ref in slot.refs)
        rows = "".join(
            f"<div><span><small>{escape(items[key]['subject'])}</small><strong>{escape(items[key]['title'])}</strong></span>"
            f"<b>{n}</b></div>"
            for key, n in counts.items()
        )
        st.html(f'<div class="sv-day-list">{rows}</div>')
        if now and not s.book.get("paper"):
            batch = slot.refs[: exams.LIMIT]
            if st.button(
                f"Start plan · {len(batch)}",
                icon=":material/play_arrow:",
                type="primary",
                width="stretch",
            ):
                start_paper(batch, "Study plan")
            if len(batch) < len(slot.refs):
                st.caption("Take up to 20 questions at a time. Return here for the next batch.")
        elif not now:
            st.caption("Preview only. The plan adjusts as you study.")
    if now and s.book.get("paper"):
        st.caption("Finish or discard your current test before starting another.")
        if st.button("Resume test", icon=":material/play_arrow:", type="primary"):
            navigate("Practice")
    if now and st.button("Open review", icon=":material/style:", type="tertiary"):
        navigate("Review")


def _prep(today, upcoming):
    label("Exam prep")
    names = [name for _, name in upcoming]
    subjects = s.book["subjects"]
    names.extend(
        name for name in dict.fromkeys(x["subject"] for x in s.book["lessons"]) if name not in names
    )
    names.extend(name for name in subjects if name not in names)
    subject = st.selectbox("Prep subject", names, key="prep_subject", label_visibility="collapsed")
    value = s.book["subjects"][subject]
    if value:
        exam = date.fromisoformat(value)
        days = (exam - today).days
        when = (
            "Past exam"
            if days < 0
            else "Exam today"
            if not days
            else "Tomorrow"
            if days == 1
            else f"{days} days left"
        )
        st.html(f'<div class="sv-countdown"><b>{when}</b><span>{exam:%d %b %Y}</span></div>')
    else:
        st.caption("Set a deadline under Exam dates or practice any time.")
    lessons, refs = planner.focus(s.book, subject)
    if not lessons:
        st.caption("Add a lesson with questions to this subject to start practicing.")
        return
    total = sum(len(item["material"]["quiz"]) for item, _, _ in lessons)
    missed = sum(len(misses) for _, misses, _ in lessons)
    correct = total - len(refs)
    legend = [(correct, "Correct"), (missed, "Revisit"), (len(refs) - missed, "Untested")]
    bars = "".join(f'<i style="width:{100 * n / total}%"></i>' for n, _ in legend)
    detail = "".join(f"<span><b>{n}</b> {text}</span>" for n, text in legend)
    st.html(f'<div class="sv-coverage"><div>{bars}</div><div>{detail}</div></div>')
    st.caption("Latest quiz and test grades. Card ratings only affect review dates.")
    if refs:
        item = lessons[0][0]
        st.html(
            f'<div class="sv-priority"><small>Start with</small><strong>{escape(item["title"])}</strong></div>'
        )
        if not s.book.get("paper"):
            drill = refs[:5]
            if st.button(
                f"Targeted practice · {len(drill)}", icon=":material/track_changes:", width="stretch"
            ):
                start_paper(drill, "Exam prep")
            st.caption(
                "Extra practice puts missed answers before untested questions, even ahead of schedule."
            )
        if st.button("Read lesson", type="tertiary", icon=":material/menu_book:"):
            s.next_tab = "Lesson"
            navigate("Lesson", item["id"])
    else:
        st.success("All questions correct on the last check.")


def planner_page():
    today = L.today()
    capacity, rest = planner.preferences(s.book)
    week, missed = planner.schedule(s.book, today, capacity, rest)
    dates = planner.upcoming(s.book, today)
    total = sum(len(slot.refs) for slot in week)
    hero(
        "Next seven days · UTC",
        "Study planner",
        "",
        tags=(
            f"{total} scheduled",
            f"Daily limit · {capacity}",
            f"Exams this week · {sum(len(slot.exams) for slot in week)}",
        ),
    )
    with st.container(horizontal=True, key="planTools"):
        _settings(capacity, rest)
        _exam_editor(today)
        if total or any(slot.exams for slot in week):
            st.download_button(
                "Export calendar",
                planner.calendar(planner.agenda(week)),
                "studyverse.ics",
                "text/calendar",
                on_click="ignore",
                icon=":material/calendar_add_on:",
            )
    if not dates and not s.book["lessons"]:
        st.info("Add a lesson from your desk to plan your first week.")
        if st.button("Go to desk"):
            navigate("Desk")
        return
    with st.container(key="weekPanel"):
        st.html('<div class="sv-week-key"><strong>Cards per day</strong><span>Exam day</span></div>')
        selected = _strip(week, capacity)
    if missed:
        counts = ", ".join(f"{name} ({n})" for name, n in missed.items())
        fit = planner.fitting_limit(s.book, today, capacity, rest)
        st.warning("Outside the schedule · " + safe(counts))
        if fit:
            if st.button(f"Fit all cards · Set {fit} per day", icon=":material/tune:"):
                s.book["planner"] = {"capacity": fit, "rest": rest}
                changed("Daily limit updated")
        else:
            st.caption(
                "A higher limit alone won’t fit everything. Check your rest days, exam dates and the seven-day window."
            )
    left, right = st.columns([1.12, 1])
    with left, st.container(key="planDay"):
        _day(selected, today, capacity)
    with right, st.container(key="examPrep"):
        _prep(today, dates)
    st.caption(
        "Each pending card appears once. The plan recalculates after practice and may move a review forward for an exam. Calendar exports capture the current week."
    )
