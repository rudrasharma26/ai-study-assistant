"""Choose a paper without starting a test or recording study activity."""

from html import escape

import streamlit as st

from backend import exams, worksheets
from frontend.session import navigate, s
from frontend.styles import label


def _preview(items):
    rows = []
    for n, item in enumerate(items, 1):
        choices = "".join(f"<li><b>{escape(k)}</b> {escape(v)}</li>" for k, v in item.options)
        body = f"<ul>{choices}</ul>" if choices else "<span>Written response</span>"
        rows.append(f"<div><b>{n:02}</b><div><strong>{escape(item.prompt)}</strong>{body}</div></div>")
    st.html(f'<section class="sv-print-preview">{"".join(rows)}</section>')


def _downloads(paper, files):
    total = len(paper.items)
    written = sum(not item.options for item in paper.items)
    st.html(f"""<section class="sv-print-ticket">
        <div><small>Matching set</small><strong>{paper.code}</strong></div>
        <div>{paper.size} · {total - written} multiple choice · {written} written</div></section>""")
    if "PDF" not in files:
        st.info(
            "This set uses characters or a length best handled by your browser. Open the HTML files and choose Print or Save as PDF."
        )
    fmt = (
        st.segmented_control("Download format", list(files), default="PDF", required=True)
        if "PDF" in files
        else "HTML"
    )
    ext = fmt.lower()
    mime = "application/pdf" if fmt == "PDF" else "text/html"
    a, b = st.columns(2)
    for panel, title, suffix, data in zip(
        (a, b), ("Worksheet", "Answer key"), ("exam", "key"), files[fmt], strict=True
    ):
        panel.download_button(
            f"{title} · {fmt}",
            data,
            file_name=f"studyverse-{paper.code}-{suffix}.{ext}",
            mime=mime,
            on_click="ignore",
            type="primary" if panel is a else "secondary",
            icon=":material/download:",
            width="stretch",
        )
    st.caption(
        "Share the worksheet and keep the key separate. Match the set code before marking. Check generated questions against your course materials."
    )
    with st.expander("Preview questions", expanded=True):
        _preview(paper.items)


def printable():
    if st.button("Back to practice", type="tertiary", icon=":material/arrow_back:"):
        navigate("Practice")
    st.html("""<section class="sv-transfer sv-print-header">
        <div class="sv-label">✦ &nbsp; Practice</div><h1>Printable exam</h1>
        <p>Choose questions from your library. Print a worksheet and a separate answer key.</p>
        <div class="sv-sheets" aria-hidden="true"><i></i><i></i></div></section>""")
    bank = exams.bank(s.book)
    if not bank:
        st.info("Add a lesson with quiz questions to build a paper.")
        return
    with st.container(key="printEditor"):
        label("Question bank")
        subjects = st.multiselect(
            "Subjects to include", list(s.book["subjects"]), placeholder="All subjects"
        )
        mode = st.segmented_control(
            "Include",
            ["Mixed", "Multiple choice", "Written"],
            default="Mixed",
            required=True,
            width="stretch",
        )
        missed = st.toggle("Missed or partial answers only")
        kind = {"Multiple choice": "mcq", "Written": "short"}.get(mode, "Mixed")
        pool = exams.eligible(s.book, subjects, kind, missed)
        if not pool:
            s.pop("print_set", None)
            st.info("No questions match. Try a different subject or question type.")
            return
        names = [
            f"{i + 1}. {bank[r][0]['title'][:32]} · {' '.join(bank[r][1]['question'].split())[:80]}"
            for i, r in enumerate(pool)
        ]
        picks = st.multiselect(
            "Questions in print order",
            list(range(len(pool))),
            default=list(range(min(5, len(pool)))),
            format_func=lambda i: names[i],
            max_selections=exams.LIMIT,
            help="The first five matches are selected for you. Add or remove questions to print up to 20.",
        )
        st.caption(f"{len(picks)} selected · {len(pool)} available · Up to {exams.LIMIT} per worksheet")
        a, b = st.columns(2)
        size = a.selectbox("Paper size", list(worksheets.SIZES))
        spacing = b.selectbox(
            "Writing space",
            list(worksheets.SPACING),
            index=1,
            format_func=lambda k: f"{k} · {worksheets.SPACING[k]} lines",
        )
        shuffle = st.toggle("Shuffle question order")
        signature = (tuple(pool[i] for i in picks), size, spacing, shuffle)
        if s.get("print_set", {}).get("signature") != signature:
            s.pop("print_set", None)
        if st.button("Prepare paper", disabled=not picks, type="primary", icon=":material/print:"):
            refs = signature[0]
            if shuffle:
                refs = exams.shuffled(refs, len(refs))
            paper = worksheets.build(s.book, refs, size, spacing)
            files = {}
            if worksheets.pdf_supported(paper):
                files["PDF"] = (worksheets.pdf(paper), worksheets.pdf(paper, key=True))
            files["HTML"] = (worksheets.html(paper), worksheets.html(paper, key=True))
            s.print_set = {"signature": signature, "paper": paper, "files": files}
        st.caption(
            "Preparing a paper creates a new set code. Your saved tests, scores and review dates stay unchanged."
        )
    if current := s.get("print_set"):
        _downloads(current["paper"], current["files"])
