from __future__ import annotations

import streamlit as st
import pandas as pd

from core.demo import run_demo
from core.node_manager import restart_node, start_all, start_node, stop_all, stop_node
from core.protocol import request



st.set_page_config(page_title="Distributed Systems Lab",
                   layout="wide", initial_sidebar_state="expanded")

if "theme_mode" not in st.session_state:
    st.session_state.theme_mode = "Dark"

theme_mode = st.session_state.theme_mode

# ---- visual theme ----

st.markdown("""

<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Manrope:wght@400;500;600;700;800&display=swap');
html,
body,
[data-testid="stAppViewContainer"],
[data-testid="stSidebar"],
[data-testid="stHeader"] {
    font-family: 'Manrope', sans-serif;
}
[data-testid="stIconMaterial"] {
    color: inherit !important;
    font-family: "Material Symbols Rounded" !important;
    font-feature-settings: "liga";
    font-style: normal;
    font-weight: 400;
    line-height: 1;
    letter-spacing: normal;
    text-transform: none;
    white-space: nowrap;
    direction: ltr;
    -webkit-font-feature-settings: "liga";
    -webkit-font-smoothing: antialiased;
}

:root {
    color-scheme: light;
    --primary-color: #315eb5;
    --background-color: #f3f6fa;
    --secondary-background-color: #ffffff;
    --text-color: #172033;
    --font: 'Manrope', sans-serif;
}

[data-testid="stAppViewContainer"],
[data-testid="stMain"],
[data-testid="stMainBlockContainer"] {
    background: #f3f6fa;
    color: #172033;
}
[data-testid="stHeader"] { background: rgba(243, 246, 250, 0.96); }
[data-testid="stMainBlockContainer"] {
    max-width: 1600px;
    padding: 1.5rem clamp(1.25rem, 3vw, 3rem) 2rem;
}
[data-testid="stAppViewContainer"] h1,
[data-testid="stAppViewContainer"] h2,
[data-testid="stAppViewContainer"] h3,
[data-testid="stAppViewContainer"] h4,
[data-testid="stAppViewContainer"] p,
[data-testid="stAppViewContainer"] label,
[data-testid="stAppViewContainer"] [data-testid="stWidgetLabel"],
[data-testid="stAppViewContainer"] [data-testid="stMarkdownContainer"] {
    color: #25324a;
}
[data-testid="stAppViewContainer"] h1,
[data-testid="stAppViewContainer"] h2,
[data-testid="stAppViewContainer"] h3,
[data-testid="stAppViewContainer"] h4 { letter-spacing: -0.02em; }
[data-testid="stSidebar"] {
    background: #111c2e;
    border-right: 1px solid #27344b;
}
[data-testid="stSidebar"] [data-testid="stSidebarContent"] { padding: 1.4rem 1.1rem; }
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] { color: #e5edf8; }
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] { color: #aab8ca; }
[data-testid="stSidebar"] hr { border-color: #29364d; }
[data-testid="stSidebar"] .stButton > button {
    min-height: 2.65rem;
    background: #1c2a40;
    border: 1px solid #334259;
    color: #eef4fb;
    transition: background 150ms ease, border-color 150ms ease;
}
[data-testid="stSidebar"] .stButton > button[kind="primary"] {
    background: #315eb5;
    border-color: #315eb5;
    color: #ffffff;
}
[data-testid="stSidebar"] .stButton > button p { color: #eef4fb !important; }
[data-testid="stSidebar"] .stButton > button[kind="primary"] p { color: #ffffff !important; }
[data-testid="stSidebar"] .stButton > button:hover { background: #293b56; border-color: #58739b; }
[data-testid="stSidebar"] .stButton > button[kind="primary"]:hover { background: #254c9a; }
[data-testid="stSidebar"] code {
    background: #0d1524;
    border: 1px solid #29364d;
    color: #c3d5f3;
}

.hero {
    position: relative;
    overflow: hidden;
    padding: clamp(22px, 3vw, 34px);
    border: 1px solid #d9e2ed;
    border-radius: 16px;
    background: linear-gradient(115deg, #ffffff 0%, #ffffff 66%, #edf3fc 100%);
    box-shadow: 0 6px 24px rgba(33, 48, 74, 0.06);
    margin-bottom: 20px;
}
.hero::before {
    content: "";
    position: absolute;
    left: 0;
    top: 0;
    bottom: 0;
    width: 4px;
    background: #315eb5;
}
.hero h1 { color: #172033 !important; font-size: clamp(1.65rem, 3vw, 2.15rem); margin: 0 0 7px; font-weight: 800; letter-spacing: -0.03em; }
.hero p { color: #58677d !important; margin: 0; font-size: 0.98rem; line-height: 1.6; }
.eyebrow { display: none; }

.metric {
    box-sizing: border-box;
    background: #ffffff;
    border: 1px solid #dde5ef;
    border-radius: 13px;
    padding: 16px 18px;
    min-height: 148px;
    height: 148px;
    box-shadow: 0 4px 14px rgba(33, 48, 74, 0.045);
}
.metric .label { color: #64738a; font-size: 0.73rem; font-weight: 800; text-transform: uppercase; letter-spacing: 0.07em; line-height: 1.4; }
.metric .value { color: #1c355e; font-size: clamp(1.05rem, 1.25vw, 1.35rem); font-weight: 800; margin: 6px 0 2px; line-height: 1.25; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

.node-card {
    background: #ffffff;
    border: 1px solid #dde5ef;
    border-radius: 13px;
    padding: 18px;
    min-height: 156px;
    box-shadow: 0 4px 14px rgba(33, 48, 74, 0.045);
}
.node-card b { color: #172033; }
.node-card h2 { color: #172033 !important; }
.node-record-count { color: #526178; }
.online { color: #18866d; font-weight: 800; }
.offline { color: #c64b55; font-weight: 800; }
.small-muted { color: #65748a; font-size: 0.82rem; }
.replication-empty-state {
    margin: 0.35rem 0 1.1rem;
    padding: 14px 16px;
    border: 1px solid #d5deea;
    border-left: 3px solid #315eb5;
    border-radius: 10px;
    background: #ffffff;
    color: #526178;
    font-size: 0.9rem;
    line-height: 1.55;
    box-shadow: 0 4px 14px rgba(33, 48, 74, 0.04);
}
.replication-empty-state strong {
    display: block;
    margin-bottom: 3px;
    color: #25324a;
    font-weight: 800;
}

div[data-testid="stTabs"] {
    background: #ffffff;
    border: 1px solid #dde5ef;
    border-radius: 13px;
    padding: 4px 12px 0;
    box-shadow: 0 4px 14px rgba(33, 48, 74, 0.04);
    margin: 1.3rem 0 1rem;
}
div[data-testid="stTabs"] button,
div[data-testid="stTabs"] [data-baseweb="tab"],
div[data-testid="stTabs"] [data-baseweb="tab"] p { color: #526178 !important; font-weight: 700; }
div[data-testid="stTabs"] button[aria-selected="true"],
div[data-testid="stTabs"] [data-baseweb="tab"][aria-selected="true"],
div[data-testid="stTabs"] [data-baseweb="tab"][aria-selected="true"] p { color: #244b91 !important; }
div[data-testid="stTabs"] [data-baseweb="tab-highlight"] { background: #315eb5 !important; }

.stButton > button {
    min-height: 2.6rem;
    border-radius: 9px;
    border: 1px solid #cbd5e2;
    background: #ffffff;
    color: #25324a !important;
    font-weight: 700;
    transition: background 150ms ease, border-color 150ms ease, box-shadow 150ms ease;
}
.stButton > button[kind="primary"] {
    background: #315eb5;
    border: 1px solid #315eb5;
    color: #ffffff !important;
    font-weight: 800;
}
.stButton > button p { color: #25324a !important; }
.stButton > button[kind="primary"] p { color: #ffffff !important; }
.stButton > button:not(:disabled):hover { background: #f0f4fa; border-color: #9bacc4; }
.stButton > button[kind="primary"]:not(:disabled):hover { background: #254c9a; border-color: #254c9a; }

[data-testid="stAppViewContainer"] [data-testid="stWidgetLabel"],
[data-testid="stAppViewContainer"] [data-testid="stWidgetLabel"] p,
[data-testid="stAppViewContainer"] label,
[data-testid="stAppViewContainer"] [data-testid="stMarkdownContainer"] p {
    color: #34445c !important;
}
[data-testid="stAppViewContainer"] input,
[data-testid="stAppViewContainer"] textarea,
[data-testid="stAppViewContainer"] [role="combobox"],
[data-testid="stAppViewContainer"] [data-baseweb="select"] > div,
[data-testid="stAppViewContainer"] [data-baseweb="select"] > div > div,
[data-testid="stAppViewContainer"] [data-baseweb="input"] > div {
    background: #ffffff !important;
    color: #172033 !important;
    border-color: #cbd5e2 !important;
}
[data-testid="stAppViewContainer"] [role="group"] button[aria-haspopup="listbox"] {
    background: #f5f7fb !important;
    color: #526178 !important;
    border: 1px solid #cbd5e2 !important;
}
[data-testid="stAppViewContainer"] [role="group"] button[aria-haspopup="listbox"] svg {
    color: #526178 !important;
    fill: #526178 !important;
}
[data-testid="stAppViewContainer"] [data-baseweb="select"] > div > div:last-child {
    background: #f5f7fb !important;
    border-left: 1px solid #d5deea !important;
}
[data-testid="stAppViewContainer"] input::placeholder,
[data-testid="stAppViewContainer"] textarea::placeholder {
    color: #78869a !important;
    opacity: 1;
}
[data-testid="stAppViewContainer"] [data-baseweb="select"] svg {
    color: #526178 !important;
    fill: #526178 !important;
}
[data-testid="stAppViewContainer"] [role="listbox"],
[data-testid="stAppViewContainer"] [role="option"] {
    background: #ffffff;
    color: #25324a;
}
[data-testid="stAppViewContainer"] [role="option"]:hover { background: #edf3fc; }
[role="listbox"],
[role="option"] { background: #ffffff !important; color: #25324a !important; }
[role="option"]:hover,
[role="option"][data-focused="true"] { background: #edf3fc !important; }
[data-testid="stAppViewContainer"] [data-testid="stDataFrame"] {
    border: 1px solid #d7e0eb;
    border-radius: 11px;
    overflow: hidden;
}
[data-testid="stAppViewContainer"] [data-testid="stAlert"] { border-radius: 10px; }
[data-testid="stAppViewContainer"] [data-testid="stAlert"] p { color: #26364d !important; }
[data-testid="stAppViewContainer"] [data-testid="stCaptionContainer"] { color: #65748a; }
[data-testid="stAppViewContainer"] [data-testid="stTab"] {
    color: #526178 !important;
    border-radius: 9px 9px 0 0;
}
[data-testid="stAppViewContainer"] [data-testid="stTab"] p { color: #526178 !important; }
[data-testid="stAppViewContainer"] [data-testid="stTab"][aria-selected="true"],
[data-testid="stAppViewContainer"] [data-testid="stTab"][aria-selected="true"] p {
    color: #244b91 !important;
}
[data-testid="stAppViewContainer"] [data-testid="stTab"]:hover { background: #f3f6fb; }
[data-testid="stAppViewContainer"] .react-aria-SelectionIndicator { background: #315eb5 !important; }

div[data-testid="stForm"] {
    background: #ffffff;
    padding: 18px;
    border: 1px solid #dde5ef;
    border-radius: 13px;
    box-shadow: 0 4px 14px rgba(33, 48, 74, 0.04);
}
div[data-testid="stForm"] [data-testid="stFormSubmitButton"] { width: 100%; }
div[data-testid="stForm"] [data-testid="stBaseButton-primaryFormSubmit"],
div[data-testid="stForm"] [data-testid="stBaseButton-secondaryFormSubmit"] {
    width: 100%;
    min-height: 2.8rem;
    border-radius: 9px;
    font-weight: 800;
}
div[data-testid="stForm"] [data-testid="stBaseButton-primaryFormSubmit"] {
    background: #315eb5 !important;
    border: 1px solid #315eb5 !important;
    color: #ffffff !important;
}
div[data-testid="stForm"] [data-testid="stBaseButton-primaryFormSubmit"] p {
    color: #ffffff !important;
}
div[data-testid="stForm"] [data-testid="stBaseButton-secondaryFormSubmit"] {
    background: #ffffff !important;
    border: 1px solid #b54754 !important;
    color: #a43542 !important;
}
div[data-testid="stForm"] [data-testid="stBaseButton-secondaryFormSubmit"] p {
    color: #a43542 !important;
}
div[data-testid="stForm"] [data-testid="stBaseButton-primaryFormSubmit"]:hover {
    background: #254c9a !important;
}
div[data-testid="stForm"] [data-testid="stBaseButton-secondaryFormSubmit"]:hover {
    background: #fff1f2 !important;
    border-color: #9c3440 !important;
}
div[data-testid="stForm"] [data-testid="stFormSubmitButton"] button:focus-visible {
    outline: 3px solid #8aadeb;
    outline-offset: 2px;
}
code, pre { font-family: 'DM Mono', monospace; }

@media (max-width: 768px) {
    [data-testid="stMainBlockContainer"] { padding: 1rem 1rem 1.5rem; }
    .hero { padding: 22px 20px 22px 24px; }
    .node-card { min-height: 0; }
    .metric { height: auto !important; min-height: 132px !important; }
    .metric .value { font-size: 1rem !important; }
    div[data-testid="stTabs"] { padding-left: 4px; padding-right: 4px; }
    div[data-testid="stTabs"] [role="tablist"] { flex-wrap: wrap; }
    div[data-testid="stTabs"] [data-testid="stTab"] { padding: 0.55rem 0.5rem; }
}
""" + ("""
:root { color-scheme: dark; }
[data-testid="stSidebar"] [data-testid="stWidgetLabel"],
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
[data-testid="stSidebar"] [data-testid="stRadioGroup"] label,
[data-testid="stSidebar"] [data-testid="stRadioGroup"] p,
[data-testid="stSidebar"] [data-testid="stRadioGroup"] legend {
    color: #e5edf8 !important;
}
[data-testid="stAppViewContainer"],
[data-testid="stMain"],
[data-testid="stMainBlockContainer"] {
    background: #0b1220 !important;
    color: #e6edf7 !important;
}
[data-testid="stHeader"] { background: rgba(11, 18, 32, 0.96) !important; }
[data-testid="stAppViewContainer"] h1,
[data-testid="stAppViewContainer"] h2,
[data-testid="stAppViewContainer"] h3,
[data-testid="stAppViewContainer"] h4,
[data-testid="stAppViewContainer"] p,
[data-testid="stAppViewContainer"] label,
[data-testid="stAppViewContainer"] [data-testid="stWidgetLabel"],
[data-testid="stAppViewContainer"] [data-testid="stMarkdownContainer"] {
    color: #e6edf7 !important;
}
.hero,
.metric,
.node-card,
div[data-testid="stTabs"],
div[data-testid="stForm"] {
    background: #111c2e !important;
    border-color: #293950 !important;
    box-shadow: 0 6px 24px rgba(0, 0, 0, 0.2) !important;
}
.hero { background: linear-gradient(115deg, #111c2e 0%, #111c2e 66%, #192b45 100%) !important; }
.replication-empty-state {
    background: #111c2e !important;
    border-color: #3a4b64 !important;
    border-left-color: #5b8def !important;
    color: #b6c3d5 !important;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.18) !important;
}
.replication-empty-state strong { color: #e6edf7 !important; }
.hero h1,
.node-card b,
.node-card h2,
.metric .value { color: #e6edf7 !important; }
.node-record-count { color: #b6c3d5 !important; }
.online { color: #53d6a5 !important; }
.hero p,
.metric .label,
.small-muted,
[data-testid="stAppViewContainer"] [data-testid="stCaptionContainer"] {
    color: #9babbe !important;
}
[data-testid="stAppViewContainer"] .hero p { color: #b7c5d8 !important; }
div[data-testid="stTabs"] button,
div[data-testid="stTabs"] [data-baseweb="tab"],
div[data-testid="stTabs"] [data-baseweb="tab"] p,
[data-testid="stAppViewContainer"] [data-testid="stTab"],
[data-testid="stAppViewContainer"] [data-testid="stTab"] p {
    color: #b6c3d5 !important;
}
div[data-testid="stTabs"] button[aria-selected="true"],
div[data-testid="stTabs"] [data-baseweb="tab"][aria-selected="true"],
div[data-testid="stTabs"] [data-baseweb="tab"][aria-selected="true"] p {
    color: #8db4ff !important;
}
.stButton > button {
    background: #17263b !important;
    border-color: #3a4b64 !important;
    color: #e6edf7 !important;
}
.stButton > button p { color: #e6edf7 !important; }
.stButton > button[kind="primary"] {
    background: #315eb5 !important;
    border-color: #4775cb !important;
    color: #ffffff !important;
}
.stButton > button[kind="primary"] p { color: #ffffff !important; }
.stButton > button:not(:disabled):hover { background: #233750 !important; }
.stButton > button[kind="primary"]:not(:disabled):hover { background: #416fca !important; }
[data-testid="stAppViewContainer"] input,
[data-testid="stAppViewContainer"] textarea,
[data-testid="stAppViewContainer"] [role="combobox"],
[data-testid="stAppViewContainer"] [data-baseweb="select"] > div,
[data-testid="stAppViewContainer"] [data-baseweb="select"] > div > div,
[data-testid="stAppViewContainer"] [data-baseweb="input"] > div {
    background: #0f192a !important;
    color: #e6edf7 !important;
    border-color: #3a4b64 !important;
}
[data-testid="stAppViewContainer"] input::placeholder,
[data-testid="stAppViewContainer"] textarea::placeholder { color: #8e9db2 !important; }
[data-testid="stAppViewContainer"] [role="group"] button[aria-haspopup="listbox"],
[data-testid="stAppViewContainer"] [data-baseweb="select"] > div > div:last-child {
    background: #17263b !important;
    color: #c8d4e4 !important;
    border-color: #3a4b64 !important;
}
[data-testid="stAppViewContainer"] [role="group"] button[aria-haspopup="listbox"] svg,
[data-testid="stAppViewContainer"] [data-baseweb="select"] svg { fill: #c8d4e4 !important; }
[data-testid="stAppViewContainer"] [role="listbox"],
[data-testid="stAppViewContainer"] [role="option"],
[role="listbox"],
[role="option"] {
    background: #111c2e !important;
    color: #e6edf7 !important;
}
[data-testid="stAppViewContainer"] [role="option"]:hover,
[role="option"]:hover,
[role="option"][data-focused="true"] { background: #233750 !important; }
[data-testid="stAppViewContainer"] [data-testid="stDataFrame"] { border-color: #293950 !important; }
[data-testid="stAppViewContainer"] [data-testid="stAlert"] p { color: #e6edf7 !important; }
div[data-testid="stForm"] [data-testid="stBaseButton-secondaryFormSubmit"] {
    background: #351f2a !important;
    border-color: #a64b5b !important;
    color: #ff9aa7 !important;
}
div[data-testid="stForm"] [data-testid="stBaseButton-secondaryFormSubmit"] p { color: #ff9aa7 !important; }
div[data-testid="stForm"] [data-testid="stBaseButton-secondaryFormSubmit"]:hover {
    background: #48232f !important;
    border-color: #c96473 !important;
}
[data-testid="stSidebar"] { background: #080e19 !important; }
[data-testid="stSidebar"] .stButton > button { background: #111c2e !important; }
[data-testid="stSidebar"] .stButton > button[kind="primary"] { background: #315eb5 !important; }
""" if theme_mode == "Dark" else """
:root { color-scheme: light; }
[data-testid="stSidebar"] {
    background: #ffffff !important;
    border-right: 1px solid #d9e2ed !important;
}
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"],
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {
    color: #25324a !important;
}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] { color: #65748a !important; }
[data-testid="stSidebar"] hr { border-color: #dde5ef !important; }
[data-testid="stSidebar"] .stButton > button {
    background: #f5f7fb !important;
    border-color: #cbd5e2 !important;
    color: #25324a !important;
}
[data-testid="stSidebar"] .stButton > button p { color: #25324a !important; }
[data-testid="stSidebar"] .stButton > button[kind="primary"] {
    background: #315eb5 !important;
    border-color: #315eb5 !important;
    color: #ffffff !important;
}
[data-testid="stSidebar"] .stButton > button[kind="primary"] p { color: #ffffff !important; }
[data-testid="stSidebar"] .stButton > button:not([kind="primary"]):hover {
    background: #eaf0f8 !important;
    border-color: #9bacc4 !important;
}
[data-testid="stSidebar"] code {
    background: #f3f6fa !important;
    border-color: #d9e2ed !important;
    color: #315eb5 !important;
}
[data-testid="stAppViewContainer"] [data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) {
    background: #eaf2ff !important;
    color: #26364d !important;
}
[data-testid="stAppViewContainer"] [data-testid="stAlertContentInfo"] {
    color: #315eb5 !important;
}
""") + """
</style>

""", unsafe_allow_html=True)



