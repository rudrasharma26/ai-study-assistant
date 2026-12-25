"""Study desk, library, and comparison views."""

import re
from html import escape

import streamlit as st

from backend import ai_handler as ai
from backend import decks, examples, prompts, reading, sources
from backend import learning as L
from frontend import coach, guide, rewards
from frontend.session import navigate, s, save
from frontend.styles import SCENE, hero, label, metrics
from frontend.voice import voice_input
from utils import export


def safe(text):
    # User/model Markdown can contain tracking images. Keep equations and code.
    return re.sub(r"!\s*\[", "[", text).replace("<img", "&lt;img")


def open_row(item, prefix):
    with st.container(key="shelf_" + item["id"]):
        a, b = st.columns([4, 1], vertical_alignment="center")
        correct, count = L.score(item)
        total = len(item["material"]["quiz"])
        score = f"{correct}/{count} correct" if count else f"{total} questions"
        read = len(item.get("read", []))
        detail = item["created"]
        if read:
            total_parts = len(reading.chapters(item["material"]["explanation"]))
            detail = "Reading complete" if read == total_parts else f"{read}/{total_parts} sections read"
        mark = "★ " if item["starred"] else ""
        hue = sum(map(ord, item["subject"])) % 180 - 90
        with a:
            st.html(f"""<div class="sv-lesson">
            <img style="filter:hue-rotate({hue}deg)" src="{SCENE}" alt="">
            <div><div class="sv-label">{escape(item["subject"])}</div>
            <strong>{mark}{escape(item["title"])}</strong>
            <small>{escape(item["level"])} · {score} · {detail}</small></div></div>""")
        if b.button(
            "Open",
            key=prefix + item["id"],
            icon=":material/arrow_forward:",
            icon_position="right",
            width="stretch",
        ):
            is_deck = item["mode"] == decks.MODE and item["material"]["quiz"]
            navigate("Cards" if is_deck else "Lesson", item["id"])


def _prefill(topic):
    s.topic = topic


def _saved_lesson(book, title, subject, mode, level):
    # Look up current library records so deletes, moves and account changes take effect immediately.
    return next(
        (
            item
            for item in book["lessons"]
            if not item.get("source")
            and not item.get("passages")
            and item["title"] == title.strip()
            and item["subject"] == subject
            and item["mode"] == mode
            and item["level"] == level
        ),
        None,
    )


def _diagnostics():
    rows = s.get("ai_attempts", [])
    if not rows:
        return
    with st.expander("Generation details", icon=":material/monitoring:"):
        first, _ = ai.routes(rows)
        label("Next text request · " + ("Free pool" if first == ai.MODEL else "Nemotron Nano"))
        st.caption("Latest attempts in this session, newest first. Availability can change.")
        for row in reversed(rows):
            name = "Free pool" if row["route"] == ai.MODEL else "Nemotron Nano"
            if row["image"]:
                name += " · image"
            st.write(f"{name} · {row['seconds']:.1f}s · {row['status']}")
        if st.button("Reset routing history"):
            s.pop("ai_attempts", None)
            st.rerun()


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
        progress = st.empty()
        draft = st.empty()

        def preview(text):
            # Plain text prevents partial Markdown from fetching images during generation.
            body = re.split(r"(?im)^#{2,4}\s*(?:quiz|summary|important points|key points)", text)[0]
            body = re.sub(r"^#+\s*Explanation\s*", "", body.strip(), flags=re.I).replace("**", "")
            if body:
                progress.caption("Live preview · Your lesson will open when it’s complete.")
                draft.text(body[:750] + ("…" if len(body) > 750 else ""))

        def retry():
            draft.empty()
            progress.caption("Trying a shorter lesson on a free route. This is the final attempt.")

        try:
            with st.spinner(
                f"Creating your lesson · {ai.LESSON_TIMEOUT} seconds maximum for both attempts",
                show_time=True,
            ):
                material = ai.generate(
                    title,
                    level,
                    mode,
                    passages,
                    image,
                    on_retry=retry,
                    preview=preview,
                    history=s.setdefault("ai_attempts", []),
                )
        finally:
            progress.empty()
            draft.empty()
    item = L.add_lesson(s.book, title, s.subject, mode, level, material, source)
    if passages and not local:
        item["passages"] = passages
    save()
    s.notice = "Lesson added to your library"
    navigate("Lesson", item["id"])


