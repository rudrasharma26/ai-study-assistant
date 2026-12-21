"""Build, preview and flip flashcards without sending content to a model."""

from html import escape
from random import sample

import streamlit as st

from backend import decks, exams
from backend import learning as L
from frontend.session import commit_import, navigate, s, start_paper
from frontend.styles import label

EXAMPLE = """Orbit | Path an object follows around another body
Eclipse | Event when one body blocks light from another
Nebula | Cloud of gas and dust in space
Light-year | Distance light travels in a year
Exoplanet | Planet orbiting a star outside our solar system"""


def _face(prompt, pos, size, *, back=False, options=None):
    side = "Answer" if back else "Prompt"
    choices = "".join(f"<li><b>{escape(k)}</b>{escape(v)}</li>" for k, v in (options or {}).items())
    st.html(f"""<article class="sv-flip {"back" if back else "front"}">
        <header><span>{side}</span><span>{pos + 1:02} / {size:02}</span></header>
        <strong>{escape(prompt)}</strong>
        {f"<ul>{choices}</ul>" if choices else ""}
        <div aria-hidden="true" class="sv-track"><i style="width:{(pos + 1) / size * 100}%"></i></div>
        </article>""")


def _draft_changed():
    s.deck_draft = {
        key: s[key] for key in ("deck_name", "deck_pairs", "deck_swap", "deck_format", "deck_subject")
    }


def _sample():
    s.deck_name = "Space vocabulary"
    s.deck_pairs = EXAMPLE
    s.deck_format = "Multiple choice"
    s.deck_swap = False
    _draft_changed()


def builder():
    if st.button("Back to library", type="tertiary", icon=":material/arrow_back:"):
        navigate("Library")
    st.html("""<section class="sv-transfer sv-workshop">
        <div class="sv-label">✦ &nbsp; Library</div><h1>Build a deck</h1>
        <p>Paste two columns and turn them into flashcards and a quiz. No AI needed.</p>
        <div class="sv-deck" aria-hidden="true"><i></i><i></i><i>+</i></div></section>""")
    draft = s.get("deck_draft", {})
    for key, value in draft.items():
        s.setdefault(key, value)
    if s.get("deck_subject") not in s.book["subjects"]:
        s.deck_subject = s.subject
    a, b = st.columns([1.15, 1], gap="medium")
    with a, st.container(key="deckEditor"):
        st.text_input(
            "Deck name",
            key="deck_name",
            max_chars=160,
            placeholder="e.g. Cell biology",
            on_change=_draft_changed,
        )
        st.selectbox("Subject", list(s.book["subjects"]), key="deck_subject", on_change=_draft_changed)
        text = st.text_area(
            "Card pairs",
            key="deck_pairs",
            height=188,
            max_chars=decks.MAX_TEXT,
            placeholder="Mitochondria | Produce most of the cell's ATP\nRibosomes | Assemble proteins",
            on_change=_draft_changed,
        )
        st.caption(
            "One pair per line. Separate sides with a tab or | and leave out column headings. Up to 30 cards, 700 characters per side."
        )
        if not text.strip() and not s.deck_name.strip():
            st.button("Try a sample deck", icon=":material/auto_awesome:", on_click=_sample)
        st.toggle("Swap front and back", key="deck_swap", on_change=_draft_changed)
        kind = st.segmented_control(
            "Quiz style",
            ["Written", "Multiple choice"],
            key="deck_format",
            default=None if "deck_format" in s else "Written",
            required=True,
            width="stretch",
            on_change=_draft_changed,
        )
        st.caption("Your draft stays in this session until you save it. Each deck uses one lesson slot.")
    with b:
        label("Live preview")
        if not text.strip():
            _face("Your first prompt will appear here.", 0, 1)
            st.caption("Paste your cards or load the sample, then click outside the editor to preview.")
            return
        try:
            pairs = decks.parse(text, reverse=s.deck_swap)
            material = decks.material(pairs, choices=kind == "Multiple choice")
        except ValueError as error:
            st.warning(str(error))
            return
        pos = st.select_slider("Preview card", range(1, len(pairs) + 1)) - 1 if len(pairs) > 1 else 0
        q = material["quiz"][pos]
        _face(q["question"], pos, len(pairs), options=q.get("options"))
        st.caption("Answer")
        st.text(L.answer_text(q))
        if kind == "Multiple choice":
            st.caption(
                "Other answers in this deck become choices. Check that only one fits each prompt."
            )
        if st.button(
            f"Save deck · {len(pairs)}", icon=":material/library_add:", type="primary", width="stretch"
        ):
            try:
                candidate = decks.prepare(s.book, s.deck_name, s.deck_subject, material)
            except ValueError as error:
                st.error(str(error))
                return
            commit_import(candidate, open_deck=True)