if "last_result" not in st.session_state:

    st.session_state.last_result = None

if "notice" not in st.session_state:

    st.session_state.notice = ""

if "notice_type" not in st.session_state:

    st.session_state.notice_type = "info"



def safe_request(node_id, payload, timeout=2.5, retries=0):

    try:

        return request(node_id, payload, timeout=timeout, retries=retries)

    except (OSError, ValueError) as exc:

        return {"ok": False, "error": str(exc)}



def get_status(node_id):

    result = safe_request(node_id, {"action": "PING"})

    return result if result.get("ok") else {"ok": False, "node_id": node_id,

                                             "clock": "—", "records": "—",

                                             "error": result.get("error", "Offline")}



def metric(label, value, note=""):

    st.markdown(f'<div class="metric"><div class="label">{label}</div><div class="value">{value}</div><div class="small-muted">{note}</div></div>', unsafe_allow_html=True)

def display_dataframe(data: pd.DataFrame, **kwargs):
    if theme_mode == "Dark":
        background, header, foreground, border = (
            "#111c2e",
            "#17263b",
            "#e6edf7",
            "#293950",
        )
    else:
        background, header, foreground, border = (
            "#ffffff",
            "#edf2f8",
            "#25324a",
            "#d9e2ed",
        )

    styled_data = data.style.set_properties(
        **{"background-color": background, "color": foreground}
    ).set_table_styles(
        [
            {
                "selector": "th",
                "props": [
                    ("background-color", header),
                    ("color", foreground),
                    ("border-color", border),
                ],
            }
        ]
    )
    st.dataframe(styled_data, **kwargs)


