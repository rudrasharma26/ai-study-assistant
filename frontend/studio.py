"""Practice across lessons without generating new material or revealing answers early."""

from html import escape

import streamlit as st

from backend import confidence, exams
from backend import learning as L
from backend.reading import goal
from frontend import assessment, coach
from frontend import confidence as insight
from frontend.components import safe
from frontend.session import changed, navigate, open_mistake, s, save, start_paper
from frontend.styles import hero, label


def _history():
    history = s.book.get("exam_history", [])
    if not history:
        return
    label("Recent results")
    for entry in history[:5]:
        result = f"{entry['correct']} / {entry['size']}"
        if "elapsed" in entry:
            result += (
                f" · {assessment.duration(entry['elapsed'])} / {assessment.duration(entry['limit'])}"
            )
        st.html(f"""<div class="sv-history"><span>{entry["date"]}</span><strong>{escape(entry["title"])}</strong>
            <b>{result}</b></div>""")
    if s.book.get("last_paper") and st.button("View last result", icon=":material/analytics:"):
        s.show_result = True
        st.rerun()


def _builder():
    hero(
        "Practice studio",
        "Mock exam",
        "Combine lessons into one test. Answers stay hidden until you submit.",
        quiz=True,
    )
    if not exams.bank(s.book):
        st.info("Add a lesson with quiz questions first. You can use a starter lesson on your desk.")
        if st.button("Go to desk"):
            navigate("Desk")
        return
    with st.container(horizontal=True):
        if st.button("Orbit Match", icon=":material/sports_esports:", width="stretch"):
            navigate("Orbit")
        if st.button("Printable exam", icon=":material/print:", width="stretch"):
            navigate("Print")
    mix = exams.daily(s.book, L.today())
    if mix:
        with st.container(
            key="dailyPanel",
            horizontal=True,
            vertical_alignment="center",
            horizontal_alignment="distribute",
        ):
            st.html(
                f'<div><div class="sv-label">Daily mix</div><strong>{len(mix)} due now · Missed cards first</strong></div>',
                width="content",
            )
            if st.button("Start daily mix", icon=":material/bolt:"):
                start_paper(mix, "Daily mix")
    with st.container(key="examBuilder"):
        st.subheader("Build a test", anchor=False)
        subjects = st.multiselect("Subjects", list(s.book["subjects"]), placeholder="All subjects")
        kind = st.segmented_control(
            "Question type",
            ["Mixed", "Multiple choice", "Written"],
            default="Mixed",
            required=True,
            width="stretch",
        )
        missed = st.toggle("Only questions I missed", help="Use the most recent quiz or test grade.")
        refs = exams.eligible(
            s.book, subjects, {"Multiple choice": "mcq", "Written": "short"}.get(kind, "Mixed"), missed
        )
        if refs:
            size = min(exams.LIMIT, len(refs))
            count = st.slider("Questions in this test", 1, size, min(size, 5)) if size > 1 else 1
            lessons = len({r[0] for r in refs})
            st.caption(
                f"{len(refs)} available across {lessons} lesson{'s' if lessons != 1 else ''}. Questions are shuffled. You’ll check written answers against the reference."
            )
            assessment.readiness(s.book, refs)
            minutes = None
            if st.toggle("Timed exam", key="timed_exam"):
                minutes = st.select_slider(
                    "Minutes", list(exams.DURATIONS), value=10, key="exam_minutes"
                )
                st.caption(
                    f"Budget {minutes * 60 / count:.0f} seconds per question. Only answers saved before the deadline count. Blanks score zero. Leaving won’t pause the timer."
                )
            if st.button(f"Start test · {count}", type="primary", icon=":material/play_arrow:"):
                start_paper(
                    exams.shuffled(refs, count),
                    "Timed exam" if minutes else "Mock exam",
                    minutes=minutes,
                )
        else:
            st.info("No matching questions. Try a different subject or question type.")
    _history()


def _meter(paper, current=None):
    cards = paper["cards"]
    finished = sum(bool(card["answer"]) for card in cards)
    flags = sum(card["flagged"] for card in cards)
    bars = "".join(
        f'<i class="{"current" if n == current else "saved" if c["answer"] else ""}"></i>'
        for n, c in enumerate(cards)
    )
    st.html(f"""<div class="sv-paper-meter">
        <div><strong>{escape(paper["title"])}</strong><span>{finished}/{len(cards)} answered · {flags} flagged</span></div>
        <div aria-hidden="true">{bars}</div></div>""")