def _round(item, shuffle=False):
    size = len(item["material"]["quiz"])
    order = sample(range(size), size) if shuffle else list(range(size))
    return {"order": order, "step": 0, "marked": [], "back": False}


def _next(state, index, mark):
    # Ignore a delayed second click after the round has advanced.
    if (
        not state["back"]
        or state["step"] >= len(state["order"])
        or state["order"][state["step"]] != index
    ):
        return
    if mark:
        state["marked"].append(index)
    state.update(step=state["step"] + 1, back=False)


def _practice(item, state):
    marked = state["marked"]
    label("Round complete")
    st.subheader(f"{len(state['order'])} cards seen · {len(marked)} marked", anchor=False)
    if not marked:
        st.write("Ready to check your recall? Open the quiz for a graded round.")
        if st.button("Take quiz", type="primary", icon=":material/quiz:"):
            s.next_tab = "Quiz"
            navigate("Lesson", item["id"])
        return
    if s.book.get("paper"):
        st.info("Your unfinished test is safe. Finish or discard it before starting marked practice.")
        if st.button("Resume test", icon=":material/play_arrow:"):
            navigate("Practice")
    else:
        start = 0
        if len(marked) > exams.LIMIT:
            start = st.selectbox(
                "Practice batch",
                range(0, len(marked), exams.LIMIT),
                format_func=lambda i: f"Marked cards {i + 1}–{min(len(marked), i + exams.LIMIT)}",
            )
        batch = marked[start : start + exams.LIMIT]
        if st.button(f"Practice marked · {len(batch)}", type="primary", icon=":material/quiz:"):
            start_paper([(item["id"], i) for i in batch], "Marked cards")
    if st.button("Flip marked again", icon=":material/replay:"):
        state.update(order=marked.copy(), step=0, marked=[], back=False)
        st.rerun()


def player():
    item = next((x for x in s.book["lessons"] if x["id"] == s.get("current")), None)
    if not item or not item["material"]["quiz"]:
        navigate("Library")
    questions = item["material"]["quiz"]
    key = "flip_" + item["id"]
    state = s.get(key)
    if not state or state["size"] != len(questions):
        state = s[key] = {**_round(item), "size": len(questions)}
    with st.container(horizontal=True):
        if st.button("Library", type="tertiary", icon=":material/arrow_back:"):
            navigate("Library")
        if st.button("Open lesson", icon=":material/auto_stories:"):
            s.next_tab = "Lesson"
            navigate("Lesson", item["id"])
    with st.container(key="deckPlayer"):
        label(f"{item['subject']} · Flashcards")
        st.html(f'<h2 class="sv-card-title">{escape(item["title"])}</h2>')
        pos, order = state["step"], state["order"]
        if pos == len(order):
            _practice(item, state)
        else:
            index = order[pos]
            q = questions[index]
            if state["back"]:
                _face(L.answer_text(q), pos, len(order), back=True)
                st.caption("Prompt")
                st.text(q["question"])
                with st.container(horizontal=True, key="cardActions"):
                    for mark, name, icon in [
                        (True, "Mark for practice", "bookmark_add"),
                        (False, "Got it", "done"),
                    ]:
                        st.button(
                            name,
                            key=f"flip_{index}_{mark}",
                            icon=f":material/{icon}:",
                            type="secondary" if mark else "primary",
                            on_click=_next,
                            args=(state, index, mark),
                        )
            else:
                _face(q["question"], pos, len(order), options=q.get("options"))
                if st.button(
                    "Flip card",
                    type="primary",
                    icon=":material/flip:",
                    width="stretch",
                    shortcut="Space",
                ):
                    state["back"] = True
                    st.rerun()
            st.caption(
                f"{len(state['marked'])} marked · Finish the round to practice your marked cards."
            )
        st.divider()
        with st.container(horizontal=True):
            if st.button("Restart deck", icon=":material/restart_alt:"):
                state.update(_round(item))
                st.rerun()
            if st.button("Shuffle deck", icon=":material/shuffle:"):
                state.update(_round(item, shuffle=True))
                st.rerun()
        st.caption(
            "Flipping is ungraded. Marks last in this session and reset on restart or shuffle. Only graded practice changes your scores."
        )