# Sidebar controls
with st.sidebar:
    st.markdown("## Control Center")
    st.caption("LOCAL DISTRIBUTED CLUSTER")
    st.radio("Color theme", ["Dark", "Light"], horizontal=True, key="theme_mode")

    if st.button("Start all nodes", use_container_width=True, type="primary"):

        results = start_all()

        st.session_state.notice = " | ".join(message for _, message in results)

        st.rerun()

    if st.button("Stop all nodes", use_container_width=True):

        results = stop_all()

        st.session_state.notice = " | ".join(message for _, message in results)

        st.rerun()

        # Node controls
    node_rows = [
        (1, "N1"),
        (2, "N2"),
        (3, "N3")
    ]

    for node_id, node_name in node_rows:
        start_col, stop_col = st.columns(2)

        with start_col:
            if st.button(
                f"Start {node_name}",
                use_container_width=True,
                key=f"start_node_{node_id}"
            ):
                result = start_node(node_id)
                st.session_state.notice = result[1]
                st.rerun()

        with stop_col:
            if st.button(
                f"Stop {node_name}",
                use_container_width=True,
                key=f"stop_node_{node_id}"
            ):
                result = stop_node(node_id)
                st.session_state.notice = result[1]
                st.rerun()

        if st.button(
            f"Restart {node_name}",
            use_container_width=True,
            key=f"restart_node_{node_id}"
        ):
            result = restart_node(node_id)
            st.session_state.notice = result[1]
            st.rerun()

    st.divider()

    st.markdown("**Network configuration**")

    st.code("N1  127.0.0.1:8101\nN2  127.0.0.1:8102\nN3  127.0.0.1:8103", language="text")

    st.caption("Node 1 coordinates writes. Nodes 2 and 3 maintain replicas.")

    if st.button("Refresh dashboard", use_container_width=True):

        st.rerun()



