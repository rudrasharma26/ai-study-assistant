"""Focused lesson, retrieval practice, and learning progress views."""

import re
from datetime import date, timedelta
from math import ceil

import streamlit as st

from backend import ai_handler as ai
from backend import exams, reading
from backend import learning as L
from frontend import coach, confidence, guide
from frontend.components import safe
from frontend.quiz import quiz
from frontend.session import changed, navigate, s, save
from frontend.styles import hero, label, metrics, milestones
from utils import export


def _celebrate():
    count, target = reading.goal(s.book, L.today())
    if count == target:
        s.goal_reached = True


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
        personalize = st.toggle(
            "Adapt to my quiz results",
            key="adapt_" + item["id"],
            help="Choose a teaching approach locally. Only the instruction below is added to your question.",
        )
        if personalize:
            st.caption(ai.tutor_hint(item))
        question = st.chat_input("Ask about this lesson", max_chars=900, key="ask_" + item["id"])
        if question and question.strip():
            with st.chat_message("user"):
                st.text(question)
            with st.chat_message("assistant"):
                output = st.empty()
                reply = ""
                for chunk in ai.followup(item, question, coach=personalize):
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
    with st.popover("More", icon=":material/more_horiz:"):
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
        if st.checkbox(
            "Delete this lesson, its notes, corrections and review cards", key="remove_" + item["id"]
        ):
            if any(
                card["lesson"] == item["id"]
                for field in ("paper", "last_paper")
                for card in s.book.get(field, {}).get("cards", [])
            ):
                st.warning(
                    "This also removes its unfinished test questions and any last correction sheet containing this lesson."
                )
            if st.button("Permanently delete lesson"):
                exams.forget_lesson(s.book, item["id"])
                s.book["lessons"].remove(item)
                s.get("note_drafts", {}).pop(item["id"], None)
                save()
                navigate("Library")


def lesson():
    item = next((x for x in s.book["lessons"] if x["id"] == s.get("current")), None)
    if not item:
        navigate("Library")
    with st.container(
        horizontal=True, horizontal_alignment="distribute", vertical_alignment="center", key="commands"
    ):
        if st.button("Library", icon=":material/arrow_back:", type="tertiary"):
            navigate("Library")
        with st.container(horizontal=True, width="content", vertical_alignment="center"):
            if item["material"]["quiz"] and st.button("Flip cards", icon=":material/style:"):
                navigate("Cards", item["id"])
            if st.button(
                "Remove favorite" if item["starred"] else "Favorite",
                icon=":material/star:" if item["starred"] else ":material/star_border:",
                type="tertiary",
            ):
                item["starred"] = not item["starred"]
                changed()
            _options(item)
    pages = reading.chapters(item["material"]["explanation"])
    minutes = max(1, ceil(len(item["material"]["explanation"].split()) / 185))
    default = "Quiz" if item["mode"] == "Exam Mode" else "Lesson"
    show_quiz = s.get("next_tab", s.get("lesson_tab", default)) == "Quiz"
    if show_quiz:
        hero(f"Quiz · {item['level']}", item["title"], "", quiz=True)
    else:
        hero(
            item["subject"], item["title"], "", tags=(item["mode"], item["level"], f"{minutes} min read")
        )
    if item.get("passages"):
        with st.expander("Check source excerpts", icon=":material/fact_check:"):
            st.caption("Check generated citations against the selected text.")
            for _, passage in item["passages"]:
                st.text(passage)
    if "next_tab" in s:
        s.lesson_tab = s.pop("next_tab")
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
        width="stretch",
        required=True,
        default=None if "lesson_tab" in s else default,
        label_visibility="collapsed",
    )
    guide.hint(item, tab)
    if tab == "Quiz":
        quiz(item, _celebrate)
    elif tab == "Notes":
        _notes(item)
    elif tab == "Discuss":
        _conversation(item)
    elif tab == "Lesson" and pages:
        _reader(item, pages)
    else:
        with st.container(key="reader"):
            label(tab)
            section = item["material"].get(tabs[tab], "")
            if section:
                st.markdown(safe(section))
            else:
                st.info("This section is missing. Check the full lesson.")
            if st.button("Practice with a quiz", icon=":material/quiz:"):
                s.next_tab = "Quiz"
                st.rerun()


def _keep_draft(lesson_id, key, base):
    # Streamlit removes a widget when a tab changes. Keep drafts outside its widget state.
    drafts = s.setdefault("note_drafts", {})
    if s[key] == base:
        drafts.pop(lesson_id, None)
    else:
        drafts[lesson_id] = (base, s[key])


def _discard_draft(ref, key, saved):
    s.note_drafts.pop(ref, None)
    s[key] = saved


def _notes(item):
    ref = item["id"]
    key = "note_text_" + ref
    drafts = s.setdefault("note_drafts", {})
    base, text = drafts.get(ref, (item["notes"], item["notes"]))
    with st.container(key="noteEditor"):
        notes = st.text_area(
            "Personal notes",
            value=text,
            height=260,
            max_chars=L.MAX_NOTES,
            key=key,
            on_change=_keep_draft,
            args=(ref, key, base),
        )
        conflict = base != item["notes"]
        if conflict:
            st.warning(
                "Saved notes changed while you were editing. Copy anything you need before replacing them."
            )
            st.text(item["notes"])
        elif ref in drafts:
            st.caption(
                "Unsaved draft · Kept in this session only. Save before refreshing or signing out."
            )
        else:
            st.caption(
                "Leave the field to keep a draft in this session. Save notes to update the lesson."
            )
        with st.container(horizontal=True):
            if st.button(
                "Replace saved notes" if conflict else "Save notes",
                type="primary",
                key="save_notes_" + ref,
            ):
                item["notes"] = notes
                drafts.pop(ref, None)
                changed("Notes updated")
            if ref in drafts:
                st.button(
                    "Discard draft",
                    key="discard_notes_" + ref,
                    on_click=_discard_draft,
                    args=(ref, key, item["notes"]),
                )


