"""Daily coaching surfaces. All recommendations are computed from this workspace."""

from html import escape

import streamlit as st

from backend import coach, exams, learning, notebook, planner
from frontend.session import changed, navigate, s, save, start_paper
from frontend.styles import label


def _route(drills, questions, stage=None):
    steps = [("Recap", "Main idea")]
    if drills:
        steps.append(("Recall", f"{drills} warm-up{'s' if drills > 1 else ''}"))
    steps.append(("Checkpoint", f"{questions} question{'s' if questions > 1 else ''}"))
    rows = []
    for i, (name, detail) in enumerate(steps):
        state = "active" if stage == name else ""
        current = ' aria-current="step"' if state else ""
        rows.append(
            f'<li class="{state}"{current}><b>0{i + 1}</b><div><strong>{name}</strong><span>{detail}</span></div></li>'
        )
    st.html(f'<ol aria-label="Session steps" class="sv-route">{"".join(rows)}</ol>')


def _focus(title, message):
    st.html(f"""<div class="sv-focus">
        <div class="sv-compass" aria-hidden="true"><i></i><b>✦</b></div>
        <div><h3>{escape(title)}</h3><p>{escape(message)}</p></div></div>""")


def _resume(paper):
    cards = paper["cards"]
    count = sum(bool(c["answer"]) for c in cards)
    subtitle = f"{count}/{len(cards)} answered"
    guide = paper.get("guide")
    if paper.get("timer") and paper["phase"] in ("answer", "check"):
        subtitle += " · Clock running" if exams.remaining(paper) else " · Time up, open to finish"
    if guide and guide["step"] < len(guide["warmup"]):
        subtitle = "Recap" if guide["step"] < 0 else "Recall"
    elif paper["phase"] == "mark":
        subtitle = "Finish checking your answers"
    with st.container(
        key="dailyPanel", horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"
    ):
        st.html(
            f'<div class="sv-mix"><div class="sv-stack" aria-hidden="true"><b>✦</b></div><div><div class="sv-label">In progress</div><strong>{escape(paper["title"])}</strong><small>{subtitle}</small></div></div>',
            width="content",
        )
        if st.button("Resume test", icon=":material/play_arrow:", type="primary"):
            navigate("Practice")


def desk():
    book, day = s.book, learning.today()
    if paper := book.get("paper"):
        _resume(paper)
        return
    dates = planner.upcoming(book, day)
    if not book["lessons"] and not dates:
        return
    duration = s.get("coachMinutes", s.get("session_minutes", 10))
    session = coach.plan(book, day, duration)
    mix = exams.daily(book, day)
    with st.container(key="coachPanel"):
        if session.check:
            with st.container(
                horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"
            ):
                st.html('<div class="sv-label">✦ &nbsp; Today’s session</div>', width="content")
                minutes = st.segmented_control(
                    "Study time",
                    list(coach.BUDGETS),
                    default=None if "coachMinutes" in s else duration,
                    required=True,
                    format_func=lambda m: f"{m} min",
                    label_visibility="collapsed",
                    key="coachMinutes",
                    help="Approximate time. Shorter sets fit your remaining goal, planner limit and due cards.",
                )
            s.session_minutes = minutes
            lesson = exams.bank(book)[session.check[0]][0]
            _focus(lesson["title"], session.message)
            _route(len(session.warmup), len(session.check))
        else:
            label("Today's session")
            st.text(
                session.message if book["lessons"] else "Add a lesson to get a personalized session."
            )
        with st.container(horizontal=True, vertical_alignment="center"):
            if session.check and st.button(
                "Start session", icon=":material/play_arrow:", type="primary"
            ):
                coach.start(book, day, minutes)
                s.show_result = False
                save()
                navigate("Practice")
            if mix and st.button(
                "Start daily mix",
                icon=":material/bolt:",
                help="Skip the guided steps and take a mixed test.",
            ):
                start_paper(mix, "Daily mix")
            if dates and st.button(
                "Exam plan", icon=":material/event:", help=f"{dates[0][1]} · {dates[0][0]:%d %b}"
            ):
                navigate("Planner")
            if session.check:
                with st.popover("Why this plan?", icon=":material/info:"):
                    st.write(
                        "Only due cards are eligible. Exams today or tomorrow come first, then mistakes, upcoming exams and uncertain answers. The top question stays in the checkpoint."
                    )
                    st.write(
                        "Time is a guide. The session fits your planner limit and remaining goal. Only the graded checkpoint counts toward your goal."
                    )
                    st.text("Checkpoint topics")
                    bank = exams.bank(book)
                    for title in dict.fromkeys(bank[r][0]["title"] for r in session.check):
                        st.text("• " + title)


def _next(paper, title):
    if st.button(
        title,
        icon=":material/arrow_forward:",
        type="primary",
        key=f"guide_{paper['id']}_{paper['guide']['step']}",
    ):
        coach.advance(paper)
        changed()


