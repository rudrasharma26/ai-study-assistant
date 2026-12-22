"""Isolated Streamlit component for a tab-local focus timer."""

from pathlib import Path

import streamlit as st

timer = st.components.v2.component(
    "studyverse_focus",
    js=Path(__file__).with_name("timer.js").read_text(encoding="utf8"),
    html="""<div class="clock">
    <div class="dial"><output aria-label="Time remaining" aria-live="off">25:00</output></div>
    <div class="settings"><small role="status" aria-atomic="true">Focus timer</small>
    <select aria-label="Focus duration"><option value="5">5 min</option><option value="15">15 min</option>
    <option value="25" selected>25 min</option><option value="45">45 min</option></select></div>
    <button class="play">Start</button><button class="reset" title="Reset timer" aria-label="Reset timer">↺</button></div>""",
    css="""* {box-sizing:border-box}
    .clock{display:flex;align-items:center;gap:9px;flex-wrap:wrap;color:inherit;font-family:inherit;padding:2px}
    .dial{border-radius:50%;padding:4px;background:conic-gradient(#63d9c1 var(--sweep),#8984bb44 0)}
    output{display:grid;place-items:center;font-size:15px;letter-spacing:-.03em;font-weight:650;font-variant-numeric:tabular-nums;
      background:var(--st-background-color,#191b35);height:60px;width:60px;border-radius:50%}
    .settings{flex:1;min-width:88px}small{display:block;font-size:13px;font-weight:600}
    select,button{cursor:pointer;color:inherit;font:inherit;border:none;font-size:13px;padding:6px 0;background:transparent}
    select{width:85px;min-height:44px;font-size:16px}option{background:var(--st-background-color,#191b35)}
    button{background:#8675eb33;min-width:44px;border-radius:10px;font-weight:600;height:44px}
    .play{flex:1 1 56%}.reset{font-size:21px;line-height:16px}
    :focus-visible{outline:3px solid currentColor;outline-offset:2px}
    button:hover{background:#8675eb66}
    """,
)
