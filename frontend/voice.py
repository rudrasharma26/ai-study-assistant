"""Opt-in browser dictation. Only the confirmed transcript goes to Streamlit."""

from pathlib import Path

import streamlit as st

_microphone = st.components.v2.component(
    "studyverse_voice",
    js=Path(__file__).with_name("voice.js").read_text(encoding="utf8"),
    html="""<div class="speech">
    <div class="controls"><select aria-label="Dictation language">
    <option value="en-IN">English (India)</option><option value="en-US">English (US)</option>
    <option value="en-GB">English (UK)</option><option value="hi-IN">हिन्दी</option>
    <option value="es-ES">Español</option><option value="fr-FR">Français</option>
    <option value="de-DE">Deutsch</option><option value="pt-BR">Português</option>
    </select><button class="record" type="button">Start speaking</button></div>
    <p role="status">Select a language and say one short topic.</p>
    <textarea aria-label="Dictated topic" rows="2" maxlength="160" hidden></textarea>
    <button class="apply" type="button" hidden>Use this topic</button></div>""",
    css="""*{box-sizing:border-box}
    .controls{display:flex;gap:8px;flex-wrap:wrap}
    select,textarea,button{color:inherit;font:inherit;font-size:16px;min-height:44px;border-radius:12px;
    padding:10px;background:transparent;border:1px solid #9788ee66;max-width:100%}
    textarea{width:100%;margin-bottom:8px;resize:vertical}
    select,button{cursor:pointer;flex:1}option{color:#20203b;background:white}
    p{font:inherit;font-size:14px;line-height:1.5;margin:12px 0}
    button{background:#6951d5;color:white;font-weight:600}
    :focus-visible{outline:3px solid #9788ee;outline-offset:2px}
    button:disabled{cursor:default;opacity:.65}
    .live{background:#ac3864}.apply{width:100%}""",
)


def voice_input():
    with st.popover("Speak a topic", icon=":material/mic:"):
        st.caption(
            "Your browser may send speech to its recognition service. StudyVerse receives only "
            "the text you confirm. Avoid sensitive details."
        )
        result = _microphone(key="voice_topic", on_transcript_change=lambda: None)
        if isinstance(result.transcript, str) and result.transcript.strip():
            st.session_state.topic = " ".join(result.transcript.split())[:160]
        st.caption(
            "You can also dictate directly in the topic field using your keyboard mic or Windows + H."
        )