statuses = {i: get_status(i) for i in (1, 2, 3)}

online_count = sum(1 for s in statuses.values() if s.get("ok"))


def record_signature(records):
    return {
        row["student_id"]: (
            int(row["version_clock"]),
            int(row["version_node"]),
            int(row.get("deleted", 0)),
            row.get("name", ""),
            row.get("department", ""),
        )
        for row in records
    }


node_states = {
    node_id: safe_request(node_id, {"action": "GET_STATE"})
    if statuses[node_id].get("ok")
    else {"ok": False, "records": []}
    for node_id in (1, 2, 3)
}
replication_response = safe_request(1, {"action": "GET_REPLICATION_STATUS"})
replication_rows = replication_response.get("replications", [])
pending_count = sum(row.get("status") != "ACKNOWLEDGED" for row in replication_rows)
if statuses[1].get("ok"):
    pending_count = int(statuses[1].get("pending_replications", pending_count))
available_states = [node_states[node_id] for node_id in (1, 2, 3) if node_states[node_id].get("ok")]
replicas_converged = (
    len(available_states) == 3
    and all(
        record_signature(state["records"]) == record_signature(available_states[0]["records"])
        for state in available_states[1:]
    )
)
replication_health = (
    "CONVERGED"
    if replicas_converged and pending_count == 0
    else "PENDING"
    if pending_count
    else "DIVERGED"
)
active_record_count = (
    sum(
        not row.get("deleted", 0)
        for row in node_states[1].get("records", [])
    )
    if node_states[1].get("ok")
    else "—"
)