def _answer(paper, bank):
    cards, i = paper["cards"], paper["step"]
    card = cards[i]
    item, q = bank[exams.reference(card)]
    _meter(paper, i)
    with st.container(key="testCard"):
        st.html(f'<div class="sv-qtag"><b>{i + 1:02}</b><span>{escape(item["subject"])}</span></div>')
        st.caption(safe(item["title"]))
        st.subheader(safe(q["question"]), anchor=False)
        ref = f"{paper['id']}_{card['lesson']}_{card['index']}"
        with st.form("paper_" + ref):
            if q["type"] == "mcq":
                options = q["options"]
                value = st.radio(
                    "Choose an answer",
                    list(options),
                    index=list(options).index(card["answer"]) if card["answer"] else None,
                    format_func=lambda k: safe(f"{k} · {options[k]}"),
                    width="stretch",
                )
            else:
                value = st.text_area(
                    "Your answer",
                    value=card["answer"],
                    height=130,
                    max_chars=800,
                    placeholder="Explain it in your own words…",
                )
            rating = insight.picker(ref, card.get("confidence"))
            flag = st.checkbox("Flag for another look", value=card["flagged"])
            with st.container(horizontal=True):
                advance = st.form_submit_button(
                    "Save and continue", type="primary", icon=":material/arrow_forward:"
                )
                review = st.form_submit_button("Answer sheet", icon=":material/checklist:")
                pause = st.form_submit_button("Save and exit", type="tertiary")
            if advance or review or pause:
                if not exams.respond(s.book, value, flag, pause=pause, confidence=rating):
                    _advance(paper)
                    return
                if review:
                    paper["phase"] = "check"
                if pause:
                    save()
                    navigate("Desk")
                changed()
    st.caption(
        "Leave an answer blank to skip it. Save before leaving this page. Grading starts after submission."
    )


def _check(paper, bank):
    _meter(paper)
    st.subheader("Answer sheet", anchor=False)
    missing = 0
    for i, card in enumerate(paper["cards"]):
        _, q = bank[exams.reference(card)]
        answer = card["answer"]
        missing += int(not answer)
        icon = "flag" if card["flagged"] else "check_circle" if answer else "radio_button_unchecked"
        text = " ".join(q["question"].split())
        status = "Skipped" if not answer else "Answered"
        if card.get("confidence"):
            status += " · " + card["confidence"]
        if card["flagged"]:
            status += " · Flagged"
        if st.button(
            safe(f"{i + 1}. {text[:80]}{'…' if len(text) > 80 else ''} · {status}"),
            icon=f":material/{icon}:",
            key=f"edit_{i}",
            help=safe(q.get("options", {}).get(answer, answer)) or "Choose an answer",
            width="stretch",
        ):
            paper.update(step=i, phase="answer")
            st.rerun()
    if missing:
        st.info(f"{missing} unanswered. Select a question above to finish it.")
    else:
        st.caption("Select any question to edit. Submitting locks your answers and starts marking.")
    if st.button("Submit test", type="primary", disabled=bool(missing), icon=":material/task_alt:"):
        exams.submit(s.book)
        _advance(paper)


def _advance(paper):
    if any("grade" not in c for c in paper["cards"]):
        changed()
    today = L.today()
    before, target = goal(s.book, today)
    exams.finish(s.book, today)
    for card in paper["cards"]:
        if card["grade"] == "unanswered":
            continue
        # Preserve an active lesson round, but invalidate any stale answer feedback.
        current = s.get("round_" + card["lesson"])
        if current and card["index"] in current["order"]:
            current["grades"][str(card["index"])] = card["grade"]
            current["answers"].pop(card["index"], None)
    if before < target <= goal(s.book, today)[0]:
        s.goal_reached = True
    s.show_result = True
    changed("Test complete")


def _compare(q, card):
    label("Your answer")
    st.text(q.get("options", {}).get(card["answer"], card["answer"]) or "Unanswered")
    label("Reference answer")
    st.markdown(safe(L.answer_text(q)))


def _mark(paper, bank):
    cards = paper["cards"]
    pending = [c for c in cards if "grade" not in c]
    if not pending:
        _advance(paper)
    card = pending[0]
    _, q = bank[exams.reference(card)]
    st.subheader("Check your reasoning", anchor=False)
    with st.container(key="testCard"):
        label(f"Written responses · {len(pending)} left to check")
        st.markdown(safe(q["question"]))
        _compare(q, card)
        st.caption(
            "Choose Correct if the meaning matches. Partial and missed answers go back to Review."
        )
        with st.container(horizontal=True):
            for title, grade in (
                ("Missed", "incorrect"),
                ("Partial", "partial"),
                ("Correct", "correct"),
            ):
                if st.button(
                    title,
                    key=f"mark_{len(pending)}_{grade}",
                    type="primary" if grade == "correct" else "secondary",
                ):
                    card["grade"] = grade
                    _advance(paper)


