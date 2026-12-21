"""StudyVerse entry point. Sign-in and session initialization precede private UI."""

import streamlit as st

from backend.ai_handler import ModelError
from frontend import components, practice, session, styles

st.set_page_config(
    page_title="StudyVerse · Learn, practice and review",
    page_icon=":material/auto_stories:",
    layout="wide",
    initial_sidebar_state="auto",
    menu_items={
        "About": (
            "### StudyVerse 2.1\n\n"
            "Try a shuffled round in **Quiz settings** or personalize the sky under **Appearance**. "
            "Voice input uses browser dictation. Only confirmed text enters the topic field.\n\n"
            "AI explanations and automatic grades can be inaccurate. Check your course materials."
        )
    },
)
styles.inject()
session.initialize()
session.sidebar()
session.sync_status()

pages = {
    "Desk": components.desk,
    "Library": components.library,
    "Lesson": practice.lesson,
    "Review": practice.review,
    "Planner": practice.planner,
    "Progress": practice.progress,
    "Compare": components.compare,
}
try:
    pages[st.session_state.page]()
except ModelError as error:
    st.warning(str(error))
