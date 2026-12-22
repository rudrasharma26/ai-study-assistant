"""StudyVerse visuals. All dynamic strings in HTML templates are escaped."""

from base64 import b64encode
from html import escape
from pathlib import Path

import streamlit as st

from backend import learning, reading

ROOT = Path(__file__).parent


def asset(path):
    return "data:image/svg+xml;base64," + b64encode((ROOT / path).read_bytes()).decode()


SCENE = asset("horizon.svg")
VOYAGE = asset("voyage.svg")
SKIES = {
    "Aurora": ("#7342e8", "#14bdb6", "#ad9aff", "#6c50d5", 0),
    "Lagoon": ("#077dce", "#2de8c4", "#62dfeb", "#106f9e", -48),
    "Sunset": ("#b73990", "#ff8743", "#ffb8c8", "#ae3973", 55),
}
NOVA = asset("nova.svg")
CSS = (ROOT / "theme.css").read_text(encoding="utf8")
MARK = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36" fill="none">
<path d="M2 10l14 6v16L2 25z" fill="#8874ee"/><path d="M34 10l-14 6v16l14-7z" fill="#b3a3ff"/>
<path d="M18 1q1 8 9 9-8 1-9 9-1-8-9-9 8-1 9-9" fill="#70dfc5"/></svg>"""
LOGO = b64encode(MARK.encode()).decode()


def brand():
    st.html(
        f'<div class="sv-brand"><img width="37" src="data:image/svg+xml;base64,{LOGO}" alt="">StudyVerse</div>'
    )


def restore_appearance(book):
    """Load supported settings only, before the first workspace render."""
    values = book.get("appearance", {})
    if not isinstance(values, dict):
        return
    if values.get("sky") in tuple(SKIES):
        st.session_state.sky = values["sky"]
    glow = values.get("glow")
    if type(glow) is int and 0 <= glow <= 100 and glow % 4 == 0:
        st.session_state.glow = glow
    for key in ("large_text", "contrast", "still", "compact"):
        if isinstance(values.get(key), bool):
            st.session_state[key] = values[key]


def atmosphere():
    with st.expander("Appearance", icon=":material/palette:"):
        st.selectbox("Sky", list(SKIES), key="sky")
        if "glow" not in st.session_state:
            st.session_state.glow = 72
        st.slider("Sky glow", 0, 100, step=4, key="glow")
        st.toggle("Larger study text", key="large_text")
        st.toggle("Higher contrast", key="contrast")
        st.toggle("Reduce motion", key="still")
        st.toggle(
            "Simplify backgrounds",
            key="compact",
            help="Hide decorative scenes and turn off blur for a simpler reading view.",
        )
        st.caption(
            "Changes apply here immediately. Save them to reuse these settings in your workspace."
        )
        return st.button("Save appearance", icon=":material/save:", width="stretch")


def hero(kicker, title, subtitle, large=False, tags=(), quiz=False):
    palette = {
        "Review": -35,
        "Progress": 12,
        "Compare topics": 25,
        "Study planner": -55,
        "Library": -15,
    }.get(title, 0)
    palette += SKIES[st.session_state.get("sky", "Aurora")][-1]
    style = "large" if large else "flight" if quiz else ""
    pills = "".join(f"<span>{escape(t)}</span>" for t in tags)
    st.html(f"""<section class="sv-hero {style}">
      <img style="filter:hue-rotate({palette}deg)" src="{VOYAGE if quiz else SCENE}" alt="">
      <div class="sv-copy"><div class="sv-label">{escape(kicker)}</div>
      <h1>{escape(title)}</h1>
      {f"<p>{escape(subtitle)}</p>" if subtitle else ""}
      {f'<div class="sv-tags">{pills}</div>' if tags else ""}</div>
      <i class="sv-star">✦</i><i class="sv-star two">✧</i>
    </section>""")


def label(text):
    st.html(f'<div class="sv-label">{escape(text)}</div>')


def metrics(items):
    marks = ("✧", "◈", "↗", "◷")
    cells = "".join(
        f'<div><b aria-hidden="true">{marks[i]}</b><strong>{escape(str(n))}</strong><span>{escape(t)}</span></div>'
        for i, (n, t) in enumerate(items)
    )
    st.html(f'<div class="sv-stats">{cells}</div>')


def goal(book):
    count, target = reading.goal(book, learning.today())
    pct = min(100, 100 * count / target)
    remaining = target - count
    caption = "Goal reached. Nicely done!" if remaining <= 0 else "Quiz answers and card reviews"
    st.html(f"""<div class="sv-goal">
    <img alt="" src="{NOVA}"><small>Daily goal</small>
    <strong>{count} <span>/ {target}</span></strong><div class="sv-track"><i style="width:{pct}%"></i></div>
    <span>{caption}</span></div>""")


def status(book, demo, pending):
    state = "Demo · local session" if demo else "Sync paused" if pending else "Cloud synced"
    st.html(f'<div class="sv-status"><span>🔥 {book["streak"]} day streak</span> {state}</div>')


def inject():
    state = st.session_state
    primary, secondary, accent, button, _ = SKIES[state.get("sky", "Aurora")]
    glow = max(0, min(100, state.get("glow", 72)))
    variables = f""".stApp {{
        --dusk:{primary};--dawn:{secondary};--iris:{accent};--action:{button};
        --mist:color-mix(in srgb,var(--dusk) {glow * 0.48}%,transparent);
        --tide:color-mix(in srgb,var(--dawn) {glow * 0.24}%,transparent);
        --spark:rgba(194,203,255,{glow * 0.0046});
    }}"""
    reduced = (
        ".stApp *,.stApp *::before,.stApp *::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}"
        if state.get("still")
        else ""
    )
    large = (
        """.stMain :is(.st-key-reader,.st-key-testCard) [data-testid=stMarkdownContainer] :is(p,li,td,th),
