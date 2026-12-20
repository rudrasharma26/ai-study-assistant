"""Brand and layout. HTML is confined to templates with escaped values."""

from base64 import b64encode
from html import escape
from pathlib import Path

import streamlit as st

ART = b64encode(Path(__file__).with_name("orbit.svg").read_bytes()).decode()
MARK = """<svg width="34" height="34" viewBox="0 0 36 36" fill="none" aria-hidden="true">
<path d="M2 10l14 6v16L2 25z" fill="#8874ee"/><path d="M34 10l-14 6v16l14-7z" fill="#b3a3ff"/>
<path d="M18 1q1 8 9 9-8 1-9 9-1-8-9-9 8-1 9-9" fill="#70dfc5"/></svg>"""


LOGO = b64encode(MARK.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ').encode()).decode()


def brand():
    st.html(
        f'<div class="sv-brand"><img width="34" height="34" src="data:image/svg+xml;base64,{LOGO}" alt="">StudyVerse</div>'
    )


def hero(kicker, title, subtitle, large=False):
    st.html(f"""<section class="sv-hero {"large" if large else ""}">
      <div><div class="sv-label">{escape(kicker)}</div>
      <h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div>
      <img src="data:image/svg+xml;base64,{ART}" alt="">
    </section>""")


def label(text):
    st.html(f'<div class="sv-label">{escape(text)}</div>')


def metrics(items):
    cells = "".join(
        f"<div><strong>{escape(str(n))}</strong><span>{escape(t)}</span></div>" for n, t in items
    )
    st.html(f'<div class="sv-stats">{cells}</div>')


def inject():
    st.html("""<style>
    .stMainBlockContainer {max-width:1120px;padding:3.8rem clamp(1.05rem,4vw,4rem) 4rem;}
    [data-testid="stSidebar"] {border-right:1px solid #8985b32e;}
    [data-testid="stSidebarUserContent"] {padding-top:1rem;}
    [data-testid="stSidebar"] button {text-align:left;justify-content:flex-start;padding: .55rem .85rem;}
    [data-testid="stSidebar"] hr {margin:.3rem 0}
    [data-testid="stSidebar"] button[kind="primary"] {background:#9282f327;color:inherit;border:1px solid #9081f34a}
    .sv-brand {display:flex;gap:.55rem;align-items:center;font-size:1.42rem;font-weight:740;letter-spacing:-.05em;padding:0 0 .6rem;}
    .sv-label {font-size:.72rem;line-height:1.4;font-weight:720;letter-spacing:.14em;text-transform:uppercase;color:#a899fc;margin:.55rem 0 .15rem}
    .sv-hero {display:flex;isolation:isolate;position:relative;align-items:center;overflow:hidden;
        border-radius:22px;padding:1.6rem 2rem;min-height:165px;
        border:1px solid #8879dd5e;background:linear-gradient(113deg,#1c1c39,#27254a 75%,#2b2856);}
    .sv-hero>div {width:74%}
    .sv-hero .sv-label {color:#8fe6d3;margin:0 0 .6rem}
    .sv-hero h1 {color:#fbfaff;font-size:clamp(1.85rem,3.2vw,2.65rem);line-height:1.09;letter-spacing:-.047em;margin:0;padding:0;text-wrap:balance}
    .sv-hero p {color:#d0d1e6;max-width:34rem;margin:.65rem 0 0;font-size:1rem;line-height:1.55;text-wrap:pretty}
    .sv-hero img {position:absolute;right:1%;width:27%;max-height:100%;z-index:-1}
    .sv-hero.large {min-height:350px;padding:3.25rem 3rem}
    .sv-hero.large>div {width:57%}
    .sv-hero.large h1 {font-size:clamp(2.6rem,4.3vw,3.65rem)}
    .sv-hero.large p {font-size:1.07rem;margin-top:1.1rem}
    .sv-hero.large img {width:44%;right:0}
    .sv-stats {display:flex;border:1px solid #918dbd40;border-radius:16px;align-items:stretch;padding:1.1rem 0}
    .sv-stats div {flex:1;display:flex;flex-direction:column;text-align:center;padding:0 .3rem;gap:.1rem}
    .sv-stats div+div {border-left:1px solid #918dbd40}
    .sv-stats strong {font-size:1.62rem;line-height:1.25;letter-spacing:-.045em}
    .sv-stats span {font-size:.82rem;opacity:.78}
    .stMain h2,.stMain h3 {letter-spacing:-.035em;padding:.35rem 0 .15rem}
    .stMain h2 {font-size:1.62rem}
    .stMain h3 {font-size:1.18rem}
    .stMain button[kind="primary"],.stMain button[kind="primaryFormSubmit"] {background:#6b54db;color:white;border-color:#937efb}
    .stMain button[kind="primary"]:hover,.stMain button[kind="primaryFormSubmit"]:hover {background:#5942cb}
    .stMain [data-testid="stVerticalBlockBorderWrapper"],.stMain [data-testid="stForm"] {border-color:#918dbd40}
    .st-key-recall {background:linear-gradient(125deg,#9170fa18,#69d5be0e);padding:clamp(1rem,3vw,2.3rem);border-radius:18px}
    .st-key-recall h2 {line-height:1.42;text-wrap:pretty}
    .st-key-landing .stButton button {min-height:3.2rem;font-weight:bold}
    .sv-week {display:flex;gap:9px;height:132px;align-items:flex-end;margin-bottom:.9rem}
    .sv-week div {flex:1;text-align:center;font-size:.78rem}
    .sv-week i {display:block;border-radius:6px;background:#9986ee;margin:.35rem auto;max-width:52px}
    @media(max-width:700px){
        .stMainBlockContainer {padding-top:3.4rem}
        .sv-hero,.sv-hero.large {padding:1.4rem 1.25rem}
        .sv-hero>div,.sv-hero.large>div {width:100%}
        .sv-hero img {display:none}
        .sv-hero.large img {display:block;position:relative;width:60%;max-height:145px;align-self:center}
        .sv-hero.large {flex-direction:column-reverse;gap:.3rem}
        .sv-hero.large h1 {font-size:2.2rem}
        .sv-stats strong {font-size:1.25rem}
        .sv-stats span {font-size:.72rem}
    }
    </style>""")
