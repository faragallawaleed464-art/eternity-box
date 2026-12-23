"""Look and feel of the dashboard, taken from the Eternity Box poster:
green gradients, rounded white cards and pill-shaped section titles."""
import html

import streamlit as st

GREEN_DARK = "#1b5e20"
GREEN = "#2e7d32"
GREEN_LIGHT = "#66bb6a"
MINT = "#eef8ea"

_CSS = f"""
<style>
.stApp {{
  background: linear-gradient(180deg, {MINT} 0%, #ffffff 60%);
}}
.block-container {{ padding-top: 1.2rem; max-width: 1150px; }}
#MainMenu, footer {{ visibility: hidden; }}

/* Banner like the top of the poster */
.eb-banner {{
  background: linear-gradient(90deg, #2e7d32 0%, #7bd389 50%, #2e7d32 100%);
  border-radius: 22px;
  padding: 18px 26px;
  color: #fff;
  display: flex; align-items: center; justify-content: space-between;
  box-shadow: 0 6px 18px rgba(27, 94, 32, .18);
  margin-bottom: 18px;
}}
.eb-banner .eb-title {{
  font-size: 2.4rem; font-weight: 900; letter-spacing: 2px;
  color: #102a12; background: rgba(255,255,255,.75);
  padding: 6px 28px; border-radius: 40px;
}}
.eb-banner .eb-sub {{ font-size: 1rem; font-weight: 600; text-align: right; line-height: 1.5; }}

/* Pill section titles */
.eb-pill {{
  display: inline-block;
  background: linear-gradient(90deg, {GREEN} 0%, {GREEN_LIGHT} 100%);
  color: #fff; font-weight: 800; font-size: 1.25rem;
  padding: 6px 26px; border-radius: 40px; margin: 14px 0 10px 0;
  box-shadow: 0 3px 8px rgba(46,125,50,.25);
}}

/* White cards */
.eb-card {{
  background: #fff; border-radius: 18px; padding: 18px 20px;
  border: 1px solid #d7ecd3; box-shadow: 0 4px 14px rgba(0,0,0,.05);
  height: 100%;
}}
.eb-card .eb-big {{ font-size: 2rem; font-weight: 800; color: {GREEN_DARK}; }}
.eb-card .eb-label {{ color: #4e6b50; font-size: .95rem; }}

/* Result card */
.eb-result {{
  border-radius: 20px; padding: 20px 22px; color: #fff;
  box-shadow: 0 6px 16px rgba(0,0,0,.12);
}}
.eb-result .eb-emoji {{ font-size: 2.6rem; }}
.eb-result .eb-name {{ font-size: 2rem; font-weight: 900; margin-top: 2px; }}
.eb-result .eb-why {{ font-size: 1rem; opacity: .95; margin-top: 6px; }}

/* Buttons */
.stButton > button[kind="primary"], .stDownloadButton > button {{
  background: linear-gradient(90deg, {GREEN} 0%, {GREEN_LIGHT} 100%);
  border: 0; border-radius: 40px; font-weight: 800; padding: .6rem 1.4rem;
}}
.stButton > button {{ border-radius: 40px; }}
div[data-testid="stMetric"] {{
  background: #fff; border-radius: 16px; padding: 10px 14px;
}}

/* Force a light look even when Streamlit is in dark mode */
header[data-testid="stHeader"] {{ background: transparent; }}
.stApp, .stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
.stApp [data-testid="stMarkdownContainer"], .stApp [data-testid="stCaptionContainer"],
.stApp [data-testid="stMetricValue"], .stApp [data-testid="stMetricLabel"],
.stApp [data-testid="stWidgetLabel"] {{ color: #1d2b1e; }}
.stApp [data-testid="stCaptionContainer"] {{ color: #5b6f5c; }}
.stApp a {{ color: {GREEN}; }}

/* Page buttons (segmented control) */
.stApp [data-testid="stButtonGroup"] button {{
  background: #ffffff; color: {GREEN_DARK}; border: 1px solid #cfe8cc; font-weight: 700;
}}
.stApp [data-testid="stButtonGroup"] button[aria-checked="true"],
.stApp [data-testid="stButtonGroup"] button[data-selected="true"] {{
  background: linear-gradient(90deg, {GREEN} 0%, {GREEN_LIGHT} 100%); color: #fff; border: 0;
}}
.stApp [data-testid="stButtonGroup"] button p {{ color: inherit; }}
.stApp [data-testid="stButtonGroup"] button[aria-checked="true"] * {{ color: #fff !important; }}

/* Inputs, uploader, expanders, selects */
.stApp input, .stApp textarea, .stApp [data-baseweb="select"] > div {{
  background: #ffffff; color: #1d2b1e;
}}
.stApp [data-testid="stFileUploaderDropzone"] {{
  background: #ffffff; border: 2px dashed {GREEN_LIGHT}; border-radius: 16px;
}}
.stApp [data-testid="stFileUploaderDropzone"] * {{ color: #1d2b1e; }}
.stApp [data-testid="stFileUploaderDropzone"] button {{
  background: linear-gradient(90deg, {GREEN} 0%, {GREEN_LIGHT} 100%); border: 0; border-radius: 40px;
}}
.stApp [data-testid="stFileUploaderDropzone"] button * {{ color: #fff !important; }}
.stApp [data-testid="stExpander"] details {{
  background: #ffffff; border: 1px solid #d7ecd3; border-radius: 14px;
}}
.stApp [data-testid="stExpander"] summary * {{ color: {GREEN_DARK}; }}
.stApp .stButton > button:not([kind="primary"]) {{
  background: #ffffff; color: {GREEN_DARK}; border: 1px solid #cfe8cc;
}}
.stApp .stButton > button[kind="primary"] p, .stApp .stDownloadButton > button p {{ color: #fff; }}
.stApp [data-testid="stAlert"] [data-testid="stAlertContainer"],
.stApp [data-testid="stAlertContainer"] {{
  background: #e8f5e9 !important; border: 1px solid #c8e6c9; border-radius: 14px;
}}
.stApp [data-testid="stAlertContainer"] * {{ color: #1d2b1e !important; }}
/* Phones */
@media (max-width: 640px) {{
  .eb-banner {{ flex-direction: column; gap: 8px; padding: 14px; }}
  .eb-banner .eb-title {{ font-size: 1.35rem; letter-spacing: 1px; padding: 6px 16px; white-space: nowrap; }}
  .eb-banner .eb-sub {{ font-size: .85rem; text-align: center; }}
}}
</style>
"""


