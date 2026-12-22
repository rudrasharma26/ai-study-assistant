"""Session lifecycle and explicit writes. Demo sessions have no database or AI access."""

import json
import logging
import os
from datetime import date, timedelta

import streamlit as st
from supabase import create_client

from backend import exams, recovery, rewards
from backend import learning as L
from backend.transfer import MAX_FILE
from frontend import styles
from frontend.focus import timer
from frontend.styles import atmosphere, brand, goal, hero, label, status
from utils.storage import Conflict, WorkspaceStore

log = logging.getLogger(__name__)
s = st.session_state


def save():
    if s.demo:
        return
    s.pop("cloud_preview", None)
    s.pop("confirm_replace", None)
    s.pending = True
    if not s.store or s.get("conflict"):
        return
    try:
        s.store.save(s.book)
        s.pending = False
    except Conflict:
        s.conflict = True
    except Exception as error:
        log.warning("Workspace save failed (%s)", type(error).__name__)


def commit_import(candidate, *, open_deck=False):
    """Keep the live workspace intact until storage acknowledges the whole import."""
    if s.demo:
        if len(_workspace_download(candidate)) > MAX_FILE:
            st.error("The demo backup would exceed 8 MB. Choose fewer lessons or cards.")
            return
    else:
        if s.pending or s.conflict or not s.store:
            st.warning("Your current workspace has not synced. Resolve this before adding lessons.")
            return
        try:
            s.store.save(candidate)
        except Conflict:
            s.pending = True
            s.conflict = True
            st.rerun()
        except ValueError:
            st.error("The workspace could not be saved. Try a smaller selection.")
            return
        except Exception as error:
            log.warning("Import save failed (%s)", type(error).__name__)
            st.error("Could not confirm the save. Refresh and check your library before retrying.")
            return
    count = len(candidate["lessons"]) - len(s.book["lessons"])
    for item in candidate["lessons"][:count]:
        # A restored lesson may have been deleted in this browser session.
        for prefix in ("round_", "quiz_idx_", "flip_"):
            s.pop(prefix + item["id"], None)
    s.book = candidate
    if open_deck:
        s.pop("deck_draft", None)
        s.notice = "Deck saved to your library"
        navigate("Cards", candidate["lessons"][0]["id"])
    s.notice = f"Added {count} lesson{'s' if count != 1 else ''} to your library"
    navigate("Library")


def changed(message=""):
    save()
    if message:
        s.notice = message
    st.rerun()


def navigate(page, lesson_id=None):
    if page != "Sources":
        s.pop("source_docs", None)
        s.pop("source_terms", None)
    if page != "Print":
        s.pop("print_set", None)
    s.page = page
    if lesson_id:
        s.current = lesson_id
        s.pop("lesson_tab", None)
    st.rerun()


def start_paper(refs, title, *, minutes=None):
    exams.start(s.book, refs, title, minutes=minutes)
    s.show_result = False
    save()
    navigate("Practice")


def open_mistake(ref):
    s.notebook_jump = ref
    navigate("Mistakes")


def reset():
    for key in list(s):
        del s[key]


def _connect(email):
    config = st.secrets
    secret = config.get("WORKSPACE_SECRET") or config["auth"]["cookie_secret"]
    client = create_client(
        config.get("SUPABASE_URL") or os.environ["SUPABASE_URL"],
        config.get("SUPABASE_KEY") or os.environ["SUPABASE_KEY"],
    )
    return WorkspaceStore(client, email, secret)


def landing():
    with st.container(key="landing"):
        brand()
        hero(
            "Study at your pace",
            "Learn it today. Recall it tomorrow.",
            "Turn a topic or your own notes into a lesson, test yourself, and come back to a review list built from your answers.",
            True,
        )
        a, b = st.columns(2)
        if a.button("Continue with Google", icon=":material/login:", type="primary", width="stretch"):
            try:
                st.login("google")
            except Exception as error:
                log.warning("Google login unavailable (%s)", type(error).__name__)
                st.error("Google sign-in is unavailable. You can still explore the demo.")
        if b.button("Explore the demo", icon=":material/play_circle:", width="stretch"):
            s.demo = True
            st.rerun()
        st.caption(
            "Explore three interactive lessons for free. Sign in to keep your work across devices."
        )
        with st.expander("How your data is used"):
            st.write(
                "Google identifies your account. Supabase stores your study workspace. "
                "AI actions send the relevant question, excerpts, image or lesson context "
                "to OpenRouter and its selected provider. Avoid private or sensitive material. "
                "If you use dictation, your browser may send audio to its own speech service. "
                "Local practice uses the app server without sending content to an AI provider."
            )
            st.caption(
                "Free models vary in availability and accuracy. Check important answers against your course materials."
            )
    st.stop()