def _composer():
    with st.container(key="topicComposer"):
        with st.container(
            horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"
        ):
            st.html(f'<div class="sv-label">New lesson · {escape(s.subject)}</div>', width="content")
            voice_input()
        topic = st.text_input(
            "Topic or question",
            key="topic",
            max_chars=160,
            placeholder="How does a neural network learn?",
            label_visibility="collapsed",
        )
        if not s.demo:
            topics = (
                ("Binary search", "Photosynthesis", "Supply and demand"),
                ("Neural networks", "Nuclear fusion", "Game theory"),
                ("Black holes", "Working memory", "Compound interest"),
                ("Graph traversal", "Climate systems", "The Renaissance"),
            )
            batch = s.get("suggestions", 0)
            with st.container(horizontal=True, key="suggestionsRow"):
                if st.button("Shuffle", icon=":material/shuffle:", type="tertiary"):
                    s.suggestions = (batch + 1) % len(topics)
                    st.rerun()
                for suggestion in topics[batch]:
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
        instant = examples.instant_title(topic) if not upload else None
        if instant:
            with st.container(key="instantLesson", border=True):
                label("Available now · No AI needed")
                st.subheader(instant, anchor=False)
                if instant == "Total internal reflection":
                    st.write(examples.reflection()["explanation"].split("\n\n")[0])
                elif instant == "Black holes":
                    st.write(examples.black_holes()["explanation"].split("\n\n")[0])
                else:
                    st.write(examples.LESSONS[instant][1])
                guide.instant_button(instant)
        if not s.demo:
            a, b = st.columns(2)
            mode = a.segmented_control(
                "Study mode",
                prompts.STUDY_MODES,
                default=prompts.DEFAULT_STUDY_MODE,
                required=True,
                format_func=lambda name: name.removesuffix(" Mode"),
                width="stretch",
                key="lesson_mode",
            )
            s.setdefault("difficulty", prompts.DEFAULT_DIFFICULTY)
            if s.get("level_hint"):
                s.difficulty = s.pop("level_hint")
            level = b.select_slider("Level", prompts.DIFFICULTY_LEVELS, key="difficulty")
            st.caption(
                "AI sends your topic and any selected excerpts or image to OpenRouter. Slow or incomplete responses can trigger one free retry. Local practice uses no AI."
            )
            saved = None if upload else _saved_lesson(s.book, topic, s.subject, mode, level)
            if saved:
                st.caption(
                    f"Saved on {saved['created']} · Reopen with notes and progress, or create a separate copy with AI."
                )
            with st.container(horizontal=True):
                if saved and st.button(
                    "Reopen saved lesson",
                    icon=":material/history:",
                    type="primary",
                    shortcut="Ctrl+Enter",
                ):
                    navigate("Lesson", saved["id"])
                generate = st.button(
                    "Generate fresh copy" if saved else "Create lesson",
                    icon=":material/auto_awesome:",
                    type="secondary" if saved else "primary",
                    shortcut=None if saved else "Ctrl+Enter",
                )
                local = st.button(
                    "Local practice", icon=":material/description:", disabled=upload is None
                )
                if st.button("Suggest level", type="tertiary", disabled=not topic.strip()):
                    try:
                        s.level_hint = ai.suggest(topic)
                        st.rerun()
                    except ai.ModelError as error:
                        st.warning(str(error))
            if generate or local:
                try:
                    _make(topic.strip(), mode, level, upload, local)
                except ai.ModelError as error:
                    st.warning(str(error))
                    if instant:
                        st.caption("The prepared lesson above is ready now. It needs no AI request.")
                    elif upload and not upload.name.lower().endswith((".jpg", ".jpeg", ".png")):
                        st.caption(
                            "Use Local practice above to build questions from the uploaded text without AI."
                        )
                    else:
                        st.caption(
                            "Try Create lesson again later, or open Getting started for a prepared example."
                        )
            _diagnostics()
        else:
            if st.button("Create local practice", type="primary", disabled=upload is None):
                _make(topic.strip(), "", "", upload, True)


def desk():
    due = L.queue(s.book, L.today())
    lessons = s.book["lessons"]
    count, target = reading.goal(s.book, L.today())
    name = s.name.split()[0][:32] if s.name.split() else "learner"
    if s.demo:
        hero(
            "Demo · Changes stay in this tab",
            "What will you learn today?",
            "Open a lesson to try a quiz, or build your own flashcards in Library.",
        )
    else:
        question = "What are you curious about?" if not lessons else f"Welcome back, {name}!"
        message = "Build a lesson from a question, a document or a photo."
        if lessons:
            message = (
                "Daily goal reached. Take a break or explore something new."
                if count >= target
                else f"{target - count} more quiz answers or card reviews to reach your daily goal."
            )
        hero(L.today().strftime("%A, %d %B"), question, message)
    guide.desk()
    metrics(
        [
            (f"{count}/{target}", "Daily practice"),
            (len(due), "Cards due"),
            (s.book["streak"], "Day streak"),
        ]
    )
    if not s.demo:
        _composer()
    rewards.strip()
    coach.desk()
    if st.button("Study multiple documents", icon=":material/folder_open:", width="stretch"):
        navigate("Sources")
    if lessons:
        a, b = st.columns([3, 2], vertical_alignment="center")
        a.subheader("Continue learning", anchor=False)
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
        if st.button("Build a deck", icon=":material/add_card:", type="primary"):
            navigate("Builder")
        if st.button("Study packs", icon=":material/inventory_2:"):
            navigate("Transfer")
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