def is_visitor() -> bool:
    """True when the page was opened through the public link (see Share Online.bat).

    Visitors see the same pages, but cannot change the experiment or its settings.
    """
    headers = st.context.headers
    host = (headers.get("Host") or "").lower().split(":")[0]
    return "Cf-Connecting-Ip" in headers or host.endswith(".trycloudflare.com")


def apply_theme() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def banner() -> None:
    st.markdown(
        """
        <div class="eb-banner">
          <div class="eb-title">🍃 ETERNITY BOX 🍃</div>
          <div class="eb-sub">Smart pear packaging<br>New Cairo STEM School · Grade 11 · Group 30208</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def pill(title: str) -> None:
    st.markdown(f'<div class="eb-pill">{html.escape(title)}</div>', unsafe_allow_html=True)


def card(big: str, label: str) -> None:
    st.markdown(
        f'<div class="eb-card"><div class="eb-big">{html.escape(big)}</div>'
        f'<div class="eb-label">{html.escape(label)}</div></div>',
        unsafe_allow_html=True,
    )


# What each predicted state looks like on screen
_STATES = {
    "ripe":     ("✅", "Ripe",      "#2e7d32", "Ready to eat."),
    "unripe":   ("🟢", "Unripe",    "#558b2f", "Needs more time to ripen."),
    "overripe": ("🟠", "Overripe",  "#ef6c00", "Eat soon."),
    "bruised":  ("🟤", "Bruised",   "#8d6e63", "Damaged spots were found."),
    "rotten":   ("🔴", "Rotten",    "#c62828", "Signs of decay were found."),
}


def problem_card(reason: str) -> None:
    """The photo cannot be judged, and what to change."""
    st.markdown(
        '<div class="eb-result" style="background:#607d8b">'
        '<div class="eb-emoji">📷</div><div class="eb-name">Take it again</div>'
        f'<div class="eb-why">{html.escape(reason)}</div></div>',
        unsafe_allow_html=True,
    )


def result_card(prediction: str | None, rejected: bool = False) -> None:
    """Big, simple result box. `prediction` is the model's class name."""
    if prediction is None:
        emoji, name, color, why = ("❔", "No pear found", "#607d8b",
                                   "Put one pear on a plain white background and try again.")
    elif rejected or prediction.lower() not in _STATES:
        emoji, name, color, why = ("❔", "Not sure", "#607d8b",
                                   "This photo looks different from the training photos. "
                                   "Try one pear on a plain white background.")
    else:
        emoji, name, color, why = _STATES[prediction.lower()]
    st.markdown(
        f'<div class="eb-result" style="background:{color}">'
        f'<div class="eb-emoji">{emoji}</div>'
        f'<div class="eb-name">{html.escape(name)}</div>'
        f'<div class="eb-why">{html.escape(why)}</div></div>',
        unsafe_allow_html=True,
    )
    st.caption("Demonstration AI model (KNN). Results are not a food-safety check.")
