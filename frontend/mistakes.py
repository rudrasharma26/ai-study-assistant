"""Explore previous misses and turn a correction into another attempt."""

from html import escape

import streamlit as st

from backend import learning as L
from backend import notebook
from frontend.components import safe
from frontend.session import changed, navigate, s, save, start_paper
from frontend.styles import label

PAGE = 5


def _cover(rows):
    recovered = sum(e.recovered for e in rows)
    repeat = sum(e.record["misses"] > 1 and not e.recovered for e in rows)
    left = len(rows) - recovered
    st.html(f"""
    <section class="sv-notebook">
        <div><div class="sv-label">✦ &nbsp; Personal revision</div>
        <h1>Mistake notebook</h1>
        <p>{left} to revisit <span>·</span> {repeat} missed twice or more <span>·</span> {recovered} recovered</p></div>
        <div class="sv-journal" aria-hidden="true"><i></i><b>✓</b></div>
    </section>""")


def _filters(rows):
    # Jump from quiz feedback to its question, even when an earlier filter
    # would otherwise hide it.
    default = "To revisit" if any(not e.recovered for e in rows) else "Recovered"
    if ref := s.pop("notebook_jump", None):
        for key in ("book_state", "book_subject", "book_reason", "book_search"):
            s.pop(key, None)
        s.active_entry = ref
        if target := next((e for e in rows if e.ref == ref), None):
            default = "Recovered" if target.recovered else "To revisit"
    subjects = list(dict.fromkeys(e.lesson["subject"] for e in rows))
    with st.container(horizontal=True, vertical_alignment="center", key="bookTools"):
        status = st.segmented_control(
            "Status",
            ["To revisit", "Recovered", "All"],
            default=default,
            required=True,
            label_visibility="collapsed",
            key="book_state",
        )
        with st.popover("Filters", icon=":material/tune:"):
            subject = st.selectbox(
                "Subject",
                [None, *subjects],
                format_func=lambda x: x or "All subjects",
                key="book_subject",
            )
            reason = st.selectbox(
                "Reason",
                [None, *notebook.REASONS],
                format_func=lambda x: x or "All reasons",
                key="book_reason",
            )
            query = st.text_input("Find a question, lesson or note", max_chars=80, key="book_search")
        selected = [
            e
            for e in rows
            if (
                (status == "All" or e.recovered == (status == "Recovered"))
                and (not subject or subject == e.lesson["subject"])
                and (not reason or reason == e.reason)
                and e.matches(query)
            )
        ]
        if selected:
            st.download_button(
                "Export notes",
                notebook.export_notes(selected),
                "studyverse-notebook.txt",
                "text/plain",
                icon=":material/download:",
                on_click="ignore",
                help="Includes matching questions, references and personal corrections.",
                key="notebook_download",
            )
    if subject or reason or query:
        st.caption("Filters · " + safe(" / ".join(x for x in (subject, reason, query) if x)))
    return selected


def _choose(entry):
    s.active_entry = entry.ref
    st.rerun()


def _index(rows, position):
    start = position // PAGE * PAGE
    stop = min(start + PAGE, len(rows))
    with st.container(key="bookIndex"):
        label(f"Questions · {start + 1}–{stop} of {len(rows)}")
        for n in range(start, stop):
            entry = rows[n]
            text = " ".join(entry.question["question"].split())
            icon = (
                "check_circle"
                if entry.recovered
                else "replay"
                if entry.record["misses"] > 1
                else "radio_button_unchecked"
            )
            if st.button(
                safe(f"{n + 1}. {text[:70]}{'…' if len(text) > 70 else ''}"),
                key=f"entry_{n}",
                icon=f":material/{icon}:",
                width="stretch",
                type="secondary" if n == position else "tertiary",
            ):
                _choose(entry)
        if len(rows) > PAGE:
            with st.container(horizontal=True):
                if st.button("Previous", disabled=not start):
                    _choose(rows[start - PAGE])
                if st.button("More", disabled=stop == len(rows)):
                    _choose(rows[stop])
        if len(rows) > 1 and not s.book.get("paper"):
            batch = rows[start:stop]
            if st.button(f"Practice this page · {len(batch)}", width="stretch", icon=":material/quiz:"):
                start_paper([e.ref for e in batch], "Notebook retry")
        st.caption(
            "Repeat misses come first. A correct quiz or test answer moves a question to Recovered."
        )


