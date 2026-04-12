"""
ui.py — All Streamlit UI rendering functions for the gBanker SQL Assistant.

Functions (called in order from app.py):
  inject_styles()        — global CSS
  render_top_bar()       — header bar with DB badge
  render_sidebar()       — DB selector, quick queries, stats
  render_chat_panel()    — left column: conversation + input form + query handler
  render_results_panel() — center column: results table + CSV download
  render_sql_panel()     — right column: SQL, logical plan, security checks
"""

import time
import streamlit as st


# ══════════════════════════════════════════════════════════════════════════════
#  STYLES
# ══════════════════════════════════════════════════════════════════════════════

def inject_styles() -> None:
    st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=Syne:wght@600;700;800&display=swap');

/* ── Global ─────────────────────────────────────────────────────────────── */
html, body, [class*="css"] { font-family: 'Syne', sans-serif; }
.stApp { background: #f5f0eb; color: #1a1714; }

/* Hide Streamlit default chrome */
#MainMenu, footer, header { visibility: hidden; }
.block-container { padding: 1.2rem 1.5rem 1rem; max-width: 100%; }

/* ── Top header bar ─────────────────────────────────────────────────────── */
.top-bar {
    display: flex; align-items: center; justify-content: space-between;
    background: #fffdf9; border: 1px solid #ddd6cc; border-radius: 10px;
    padding: 10px 20px; margin-bottom: 16px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.06);
}
.top-bar-logo { font-size: 20px; font-weight: 800; color: #1a1714; }
.top-bar-logo span { color: #3d3580; }
.db-badge {
    background: rgba(61,53,128,0.08); border: 1px solid rgba(61,53,128,0.2);
    border-radius: 6px; padding: 4px 12px; font-family: 'IBM Plex Mono', monospace;
    font-size: 11px; color: #3d3580;
}
.sec-badge {
    background: #eee9e2; border: 1px solid #ddd6cc; border-radius: 5px;
    padding: 4px 10px; font-family: 'IBM Plex Mono', monospace;
    font-size: 10px; color: #8a7f74;
}

/* ── Sidebar ────────────────────────────────────────────────────────────── */
[data-testid="stSidebarCollapseButton"],
[data-testid="stSidebarCollapsedControl"],
button[kind="header"] { display: none !important; }

[data-testid="stSidebar"] {
    background-color: #fffdf9 !important;
    border-right: 1px solid #ddd6cc;
}
[data-testid="stSidebar"] .stMarkdown p { color: #6b6059; font-size: 12px; }
[data-testid="stSidebar"] * { color: #1a1714 !important; }

[data-testid="stSidebar"] .stButton button {
    background: #eee9e2 !important; color: #1a1714 !important;
    border: 1px solid #ddd6cc !important; font-weight: 600 !important;
    text-align: left !important; font-size: 12px !important;
}
[data-testid="stSidebar"] .stButton button:hover {
    background: #e4ddd5 !important; border-color: #3d3580 !important;
    color: #3d3580 !important; opacity: 1 !important;
}

/* ── Chat bubbles ───────────────────────────────────────────────────────── */
.msg-user {
    background: #3d3580; color: #f5f0eb; font-weight: 600;
    border-radius: 10px 10px 2px 10px; padding: 10px 14px;
    margin: 6px 0 6px 60px; font-size: 13px; line-height: 1.5;
}
.msg-ai {
    background: #fffdf9; border: 1px solid #ddd6cc; color: #1a1714;
    border-radius: 2px 10px 10px 10px; padding: 10px 14px;
    margin: 6px 60px 6px 0; font-size: 13px; line-height: 1.55;
}
.msg-error {
    background: rgba(160,40,40,0.06); border: 1px solid rgba(160,40,40,0.18);
    color: #a02828; border-radius: 6px; padding: 10px 14px;
    margin: 6px 0; font-family: 'IBM Plex Mono', monospace; font-size: 12px;
}
.msg-role-user {
    text-align: right; font-size: 9px; color: #8a7f74;
    font-family: 'IBM Plex Mono', monospace; letter-spacing: 1px; margin-bottom: 2px;
}
.msg-role-ai {
    font-size: 9px; color: #3d3580;
    font-family: 'IBM Plex Mono', monospace; letter-spacing: 1px; margin-bottom: 2px;
}

/* ── SQL / Plan blocks ──────────────────────────────────────────────────── */
.sql-block {
    background: #fffdf9; border: 1px solid #ddd6cc; border-radius: 8px;
    padding: 14px; font-family: 'IBM Plex Mono', monospace; font-size: 12px;
    line-height: 1.8; color: #1a1714; overflow-x: auto; white-space: pre;
}
.plan-block {
    background: #fffdf9; border: 1px solid #ddd6cc; border-radius: 8px;
    padding: 12px 14px; margin-top: 10px;
}
.plan-row { display: flex; gap: 10px; margin-bottom: 5px; font-size: 11px; font-family: 'IBM Plex Mono', monospace; }
.plan-key { color: #8a7f74; min-width: 90px; }
.plan-val { color: #1a1714; }
.plan-val-accent { color: #3d3580; font-weight: 700; }

/* ── Security checks ────────────────────────────────────────────────────── */
.sec-check { display: flex; gap: 8px; align-items: center; margin-bottom: 5px; font-size: 11px; font-family: 'IBM Plex Mono', monospace; color: #6b6059; }
.chk-pass { background: rgba(61,53,128,0.08); color: #3d3580; border-radius: 3px; padding: 1px 5px; font-size: 9px; font-weight: 600; }
.chk-warn { background: rgba(160,110,0,0.08); color: #8a6000; border-radius: 3px; padding: 1px 5px; font-size: 9px; font-weight: 600; }
.chk-fail { background: rgba(160,40,40,0.08); color: #a02828; border-radius: 3px; padding: 1px 5px; font-size: 9px; font-weight: 600; }

/* ── Section label ──────────────────────────────────────────────────────── */
.section-label {
    font-size: 9px; font-family: 'IBM Plex Mono', monospace;
    color: #8a7f74; letter-spacing: 1.2px; text-transform: uppercase;
    margin-bottom: 8px; padding-bottom: 6px; border-bottom: 1px solid #ddd6cc;
}

/* ── Metric pills ───────────────────────────────────────────────────────── */
.metric-pill {
    background: rgba(61,53,128,0.07); border: 1px solid rgba(61,53,128,0.18);
    border-radius: 5px; padding: 4px 10px; font-family: 'IBM Plex Mono', monospace;
    font-size: 11px; color: #3d3580;
}
.metric-pill-dim {
    background: #eee9e2; border: 1px solid #ddd6cc; border-radius: 5px;
    padding: 4px 10px; font-family: 'IBM Plex Mono', monospace;
    font-size: 11px; color: #8a7f74;
}

/* ── Model badge ────────────────────────────────────────────────────────── */
.model-badge {
    background: rgba(61,53,128,0.07); border: 1px solid rgba(61,53,128,0.18);
    border-radius: 4px; padding: 2px 8px; font-family: 'IBM Plex Mono', monospace;
    font-size: 10px; color: #3d3580;
}

/* ── Dataframe ──────────────────────────────────────────────────────────── */
[data-testid="stDataFrame"] {
    border: 1px solid #ddd6cc !important;
    border-radius: 8px !important;
    overflow: hidden !important;
}
[data-testid="stDataFrame"] > div { overflow-x: auto !important; }

[role="tooltip"], [role="menu"] {
    background: #fffdf9 !important;
    color: #1a1714 !important;
    border: 1px solid #ddd6cc !important;
}

/* ── Misc Streamlit components ──────────────────────────────────────────── */
[data-testid="stVerticalBlockBorderWrapper"] {
    background: #faf6f1 !important;
    border: 1px solid #ddd6cc !important;
    border-radius: 10px !important;
}
.stTextInput input, .stTextArea textarea {
    background: #fffdf9 !important; border: 1px solid #ccc4b8 !important;
    color: #1a1714 !important; border-radius: 8px !important;
    font-family: 'Syne', sans-serif !important;
}
.stTextInput input::placeholder { color: #b0a89e !important; }
.stTextInput input:focus, .stTextArea textarea:focus {
    border-color: #3d3580 !important;
    box-shadow: 0 0 0 2px rgba(61,53,128,0.1) !important;
}
.stButton button {
    background: #3d3580 !important; color: #f5f0eb !important;
    font-weight: 700 !important; border: none !important;
    border-radius: 8px !important; font-family: 'Syne', sans-serif !important;
    transition: opacity 0.15s !important;
}
.stButton button:hover { opacity: 0.85 !important; }
[data-testid="stDownloadButton"] button {
    background: #eee9e2 !important; color: #1a1714 !important;
    border: 1px solid #ddd6cc !important; font-weight: 600 !important;
    width: 100% !important;
}
[data-testid="stDownloadButton"] button:hover { background: #e4ddd5 !important; opacity: 1 !important; }
[data-testid="stExpander"] {
    background: #fffdf9 !important; border: 1px solid #ddd6cc !important;
    border-radius: 8px !important;
}
[data-testid="stExpander"] summary { color: #1a1714 !important; }
[data-testid="stSelectbox"] > div > div {
    background: #fffdf9 !important; border-color: #ccc4b8 !important; color: #1a1714 !important;
}
.stRadio label { color: #6b6059 !important; font-size: 12px !important; }
[data-testid="stCode"] {
    background: #fffdf9 !important; border: 1px solid #ddd6cc !important; border-radius: 8px !important;
}
[data-testid="stCode"] code { color: #1a1714 !important; background: transparent !important; }
[data-testid="stCode"] pre { background: #fffdf9 !important; }
[data-testid="stSpinner"] p { color: #3d3580 !important; }
[data-testid="stAlert"] { border-radius: 8px !important; }
[data-testid="stForm"] { background: transparent !important; border: none !important; padding: 0 !important; }
.stFormSubmitButton button {
    background: #3d3580 !important; color: #f5f0eb !important;
    font-weight: 700 !important; border: none !important;
    border-radius: 8px !important; width: 100% !important;
}
.stFormSubmitButton button:hover { opacity: 0.85 !important; color: #f5f0eb !important; }

/* ── Scrollbar ──────────────────────────────────────────────────────────── */
::-webkit-scrollbar { width: 5px; height: 5px; }
::-webkit-scrollbar-track { background: #f5f0eb; }
::-webkit-scrollbar-thumb { background: #ccc4b8; border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: #b0a89e; }
</style>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
#  TOP BAR
# ══════════════════════════════════════════════════════════════════════════════

def render_top_bar(pipeline) -> None:
    active_db = st.session_state.get("active_db")
    db_label  = active_db if active_db else "Not connected"
    tbl_count = pipeline["allowed_table_count"](active_db) if (pipeline and active_db) else 0

    st.markdown(f"""
<div class="top-bar">
  <div class="top-bar-logo">🏦 g<span>Banker</span> <span style="color:#4b5563;font-weight:400;font-size:14px">SQL Assistant</span></div>
  <div style="display:flex;gap:10px;align-items:center">
    <div class="db-badge">{'🟢 ' + db_label if pipeline else '🔴 Disconnected'}</div>
    <div class="sec-badge">🔒 {tbl_count} tables · Schema-only</div>
  </div>
</div>
""", unsafe_allow_html=True)

    if st.session_state.pipeline_error:
        st.error(f"⚠️ Pipeline init failed: {st.session_state.pipeline_error}\n\nCheck your `.env` file and DB connection.")
        st.stop()


# ══════════════════════════════════════════════════════════════════════════════
#  SIDEBAR
# ══════════════════════════════════════════════════════════════════════════════

def render_sidebar(pipeline) -> None:
    with st.sidebar:

        # ── Database connection panel ──────────────────────────────────────────
        st.markdown('<div class="section-label">🗄 Database</div>', unsafe_allow_html=True)

        if st.session_state.available_dbs:
            selected = st.selectbox(
                "Select database:",
                options=st.session_state.available_dbs,
                index=(
                    st.session_state.available_dbs.index(st.session_state.active_db)
                    if st.session_state.active_db in st.session_state.available_dbs
                    else 0
                ),
                key="db_selector",
                label_visibility="collapsed",
            )

            already_connected = pipeline and pipeline["is_db_connected"](selected)
            if already_connected:
                st.markdown(
                    f'<div class="sec-check"><span class="chk-pass">✓</span> '
                    f'Connected · {pipeline["allowed_table_count"](selected)} tables</div>',
                    unsafe_allow_html=True,
                )

            connect_label = "✓ Switch DB" if st.session_state.active_db else "Connect →"
            if st.button(connect_label, use_container_width=True, key="btn_connect_db"):
                with st.spinner(f"Loading {selected}…"):
                    result = pipeline["connect_to_db"](selected)
                if result is True:
                    st.session_state.active_db    = selected
                    st.session_state.last_sql     = ""
                    st.session_state.last_df      = None
                    st.session_state.last_plan    = {}
                    st.session_state.chat_history = []
                    st.rerun()
                else:
                    st.error(f"Connection failed: {result}")

            if st.button("↻ Refresh DB List", use_container_width=True, key="btn_refresh_dbs"):
                st.session_state.available_dbs = pipeline["list_databases"]()
                st.rerun()

        else:
            st.warning("No databases found on server.")

        st.markdown("---")

        # ── Quick queries ──────────────────────────────────────────────────────
        st.markdown('<div class="section-label">⚡ Quick Queries</div>', unsafe_allow_html=True)

        suggestions = [
            "Top 10 borrowers by loan amount",
            "Show outstanding loans with member details",
            "Total loans per branch",
            "Overdue loans count",
            "Monthly loan disbursement total",
            "Members with no savings",
            "Show closed loans",
            "Loan recovery rate per branch",
            "Weekly overdue count per branch",
            "Top 5 borrowers with highest outstanding",
        ]
        for s in suggestions:
            if st.button(s, key=f"sug_{s}", use_container_width=True):
                st.session_state.suggestion_clicked = s
                st.rerun()

        st.markdown("---")

        # ── Security status ────────────────────────────────────────────────────
        st.markdown('<div class="section-label">🔒 Security Status</div>', unsafe_allow_html=True)
        st.markdown("""
<div class="sec-check"><span class="chk-pass">✓</span> No raw data to LLM</div>
<div class="sec-check"><span class="chk-pass">✓</span> Schema-only context</div>
<div class="sec-check"><span class="chk-pass">✓</span> Table allowlist enforced</div>
<div class="sec-check"><span class="chk-pass">✓</span> Verbose logging off</div>
<div class="sec-check"><span class="chk-pass">✓</span> .env credentials only</div>
""", unsafe_allow_html=True)

        st.markdown("---")

        # ── Model chain ────────────────────────────────────────────────────────
        st.markdown('<div class="section-label">🤖 Model Chain</div>', unsafe_allow_html=True)
        st.markdown("""
<div style="font-family:'IBM Plex Mono',monospace;font-size:10px;color:#6b7280;line-height:1.8">
1. Gemini 2.5 Flash<br>2. Groq llama-3.3-70b<br>3. Gemini 2.5 Flash-Lite
</div>
""", unsafe_allow_html=True)

        st.markdown("---")

        # ── Session stats ──────────────────────────────────────────────────────
        st.markdown('<div class="section-label">📊 Session Stats</div>', unsafe_allow_html=True)
        q_count = len([m for m in st.session_state.chat_history if m["role"] == "user"])
        st.markdown(
            f'<div style="font-family:\'IBM Plex Mono\',monospace;font-size:11px;color:#6b7280">'
            f'Queries this session: <span style="color:#00e5a0">{q_count}</span></div>',
            unsafe_allow_html=True,
        )

        if st.button("🗑 Clear Chat", use_container_width=True):
            st.session_state.chat_history = []
            st.session_state.last_sql     = ""
            st.session_state.last_plan    = {}
            st.session_state.last_df      = None
            st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
#  CHAT PANEL  (left column)
# ══════════════════════════════════════════════════════════════════════════════

def render_chat_panel(pipeline) -> None:
    st.markdown('<div class="section-label">💬 Conversation</div>', unsafe_allow_html=True)

    # ── Message history ────────────────────────────────────────────────────────
    chat_container = st.container(height=480)
    with chat_container:
        if not st.session_state.chat_history:
            st.markdown("""
<div class="msg-ai">
  Hello! I'm your secured gBanker SQL assistant.<br><br>
  Ask me anything about loans, members, savings, branches, or staff.
  I'll generate T-SQL and show you the results — without sending your data anywhere.
</div>
""", unsafe_allow_html=True)

        for msg in st.session_state.chat_history:
            if msg["role"] == "user":
                st.markdown(
                    f'<div class="msg-role-user">YOU</div>'
                    f'<div class="msg-user">{msg["content"]}</div>',
                    unsafe_allow_html=True,
                )
            elif msg["role"] == "error":
                st.markdown(
                    f'<div class="msg-error">⚠️ {msg["content"]}</div>',
                    unsafe_allow_html=True,
                )
            else:
                model_tag = (
                    f'<span class="model-badge">{msg.get("model","")}</span>'
                    if msg.get("model") else ""
                )
                elapsed_tag = (
                    f'<span style="color:#4b5563;font-size:9px;font-family:\'IBM Plex Mono\',monospace">'
                    f' · {msg.get("elapsed","")}s</span>'
                    if msg.get("elapsed") else ""
                )
                st.markdown(
                    f'<div class="msg-role-ai">gBANKER AI {model_tag}{elapsed_tag}</div>'
                    f'<div class="msg-ai">{msg["content"]}</div>',
                    unsafe_allow_html=True,
                )

    # ── Input form ─────────────────────────────────────────────────────────────
    prefill = st.session_state.suggestion_clicked
    st.session_state.suggestion_clicked = ""

    with st.form(key="chat_form", clear_on_submit=True):
        user_input = st.text_input(
            "", value=prefill, placeholder="Ask a banking question…",
            label_visibility="collapsed",
        )
        submitted = st.form_submit_button("Send ➤", use_container_width=True)

    # ── Query handler ──────────────────────────────────────────────────────────
    if submitted and user_input.strip() and pipeline:
        if not st.session_state.active_db:
            st.warning("⚠️ Please select and connect to a database first.")
            st.stop()

        active_db = st.session_state.active_db
        query     = user_input.strip()
        st.session_state.chat_history.append({"role": "user", "content": query})

        with st.spinner("🔄 Generating SQL…"):
            t0 = time.time()
            sql, plan, model_or_err = pipeline["generate_sql"](query, db_name=active_db)
            elapsed = f"{time.time() - t0:.2f}"

        if sql is None:
            st.session_state.chat_history.append({"role": "error", "content": model_or_err})
            st.session_state.last_sql  = ""
            st.session_state.last_plan = {}
            st.session_state.last_df   = None
        else:
            df, exec_err = None, None
            try:
                df = pipeline["execute_query"](sql, db_name=active_db)
            except Exception as e:
                exec_err = str(e)

            if exec_err:
                reply = f"SQL generated successfully but execution failed: {exec_err}"
                st.session_state.chat_history.append({"role": "error", "content": reply})
            else:
                reply = f"Found <strong>{len(df)}</strong> row(s). Query executed successfully."
                st.session_state.chat_history.append({
                    "role": "ai", "content": reply,
                    "sql": sql, "plan": plan, "df": df,
                    "model": model_or_err, "elapsed": elapsed,
                })

            st.session_state.last_sql     = sql
            st.session_state.last_plan    = plan
            st.session_state.last_df      = df
            st.session_state.last_model   = model_or_err
            st.session_state.last_elapsed = elapsed

        st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
#  RESULTS PANEL  (center column)
# ══════════════════════════════════════════════════════════════════════════════

def render_results_panel(pipeline) -> None:
    df        = st.session_state.last_df
    row_count = len(df) if df is not None else 0
    elapsed   = st.session_state.last_elapsed

    meta_html = ""
    if df is not None:
        meta_html = f'<span class="metric-pill">⚡ {row_count} row{"s" if row_count != 1 else ""}</span>'
        if elapsed:
            meta_html += f'<span class="metric-pill-dim">{elapsed}s</span>'

    st.markdown(
        f'<div class="section-label">📋 Query Results &nbsp; {meta_html}</div>',
        unsafe_allow_html=True,
    )

    if df is None:
        st.markdown("""
<div style="display:flex;flex-direction:column;align-items:center;justify-content:center;
            height:460px;gap:12px;color:#4b5563;text-align:center">
  <div style="font-size:40px">⚡</div>
  <div style="font-weight:700;font-size:15px;color:#6b7280">Ready to query</div>
  <div style="font-family:'IBM Plex Mono',monospace;font-size:11px">Ask a question in natural language</div>
</div>
""", unsafe_allow_html=True)
    else:
        st.dataframe(df, use_container_width=True, height=420, hide_index=True)

        csv = df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="⬇️ Download CSV",
            data=csv,
            file_name="gbanker_results.csv",
            mime="text/csv",
            use_container_width=True,
        )

        if st.session_state.last_sql:
            with st.expander("💾 Save as Verified Query"):
                vq_label = st.text_input("Label for this query:", key="vq_label")
                if st.button("Save", key="save_vq"):
                    if vq_label.strip():
                        pipeline["save_verified_query"](vq_label.strip(), st.session_state.last_sql)
                        st.success(f"✅ Saved: '{vq_label.strip()}'")


# ══════════════════════════════════════════════════════════════════════════════
#  SQL PANEL  (right column)
# ══════════════════════════════════════════════════════════════════════════════

def render_sql_panel() -> None:
    sql  = st.session_state.last_sql
    plan = st.session_state.last_plan

    # ── Generated SQL ──────────────────────────────────────────────────────────
    st.markdown('<div class="section-label">&lt;/&gt; Generated SQL</div>', unsafe_allow_html=True)

    if not sql:
        st.markdown("""
<div class="sql-block" style="color:#4b5563;height:200px">-- SQL will appear here
-- after your first query</div>
""", unsafe_allow_html=True)
    else:
        st.code(sql, language="sql", line_numbers=True)

    # ── Logical plan ───────────────────────────────────────────────────────────
    if plan:
        st.markdown(
            '<div class="section-label" style="margin-top:12px">📋 Logical Plan</div>',
            unsafe_allow_html=True,
        )
        base  = plan.get("base_table", "—")
        joins = [j.get("table") if isinstance(j, dict) else j for j in plan.get("joins", [])]
        agg   = plan.get("aggregation") or "none"
        grpby = plan.get("group_by", [])
        flts  = plan.get("filters", [])

        st.markdown(f"""
<div class="plan-block">
  <div class="plan-row"><span class="plan-key">base_table</span><span class="plan-val-accent">{base}</span></div>
  <div class="plan-row"><span class="plan-key">joins</span><span class="plan-val">{', '.join(joins) if joins else 'none'}</span></div>
  <div class="plan-row"><span class="plan-key">aggregation</span><span class="plan-val">{agg}</span></div>
  <div class="plan-row"><span class="plan-key">group_by</span><span class="plan-val">{', '.join(grpby) if grpby else 'none'}</span></div>
  <div class="plan-row"><span class="plan-key">filters</span><span class="plan-val">{', '.join(flts) if flts else 'none'}</span></div>
</div>
""", unsafe_allow_html=True)

    # ── Model badge ────────────────────────────────────────────────────────────
    if st.session_state.last_model:
        st.markdown(
            f'<div style="margin-top:10px"><span class="model-badge">🤖 {st.session_state.last_model}</span></div>',
            unsafe_allow_html=True,
        )

    # ── Security checks ────────────────────────────────────────────────────────
    st.markdown(
        '<div class="section-label" style="margin-top:16px">🔒 Security</div>',
        unsafe_allow_html=True,
    )
    query_status = ("chk-pass", "✓", "Query validated") if sql else ("chk-warn", "…", "Awaiting query")
    st.markdown(f"""
<div class="sec-check"><span class="chk-pass">✓</span> No raw data to LLM</div>
<div class="sec-check"><span class="chk-pass">✓</span> Schema-only context</div>
<div class="sec-check"><span class="chk-pass">✓</span> Allowlist enforced</div>
<div class="sec-check"><span class="chk-pass">✓</span> .env credentials</div>
<div class="sec-check"><span class="{query_status[0]}">{query_status[1]}</span> {query_status[2]}</div>
""", unsafe_allow_html=True)
