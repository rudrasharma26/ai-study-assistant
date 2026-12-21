"""Self-paced practice rounds. The workspace keeps each card's latest grade."""

import re
from random import sample

import streamlit as st

from backend import ai_handler as ai
from backend import learning as L
from frontend import confidence
from frontend.components import safe
from frontend.session import changed, navigate, open_mistake, s
from frontend.styles import NOVA, label


def _add_card(item):
    questions = item["material"]["quiz"]
    with st.popover("Flashcard", icon=":material/add_card:", help="Add your own question and answer"):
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
                    s.pop("round_" + item["id"], None)
                    changed("Card added to the quiz and review queue")


def _new_round(item, indices):
    order = sample(indices, len(indices))
    s["round_" + item["id"]] = {"order": order, "grades": {}, "answers": {}}
    s["quiz_idx_" + item["id"]] = order[0]
    s.close_settings = True
    s.round_number = s.get("round_number", 0) + 1
    st.rerun()


def _score(grades, size):
    done = len(grades)
    correct = sum(v == "correct" for v in grades.values())
    title = "Round complete" if done == size else "Round progress"
    st.html(
        f"""<div class="sv-score">
      <div class="sv-ring" style="--fill:{100 * done / size}%"><b>{done}/{size}</b></div>
      <div><div class="sv-label">{title}</div>
      <strong>{correct} correct</strong><small>{done - correct} to revisit · {size - done} left</small></div>
      <img alt="" src="{NOVA}"></div>""",
        width="content",
    )


def _controls(item, questions, key):
    missed = [int(i) for i, v in item["results"].items() if v != "correct"]
    if s.pop("close_settings", False):
        s.quiz_settings = False
    with st.popover("Quiz settings", icon=":material/tune:", key="quiz_settings", on_change="rerun"):
        reveal = st.toggle("Show answers for revision", key="reveal_" + key)
        use_ai = False
        if not s.demo and any(q["type"] == "short" for q in questions):
            use_ai = st.toggle(
                "Ask free AI to grade written answers",
                key="grade_" + key,
                help="Sends the question, answer key and your response for feedback. Otherwise, checking is local.",
            )
        if not reveal:
            st.divider()
            label("New round")
            size = len(questions)
            count = st.slider("Questions", 1, size, size, key="size_" + key) if size > 1 else 1
            st.caption(
                "New rounds replace this round. Each checked answer still updates your review schedule."
            )
            if st.button("Shuffle and start", icon=":material/shuffle:", width="stretch"):
                _new_round(item, sample(range(size), count))
            if missed and st.button(f"Practice missed ({len(missed)})", width="stretch"):
                _new_round(item, missed)
    return reveal, use_ai


def word_clue(answer):
    """Mask up to three distinct words without giving away numbers or equations."""
    if any(mark in answer for mark in ("$", "\\", "`", "=")):
        return ""
    words = re.findall(r"\b[^\W\d_]{5,}\b", answer.casefold())
    terms = sorted(dict.fromkeys(words), key=len, reverse=True)[:3]
    return "   ·   ".join(term[0] + "•" * (len(term) - 2) + term[-1] for term in terms)


def _answer_form(item, i, current, use_ai, celebrate):
    q = item["material"]["quiz"][i]
    ref = f"{item['id']}_{i}_{s.get('round_number', 0)}"
    with st.form("attempt_" + ref):
        if q["type"] == "mcq":
            choices = q["options"]
            value = st.radio(
                "Your choice",
                list(choices),
                index=None,
                width="stretch",
                key="radio_" + ref,
                format_func=lambda k: safe(f"{k} · {choices[k]}"),
                label_visibility="collapsed",
            )
        else:
            if clue := word_clue(q["answer"]):
                with st.expander("Show a word clue", icon=":material/lightbulb:"):
                    st.caption("These words appear in the answer. Can you fill in the missing letters?")
                    st.markdown(f"**{clue}**")
            value = st.text_area(
                "Your answer",
                max_chars=800,
                height=116,
                key="input_" + ref,
                placeholder="Write what you remember, in your own words…",
            )
        rating = confidence.picker(ref)
        if st.form_submit_button(
            "Check answer", key="check_" + ref, icon=":material/check_circle:", type="primary"
        ):
            if not (value or "").strip():
                st.info("Give it a try before checking.")
            else:
                verdict, feedback = ai.grade(q, value, use_ai)
                L.record_answer(s.book, item, i, verdict, L.today(), confidence=rating)
                current["grades"][str(i)] = verdict
                current["answers"][i] = (q.get("options", {}).get(value, value), feedback)
                celebrate()
                changed()
    if q["type"] == "short":
        st.caption(
            "Free AI grading on · Local fallback if unavailable"
            if use_ai
            else "Checked locally by wording. Compare your reasoning with the reference after answering."
        )


