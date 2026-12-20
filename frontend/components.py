"""Study desk, library, and comparison views."""

import re

import streamlit as st

from backend import ai_handler as ai
from backend import examples, prompts, sources
from backend import learning as L
from frontend.session import navigate, s, save
from frontend.styles import hero, label, metrics
from utils import export


def safe(text):
    # User/model Markdown can contain tracking images. Keep equations and code.
    return re.sub(r"!\s*\[", "[", text).replace("<img", "&lt;img")


def open_row(item, prefix):
    with st.container(border=True):
        a, b = st.columns([4, 1], vertical_alignment="center")
        with a:
            title = ("★ " if item["starred"] else "") + item["title"]
            st.subheader(safe(title), anchor=False)
            correct, count = L.score(item)
            score = f" · {correct}/{count} correct" if count else ""
            st.caption(safe(f"{item['subject']} · {item['mode']} · {item['created']}{score}"))
        if b.button(
            "Open",
            key=prefix + item["id"],
            icon=":material/arrow_forward:",
            icon_position="right",
            width="stretch",
        ):
            navigate("Lesson", item["id"])


def _prefill(topic):
    s.topic = topic


def _make(title, mode, level, upload, local):
    if len(s.book["lessons"]) >= L.MAX_LESSONS:
        st.warning("Your library is full. Export and remove a lesson to make space.")
        return
    passages, image, source = [], None, ""
    if upload:
        kind = upload.name.rsplit(".", 1)[-1].lower()
        try:
            if kind in ("png", "jpg", "jpeg"):
                if local:
                    st.info(
                        "Image reading needs a free vision model. Local practice accepts PDF or text."
                    )
                    return
                image = sources.image_url(upload.getvalue())
                source = "Image"
            else:
                pages = sources.read_pages(upload.getvalue(), kind)
                passages = sources.select_passages(pages, title)
                units = "Pages" if kind == "pdf" else "Text blocks"
                source = units + " · " + ", ".join(str(p) for p in sorted({p for p, _ in passages}))
        except Exception:
            st.error(
                "Could not read this upload. Use a text PDF up to 40 pages, a UTF-8 text file or a JPG/PNG under 16 MP. Limit 8 MB."
            )
            return
    if not title and not upload:
        st.info("Enter a topic or attach a source.")
        return
    title = title or "Study my uploaded material"
    if local:
        if not passages:
            st.info("Attach a PDF, TXT or Markdown file to build local practice.")
            return
        try:
            material = sources.local_lesson(passages)
        except ValueError as error:
            st.warning(str(error))
            return
        mode, level = "Local practice", "Source text"
    else:
        with st.spinner("Preparing your lesson with a free model…"):
            material = ai.generate(title, level, mode, passages, image)
    item = L.add_lesson(s.book, title, s.subject, mode, level, material, source)
    if passages and not local:
        item["passages"] = passages
    save()
    s.notice = "Lesson added to your library"
    navigate("Lesson", item["id"])


def _composer():
    with st.container(border=True):
        label("New lesson · " + s.subject)
        if not s.demo:
            with st.expander("Speak a topic", icon=":material/mic:"):
                audio = st.audio_input("Record up to 25 seconds")
                if st.button("Transcribe with free AI", disabled=audio is None):
                    with st.spinner("Checking for a free audio model…"):
                        s.topic = ai.transcribe(audio.getvalue())
                st.caption("Requires a compatible free audio model. You can always type instead.")
        topic = st.text_input(
            "Topic or question",
            key="topic",
            max_chars=160,
            placeholder="How does a neural network learn?",
            label_visibility="collapsed",
        )
        if not s.demo:
            with st.container(horizontal=True):
                for suggestion in ("Binary search", "Photosynthesis", "Supply and demand"):
                    st.button(
                        suggestion, key="suggest_" + suggestion, on_click=_prefill, args=(suggestion,)
                    )
        with st.expander("Add source material", icon=":material/attach_file:", expanded=s.demo):
            upload = st.file_uploader(
                "PDF, TXT, Markdown, PNG or JPG · 8 MB maximum",
                type=["pdf", "txt", "md", "jpg", "jpeg", "png"],
            )
            st.caption(
                "Up to 40 PDF pages. Selected passages are saved with your lesson. For scans, use a page image with AI."
            )
        if not s.demo:
            a, b = st.columns(2)
            mode = a.selectbox("Study mode", prompts.STUDY_MODES)
            if s.get("level_hint"):
                s.difficulty = s.pop("level_hint")
            level = b.selectbox("Level", prompts.DIFFICULTY_LEVELS, index=1, key="difficulty")
            st.caption(
                "AI actions send the topic and any selected excerpts or image to OpenRouter. Local practice uses no AI."
            )
            with st.container(horizontal=True):
                generate = st.button(
                    "Create lesson",
                    icon=":material/auto_awesome:",
                    type="primary",
                    shortcut="Ctrl+Enter",
                )
                local = st.button(
                    "Local practice", icon=":material/description:", disabled=upload is None
                )
                if st.button("Suggest level", type="tertiary", disabled=not topic.strip()):
                    s.level_hint = ai.suggest(topic)
                    st.rerun()
            if generate or local:
                _make(topic.strip(), mode, level, upload, local)
        else:
            if st.button("Create local practice", type="primary", disabled=upload is None):
                _make(topic.strip(), "", "", upload, True)


