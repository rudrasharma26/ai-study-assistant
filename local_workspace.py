"""Explicit loopback-only entry point for the offline workspace."""

import sys
from pathlib import Path
from uuid import uuid4

import streamlit as st

from utils.sqlite_workspace import SQLiteWorkspaceStore
from utils.workspace import WorkspaceStore


def main() -> None:
    if sys.argv[1:] != ["--local-dev"] or st.get_option("server.address") != "127.0.0.1":
        st.error("Launch the workspace on 127.0.0.1 with the explicit --local-dev argument.")
        st.stop()

    owner_id = "studyverse-local-test-user"
    store: WorkspaceStore = SQLiteWorkspaceStore(
        Path(__file__).resolve().parent / "data" / "local-workspace.sqlite3"
    )
    st.title("StudyVerse workspace")
    st.caption("Local development session")

    with st.form("new_subject", clear_on_submit=True):
        name = st.text_input("Subject name")
        exam_date = st.date_input("Exam date (optional)", value=None)
        create = st.form_submit_button("Create subject")
    if create:
        try:
            store.create_subject(owner_id, name, exam_date)
        except ValueError as error:
            st.error(str(error))

    subjects = {subject.id: subject for subject in store.list_subjects(owner_id)}
    if not subjects:
        return
    subject_id = st.selectbox(
        "Subject", list(subjects),
        format_func=lambda key: f"{subjects[key].name} ({key[:8]})",
    )
    conversation = store.get_conversation(owner_id, subject_id)
    for message in store.get_history(owner_id, conversation.id):
        with st.chat_message(message.role):
            st.text(message.content)

    # Submitting rotates the widget key only after the database commits.
    # A rerun that retries the same widget event carries the same submission ID.
    draft_key = f"draft:{conversation.id}"
    if draft_key not in st.session_state:
        st.session_state[draft_key] = str(uuid4())
    submission_id = st.session_state[draft_key]
    content = st.chat_input("Add a message", key=f"message:{submission_id}")
    if content:
        try:
            store.append_message(owner_id, conversation.id, "user", content, submission_id)
        except ValueError as error:
            st.error(str(error))
        else:
            st.session_state[draft_key] = str(uuid4())
            st.rerun()


if __name__ == "__main__":
    main()