.stMain :is(.sv-match-question,.sv-match-answer,.st-key-matchBoard [data-testid=stText],.st-key-recall [data-testid=stMarkdownContainer] p,.st-key-noteEditor textarea), .stMain .sv-print-preview :is(strong,li), .stMain .sv-flip li, .stMain .sv-quote, .stMain .sv-focus p {
    font-size:1.25rem!important;line-height:1.75;overflow-wrap:anywhere}
.stMain .st-key-reader .st-key-readingBody{max-width:65ch}
.stMain .st-key-testCard h3{font-size:1.8rem}
"""
        if state.get("large_text")
        else ""
    )
    contrast = (
        """.stApp{--muted:currentColor;--border:currentColor;--glass:transparent;--soft:transparent}
.stApp :is(.sv-label,.sv-step span,.sv-stats span,.sv-goal small,.st-key-reader strong,[data-testid=stCaptionContainer] p){color:inherit!important}
.stMain :is(button[kind=primary],button[kind=primaryFormSubmit],button[role=radio][aria-checked=true]){background:#49319a!important;color:white!important}
.stMain button[role=radio][aria-checked=true] p{color:white!important}
.stApp :is(button[kind=secondary],button[kind=secondaryFormSubmit]){border-color:currentColor}
.stApp .sv-hero:after{background:#100e33de}
.stApp .sv-hero .sv-label{color:white!important}
.stApp [data-testid=stMain]{background:var(--background-color)}
"""
        if state.get("contrast")
        else ""
    )
    quiet = (
        """
.stApp,.stApp [data-testid=stSidebar]{background-image:none!important}
.stApp [data-testid=stHeader]{background:var(--background-color)}
.stApp *{backdrop-filter:none!important}
.stApp .sv-hero :is(img,.sv-star),.stApp .sv-goal img{display:none}
.stApp .sv-hero{min-height:0;padding:1rem 1.25rem;box-shadow:none}
.stApp .sv-hero:after{background:#201d49}
.stApp .sv-hero .sv-copy{width:100%;max-width:none}
"""
        if state.get("compact")
        else ""
    )
    st.html(f"<style>{CSS}{variables}{reduced}{large}{contrast}{quiet}</style>")


def milestones(book, week):
    """Display attainable goals using only recorded actions."""
    lessons = book["lessons"]
    answers = sum(day.get("answers", 0) for day in week)
    reviews = sum(day.get("reviews", 0) for day in week)
    days = sum(bool(day.get("reviews") or day.get("answers")) for day in week)
    complete = sum(
        bool(item["results"]) and len(item["results"]) == len(item["material"]["quiz"])
        for item in lessons
    )
    badges = [
        ("✦", "First orbit", complete, 1, "quiz finished"),
        ("◈", "Explorer", answers, 10, "answers"),
        ("✧", "Stargazer", reviews, 15, "reviews"),
        ("☄", "Trailblazer", days, 5, "practice days"),
    ]
    cells = "".join(
        f'<div class="{"earned" if n >= total else ""}"><b aria-hidden="true">{symbol}</b>'
        f"<strong>{name}</strong><small>{min(n, total)} / {total} {description}</small></div>"
        for symbol, name, n, total, description in badges
    )
    st.subheader("Milestones", anchor=False)
    st.html(f'<div class="sv-badges">{cells}</div>')
    st.caption(
        "First orbit counts quizzes in your library. The other milestones use the last seven days."
    )