st.markdown("""

<div class="hero">

  <h1>Integrated Distributed System</h1>

  <p>Live communication · Lamport logical clocks · replicated student records · fault recovery</p>

</div>

""", unsafe_allow_html=True)



if st.session_state.notice:

    if st.session_state.notice_type == "success":
        st.success(st.session_state.notice)
    elif st.session_state.notice_type == "warning":
        st.warning(st.session_state.notice)
    elif st.session_state.notice_type == "error":
        st.error(st.session_state.notice)
    else:
        st.info(st.session_state.notice)

    st.session_state.notice = ""
    st.session_state.notice_type = "info"



# Overview metrics

max_clock = max([s["clock"] for s in statuses.values() if s.get("ok")], default=0)
metric_columns = st.columns(4)
with metric_columns[0]:
    metric("Total nodes", 3, "independent processes")
with metric_columns[1]:
    metric("Online / offline", f"{online_count} / {3 - online_count}", "current node health")
with metric_columns[2]:
    metric("Primary node", "ONLINE" if statuses[1].get("ok") else "OFFLINE", "Node 1 write coordinator")
with metric_columns[3]:
    metric("Student records", active_record_count, "active records on primary")

metric_columns = st.columns(4)
with metric_columns[0]:
    metric("Highest Lamport clock", max_clock, "logical time, not wall time")
with metric_columns[1]:
    metric("Replication health", replication_health, "full versions and tombstones")
with metric_columns[2]:
    metric("Pending operations", pending_count, "unacknowledged replica writes")
with metric_columns[3]:
    metric("Available replicas", f"{online_count}/3", "nodes responding to TCP")



st.markdown("### Node cluster")

node_cols = st.columns(3)

for idx, node_id in enumerate((1, 2, 3)):

    status = statuses[node_id]

    with node_cols[idx]:

        state_class = "online" if status.get("ok") else "offline"

        state_text = "ONLINE" if status.get("ok") else "OFFLINE"

        st.markdown(

            f'<div class="node-card"><div style="display:flex;justify-content:space-between">'

            f'<b>NODE {node_id}</b><span class="{state_class}">{state_text}</span></div>'

            f'<h2 style="margin:14px 0 2px;color:#f4f7ff">{status.get("clock","—")}</h2>'

            f'<div class="small-muted">Lamport clock</div>'

            f'<div class="node-record-count" style="margin-top:12px">Records: <b>{status.get("records","—")}</b></div>'

            f'<div class="small-muted">127.0.0.1:{8100+node_id}</div></div>',

            unsafe_allow_html=True

        )

        if not status.get("ok"):

            st.caption("Start this node from the sidebar.")

with st.expander("Node architecture", expanded=False):
    st.graphviz_chart(
        """
        digraph cluster {
            rankdir=LR;
            graph [bgcolor="transparent", pad="0.2", nodesep="0.6"];
            node [shape=box, style="rounded,filled", fontname="Arial", color="#cbd5e2", fontcolor="#172033", fillcolor="#ffffff"];
            dashboard [label="Streamlit Dashboard", fillcolor="#edf3fc"];
            n1 [label="Node 1\\nPrimary + SQLite", fillcolor="#dce8fb"];
            n2 [label="Node 2\\nReplica + SQLite"];
            n3 [label="Node 3\\nReplica + SQLite"];
            dashboard -> n1 [label="TCP / JSON"];
            n1 -> n2 [label="replicate / ack"];
            n1 -> n3 [label="replicate / ack"];
            n2 -> n1 [label="recovery state", style=dashed];
            n3 -> n1 [label="recovery state", style=dashed];
        }
        """,
        use_container_width=True,
    )

