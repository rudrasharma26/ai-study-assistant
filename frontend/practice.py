"""Focused lesson, retrieval practice, and learning progress views."""

import re
from datetime import date, timedelta

import streamlit as st

from backend import ai_handler as ai
from backend import learning as L
from frontend.components import safe
from frontend.session import changed, navigate, s, save
from frontend.styles import hero, label, metrics
from utils import export


def _quiz(item):
    questions = item["material"]["quiz"]
    with st.expander("Add a custom flashcard", icon=":material/add_card:"):
        with st.form("extra_" + item["id"], clear_on_submit=True):
            front = st.text_input("Question", max_chars=240)
            back = st.text_area("Answer", max_chars=700)
            if st.form_submit_button("Add card"):
                if not front.strip() or not back.strip():
                    st.warning("Add both a question and an answer.")
                elif len(questions) >= 30:
                    st.warning("This lesson has reached 30 cards.")
                elif any(q["question"].casefold() == front.strip().casefold() for q in questions):
                    st.info("This question is already in the lesson.")
                else:
                    questions.append(
                        {"type": "short", "question": front.strip(), "answer": back.strip()}
                    )
                    changed("Card added to the quiz and review queue")
    if not questions:
        st.info("No questions found in the response. Try generating an exam lesson.")
        return
    correct, attempts = L.score(item)
    st.progress(
        attempts / len(questions), text=f"{attempts} of {len(questions)} checked · {correct} correct"
    )
    reveal = st.toggle("Show answers for revision", key="reveal_" + item["id"])
    missed = {int(i) for i, v in item["results"].items() if v != "correct"}
    focus = bool(missed) and st.toggle("Practice missed questions only", key="missed_" + item["id"])
    use_ai = False
    if not reveal and not s.demo and any(x["type"] == "short" for x in questions):
        use_ai = st.toggle(
            "Ask free AI to grade written answers",
            help="Sends the question, answer key and your response for feedback. Otherwise, checking is local.",
        )
    for i, q in enumerate(questions):
        if focus and i not in missed:
            continue
        ref = f"{item['id']}_{i}"
        with st.container(border=True):
            label(
                f"Question {i + 1} · "
                + ("Multiple choice" if q["type"] == "mcq" else "Written response")
            )
            st.markdown(safe(q["question"]))
            if reveal:
                for k, text in q.get("options", {}).items():
                    st.markdown(safe(f"{k}. {text}"))
                st.success(safe(L.answer_text(q)))
                continue
            with st.form("attempt_" + ref):
                if q["type"] == "mcq":
                    choices = q["options"]
                    value = st.radio(
                        "Your choice",
                        list(choices),
                        index=None,
                        key="radio_" + ref,
                        format_func=lambda k, opts=choices: safe(f"{k} · {opts[k]}"),
                        label_visibility="collapsed",
                    )
                else:
                    value = st.text_input("Your answer", max_chars=800, key="input_" + ref)
                if st.form_submit_button("Check answer", key="check_" + ref):
                    if not (value or "").strip():
                        st.info("Give it a try before checking.")
                    else:
                        verdict, feedback = ai.grade(q, value, use_ai)
                        L.record_answer(s.book, item, i, verdict, L.today())
                        s["feedback_" + ref] = feedback
                        changed()
            previous = item["results"].get(str(i))
            if previous:
                if previous == "correct":
                    st.success("Correct · Scheduled for a later review")
                else:
                    st.warning(
                        "Partly correct · Added to review"
                        if previous == "partial"
                        else "Try again · Added to review"
                    )
                if feedback := s.get("feedback_" + ref):
                    st.caption(safe(feedback))
                st.markdown("**Reference answer**  \n" + safe(L.answer_text(q)))


def _conversation(item):
    for question, answer in item["turns"]:
        with st.chat_message("user"):
            st.text(question)
        with st.chat_message("assistant"):
            st.markdown(safe(answer))
    if s.demo:
        st.info("Sign in to ask follow-up questions about a lesson.")
        return
    st.caption(
        "Free AI sees lesson text, relevant saved excerpts and up to four recent exchanges. Your personal notes stay separate."
    )
    if len(item["turns"]) >= L.MAX_TURNS:
        st.info("This conversation is full. Export your workspace before clearing it.")
    else:
        question = st.chat_input("Ask about this lesson", max_chars=900, key="ask_" + item["id"])
        if question and question.strip():
            with st.chat_message("user"):
                st.text(question)
            with st.chat_message("assistant"):
                output = st.empty()
                reply = ""
                for chunk in ai.followup(item, question):
                    reply += chunk
                    output.markdown(safe(reply))
            item["turns"].append([question, reply])
            changed()
    if item["turns"]:
        with st.expander("Manage conversation"):
            if st.checkbox("Remove all messages from this lesson") and st.button("Clear messages"):
                item["turns"].clear()
                changed("Conversation removed")


