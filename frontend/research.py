"""Study several documents without sending them to an AI provider."""

from copy import deepcopy
from html import escape

import streamlit as st

from backend import learning, research, sources
from frontend.session import commit_import, s
from frontend.styles import label

SAMPLES = [
    (
        "Plants.txt",
        b"Photosynthesis converts light energy into chemical energy. Plants absorb carbon dioxide through tiny pores called stomata. Chlorophyll captures light in the chloroplasts.",
    ),
    (
        "Carbon cycle.md",
        b"During photosynthesis plants take carbon dioxide from the atmosphere. Respiration returns carbon dioxide to the air. Carbon can remain stored in wood for many years.",
    ),
]


def clear():
    s.pop("source_docs", None)
    s.pop("source_terms", None)
    s.pop("source_question", None)
    s.pop("source_title", None)


def _load(files):
    clear()
    try:
        docs = research.read([(name.rsplit(".", 1)[-1].lower(), data) for name, data in files])
    except ValueError as error:
        st.warning(str(error))
        return
    s.source_docs = ([name for name, _ in files], docs)
    s.source_terms = research.common_terms(docs)


def _ask(term):
    s.source_question = term


def workspace():
    st.html("""<section class="sv-transfer sv-print-header">
    <div class="sv-label">Study materials</div><h1>Sources</h1>
    <p>Find answers across your notes. Check each excerpt in context and turn it into practice.</p>
    <div class="sv-sheets" aria-hidden="true"><i></i><i></i></div></section>""")
    with st.container(key="sourceUpload", border=True):
        uploads = st.file_uploader(
            "Add up to four documents",
            type=["pdf", "txt", "md"],
            accept_multiple_files=True,
            max_upload_size=8,
            on_change=clear,
            key="research_files",
        )
        st.caption(
            "8 MB combined · Up to 40 pages per PDF or 120,000 characters per text file. Use selectable text. Scans and images are skipped. PDF extraction keeps the first 12,000 characters per page."
        )
        if uploads:
            if len(uploads) > research.MAX_DOCS or sum(f.size for f in uploads) > sources.MAX_FILE:
                st.warning("Choose up to four documents totaling 8 MB or less.")
                return
            if st.button("Read documents", type="primary", icon=":material/auto_stories:"):
                with st.spinner("Reading documents…"):
                    _load([(f.name, f.getvalue()) for f in uploads])
        elif st.button("Try sample notes", icon=":material/play_arrow:"):
            _load(SAMPLES)
        st.caption(
            "Processed on the app server without AI. Leaving Sources clears the working set. Save a lesson to keep selected excerpts."
        )
    if "source_docs" not in s:
        return
    names, docs = s.source_docs
    st.html(
        '<div class="sv-docs">'
        + "".join(
            f"<div><b>D{i}</b><span>{escape(name)}</span></div>" for i, name in enumerate(names, 1)
        )
        + "</div>"
    )
    if s.get("source_terms"):
        label("Words in common")
        with st.container(horizontal=True):
            for i, term in enumerate(s.source_terms):
                st.button(term, key=f"term_{i}", on_click=_ask, args=(term,))
            st.button("Reset search", type="tertiary", on_click=_ask, args=("",))
    query = st.text_input(
        "Ask your sources",
        placeholder="How does photosynthesis affect carbon dioxide?",
        max_chars=160,
        key="source_question",
    ).strip()
    st.caption(
        "Press Enter to search or clear the question for a summary. Text blocks contain up to 3,000 characters."
    )
    rows = research.find(docs, query)
    if not rows:
        st.info(
            "No matching excerpts. Try specific words from the text or clear the question for a summary."
            if query
            else "No suitable sentences found. Try documents with readable prose."
        )
        return
    st.subheader("Matching excerpts" if query else "Summary by document", anchor=False)
    st.caption(
        "These are direct excerpts ranked by shared words. Check the surrounding text before drawing conclusions."
        if query
        else "Selected sentences highlight recurring terms in each document. Check the context for details."
    )
    for i, name in enumerate(names, 1):
        with st.container(border=True):
            label(f"D{i} · {name}")
            matches = [row for row in rows if row.doc == i]
            if not matches:
                st.caption("No matching excerpt in this document.")
            for j, row in enumerate(matches, 1):
                st.html(f'<blockquote class="sv-quote">{escape(row.text)}</blockquote>')
                with st.expander(f"{row.cite} · Context {j}", icon=":material/fact_check:"):
                    st.text(row.context)
    st.download_button(
        "Download cited notes",
        research.digest(rows).encode(),
        file_name="studyverse-sources.txt",
        mime="text/plain",
        on_click="ignore",
        icon=":material/download:",
    )
    with st.container(border=True):
        title = st.text_input(
            "Lesson title", max_chars=160, placeholder=query or "Document summary", key="source_title"
        )
        material = research.material(rows)
        st.caption(
            f"Save to {s.subject} with {len(material['quiz'])} practice questions. Lessons and shared packs include quoted text and document numbers. Filenames and surrounding context stay out."
        )
        if st.button("Save as lesson", type="primary", icon=":material/library_add:"):
            candidate = deepcopy(s.book)
            try:
                learning.add_lesson(
                    candidate,
                    title.strip() or query or "Document summary",
                    s.subject,
                    "Source study",
                    "Source text",
                    material,
                    "Selected document excerpts",
                )
            except ValueError as error:
                st.warning(str(error))
                return
            commit_import(candidate)
