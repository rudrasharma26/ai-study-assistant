"""Preview, import and export lessons without sharing a private workspace."""

from html import escape
from pathlib import Path

import streamlit as st

from backend import transfer
from frontend.session import commit_import, navigate, s
from frontend.styles import label

SAMPLE = Path(__file__).resolve().parents[1] / "assets" / "probability.json"


def _name(index, title, subject):
    return f"{index + 1}. {title[:60]} · {subject}"


def _preview(source, selected):
    personal = isinstance(source, transfer.Backup)
    lessons = [source.lessons[i] for i in selected]
    questions = sum(len(x.material.quiz) for x in lessons)
    subjects = len({x.subject.casefold() for x in lessons})
    rows = "".join(
        f"<div><b>{n:02}</b><span><small>{escape(item.subject)} · {escape(item.level)}</small>"
        f"<strong>{escape(item.title)}</strong></span><em>{len(item.material.quiz)} Q</em></div>"
        for n, item in enumerate(lessons, 1)
    )
    st.html(f"""<div class="sv-pack-list"><header>
        <strong>Lessons · {len(lessons)}</strong><span>Subjects · {subjects}</span>
        <span>Questions · {questions}</span></header>{rows}</div>""")
    with st.expander("Inspect file contents", icon=":material/visibility:"):
        i = st.selectbox(
            "Lesson preview",
            selected,
            format_func=lambda n: _name(n, source.lessons[n].title, source.lessons[n].subject),
        )
        st.caption("Private backup entry" if personal else "All fields included for this lesson")
        st.text(source.lessons[i].model_dump_json(indent=2, exclude_none=True, exclude_unset=True))


def _create():
    lessons = s.book["lessons"]
    if not lessons:
        st.info("Import a study pack or create a lesson before making your own pack.")
        return
    label("Choose material")
    selected = st.multiselect(
        "Lessons to include",
        list(range(len(lessons))),
        format_func=lambda n: _name(n, lessons[n]["title"], lessons[n]["subject"]),
        placeholder="Select one or more lessons",
    )
    st.caption(
        "Packs include the subject, title, mode, level, lesson text, questions and answers. Notes, chats, grades, confidence ratings, review dates and corrections stay out."
    )
    if not selected:
        return
    data = transfer.export_pack([lessons[i] for i in selected])
    pack = transfer.parse(data)
    _preview(pack, range(len(selected)))
    st.warning(
        "Check the material before sharing. Lesson text may reproduce uploaded sources. Custom flashcards and answer keys are included."
    )
    st.download_button(
        "Download study pack",
        data,
        "studyverse-pack.json",
        "application/json",
        type="primary",
        on_click="ignore",
        icon=":material/download:",
    )


def _import():
    upload = st.file_uploader(
        "Study pack or private workspace",
        type=["json"],
        max_upload_size=transfer.MAX_FILE // 1024**2,
        key="transfer_upload",
    )
    if upload is None:
        with st.container(
            key="samplePack",
            horizontal=True,
            vertical_alignment="center",
            horizontal_alignment="distribute",
        ):
            st.html(
                """<div class="sv-pack-sample"><div aria-hidden="true"><i>⚂</i><i>⚄</i></div>
                <span><small>Free sample · Probability</small><strong>What are the odds?</strong>
                <span>3 lessons · 9 questions</span></span></div>""",
                width="content",
            )
            preview = st.toggle("Try sample pack", key="sample_open")
        if not preview:
            st.caption(
                "Upload only files you trust. A preview opens before anything is added. Your current lessons and tests stay in place."
            )
            return
        data = SAMPLE.read_bytes()
        key = "sample"
    else:
        data = upload.getvalue()
        key = upload.file_id
    source = transfer.parse(data)
    personal = isinstance(source, transfer.Backup)
    label("Restore from a private backup" if personal else "Import a study pack")
    choices = transfer.available(s.book, source)
    skipped = len(source.lessons) - len(choices)
    if skipped:
        rule = "existing lesson IDs" if personal else "matching lesson content"
        st.caption(f"Skipped {skipped} · {rule}. Existing lessons are never replaced.")
    if not choices:
        st.info("No new lessons to add from this file.")
        return
    if personal:
        st.caption(
            "Includes notes, discussions, saved excerpts, corrections, grades, confidence ratings and review dates. Your exam dates, tests, activity and settings stay as they are."
        )
    else:
        st.caption("Lessons start with fresh progress. No notes or grades are imported.")
    selected = st.multiselect(
        "Lessons to add",
        choices,
        default=choices,
        format_func=lambda n: _name(n, source.lessons[n].title, source.lessons[n].subject),
        key="pick_" + key,
    )
    if not selected:
        st.info("Choose at least one lesson.")
        return
    _preview(source, selected)
    candidate = transfer.merge(s.book, source, selected)
    if s.demo:
        st.caption("Demo imports last only in this session. Download your workspace to keep a copy.")
    elif s.pending or s.conflict:
        st.warning("Resolve the sync issue before importing.")
        return
    count = len(selected)
    if st.button(
        f"Add {count} lesson{'s' if count != 1 else ''} to library",
        key="apply_" + key,
        icon=":material/library_add:",
        type="primary",
    ):
        commit_import(candidate)


def transfer_page():
    if st.button("Back to library", type="tertiary", icon=":material/arrow_back:"):
        navigate("Library")
    st.html("""<section class="sv-transfer">
        <div><div class="sv-label">✦ &nbsp; Library</div><h1>Study packs</h1>
        <p>Bring lessons into your library or make a pack for a study partner.</p></div>
        <div class="sv-deck" aria-hidden="true"><i></i><i></i><i>✦</i></div></section>""")
    mode = st.segmented_control(
        "Transfer type",
        ["Import lessons", "Create a pack"],
        default="Import lessons",
        width="stretch",
        key="packMode",
        required=True,
        label_visibility="collapsed",
    )
    with st.container(key="packPanel"):
        try:
            if mode == "Create a pack":
                _create()
            else:
                _import()
        except transfer.TransferError as error:
            st.error(str(error))
    menu = "Demo options" if s.demo else "Account"
    st.caption(
        f"For private backups, use {menu} → Download workspace in the sidebar. "
        "Keep that file private. Share a study pack instead."
    )