def _options(item):
    with st.expander("Export and organize", icon=":material/settings:"):
        data = {**item["material"], "notes": item["notes"]}
        args = data, item["title"], item["level"], item["mode"]
        filename = re.sub(r"[^\w-]+", "_", item["title"])[:65] or "lesson"
        with st.container(horizontal=True):
            st.download_button(
                "Download text", export.to_txt(*args), filename + ".txt", "text/plain", on_click="ignore"
            )
            st.download_button(
                "Download PDF",
                export.to_pdf(*args),
                filename + ".pdf",
                "application/pdf",
                on_click="ignore",
            )
        st.caption("Exports include saved notes and answers. Use text for full Unicode support.")
        names = list(s.book["subjects"])
        name = st.selectbox(
            "File under", names, index=names.index(item["subject"]), key="move_" + item["id"]
        )
        if name != item["subject"] and st.button("Move lesson"):
            item["subject"] = name
            changed("Lesson moved")
        if st.checkbox("Delete this lesson, its notes and review cards", key="remove_" + item["id"]):
            if st.button("Permanently delete lesson"):
                s.book["lessons"].remove(item)
                save()
                navigate("Library")


def lesson():
    item = next((x for x in s.book["lessons"] if x["id"] == s.get("current")), None)
    if not item:
        navigate("Library")
    with st.container(horizontal=True):
        if st.button("Library", icon=":material/arrow_back:", type="tertiary"):
            navigate("Library")
        if st.button(
            "Remove favorite" if item["starred"] else "Favorite", icon=":material/star:", type="tertiary"
        ):
            item["starred"] = not item["starred"]
            changed()
    label(f"{item['subject']} / {item['mode']} / {item['level']}")
    st.header(safe(item["title"]), anchor=False)
    if item["source"]:
        st.caption(item["source"])
    if item.get("passages"):
        with st.expander("Check source excerpts", icon=":material/fact_check:"):
            st.caption(
                "These are the passages selected for this lesson. Check generated citations here."
            )
            for _, passage in item["passages"]:
                st.text(passage)
    _options(item)
    tabs = {
        "Lesson": "explanation",
        "Summary": "summary",
        "Key points": "important_points",
        "Quiz": None,
        "Notes": None,
        "Discuss": None,
    }
    tab = st.segmented_control(
        "Study tools",
        list(tabs),
        key="lesson_tab",
        required=True,
        default="Quiz" if item["mode"] == "Exam Mode" else "Lesson",
        label_visibility="collapsed",
    )
    if tab == "Quiz":
        _quiz(item)
    elif tab == "Notes":
        with st.form("notes_" + item["id"]):
            notes = st.text_area(
                "Personal notes", value=item["notes"], height=260, max_chars=L.MAX_NOTES
            )
            if st.form_submit_button("Save notes", type="primary"):
                item["notes"] = notes
                changed("Notes updated")
    elif tab == "Discuss":
        _conversation(item)
    else:
        with st.container(border=True):
            section = item["material"].get(tabs[tab], "")
            if section:
                st.markdown(safe(section))
            else:
                st.info("This section is missing. Check the full lesson.")
        st.caption("Check AI explanations and references against your original sources.")


def review():
    day = L.today()
    hero(
        "Spaced repetition",
        "Review",
        "Recall the answer before revealing it. Your rating sets the next review date.",
    )
    selected = st.selectbox(
        "Review subject", [None, *s.book["subjects"]], format_func=lambda x: x or "All subjects"
    )
    due = L.queue(s.book, day, selected)
    if not due:
        st.success("No cards due here today.")
        if st.button("Browse lessons"):
            navigate("Library")
        return
    # Move recently missed cards to the back of the current round.
    order = s.get("review_order", [])
    _, item, i, q = min(
        due,
        key=lambda entry: (
            order.index((entry[1]["id"], entry[2])) + 1 if (entry[1]["id"], entry[2]) in order else 0
        ),
    )
    card = (item["id"], i)
    with st.container(key="recall", border=True):
        label(f"{len(due)} due  /  {item['subject']}")
        st.caption(safe(item["title"]))
        st.subheader(safe(q["question"]), anchor=False)
        for letter, text in q.get("options", {}).items():
            st.markdown(safe(f"{letter}. {text}"))
        if s.get("flipped") != card:
            if st.button("Reveal answer", type="primary", shortcut="Space"):
                s.flipped = card
                st.rerun()
        else:
            st.divider()
            st.markdown(safe(L.answer_text(q)))
            st.caption("Again keeps this card in today's queue. Good and Easy increase the interval.")
            with st.container(horizontal=True):
                for rating in ("Again", "Good", "Easy"):
                    if st.button(rating, type="primary" if rating == "Good" else "secondary"):
                        L.rate(item, i, rating.lower(), day)
                        L.record_activity(s.book, "reviews", day)
                        s.review_order = [k for k in order if k != card] + [card]
                        s.flipped = None
                        when = item["cards"][str(i)]["due"]
                        changed("Review again today" if rating == "Again" else f"Next review · {when}")
    if st.button("Open lesson", icon=":material/auto_stories:", type="tertiary"):
        navigate("Lesson", item["id"])