def guided(paper, bank, safe):
    """Show the lead-in to a regular paper. Return True while it owns the screen."""
    guide = paper["guide"]
    drills, step = guide["warmup"], guide["step"]
    stage = "Recap" if step < 0 else "Recall" if step < len(drills) else "Checkpoint"
    _route(len(drills), len(paper["cards"]), stage)
    if stage == "Checkpoint":
        return False
    first = paper["cards"][0]
    focus, _ = bank[exams.reference(first)]
    with st.container(key="testCard"):
        if stage == "Recap":
            label("Recap · " + focus["subject"])
            st.subheader(safe(focus["title"]), anchor=False)
            record = focus.get("mistakes", {}).get(str(first["index"]), {})
            if first["prior"] in coach.MISSES:
                st.write(coach.reflection(record))
                if record.get("note"):
                    with st.expander("Show my correction", icon=":material/edit_note:"):
                        st.text(record["note"])
                match = notebook.related_section(notebook.Entry(focus, first["index"], record))
                if match:
                    with st.expander("Revisit the related section", icon=":material/menu_book:"):
                        st.markdown(safe(match[1].body))
            else:
                st.write("Explain the main idea aloud. What’s one example you could teach a friend?")
            material = focus["material"]
            overview = material["summary"].strip() or material["explanation"].strip()
            if overview or material["important_points"]:
                with st.expander("Show lesson recap", icon=":material/auto_stories:"):
                    st.markdown(safe(overview))
                    st.markdown(safe(material["important_points"]))
            st.caption("Recap and recall are ungraded. Only the checkpoint updates your results.")
            _next(paper, "Start recall" if drills else "Start checkpoint")
        else:
            ref = exams.reference(drills[step])
            item, question = bank[ref]
            label(f"Recall · {step + 1} of {len(drills)}")
            st.subheader(safe(question["question"]), anchor=False)
            st.caption("Try to answer from memory before turning the card over.")
            key = f"reveal_{paper['id']}_{step}"
            if st.toggle("Reveal answer", key=key):
                label("Reference answer")
                st.markdown(safe(learning.answer_text(question)))
                record = item.get("mistakes", {}).get(str(ref[1]), {})
                if record.get("note"):
                    label("Your correction")
                    st.text(record["note"])
                related = notebook.related_section(notebook.Entry(item, ref[1], record))
                if related:
                    with st.expander("Review the related section"):
                        st.markdown(safe(related[1].body))
                _next(paper, "Next recall" if step + 1 < len(drills) else "Start checkpoint")
    if st.button("Save and exit", type="tertiary"):
        navigate("Desk")
    return True


def result(paper):
    recovered, advice = coach.recap(paper)
    title = (
        f"{recovered} previous miss{'es' if recovered != 1 else ''} corrected"
        if recovered
        else "Your next step"
    )
    with st.container(key="coachResult"):
        _focus(title, advice)
        if st.button("Back to desk", icon=":material/home:"):
            s.show_result = False
            navigate("Desk")


def focus_report():
    rows = coach.insights(s.book)
    st.subheader("Where to focus", anchor=False)
    st.caption(
        "Based on the last graded answer to each question. Unattempted questions are excluded. A corrected answer was missed on an earlier attempt."
    )
    if not rows:
        st.info("Complete a quiz or checkpoint to see your first lesson breakdown.")
        if st.button("Go to desk"):
            navigate("Desk")
        return
    for row in rows:
        item = row.lesson
        with st.container(border=True):
            label(item["subject"])
            st.html(f"<h3>{escape(item['title'])}</h3>")
            st.text(
                f"{row.attempted - row.missed} of {row.attempted} correct · {row.recovered} corrected"
            )
            st.progress((row.attempted - row.missed) / row.attempted)
            if row.sure_misses:
                advice = f"{row.sure_misses} marked Sure but missed. Check the reasoning in your mistake notebook."
            elif row.missed:
                advice = f"{row.missed} missed or partial. Review the main idea and try again."
            elif row.guesses:
                advice = "You guessed correctly. Explain your reasoning without the choices."
            else:
                advice = "All attempted questions are correct. Follow your next scheduled review."
            st.write(advice)
            with st.container(horizontal=True):
                if st.button("Open lesson", key="focus_open_" + item["id"]):
                    s.next_tab = "Lesson"
                    navigate("Lesson", item["id"])
                refs = coach.retry_refs(item)
                if refs and not s.book.get("paper"):
                    if st.button(
                        "Practice weak spots",
                        key="focus_retry_" + item["id"],
                        icon=":material/refresh:",
                        help="Practice up to 20 missed, partial or guessed questions, even before their review date.",
                    ):
                        start_paper(refs, "Focused practice")