def _results(paper, bank):
    cards = paper["cards"]
    misses = [exams.reference(c) for c in cards if c["grade"] != "correct"]
    score = len(cards) - len(misses)
    caption = "Every answer correct" if not misses else f"{len(misses)} ready to revisit"
    st.html(f"""<div class="sv-result"><div class="sv-ring" style="--fill:{100 * score / len(cards)}%"><b>{score}/{len(cards)}</b></div>
        <div><div class="sv-label">{escape(paper["title"])} · {paper["date"]}</div>
        <strong>{caption}</strong><span>Only fully correct answers count toward this score.</span></div></div>""")
    assessment.report(paper, bank)
    mistakes = [exams.reference(c) for c in cards if c["grade"] in ("incorrect", "partial")]
    if "guide" in paper:
        coach.result(paper)
    blanks = [exams.reference(c) for c in cards if c["grade"] == "unanswered"]
    with st.container(horizontal=True):
        if (
            blanks
            and len(blanks) < len(misses)
            and st.button("Retry unanswered", icon=":material/timer_off:")
        ):
            start_paper(blanks, "Unanswered retry")
        if misses and st.button("Retry missed", icon=":material/replay:", type="primary"):
            start_paper(misses, "Retry")
        if mistakes and st.button("Review mistakes", icon=":material/auto_stories:"):
            open_mistake(mistakes[0])
        if (
            not misses
            and paper["title"] == "Notebook retry"
            and st.button("View notebook", icon=":material/auto_stories:")
        ):
            open_mistake(exams.reference(cards[0]))
        if paper["title"] in ("Study plan", "Exam prep") and st.button(
            "Back to plan", icon=":material/calendar_month:"
        ):
            s.show_result = False
            navigate("Planner")
        if st.button("New test", icon=":material/add:"):
            s.show_result = False
            st.rerun()
        st.download_button(
            "Correction sheet",
            exams.correction_sheet(s.book),
            "studyverse-corrections.txt",
            "text/plain",
            icon=":material/download:",
            on_click="ignore",
        )
    report = confidence.summarize(cards)
    if report.total:
        insight.chart(report, "This test")
        insight.report_link()
    by_subject = {}
    for card in cards:
        lesson, _ = bank[exams.reference(card)]
        by_subject.setdefault(lesson["subject"], []).append(card["grade"] == "correct")
    if len(by_subject) > 1:
        label("Accuracy by subject")
        rows = "".join(
            f'<div><strong>{escape(name)}</strong><div class="sv-track"><i style="width:{100 * sum(marks) / len(marks)}%"></i></div><span>{sum(marks)}/{len(marks)}</span></div>'
            for name, marks in sorted(
                by_subject.items(), key=lambda entry: sum(entry[1]) / len(entry[1])
            )
        )
        st.html(f'<div class="sv-subjects">{rows}</div>')
    st.subheader("Review your answers", anchor=False)
    filters = ["All"]
    if misses:
        filters.append("Missed")
    if any(c["flagged"] for c in cards):
        filters.append("Flagged")
    groups = {"Confident misses": report.sure_misses, "Correct guesses": report.correct_guesses}
    filters.extend(name for name, refs in groups.items() if refs)
    show = (
        st.segmented_control(
            "Filter responses",
            filters,
            default="All",
            required=True,
            label_visibility="collapsed",
            key="resultFilter_" + paper["id"],
        )
        if len(filters) > 1
        else "All"
    )
    for n, card in enumerate(cards, 1):
        if show in groups and exams.reference(card) not in groups[show]:
            continue
        if (show == "Missed" and card["grade"] == "correct") or (
            show == "Flagged" and not card["flagged"]
        ):
            continue
        item, q = bank[exams.reference(card)]
        correct = card["grade"] == "correct"
        status = card["grade"].capitalize() + (" · Flagged" if card["flagged"] else "")
        if card.get("confidence"):
            status += " · " + card["confidence"]
        with st.expander(
            safe(f"{n}. {status} · {item['title']}"),
            icon=":material/check_circle:" if correct else ":material/replay:",
            expanded=not correct or card["flagged"] or show in groups,
        ):
            st.subheader(safe(q["question"]), anchor=False)
            _compare(q, card)
            if card.get("confidence"):
                insight.feedback(card["confidence"], correct)
            if st.button("Study lesson", key=f"study_{n}", icon=":material/auto_stories:"):
                s.next_tab = "Lesson"
                navigate("Lesson", item["id"])


def studio():
    paper = s.book.get("paper")
    if not paper:
        if s.get("show_result") and s.book.get("last_paper"):
            _results(s.book["last_paper"], exams.bank(s.book))
        else:
            _builder()
        return
    if exams.expire(s.book):
        _advance(paper)
        return
    if "timer" in paper:
        if paper["phase"] == "mark":
            st.info(
                "Time is up. Mark saved answers at your own pace."
                if paper["timer"]["expired"]
                else "Timer stopped. Mark saved answers at your own pace."
            )
        else:
            assessment.countdown(paper)
    actions = {"answer": _answer, "check": _check, "mark": _mark}
    bank = exams.bank(s.book)
    if "guide" not in paper or not coach.guided(paper, bank, safe):
        actions[paper["phase"]](paper, bank)
    with st.popover("Discard test", icon=":material/delete:", type="tertiary"):
        st.caption("Discard this unfinished test and all its answers? Your previous scores will stay.")
        if st.button("Discard unfinished test"):
            del s.book["paper"]
            s.show_result = False
            changed("Test discarded")