def initialize():
    logged = bool(getattr(st.user, "is_logged_in", False))
    email = st.user.get("email") if logged else None
    if logged and (not email or st.user.get("email_verified") is False):
        st.error("Use a Google account with a verified email.")
        if st.button("Sign out"):
            st.logout()
        st.stop()
    if s.get("owner") and s.owner != (email or "demo"):
        reset()
    if not logged and not s.get("demo"):
        styles.inject()
        landing()
    if "book" not in s:
        s.owner = email or "demo"
        s.demo = not logged
        s.page = "Desk"
        s.subject = "Inbox"
        s.store = None
        s.pending = False
        s.conflict = False
        s.name = (st.user.get("name") or email.split("@")[0]) if logged else "Guest"
        if s.demo:
            from backend import examples

            s.book = L.workspace()
            for title, (subject, *_) in reversed(examples.LESSONS.items()):
                L.set_subject(s.book, subject)
                L.add_lesson(
                    s.book,
                    title,
                    subject,
                    "Learn Mode",
                    "Beginner",
                    examples.material(title),
                    "Starter lesson",
                )
            s.book["subjects"]["Computer science"] = (L.today() + timedelta(days=5)).isoformat()
        else:
            try:
                store = _connect(email)
                s.book = store.load()
                s.store = store
            except Exception as error:
                log.warning("Workspace unavailable (%s)", type(error).__name__)
                if not s.get("allow_temporary"):
                    styles.inject()
                    brand()
                    st.warning("Could not load your library. Your cloud data has been left untouched.")
                    if st.button("Try again", type="primary"):
                        st.rerun()
                    if st.button("Use a temporary workspace"):
                        s.allow_temporary = True
                        st.rerun()
                    if st.button("Log out"):
                        st.logout()
                    st.stop()
                s.book = L.workspace()
                s.pending = True
        styles.restore_appearance(s.book)
    if s.pop("restore_preferences", False):
        styles.restore_appearance(s.book)
    if s.book["last"] != L.today().isoformat():
        L.visit(s.book, L.today())
        save()


def _cloud_copy():
    try:
        store = _connect(s.owner)
        cloud = store.load()
        if store.revision is None:
            st.warning(
                "The saved account record could not be found. Keep this tab open and download your work."
            )
            return None
        return store, cloud, recovery.compare(s.book, cloud, store.revision)
    except Exception as error:
        log.warning("Recovery read failed (%s)", type(error).__name__)
        st.warning("Could not check the cloud copy. This tab is unchanged. Try again later.")
        return None


def _recovery_panel():
    if st.button("Compare cloud copy", icon=":material/compare_arrows:"):
        s.pop("cloud_preview", None)
        s.pop("confirm_replace", None)
        if result := _cloud_copy():
            s.cloud_preview = result[2]
    preview = s.get("cloud_preview")
    if not preview:
        return
    with st.container(key="syncReview", border=True):
        st.subheader("Before you switch copies", anchor=False)
        st.caption("Comparison at last check. The cloud copy will be checked again before switching.")
        for title, names in [
            ("Only in this tab", preview.local_only),
            ("Only in the cloud", preview.cloud_only),
            ("Different in both", preview.changed),
        ]:
            st.write(f"**{title} · {len(names)}**")
            if names:
                st.text(" · ".join(names))
        if preview.workspace_changed:
            st.caption("Other workspace data differs, such as activity, settings or saved tests.")
        st.warning(
            "Switching replaces this tab, including unsynced edits and drafts. Save your work first. A backup can restore missing lessons only. Copy edits to existing lessons separately."
        )
        confirmed = st.checkbox("I have saved what I need from this tab", key="confirm_replace")
        if (
            st.button("Load cloud copy", disabled=not confirmed, icon=":material/cloud_download:")
            and confirmed
        ):
            result = _cloud_copy()
            if not result:
                return
            store, cloud, latest = result
            if latest != preview:
                s.pop("cloud_preview", None)
                st.warning("A copy changed. Compare again before switching.")
                return
            owner, name = s.owner, s.name
            reset()
            s.update(
                owner=owner,
                name=name,
                demo=False,
                book=cloud,
                store=store,
                pending=False,
                conflict=False,
                page="Library",
                subject="Inbox",
                notice="Cloud copy loaded. Use Study packs to restore missing lessons.",
            )
            s.restore_preferences = True
            st.rerun()


def sync_status():
    if s.pending:
        if s.conflict:
            st.warning(
                "Another tab saved changes. Sync paused to protect both copies. Download your work before switching."
            )
        elif not s.store:
            st.warning("Temporary workspace. Download your work before leaving.")
        else:
            st.warning("Changes have not synced. Keep this tab open and retry or export a copy.")
            if st.button("Retry sync"):
                changed()
        download()
        if not s.demo:
            _recovery_panel()
    progress = s.book.get("rewards", {})
    badges = rewards.earned(progress)
    unlocked = [name for name in badges if name not in s.get("shown_badges", badges)]
    s.shown_badges = badges
    if unlocked:
        st.toast("Badge unlocked · " + " · ".join(unlocked), icon=":material/military_tech:")
    xp = progress.get("xp", 0)
    previous = s.get("shown_xp", xp)
    s.shown_xp = xp
    if xp > previous:
        message = f"+{xp - previous} XP"
        if rewards.level(xp) > rewards.level(previous):
            message += f" · Level {rewards.level(xp)} unlocked!"
        st.toast(message, icon=":material/auto_awesome:")
    if s.pop("goal_reached", False):
        st.toast("Daily goal complete! You've earned a break.", icon=":material/emoji_events:")
    if notice := s.pop("notice", ""):
        st.toast(notice, icon=":material/check_circle:")