def _feedback(item, i, current, position):
    order, grades = current["order"], current["grades"]
    q = item["material"]["quiz"][i]
    verdict = grades[str(i)]
    answer, feedback = current["answers"].get(i, ("", ""))
    excellent = verdict == "correct"
    heading = {"correct": "You got it!", "partial": "Almost there", "incorrect": "Worth another try"}[
        verdict
    ]
    message = "Scheduled for a later review" if excellent else "Added to your review queue"
    st.html(f"""<div class="sv-verdict {verdict}"><b>{"✓" if excellent else "↻"}</b>
    <div><strong>{heading}</strong><span>{message}</span></div></div>""")
    if answer and not excellent:
        st.caption("Your answer")
        st.text(answer)
    st.markdown("**Reference answer**  \n" + safe(L.answer_text(q)))
    if feedback and feedback != "Exact match":
        st.caption(safe(feedback))
    rating = item.get("confidence", {}).get(str(i))
    if rating:
        confidence.feedback(rating, excellent)
    pivot = order.index(i) + 1
    pending = [n for n in order[pivot:] + order[:pivot] if str(n) not in grades]
    with st.container(horizontal=True):
        if pending:
            if st.button(
                "Next question", icon=":material/arrow_forward:", icon_position="right", type="primary"
            ):
                s[position] = pending[0]
                st.rerun()
        else:
            misses = [n for n in order if grades[str(n)] != "correct"]
            if misses and st.button("Retry missed", icon=":material/replay:", type="primary"):
                _new_round(item, misses)
            if not misses and st.button("Practice again", icon=":material/shuffle:", type="primary"):
                _new_round(item, order)
            if st.button("See progress", icon=":material/monitoring:"):
                navigate("Progress")
        if not excellent and st.button("Review mistake", icon=":material/auto_stories:"):
            open_mistake((item["id"], i))
        if rating:
            confidence.report_link()
        if st.button("Try again", type="tertiary"):
            del grades[str(i)]
            current["answers"].pop(i, None)
            st.rerun()


def quiz(item, celebrate):
    questions, key = item["material"]["quiz"], item["id"]
    if not questions:
        st.info("Add a question to start practicing.")
        _add_card(item)
        return
    position = "quiz_idx_" + key
    if "round_" + key not in s:
        s["round_" + key] = {
            "order": list(range(len(questions))),
            "grades": dict(item["results"]),
            "answers": {},
        }
    current = s["round_" + key]
    order, grades = current["order"], current["grades"]
    first = next((n for n in order if str(n) not in grades), order[0])
    i = s.get(position, first)
    if i not in order:
        i = first
    s[position] = i
    with st.container(key="quizBoard"):
        with st.container(
            horizontal=True,
            vertical_alignment="center",
            key="quizTools",
            horizontal_alignment="distribute",
        ):
            _score(grades, len(order))
            with st.container(horizontal=True, width="content", gap="small"):
                reveal, use_ai = _controls(item, questions, key)
                _add_card(item)
        if reveal:
            for n, q in enumerate(questions, 1):
                with st.container(border=True):
                    label(f"Question {n}")
                    st.subheader(safe(q["question"]), anchor=False)
                    for k, text in q.get("options", {}).items():
                        st.markdown(safe(f"{k}. {text}"))
                    st.success(safe(L.answer_text(q)))
            return
        with st.container(horizontal=True, key="questionIndex"):
            for n, index in enumerate(order, 1):
                result = grades.get(str(index))
                icon = (
                    None
                    if not result
                    else ":material/check_circle:"
                    if result == "correct"
                    else ":material/replay:"
                )
                if st.button(
                    str(n),
                    key=f"q_{index}",
                    icon=icon,
                    type="primary" if i == index else "secondary",
                    help=f"Question {n} · {result or 'Not checked'}",
                ):
                    s[position] = index
                    st.rerun()
        with st.container(key="testCard"):
            q = questions[i]
            kind = "Multiple choice" if q["type"] == "mcq" else "Written response"
            st.html(f'<div class="sv-qtag"><b>{order.index(i) + 1:02}</b><span>{kind}</span></div>')
            st.subheader(safe(q["question"]), anchor=False)
            if str(i) in grades:
                _feedback(item, i, current, position)
            else:
                _answer_form(item, i, current, use_ai, celebrate)