tabs = st.tabs([
    "Student records",
    "Communication monitor",
    "Lamport clock visualizer",
    "Replication monitor",
    "Fault recovery",
    "Guided demonstration",
    "How it works",
])



with tabs[0]:

    left, right = st.columns([1, 1.35], gap="large")

    with left:

        st.markdown("#### Create / update a record")

        with st.form("student_write_form", clear_on_submit=True):

            operation = st.selectbox("Operation", ["Add", "Update"], key="student_operation")

            student_id = st.text_input("Student ID", placeholder="e.g. 101")

            name = st.text_input("Student name", placeholder="e.g. Asha Kumar")

            department = st.selectbox("Department", ["AIML", "CSE", "ISE", "ECE", "EEE", "Mechanical", "Civil", "Other"])

            submitted = st.form_submit_button("Save and replicate", type="primary", use_container_width=True)

        if submitted:

            if not student_id.strip():

                st.error("Please enter a Student ID.")

            elif not name.strip() or not department.strip():

                st.error("Please enter both student name and department.")

            elif not statuses[1].get("ok"):

                st.error("Primary Node 1 is offline. Start Node 1 before writing.")

            else:

                result = safe_request(1, {"action": "CLIENT_WRITE", "operation": operation.upper(),

                                          "student_id": student_id.strip(), "name": name.strip(),

                                          "department": department}, timeout=10, retries=1)

                st.session_state.last_result = result

                if result.get("primary_committed"):

                    st.success(f"Primary write committed at Lamport clock {result['clock']}.")

                else:

                    st.error(result.get("error", "Write failed."))

                st.rerun()



        st.markdown("#### Delete a record")

        with st.form("delete_form"):

            delete_id = st.text_input("Student ID to delete")

            delete_submitted = st.form_submit_button(
                "Delete and replicate",
                type="secondary",
                use_container_width=True
            )

        if delete_submitted:

            if not delete_id.strip():

                st.warning("Enter a Student ID.")

            else:

                result = safe_request(1, {"action": "CLIENT_WRITE", "operation": "DELETE",

                                          "student_id": delete_id.strip()}, timeout=10, retries=1)

                st.session_state.last_result = result

                if result.get("primary_committed"):

                    st.success(f"Delete committed at Lamport clock {result['clock']}.")

                else:

                    st.error(result.get("error", "Delete failed."))

                st.rerun()



    with right:

        st.markdown("#### Replication result")

        result = st.session_state.last_result

        if result and result.get("ok"):

            st.markdown(f"**Event:** `{result.get('event_id','')[:12]}…`")

            st.markdown(f"**Primary Lamport timestamp:** `{result.get('clock')}`")

            for replica in result.get("replicas", []):

                if replica.get("ok"):

                    st.success(f"Node {replica['node_id']}: {replica.get('message','Replicated')}")

                else:

                    st.error(f"Node {replica['node_id']}: replication pending — {replica.get('message','offline')}")

        elif result:

            st.error(result.get("error", "Last operation failed."))

        else:

            st.markdown(
                '<div class="replication-empty-state" role="status">'
                "<strong>No replication result yet</strong>"
                "<span>Submit a record to see its replication acknowledgements here.</span>"
                "</div>",
                unsafe_allow_html=True,
            )



        st.markdown("#### Current records by node")

        selected_node = st.selectbox("View replica", [1, 2, 3], format_func=lambda n: f"Node {n}")

        state = safe_request(selected_node, {"action": "GET_STATE"})

        if state.get("ok"):

            include_deleted = st.checkbox("Include deleted records (tombstones)")
            search_term = st.text_input("Search by student ID, name or department")
            visible = state["records"] if include_deleted else [
                r for r in state["records"] if not r.get("deleted")
            ]
            if search_term.strip():
                query = search_term.strip().casefold()
                visible = [
                    record for record in visible
                    if query in record["student_id"].casefold()
                    or query in record["name"].casefold()
                    or query in record["department"].casefold()
                ]

            if visible:

                display_dataframe(pd.DataFrame([{

                    "Student ID": r["student_id"], "Name": r["name"],

                    "Department": r["department"], "Version clock": r["version_clock"],

                    "Origin node": r["version_node"], "Deleted": bool(r.get("deleted", 0)),
                    "Event ID": r.get("event_id") or "Legacy record",

                } for r in visible]), use_container_width=True, hide_index=True)

            else:

                st.info("No records match this search in the selected replica.")

        else:

            st.warning(f"Node {selected_node} is unavailable.")



communication_events = []
for node_id in (1, 2, 3):
    if not statuses[node_id].get("ok"):
        continue
    result = safe_request(node_id, {"action": "GET_EVENTS", "limit": 300})
    for event in result.get("events", []):
        communication_events.append({**event, "node_id": node_id})
communication_events.sort(
    key=lambda event: (
        int(event.get("clock_after") or event.get("lamport_clock") or 0),
        int(event.get("node_id") or 0),
        int(event.get("id") or 0),
    )
)