def _workspace_download(book):
    return json.dumps(book, indent=2, ensure_ascii=False).encode()


def download():
    st.download_button(
        "Download workspace",
        _workspace_download(s.book),
        "studyverse.json",
        "application/json",
        on_click="ignore",
        icon=":material/download:",
    )


def sidebar():
    with st.sidebar:
        brand()
        pages = {
            "Desk": "space_dashboard",
            "Getting started": "help_outline",
            "Library": "library_books",
            "Sources": "source",
            "Practice": "quiz",
            "Review": "style",
            "Mistakes": "auto_stories",
            "Planner": "calendar_month",
            "Progress": "monitoring",
            "Rewards": "emoji_events",
            "Compare": "compare_arrows",
        }
        with st.container(key="navigation"):
            for page, icon in pages.items():
                active = (
                    s.page == page
                    or (s.page in ("Print", "Orbit") and page == "Practice")
                    or (page == "Library" and s.page in ("Lesson", "Transfer", "Builder", "Cards"))
                )
                if st.button(
                    page,
                    key=f"go_{page}",
                    icon=f":material/{icon}:",
                    type="primary" if active else "tertiary",
                    width="stretch",
                ):
                    navigate(page)
        goal(s.book)
        with st.expander("Focus timer", icon=":material/timer:"):
            timer(key="focus_watch")
        if atmosphere():
            s.book["appearance"] = {
                key: s[key] for key in ("sky", "glow", "large_text", "contrast", "still", "compact")
            }
            changed("Appearance saved for this demo" if s.demo else "Appearance updated")
        status(s.book, s.demo, s.pending)
        st.divider()
        label("New lesson subject")
        names = list(s.book["subjects"])
        if s.subject not in names:
            s.subject = "Inbox"
        s.subject = st.selectbox(
            "Current subject",
            names,
            index=names.index(s.subject),
            label_visibility="collapsed",
            key="subject_choice",
        )
        exam = s.book["subjects"][s.subject]
        if exam:
            days = (date.fromisoformat(exam) - L.today()).days
            st.caption(
                f"Exam in {days} days" if days > 0 else "Exam today" if days == 0 else f"Exam · {exam}"
            )
        with st.expander("Manage subjects", icon=":material/edit_calendar:"):
            with st.form("subject_editor", clear_on_submit=True):
                name = st.text_input(
                    "New subject", key="new_subject", max_chars=48, placeholder="Blank to edit current"
                )
                deadline = st.date_input(
                    "Exam date",
                    value=date.fromisoformat(exam) if exam else None,
                    key=f"date_{s.subject}_{exam}",
                )
                if st.form_submit_button("Save subject", width="stretch"):
                    try:
                        s.subject = L.set_subject(s.book, name.strip() or s.subject, deadline)
                        s.pop("subject_choice", None)
                        changed("Subject updated")
                    except ValueError as error:
                        st.error(str(error))
            if s.subject != "Inbox" and not any(x["subject"] == s.subject for x in s.book["lessons"]):
                if st.button("Remove empty subject", type="tertiary"):
                    del s.book["subjects"][s.subject]
                    s.subject = "Inbox"
                    s.pop("subject_choice", None)
                    changed("Subject removed")
        with st.expander("Account" if not s.demo else "Demo options", icon=":material/person:"):
            st.text(s.name)
            target = st.select_slider(
                "Daily practice goal", [3, 5, 10, 15, 20, 30], value=s.book.get("target", 5)
            )
            if target != s.book.get("target", 5):
                s.book["target"] = target
                changed("Daily goal updated")
            if not s.pending:
                download()
            st.caption("The download contains your lessons and notes as readable JSON. Keep it private.")
            st.caption("Appearance · Use Settings → Theme in the Streamlit menu to switch themes.")
        if st.button("Exit demo" if s.demo else "Log out", icon=":material/logout:", type="tertiary"):
            demo = s.demo
            reset()
            if not demo:
                st.logout()
            st.rerun()


def quick_nav():
    """A compact route bar for narrow screens where the sidebar starts closed."""
    with st.container(horizontal=True, key="quickNav", gap="small"):
        for title, page in (
            ("Home", "Desk"),
            ("Books", "Library"),
            ("Revise", "Review"),
            ("Tests", "Practice"),
        ):
            if st.button(
                title,
                key="quick_" + page,
                width="stretch",
                type="primary" if s.page == page else "secondary",
            ):
                navigate(page)