def progress():
    book, day = s.book, L.today()
    hero(
        "Study insights",
        "Progress",
        "See what you practiced, what needs another look and which exams are coming up.",
    )
    days = [day - timedelta(days=n) for n in reversed(range(7))]
    week = [book["activity"].get(d.isoformat(), {}) for d in days]
    answers = sum(x.get("answers", 0) for x in week)
    correct = sum(x.get("correct", 0) for x in week)
    reviews = sum(x.get("reviews", 0) for x in week)
    label("Last 7 days · UTC")
    metrics(
        [
            (answers, "Quiz attempts"),
            (f"{correct / answers:.0%}" if answers else "—", "Accuracy"),
            (reviews, "Cards rated"),
            (len(L.queue(book, day)), "Due now"),
        ]
    )
    totals = [x.get("answers", 0) + x.get("reviews", 0) for x in week]
    peak = max(1, max(totals))
    bars = "".join(
        f'<div>{n}<i style="height:{max(2, int(n / peak * 78))}px"></i>{d:%a}</div>'
        for d, n in zip(days, totals, strict=True)
    )
    with st.container(border=True):
        st.subheader("Quiz attempts and reviews", anchor=False)
        st.html(f'<div class="sv-week">{bars}</div>')
        st.caption("Each answer check and card rating counts once, including retries.")
    label("Subject plan")
    for subject, exam in sorted(book["subjects"].items(), key=lambda x: x[1] or "9999"):
        lessons = [x for x in book["lessons"] if x["subject"] == subject]
        if not exam and not lessons:
            continue
        with st.container(border=True):
            st.subheader(safe(subject), anchor=False)
            if exam:
                remaining = (date.fromisoformat(exam) - day).days
                st.caption(
                    f"Exam · {exam} · {remaining} days left" if remaining >= 0 else f"Past exam · {exam}"
                )
            results = [v for x in lessons for v in x["results"].values()]
            size = sum(len(x["material"]["quiz"]) for x in lessons)
            count = results.count("correct")
            st.progress(
                count / max(1, size),
                text=f"{count} of {size} questions correct on last check · {len(L.queue(book, day, subject))} cards due",
            )
            for x in lessons:
                misses = sum(v != "correct" for v in x["results"].values())
                if misses and st.button(
                    safe(f"Revisit {x['title']} · {misses} missed"), key="weak_" + x["id"]
                ):
                    navigate("Lesson", x["id"])
    if not book["lessons"]:
        st.info("Create a lesson and answer a quiz question to start tracking progress.")


def planner():
    from backend.planner import calendar, plan

    hero(
        "Next seven days",
        "Study planner",
        "Set a daily card budget. Upcoming exams and missed questions guide your schedule.",
    )
    capacity = st.slider("Cards per day", min_value=1, max_value=50, value=10)
    agenda, missed = plan(s.book, L.today(), capacity)
    total = sum(topics.total() for _, topics, _ in agenda)
    metrics(
        [
            (total, "Planned cards"),
            (sum(len(e) for _, _, e in agenda), "Exams"),
            (missed.total(), "Unscheduled"),
        ]
    )
    if missed:
        st.warning(
            "Increase the daily budget to fit these cards before the exam or end of the week · "
            + safe(", ".join(f"{subject} ({count})" for subject, count in missed.items()))
        )
    for i, (day, topics, exams) in enumerate(agenda):
        with st.container(border=True):
            label(("Today · " if i == 0 else "") + day.strftime("%a %d %b"))
            for subject in exams:
                st.markdown("**Exam** · " + safe(subject))
            if topics:
                st.markdown(safe("  ·  ".join(f"{key} ({value})" for key, value in topics.items())))
                if i == 0 and st.button("Start review", type="primary"):
                    navigate("Review")
            elif not exams:
                st.caption("No cards scheduled")
    st.caption(
        "This snapshot counts each pending card once. Ratings change the next plan. Add exam dates under Manage subjects."
    )
    if total or any(exams for _, _, exams in agenda):
        st.download_button(
            "Export calendar",
            calendar(agenda),
            "studyverse.ics",
            "text/calendar",
            on_click="ignore",
            icon=":material/calendar_add_on:",
        )
