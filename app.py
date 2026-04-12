"""
gBanker SQL Assistant — Streamlit entry point.
Run: streamlit run app.py
"""

import streamlit as st

# ── Page config (must be the very first Streamlit call) ───────────────────────
st.set_page_config(
    page_title="ggBanker SQL Assistant",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

from pipeline import init_pipeline
from ui import (
    inject_styles,
    render_top_bar,
    render_sidebar,
    render_chat_panel,
    render_results_panel,
    render_sql_panel,
)

# ── Styles ─────────────────────────────────────────────────────────────────────
inject_styles()

# ── Session state ──────────────────────────────────────────────────────────────
defaults = {
    "chat_history":       [],
    "last_sql":           "",
    "last_plan":          {},
    "last_df":            None,
    "last_model":         "",
    "last_elapsed":       "",
    "suggestion_clicked": "",
    "pipeline_error":     "",
    "available_dbs":      [],
    "active_db":          None,
    "db_connecting":      False,
}
for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val

# ── Pipeline init ──────────────────────────────────────────────────────────────
pipeline = None
try:
    pipeline = init_pipeline()
    st.session_state.pipeline_error = ""
except Exception as e:
    st.session_state.pipeline_error = str(e)

if pipeline and not st.session_state.available_dbs:
    dbs = pipeline["list_databases"]()
    if dbs:
        st.session_state.available_dbs = dbs
    else:
        st.session_state.pipeline_error = "Connected to server but no user databases found."

# ── Top bar ────────────────────────────────────────────────────────────────────
render_top_bar(pipeline)

# ── Sidebar ────────────────────────────────────────────────────────────────────
render_sidebar(pipeline)

# ── Main layout — 3 columns ────────────────────────────────────────────────────
col_chat, col_results, col_sql = st.columns([1.1, 1.7, 1.2], gap="small")

with col_chat:
    render_chat_panel(pipeline)

with col_results:
    render_results_panel(pipeline)

with col_sql:
    render_sql_panel()