def desk():
    due = L.queue(s.book, L.today())
    if s.demo:
        hero(
            "Demo workspace",
            "Pick up a lesson",
            "Try a quiz, write a note, then review the questions you missed.",
        )
    else:
        hero(
            f"Welcome, {s.name.split()[0][:32] if s.name.split() else 'learner'}",
            "What are you studying?",
            "Start a lesson or return to your next review.",
        )
    lessons = s.book["lessons"]
    metrics([(len(lessons), "Lessons"), (len(due), "Cards due"), (s.book["streak"], "Day streak")])
    if not s.demo:
        _composer()
    if lessons:
        a, b = st.columns([3, 2], vertical_alignment="center")
        a.subheader("Recent lessons", anchor=False)
        if due and b.button(f"Review {len(due)} cards", width="stretch", icon=":material/style:"):
            navigate("Review")
        for item in lessons[:3]:
            open_row(item, "desk")
    else:
        st.subheader("Start with a prepared lesson", anchor=False)
        for title, (subject, description, *_) in examples.LESSONS.items():
            with st.container(border=True):
                label(subject)
                st.subheader(title, anchor=False)
                st.caption(description)
                if st.button("Add to library", key="add_" + title, icon=":material/add:"):
                    item = L.add_lesson(
                        s.book,
                        title,
                        s.subject,
                        "Learn Mode",
                        "Beginner",
                        examples.material(title),
                        "Starter lesson",
                    )
                    save()
                    navigate("Lesson", item["id"])
    if s.demo:
        with st.expander("Try your own text or PDF"):
            _composer()


def library():
    hero(
        "Your collection",
        "Library",
        "Find lessons, personal notes and saved conversations across subjects.",
    )
    search = st.text_input(
        "Search library", placeholder="Search titles, notes and lesson text…", max_chars=120
    )
    with st.container(horizontal=True, vertical_alignment="center"):
        subject = st.selectbox(
            "Filter subjects",
            [None, *s.book["subjects"]],
            format_func=lambda x: x or "All subjects",
            label_visibility="collapsed",
        )
        stars = st.toggle("Favorites only")
    items = [
        x
        for x in s.book["lessons"]
        if (not subject or x["subject"] == subject)
        and (not stars or x["starred"])
        and search.strip().casefold()
        in " ".join(
            [
                x["title"],
                x["notes"],
                x["material"]["explanation"],
                *(text for pair in x["turns"] for text in pair),
            ]
        ).casefold()
    ]
    st.caption(f"{len(items)} shown · {len(s.book['lessons'])} of {L.MAX_LESSONS} lesson slots used")
    if not items:
        st.info("No lessons here yet. Change the filters or start one at your desk.")
    for item in items:
        open_row(item, "library")
    for field, name in [("history", "Recent searches"), ("favorites", "Previous favorite topics")]:
        if s.book[field]:
            with st.expander(name):
                for i, entry in enumerate(s.book[field]):
                    if st.button(safe(entry["topic"]), key=f"{field}_{i}"):
                        s.topic = entry["topic"]
                        navigate("Desk")
                if st.button("Clear " + name.lower()):
                    s.book[field] = []
                    save()
                    st.rerun()


def compare():
    hero("Two perspectives", "Compare topics", "See where two ideas overlap and when to use each one.")
    if s.demo:
        st.caption("Example comparison · Sign in to compare your own topics.")
        result = {
            "topic_a": "Binary search",
            "topic_b": "Linear search",
            "overview": "Both look for a target. Binary search discards half of a sorted range at a time. Linear search checks each candidate in turn.",
            "differences": "| Feature | Binary | Linear |\n|---|---|---|\n| Order | Sorted | Any |\n| Worst case | O(log n) | O(n) |",
            "summary": "Use binary search for repeated lookups on a sorted array. For a single search on unsorted data, a scan avoids sorting first.",
        }
    else:
        with st.form("compare"):
            left, right = st.columns(2)
            a = left.text_input("First topic", max_chars=100, placeholder="Mitosis")
            b = right.text_input("Second topic", max_chars=100, placeholder="Meiosis")
            level = st.selectbox("Difficulty", prompts.DIFFICULTY_LEVELS, index=1)
            if st.form_submit_button("Compare with free AI", type="primary"):
                if not a.strip() or not b.strip() or a.strip().casefold() == b.strip().casefold():
                    st.warning("Enter two different topics.")
                    return
                with st.spinner("Comparing topics…"):
                    s.comparison = ai.compare(a.strip(), b.strip(), level)
        result = s.get("comparison")
    if result:
        st.header(safe(f"{result['topic_a']} vs {result['topic_b']}"), anchor=False)
        for section in ("overview", "similarities", "differences", "use_cases", "summary"):
            if result.get(section):
                st.subheader(section.replace("_", " ").capitalize(), anchor=False)
                st.markdown(safe(result[section]))
        with st.container(horizontal=True):
            st.download_button(
                "Text", export.compare_to_txt(result), "comparison.txt", on_click="ignore"
            )
            st.download_button("PDF", export.compare_to_pdf(result), "comparison.pdf", on_click="ignore")