def _memory(item, page, ref):
    """An ungraded retrieval exercise. Nothing leaves the session until saved."""
    st.subheader(safe(page.title), anchor=False)
    attempt = st.text_area(
        "What do you remember?",
        placeholder="Explain the idea to a friend. Can you give an example?",
        max_chars=800,
        height=130,
        key="draft_" + ref,
    ).strip()
    if st.toggle("Compare with the section", key="compare_" + ref):
        st.markdown(safe(page.body))
    if attempt:
        note = f"{page.title}\n{attempt}"
        updated = (item["notes"] + "\n\n" + note).lstrip()
        if item["notes"].endswith(note):
            st.caption("Saved in Notes")
        elif len(updated) > L.MAX_NOTES:
            st.warning("Your notebook is full. Shorten the response or make room in Notes.")
        elif st.button("Save to notes", icon=":material/edit_note:"):
            item["notes"] = updated
            changed("Recall saved in Notes")
    st.caption("Save your response before leaving this section.")


def _reader(item, pages):
    total = len(pages)
    index = min(item.get("bookmark", 0), total - 1)
    done = reading.completion(item, total)
    current = pages[index]
    with st.container(key="readerGrid"):
        article, outline = st.columns([2.45, 1], gap="medium")
        with article, st.container(key="reader"):
            ref = f"{item['id']}_{index}"
            with st.container(
                horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"
            ):
                st.html(
                    f'<div class="sv-step"><span>Part {index + 1} of {total}</span></div>',
                    width="content",
                )
                recall = st.toggle(
                    "Recall mode",
                    key="recall_" + ref,
                    help="Hide the section and try to explain it from memory.",
                )
            if recall:
                _memory(item, current, ref)
            else:
                with st.container(key="readingBody"):
                    st.markdown(safe(current.body))
            st.divider()
            with st.container(horizontal=True, horizontal_alignment="distribute"):
                if st.button("Back", icon=":material/arrow_back:", disabled=index == 0):
                    item["bookmark"] = index - 1
                    changed()
                last = index + 1 == total
                action = (
                    "Take quiz"
                    if last and item["material"]["quiz"]
                    else "Read summary"
                    if last
                    else "Next section"
                )
                if st.button(
                    action, icon=":material/arrow_forward:", icon_position="right", type="primary"
                ):
                    completed = reading.finish(item, index, total)
                    if last:
                        s.next_tab = "Quiz" if item["material"]["quiz"] else "Summary"
                    else:
                        item["bookmark"] = index + 1
                    changed("Reading complete" if completed and index not in done else "")
            st.caption("Check AI explanations against your course materials.")
        with outline:
            with st.container(key="itinerary"):
                label("Lesson outline")
                st.progress(len(done) / total, text=f"{len(done)} of {total} sections read")
                for n, page in enumerate(pages):
                    icon = (
                        "check_circle"
                        if n in done
                        else "play_circle"
                        if n == index
                        else "radio_button_unchecked"
                    )
                    title = page.title if len(page.title) <= 45 else page.title[:44] + "…"
                    if st.button(
                        safe(title),
                        key=f"section_{n}",
                        icon=f":material/{icon}:",
                        width="stretch",
                        type="secondary" if n == index else "tertiary",
                    ):
                        item["bookmark"] = n
                        changed()
                if st.button("Test yourself", icon=":material/quiz:", width="stretch"):
                    s.next_tab = "Quiz"
                    st.rerun()
            with st.container(key="homeGoal"):
                correct, checked = L.score(item)
                label("Practice")
                if checked:
                    st.markdown(f"**{correct} of {checked} correct**")
                    st.caption(
                        "Return to the questions you missed in Review."
                        if correct < checked
                        else "Every answer so far is correct."
                    )
                else:
                    st.markdown("**Can you explain it without looking?**")
                    st.caption("Switch on Recall mode and try it in one sentence.")
                if st.button("Write a note", icon=":material/edit_note:", width="stretch"):
                    s.next_tab = "Notes"
                    st.rerun()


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
                        L.record_review(s.book, item, i, rating.lower(), day)
                        _celebrate()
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
    view = st.segmented_control(
        "Progress view",
        ["Overview", "Confidence", "Focus"],
        key="progress_view",
        required=True,
        default=None if "progress_view" in s else "Overview",
        width="stretch",
        label_visibility="collapsed",
    )
    if view == "Focus":
        coach.focus_report()
        return
    if view == "Confidence":
        confidence.dashboard()
        return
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
    if history := book.get("exam_history"):
        with st.container(key="examHistory"):
            label("Recent tests")
            for entry in history[:3]:
                st.write(
                    f"{entry['date']} · {entry['title']} · **{entry['correct']}/{entry['size']} correct**"
                )
            if book.get("last_paper") and not book.get("paper") and st.button("View last result"):
                s.show_result = True
                navigate("Practice")
    milestones(book, week)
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
