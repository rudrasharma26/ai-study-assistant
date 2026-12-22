"""A replayable first lesson and a map of the workspace."""

import streamlit as st

from backend import examples, learning
from frontend.session import changed, navigate, s, save
from frontend.styles import hero, label

SOURCE = "StudyVerse starter · Black holes"


def instant_button(title):
    if title == "Black holes":
        sample_button("fallback_example")
        return
    material = (
        examples.reflection() if title == "Total internal reflection" else examples.material(title)
    )
    existing = next(
        (
            x
            for x in s.book["lessons"]
            if x["title"] == title and x["material"]["explanation"] == material["explanation"]
        ),
        None,
    )
    if not existing and len(s.book["lessons"]) >= learning.MAX_LESSONS:
        st.caption("Library full. Make space before adding a lesson.")
        return
    if st.button(
        "Open instant lesson" if existing else "Save and open instant lesson",
        icon=":material/bolt:",
        key="instant_" + title,
    ):
        if not existing:
            existing = learning.add_lesson(
                s.book, title, s.subject, "Learn Mode", "Intermediate", material, "Starter lesson"
            )
            save()
        navigate("Lesson", existing["id"])


def sample_button(key):
    item = next((x for x in s.book["lessons"] if x.get("source") == SOURCE), None)
    if not item and len(s.book["lessons"]) >= learning.MAX_LESSONS:
        st.caption("Your library is full. Open a saved lesson to try its Quiz tab.")
        return
    title = "Reopen Black holes" if item else "Add Black holes to Library"
    if st.button(title, key=key, icon=":material/auto_stories:", type="primary"):
        if item is None:
            item = learning.add_lesson(
                s.book,
                "Black holes",
                s.subject,
                "Learn Mode",
                "Beginner",
                examples.black_holes(),
                SOURCE,
            )
            save()
        s.tour_lesson = item["id"]
        s.next_tab = "Lesson"
        navigate("Lesson", item["id"])


def desk():
    if s.book.get("guide_hidden"):
        if st.button(
            "Getting started", key="guide_replay", icon=":material/help_outline:", type="tertiary"
        ):
            navigate("Getting started")
        return
    with st.container(key="welcomeGuide", border=True):
        label("Start here · 2 minutes")
        st.subheader("Try your first lesson", anchor=False)
        st.write(
            "Read a short example, check one answer and see when to review it. The walkthrough uses a prepared lesson and no AI credits."
        )
        with st.container(horizontal=True):
            if st.button("Start walkthrough", icon=":material/play_circle:", type="primary"):
                navigate("Getting started")
            if st.button("Hide tips", icon=":material/close:"):
                s.book["guide_hidden"] = True
                changed("Reopen Getting started from the sidebar or Desk.")


def page():
    hero(
        "Getting started",
        "Your first study session",
        "Follow the example below or pick a destination to explore.",
        quiz=True,
    )
    with st.container(key="welcomeGuide", border=True):
        label("01 · Learn")
        st.write(
            "Open the prepared **Black holes** lesson. Read the definition, then use **Next section** to see an example."
        )
        label("02 · Recall")
        st.write(
            "Choose **Quiz**, pick an answer and press **Check answer**. A miss is a good reason to revisit the idea."
        )
        label("03 · Review")
        st.write(
            "Open **Review**, try the question from memory, then **Reveal answer**. Choose **Again** for another try today or **Good** to space it out."
        )
        sample_button("guide_sample")
        st.caption("The example takes one library slot. Reopening it keeps your notes and scores.")
    st.subheader("Where do I go?", anchor=False)
    if s.demo:
        st.info(
            "In the demo, open a starter lesson or use Desk → Try your own text or PDF → Create local practice. Sign in to generate a lesson from a topic and keep your work across sessions."
        )
    else:
        st.info(
            "On Desk, scroll to New lesson. Type a topic, pick Learn, Revision or Exam and select Create lesson. To skip AI, attach a text PDF, TXT or Markdown file and select Local practice."
        )
    st.caption(
        "On phones, Home opens Desk, Books opens Library, Revise opens Review and Tests opens Practice. Expand the sidebar for the other tools."
    )
    for title, detail in [
        ("Desk", "Create a lesson, resume studying or play Daily Orbit."),
        ("Library", "Find saved lessons, edit personal notes, build a deck or import a study pack."),
        ("Sources", "Search your documents and check page references."),
        ("Practice", "Combine lessons into a test, set a timer or play Orbit Match."),
        ("Review", "Practice cards that are due today."),
        ("Mistakes", "Write corrections and retry missed questions."),
        ("Planner", "Plan your week around exam dates set in Manage subjects."),
        ("Progress", "See weak topics and compare confidence with accuracy."),
        ("Rewards", "Check XP, weekly missions and earned badges."),
        ("Compare", "Explore two topics side by side."),
    ]:
        with st.container(horizontal=True, vertical_alignment="center"):
            if st.button("Go to " + title, key="guide_" + title, disabled=s.demo and title == "Compare"):
                navigate(title)
            st.caption(detail + (" Sign in to use AI." if s.demo and title == "Compare" else ""))
    st.caption(
        "In the sidebar, Appearance controls text size and contrast. Account or Demo options contains your daily goal and workspace download."
    )


def hint(item, tab):
    if s.get("tour_lesson") != item["id"]:
        return
    if item["results"]:
        tip = "3 of 3 · You checked an answer. Open Review for due cards. A correct answer can move a card to a later day."
    elif tab == "Quiz":
        tip = "2 of 3 · Choose an option and press Check answer. You’ll see feedback immediately."
    else:
        tip = "1 of 3 · Read the definition. Use Next section to continue, or select Quiz above to try the first question."
    with st.container(key="tourHint", border=True):
        st.write(tip)
        with st.container(horizontal=True):
            if item["results"]:
                if st.button("Continue to Review", type="primary"):
                    s.pop("tour_lesson", None)
                    s.book["guide_hidden"] = True
                    save()
                    navigate("Review")
            elif tab != "Quiz" and st.button("Try the quiz", type="primary"):
                s.next_tab = "Quiz"
                st.rerun()
            if st.button("End walkthrough", type="tertiary"):
                s.pop("tour_lesson", None)
                s.book["guide_hidden"] = True
                changed("Walkthrough closed. Reopen it from Getting started.")
