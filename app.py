"""StudyVerse entry point. Sign-in and session initialization precede private UI."""

import streamlit as st

from backend.ai_handler import ModelError
from frontend import (
    cards,
    components,
    guide,
    mistakes,
    orbit,
    packs,
    planning,
    practice,
    printing,
    research,
    rewards,
    session,
    studio,
    styles,
)

st.set_page_config(
    page_title="StudyVerse · Learn, practice and review",
    page_icon=":material/auto_stories:",
    layout="wide",
    initial_sidebar_state="auto",
    menu_items={
        "About": (
            "### StudyVerse 3.7.2\n\n"
            "Use **Appearance** to save your reading settings. Notes drafts stay in this session until saved. "
            "Voice input uses browser dictation. Only confirmed text enters the topic field.\n\n"
            "AI explanations and automatic grades can be inaccurate. Check your course materials."
        )
    },
)
session.initialize()
styles.inject()
session.sidebar()
session.sync_status()
session.quick_nav()

pages = {
    "Desk": components.desk,
    "Getting started": guide.page,
    "Sources": research.workspace,
    "Library": components.library,
    "Transfer": packs.transfer_page,
    "Builder": cards.builder,
    "Cards": cards.player,
    "Lesson": practice.lesson,
    "Review": practice.review,
    "Mistakes": mistakes.notebook_page,
    "Practice": studio.studio,
    "Orbit": orbit.page,
    "Print": printing.printable,
    "Planner": planning.planner_page,
    "Progress": practice.progress,
    "Rewards": rewards.page,
    "Compare": components.compare,
}
try:
    pages[st.session_state.page]()
except ModelError as error:
    st.warning(str(error))