with tabs[1]:
    st.markdown("#### Inter-node communication events")
    st.caption(
        "Events are recorded by the receiving or sending node. Dashboard PING and state reads "
        "are passive and do not advance Lamport clocks."
    )
    event_nodes = st.multiselect("Filter nodes", [1, 2, 3], default=[1, 2, 3], key="communication_nodes")
    event_types = sorted({str(event.get("event_type", "Unknown")) for event in communication_events})
    selected_event_type = st.selectbox(
        "Filter event type",
        ["All"] + event_types,
        key="communication_type",
    )
    filtered_events = [
        event for event in communication_events
        if event.get("node_id") in event_nodes
        and (selected_event_type == "All" or event.get("event_type") == selected_event_type)
    ]
    if filtered_events:
        display_dataframe(
            pd.DataFrame(
                [
                    {
                        "Node": event.get("node_id"),
                        "Message ID": event.get("message_id") or "—",
                        "Sender": event.get("sender_id") or "—",
                        "Receiver": event.get("receiver_id") or "—",
                        "Message type": event.get("message_type") or event.get("event_type"),
                        "Event": event.get("event_type"),
                        "Clock before": event.get("clock_before", "—"),
                        "Lamport clock": event.get("clock_after") or event.get("lamport_clock"),
                        "Acknowledgement": event.get("ack_status") or "—",
                        "Wall time (display only)": event.get("created_at"),
                        "Description": event.get("description"),
                    }
                    for event in filtered_events
                ]
            ),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No communication events match the selected filters.")


with tabs[2]:
    st.markdown("#### Lamport clock progression")
    clock_rows = [
        {
            "Node": f"Node {node_id}",
            "Status": "ONLINE" if status.get("ok") else "OFFLINE",
            "Current Lamport clock": status.get("clock", "—"),
            "Active records": status.get("records", "—"),
            "Pending replications": status.get("pending_replications", "—"),
        }
        for node_id, status in statuses.items()
    ]
    display_dataframe(pd.DataFrame(clock_rows), use_container_width=True, hide_index=True)
    st.caption("The timeline is ordered by Lamport timestamp; tied timestamps are ordered by node and event ID.")

    latest_clocks = {node_id: 0 for node_id in (1, 2, 3)}
    timeline_rows = []
    for event_order, event in enumerate(communication_events, start=1):
        node_id = int(event.get("node_id", 0))
        if node_id not in latest_clocks:
            continue
        latest_clocks[node_id] = int(event.get("clock_after") or event.get("lamport_clock") or 0)
        timeline_rows.append(
            {
                "Event order": event_order,
                **{f"Node {key}": value for key, value in latest_clocks.items()},
            }
        )
    if timeline_rows:
        timeline = pd.DataFrame(timeline_rows)
        st.line_chart(
            timeline,
            x="Event order",
            y=["Node 1", "Node 2", "Node 3"],
            use_container_width=True,
        )
        display_dataframe(
            pd.DataFrame(
                [
                    {
                        "Order": index,
                        "Node": event.get("node_id"),
                        "Event": event.get("event_type"),
                        "Clock before": event.get("clock_before", "—"),
                        "Clock after": event.get("clock_after") or event.get("lamport_clock"),
                        "Sender": event.get("sender_id") or "—",
                        "Receiver": event.get("receiver_id") or "—",
                        "Message ID": event.get("message_id") or "—",
                    }
                    for index, event in enumerate(communication_events, start=1)
                ]
            ),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No recorded events are available to build the clock timeline.")
    st.latex(r"L_{\mathrm{receive}} := \max(L_{\mathrm{local}}, T_{\mathrm{message}}) + 1")
    st.caption("Wall-clock timestamps are shown only for display and never determine event ordering.")


with tabs[3]:
    st.markdown("#### Replica consistency")
    if replicas_converged:
        st.success("All three replicas contain identical record versions and deletion tombstones.")
    else:
        st.warning("The replicas are offline or their version/tombstone maps differ.")

    node_summary = []
    record_version_rows = []
    for node_id in (1, 2, 3):
        status = statuses[node_id]
        state = node_states[node_id]
        records = state.get("records", []) if state.get("ok") else []
        node_summary.append(
            {
                "Node": f"Node {node_id}",
                "Status": "ONLINE" if status.get("ok") else "OFFLINE",
                "Active records": sum(not row.get("deleted", 0) for row in records),
                "Tombstones": sum(bool(row.get("deleted", 0)) for row in records),
                "Highest version clock": max(
                    (int(row.get("version_clock", 0)) for row in records),
                    default=0,
                ),
                "Pending writes": status.get("pending_replications", "—"),
            }
        )
        for record in records:
            record_version_rows.append(
                {
                    "Node": f"Node {node_id}",
                    "Student ID": record["student_id"],
                    "Version clock": record["version_clock"],
                    "Version node": record["version_node"],
                    "Deleted": bool(record.get("deleted", 0)),
                    "Event ID": record.get("event_id") or "Legacy record",
                }
            )
    display_dataframe(pd.DataFrame(node_summary), use_container_width=True, hide_index=True)
    with st.expander("Record versions by node", expanded=False):
        if record_version_rows:
            display_dataframe(pd.DataFrame(record_version_rows), use_container_width=True, hide_index=True)
        else:
            st.info("No replica state is available.")

    st.markdown("#### Primary replication outbox")
    if replication_rows:
        display_dataframe(
            pd.DataFrame(
                [
                    {
                        "Event ID": row["event_id"],
                        "Target node": row["target_node_id"],
                        "Student ID": row["student_id"],
                        "Version": f"{row['version_clock']}:{row['version_node']}",
                        "Status": row["status"],
                        "Attempts": row["attempts"],
                        "Last error": row.get("last_error") or "—",
                        "Updated": row["updated_at"],
                    }
                    for row in replication_rows
                ]
            ),
            use_container_width=True,
            hide_index=True,
        )
    elif replication_response.get("ok"):
        st.info("The primary outbox has no replication entries yet.")
    else:
        st.warning("Replication outbox is unavailable because Node 1 is offline.")
    if statuses[1].get("ok") and pending_count:
        if st.button("Retry pending replications", type="primary"):
            retry_result = safe_request(
                1,
                {"action": "RETRY_PENDING", "limit": 20},
                timeout=20,
                retries=1,
            )
            if retry_result.get("ok"):
                failed_retries = sum(not item.get("ok") for item in retry_result.get("results", []))
                if failed_retries:
                    st.warning(
                        f"Retried {retry_result.get('retried', 0)} operation(s); "
                        f"{retry_result.get('remaining', 0)} still pending."
                    )
                else:
                    st.success(
                        f"Retried {retry_result.get('retried', 0)} operation(s); "
                        f"{retry_result.get('remaining', 0)} still pending."
                    )
            else:
                st.error(retry_result.get("error", "Could not retry pending replications."))
            st.rerun()


with tabs[4]:

    st.markdown("#### Replica recovery")

    st.write("Restart a replica that missed writes, then synchronize its records and tombstones from available peers.")

    recovery_node = st.selectbox("Node to recover", [2, 3], key="recovery_node")

    if st.button("Restart selected node"):
        restarted, message = restart_node(recovery_node)
        if restarted:
            st.success(message)
        else:
            st.error(message)
        st.rerun()

    if st.button("Synchronize selected node", type="primary"):

        target_status = get_status(recovery_node)

        if not target_status.get("ok"):

            st.error(f"Node {recovery_node} is offline. Start it first from the sidebar.")

        else:

            source_ids = [i for i in (1, 2, 3) if i != recovery_node and get_status(i).get("ok")]

            if not source_ids:

                st.error("No online source replica is available.")

            else:

                synced = 0

                errors = []

                for source_id in source_ids:

                    source_state = safe_request(source_id, {"action": "GET_STATE"})

                    if not source_state.get("ok"):

                        errors.append(f"Could not read Node {source_id}.")

                        continue

                    for record in source_state.get("records", []):

                        applied = safe_request(recovery_node, {

                            "action": "SYNC_APPLY", "record": record,

                            "sender_clock": source_state.get("clock", 0),
                            "sender_id": source_id,

                        })

                        if applied.get("ok") and applied.get("changed"):

                            synced += 1

                        elif not applied.get("ok"):

                            errors.append(applied.get("error", "sync failed"))

                target_state = safe_request(recovery_node, {"action": "GET_STATE"})
                if not target_state.get("ok"):
                    errors.append(f"Could not verify recovered Node {recovery_node}.")
                else:
                    target_signature = record_signature(target_state.get("records", []))
                    for source_id in source_ids:
                        verification = safe_request(source_id, {"action": "GET_STATE"})
                        if not verification.get("ok"):
                            errors.append(f"Could not verify Node {source_id} after recovery.")
                        elif record_signature(verification.get("records", [])) != target_signature:
                            errors.append(f"Node {source_id} still differs from recovered Node {recovery_node}.")

                    if statuses[1].get("ok"):
                        marked = safe_request(
                            1,
                            {
                                "action": "MARK_SYNCED",
                                "target_node_id": recovery_node,
                                "records": target_state.get("records", []),
                            },
                        )
                        if not marked.get("ok"):
                            errors.append(marked.get("error", "Could not acknowledge recovered versions."))
                    else:
                        errors.append("Node 1 is offline; primary outbox status could not be acknowledged.")

                if errors:

                    st.session_state.notice_type = "warning"
                    st.session_state.notice = "Recovery completed with warnings: " + "; ".join(errors[:3])

                else:

                    st.session_state.notice_type = "success"
                    st.session_state.notice = (
                        f"Recovery complete. {synced} record version(s) applied to "
                        f"Node {recovery_node}; all available peers agree."
                    )

                st.rerun()



    st.markdown("#### Failure simulation")

    st.write("Use the sidebar to stop Node 2, perform a write, restart Node 2, and synchronize it here.")

    st.warning("This primary-write design cannot accept writes while Node 1 is offline; available replicas remain readable.")



with tabs[5]:
    st.markdown("#### Guided failure and recovery demonstration")
    st.write(
        "Run real operations against the three local node processes: write and replicate a record, "
        "stop Node 2, update while it is offline, restart it, synchronize missed versions, and "
        "verify full replica convergence."
    )
    st.warning(
        "The demonstration creates one uniquely named DEMO record and leaves it in the databases. "
        "It does not delete or reset existing student data."
    )
    if st.button("Run guided demonstration", type="primary", use_container_width=True):
        with st.spinner("Running the live replication and recovery sequence..."):
            st.session_state.demo_steps = run_demo()
        st.rerun()
    demo_steps = st.session_state.get("demo_steps", [])
    if demo_steps:
        display_dataframe(pd.DataFrame(demo_steps), use_container_width=True, hide_index=True)
        failed_step = next((step for step in demo_steps if step["status"] == "Failed"), None)
        if failed_step:
            st.error(f"{failed_step['step']}: {failed_step['details']}")
        elif demo_steps[-1]["step"] == "Verify convergence":
            st.success("The guided demo completed and verified matching records, versions, and tombstones.")
    else:
        st.info("The demonstration is ready. Start all three nodes before running it.")


with tabs[6]:

    st.markdown("#### Project overview")
    st.write(
        "A three-process distributed student-record service. Node 1 coordinates writes; Nodes 2 and 3 "
        "maintain independent SQLite replicas. The Streamlit dashboard communicates with each node "
        "over framed TCP/JSON messages."
    )

    st.markdown("#### Lamport logical clock rules")

    st.latex(r"L := L + 1")

    st.write("A node advances its persistent clock for each local state-changing event.")

    st.latex(r"L := \max(L, T) + 1")

    st.write("On receive, a node sets its clock to the maximum of its current value and timestamp T, then increments it.")

    st.markdown("#### Replication flow")

    st.markdown("""

    1. Dashboard sends a write request to primary Node 1.

    2. Node 1 increments its clock, stores the version in its local SQLite database and creates an event ID.

    3. Node 1 sends the record and its Lamport timestamp to Nodes 2 and 3.

    4. Each receiving replica updates its clock using the receive rule, applies the newest record version and sends an acknowledgement.

    5. Failed acknowledgements remain in the durable primary outbox for inspection and retry.
    6. When a replica returns, recovery merges versions by (Lamport clock, node ID), including deletion tombstones.
    7. The dashboard compares complete record/version maps rather than record counts alone.

    """)

    st.markdown("#### Important limitations")

    st.info(
        "This is an academic prototype. It demonstrates message passing, persistent logical clocks, "
        "replication and recovery; it does not implement consensus, quorum commits, secure "
        "authentication or production-grade conflict resolution."
    )



st.markdown("<div style='text-align:center;color:#7c899a;padding:24px 0 8px;font-size:.8rem'>DISTRIBUTED SYSTEMS LAB · PYTHON · TCP SOCKETS · SQLITE · STREAMLIT</div>", unsafe_allow_html=True)
