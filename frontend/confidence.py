"""Optional ratings, immediate feedback and focused practice from current grades."""

import streamlit as st

from backend import confidence, exams
from backend import learning as L
from frontend.components import safe
from frontend.session import navigate, s, start_paper
from frontend.styles import label


def picker(ref, value=None):
    return st.segmented_control(
        "How sure are you? · Optional",
        L.CONFIDENCE,
        default=value,
        key="certainty_" + ref,
        width="stretch",
        help="Choose before checking. Tap again to clear. This never changes your grade or review date.",
    )


def report_link():
    if st.button("Confidence report", icon=":material/insights:"):
        s.progress_view = "Confidence"
        navigate("Progress")


def feedback(rating, right):
    prompts = {
        ("Sure", False): "You felt sure. Which step differs from the reference answer?",
        ("Guess", True): "Your guess was right. Hide the answer and explain why it works.",
        ("Unsure", True): "You were unsure and got it right. Which clue helped you decide?",
        ("Sure", True): "You felt sure and got it right. Can you give another example?",
    }
    st.caption(
        prompts.get((rating, right), "Try explaining the reference in your own words before retrying.")
    )


def chart(report, scope):
    cells = []
    for name, (correct, count) in report.rows.items():
        percent = 100 * correct / count if count else 0
        score = f"{percent:.0f}%" if count else "—"
        if 0 < percent < 1:
            score = "&lt;1%"
        elif 99 < percent < 100:
            score = "&gt;99%"
        detail = f"{correct} of {count} correct" if count else "No ratings"
        cells.append(f"""<div class="sv-dial">
            <div aria-hidden="true" style="--turn:{percent * 2.7}deg"></div>
            <span>{name}</span><strong>{score}</strong><small>{detail}</small></div>""")
    st.html(f"""<section class="sv-confidence">
        <header><div class="sv-label">Accuracy by confidence</div><span>{scope} · {report.total} rated</span></header>
        <div>{"".join(cells)}</div></section>""")
    st.caption("Only fully correct answers count. Unrated answers are excluded.")


def _practice_group(title, detail, refs, button, key, bank):
    with st.container(key=key):
        label(f"{title} · {len(refs)}")
        st.write(detail)
        if not refs:
            return
        selected = refs[: exams.LIMIT]
        with st.expander(f"Preview questions · {len(selected)}"):
            for n, ref in enumerate(selected, 1):
                item, question = bank[ref]
                st.caption(safe(f"{n}. {item['title']}"))
                st.text(question["question"])
        if not s.book.get("paper") and st.button(
            f"{button} · {len(selected)}", icon=":material/play_arrow:", width="stretch"
        ):
            start_paper(selected, title)


def dashboard():
    cards = confidence.latest(s.book)
    if not cards:
        st.subheader("How well do you know what you know?", anchor=False)
        st.write(
            "Choose Guess, Unsure or Sure before checking a quiz answer or submitting a test. Your first rating will appear here."
        )
        if st.button("Resume test" if s.book.get("paper") else "Go to practice", type="primary"):
            s.show_result = False
            navigate("Practice")
        return
    subject = st.selectbox(
        "Filter by subject", [None, *s.book["subjects"]], format_func=lambda x: x or "All subjects"
    )
    report = confidence.summarize(confidence.latest(s.book, subject) if subject else cards)
    if not report.total:
        st.info("No rated answers in this subject yet.")
        return
    chart(report, "Latest grades")
    st.caption(
        "One result per question across your library. Checking it again replaces the previous rating, even if you skip the rating this time."
    )
    if s.book.get("paper"):
        st.info("Finish or discard your saved test before starting another one.")
        if st.button("Resume test", icon=":material/play_arrow:"):
            navigate("Practice")
    bank = exams.bank(s.book)
    left, right = st.columns(2)
    with left:
        _practice_group(
            "Confident misses",
            "You chose Sure but missed part or all of the answer. Check the assumption that led you there."
            if report.sure_misses
            else "No missed or partial answers marked Sure.",
            report.sure_misses,
            "Retry confident misses",
            "sureMisses",
            bank,
        )
    with right:
        _practice_group(
            "Correct guesses",
            "You chose Guess and got it right. Try again and explain the reasoning before answering."
            if report.correct_guesses
            else "No correct answers marked Guess.",
            report.correct_guesses,
            "Check guesses",
            "rightGuesses",
            bank,
        )
    st.caption(
        "Each practice set uses up to 20 questions. Submitting updates grades and review dates as usual."
    )
