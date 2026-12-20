"""StudyVerse entry point. Sign-in and session initialization precede private UI."""

import streamlit as st

from backend.ai_handler import ModelError
from frontend import components, practice, session, styles

st.set_page_config(
    page_title="StudyVerse · Study workspace",
    page_icon=":material/auto_stories:",
    layout="wide",
    initial_sidebar_state="auto",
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