def _reflection(entry, key):
    with st.form("reflection_" + key):
        reason = st.selectbox(
            "What tripped you up?", notebook.REASONS, index=notebook.REASONS.index(entry.reason)
        )
        note = st.text_area(
            "What will you do differently?",
            value=entry.note,
            max_chars=notebook.MAX_NOTE,
            height=100,
            placeholder="Write a rule, a memory cue or a worked step…",
        )
        if st.form_submit_button("Save correction", icon=":material/edit_note:"):
            notebook.annotate(entry, reason, note)
            changed("Correction saved")
    st.caption(
        "Save before switching questions. Corrections stay in your workspace and are never included in AI prompts."
    )


def _question(rows, position):
    entry = rows[position]
    item, q, record = entry.lesson, entry.question, entry.record
    key = f"{item['id']}_{entry.index}"
    stamp = record.get("recovered") if entry.recovered else record.get("last_miss")
    status = (
        "Recovered"
        if entry.recovered
        else "Partial"
        if item["results"][str(entry.index)] == "partial"
        else "Missed"
    )
    count = record["misses"]
    with st.container(key="bookPage"):
        st.html(f"""<div class="sv-entry">
            <span class="{"resolved" if entry.recovered else ""}">{status}</span>
            {count} recorded miss{"es" if count != 1 else ""}{" · " + escape(stamp) if stamp else ""}</div>""")
        label(f"{item['subject']} · {item['title']}")
        st.subheader(safe(q["question"]), anchor=False)
        if s.book.get("paper"):
            st.caption("There’s a test in progress. Resume it before starting another.")
            if st.button("Resume test", icon=":material/play_arrow:"):
                navigate("Practice")
        else:
            with st.container(horizontal=True):
                if st.button("Retry question", icon=":material/replay:", type="primary"):
                    start_paper([entry.ref], "Notebook retry")
                if len(rows) > 1 and st.button(
                    "Next mistake", icon=":material/arrow_forward:", icon_position="right"
                ):
                    _choose(rows[(position + 1) % len(rows)])
        with st.expander("Reference and lesson", icon=":material/menu_book:", key="explain_" + key):
            label("Reference answer")
            st.markdown(safe(L.answer_text(q)))
            related = notebook.related_section(entry)
            if related:
                i, chapter = related
                st.caption(f"Related reading · Part {i + 1} · Matched by shared words")
                st.markdown(safe(chapter.body))
            if st.button("Open lesson", icon=":material/auto_stories:"):
                if related:
                    item["bookmark"] = related[0]
                    save()
                s.next_tab = "Lesson"
                navigate("Lesson", item["id"])
        _reflection(entry, key)


def notebook_page():
    rows = notebook.entries(s.book)
    _cover(rows)
    if not rows:
        with st.container(key="bookPage"):
            st.subheader("Your first correction starts with a quiz", anchor=False)
            st.write(
                "Missed and partial answers appear here automatically. Add a memory cue and try the question again when you’re ready."
            )
            if st.button("Go to practice" if s.book["lessons"] else "Go to desk", type="primary"):
                navigate("Practice" if s.book["lessons"] else "Desk")
        return
    selected = _filters(rows)
    if not selected:
        st.info("No matching questions. Change the status or clear your filters.")
        return
    position = next((n for n, e in enumerate(selected) if e.ref == s.get("active_entry")), 0)
    s.active_entry = selected[position].ref
    left, right = st.columns([1.8, 1])
    with left:
        _question(selected, position)
    with right:
        _index(selected, position)
