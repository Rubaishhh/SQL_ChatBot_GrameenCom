"""
gBanker SQL Assistant — Streamlit Web App
Run: streamlit run app.py
"""

import os
import re
import json
import logging
import time
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

# ── Page config (must be first Streamlit call) ─────────────────────────────────
st.set_page_config(
    page_title="gBanker SQL Assistant",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Load .env ──────────────────────────────────────────────────────────────────
load_dotenv(override=True)

# ── Disable verbose logging ────────────────────────────────────────────────────
for logger_name in ["groq", "langchain", "langchain_core", "langchain_community", "httpx"]:
    logging.getLogger(logger_name).setLevel(logging.WARNING)

# ── CSS ────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=Syne:wght@600;700;800&display=swap');

/* Global */
html, body, [class*="css"] { font-family: 'Syne', sans-serif; }
.stApp { background: #f5f0eb; color: #1a1714; }

/* Hide Streamlit default chrome */
#MainMenu, footer, header { visibility: hidden; }
.block-container { padding: 1.2rem 1.5rem 1rem; max-width: 100%; }

/* Top header bar */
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

/* Sidebar */
[data-testid="stSidebar"] {
    background: #fffdf9 !important; border-right: 1px solid #ddd6cc;
}
[data-testid="stSidebar"] .stMarkdown p { color: #6b6059; font-size: 12px; }
[data-testid="stSidebar"] * { color: #1a1714 !important; }

/* Sidebar buttons override */
[data-testid="stSidebar"] .stButton button {
    background: #eee9e2 !important; color: #1a1714 !important;
    border: 1px solid #ddd6cc !important; font-weight: 600 !important;
    text-align: left !important; font-size: 12px !important;
}
[data-testid="stSidebar"] .stButton button:hover {
    background: #e4ddd5 !important; border-color: #3d3580 !important;
    color: #3d3580 !important; opacity: 1 !important;
}

/* Chat bubbles */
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

/* SQL block */
.sql-block {
    background: #fffdf9; border: 1px solid #ddd6cc; border-radius: 8px;
    padding: 14px; font-family: 'IBM Plex Mono', monospace; font-size: 12px;
    line-height: 1.8; color: #1a1714; overflow-x: auto; white-space: pre;
}

/* Plan block */
.plan-block {
    background: #fffdf9; border: 1px solid #ddd6cc; border-radius: 8px;
    padding: 12px 14px; margin-top: 10px;
}
.plan-row { display: flex; gap: 10px; margin-bottom: 5px; font-size: 11px; font-family: 'IBM Plex Mono', monospace; }
.plan-key { color: #8a7f74; min-width: 90px; }
.plan-val { color: #1a1714; }
.plan-val-accent { color: #3d3580; font-weight: 700; }

/* Sec checks */
.sec-check { display: flex; gap: 8px; align-items: center; margin-bottom: 5px; font-size: 11px; font-family: 'IBM Plex Mono', monospace; color: #6b6059; }
.chk-pass { background: rgba(61,53,128,0.08); color: #3d3580; border-radius: 3px; padding: 1px 5px; font-size: 9px; font-weight: 600; }
.chk-warn { background: rgba(160,110,0,0.08); color: #8a6000; border-radius: 3px; padding: 1px 5px; font-size: 9px; font-weight: 600; }
.chk-fail { background: rgba(160,40,40,0.08); color: #a02828; border-radius: 3px; padding: 1px 5px; font-size: 9px; font-weight: 600; }

/* Section label */
.section-label {
    font-size: 9px; font-family: 'IBM Plex Mono', monospace;
    color: #8a7f74; letter-spacing: 1.2px; text-transform: uppercase;
    margin-bottom: 8px; padding-bottom: 6px; border-bottom: 1px solid #ddd6cc;
}

/* Metric pills */
.metric-row { display: flex; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; }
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

/* Model badge */
.model-badge {
    background: rgba(61,53,128,0.07); border: 1px solid rgba(61,53,128,0.18);
    border-radius: 4px; padding: 2px 8px; font-family: 'IBM Plex Mono', monospace;
    font-size: 10px; color: #3d3580;
}

/* Streamlit dataframe - FORCE WHITE BACKGROUND */
[data-testid="stDataFrame"] { 
    border: 1px solid #ddd6cc !important; 
    border-radius: 8px !important;
    background: white !important;
}

/* All dataframe elements background */
[data-testid="stDataFrame"] * {
    background: white !important;
    color: #1a1714 !important;
}

/* Dataframe cells text - EXPLICIT */
[data-testid="stDataFrame"] tbody td {
    color: #1a1714 !important;
    background: white !important;
    border-color: #e5e7eb !important;
}

[data-testid="stDataFrame"] tbody tr {
    background: white !important;
}

[data-testid="stDataFrame"] tbody tr:hover {
    background: #f9fafb !important;
}

/* Header cells - light background */
[data-testid="stDataFrame"] thead {
    background: #f3f4f6 !important;
}

[data-testid="stDataFrame"] thead th {
    background: #f3f4f6 !important;
    color: #1a1714 !important;
    border-color: #e5e7eb !important;
}

/* Table container */
[data-testid="stDataFrame"] > div {
    background: white !important;
}

/* Arrow table wrapper */
[data-testid="stArrowTable"] {
    background: white !important;
}

/* Streamlit table specific */
.stDataFrame {
    background: white !important;
}

/* Table hover menu/popover visibility */
[role="tooltip"],
[role="menu"] {
    background: #fffdf9 !important;
    color: #1a1714 !important;
    border: 1px solid #ddd6cc !important;
}

/* Chat scroll container */
[data-testid="stVerticalBlockBorderWrapper"] {
    background: #faf6f1 !important;
    border: 1px solid #ddd6cc !important;
    border-radius: 10px !important;
}

/* Input */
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

/* Main send button */
.stButton button {
    background: #3d3580 !important; color: #f5f0eb !important;
    font-weight: 700 !important; border: none !important;
    border-radius: 8px !important; font-family: 'Syne', sans-serif !important;
    transition: opacity 0.15s !important;
}
.stButton button:hover { opacity: 0.85 !important; }

/* Download button */
[data-testid="stDownloadButton"] button {
    background: #eee9e2 !important; color: #1a1714 !important;
    border: 1px solid #ddd6cc !important; font-weight: 600 !important;
}
[data-testid="stDownloadButton"] button:hover {
    background: #e4ddd5 !important; opacity: 1 !important;
}

/* Expander */
[data-testid="stExpander"] {
    background: #fffdf9 !important; border: 1px solid #ddd6cc !important;
    border-radius: 8px !important;
}
[data-testid="stExpander"] summary { color: #1a1714 !important; }

/* Suggestion chips */
.chip-row { display: flex; flex-wrap: wrap; gap: 7px; margin: 10px 0 14px; }
.chip {
    background: #eee9e2; border: 1px solid #ddd6cc; border-radius: 5px;
    padding: 5px 11px; font-family: 'IBM Plex Mono', monospace; font-size: 10px;
    color: #6b6059; cursor: pointer; transition: all 0.15s; display: inline-block;
}

/* Divider */
hr { border-color: #ddd6cc !important; }

/* Streamlit form */
[data-testid="stForm"] {
    background: transparent !important;
    border: none !important;
    padding: 0 !important;
}

/* Selectbox / radio */
[data-testid="stSelectbox"] > div > div {
    background: #fffdf9 !important; border-color: #ccc4b8 !important; color: #1a1714 !important;
}
.stRadio label { color: #6b6059 !important; font-size: 12px !important; }

/* Code block (st.code) */
[data-testid="stCode"] {
    background: #fffdf9 !important;
    border: 1px solid #ddd6cc !important;
    border-radius: 8px !important;
}
[data-testid="stCode"] code { color: #1a1714 !important; background: transparent !important; }
[data-testid="stCode"] pre { background: #fffdf9 !important; }

/* Spinner */
[data-testid="stSpinner"] p { color: #3d3580 !important; }

/* Success / info / warning messages */
[data-testid="stAlert"] { border-radius: 8px !important; }

/* Scrollbar */
::-webkit-scrollbar { width: 5px; height: 5px; }
::-webkit-scrollbar-track { background: #f5f0eb; }
::-webkit-scrollbar-thumb { background: #ccc4b8; border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: #b0a89e; }

/* ── FIX: Dataframe table background ── */
[data-testid="stDataFrame"] > div {
    background: #fffdf9 !important;
}
iframe[data-testid="stDataFrameResizable"] {
    background: #fffdf9 !important;
}
.stDataFrame { background: #fffdf9 !important; }

/* ── FIX: Horizontal scroll on table ── */
[data-testid="stDataFrame"] > div {
    overflow-x: auto !important;
}

/* ── FIX: Send button text visible ── */
.stFormSubmitButton button {
    background: #3d3580 !important;
    color: #f5f0eb !important;
    font-weight: 700 !important;
    border: none !important;
    border-radius: 8px !important;
    width: 100% !important;
}
.stFormSubmitButton button:hover {
    opacity: 0.85 !important;
    color: #f5f0eb !important;
}

/* ── FIX: Download CSV button ── */
[data-testid="stDownloadButton"] button {
    background: #eee9e2 !important;
    color: #1a1714 !important;
    border: 1px solid #ddd6cc !important;
    font-weight: 600 !important;
    width: 100% !important;
}
            
            
            </style>
""", unsafe_allow_html=True)



# ══════════════════════════════════════════════════════════════════════════════
#  CACHED INITIALISATION — runs once per session
# ══════════════════════════════════════════════════════════════════════════════

@st.cache_resource(show_spinner="🔧 Loading gBanker pipeline…")
def init_pipeline():
    """
    Heavy one-time init: imports, DB connection, vectorstore.
    Cached by Streamlit so reloads are instant.
    """
    import tiktoken
    from rapidfuzz import process, fuzz
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_community.utilities import SQLDatabase
    from langchain_core.output_parsers import StrOutputParser
    from langchain_groq import ChatGroq
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langchain_community.vectorstores import FAISS
    from langchain_huggingface import HuggingFaceEmbeddings
    from sqlalchemy import create_engine, inspect

    # ── Credentials ──────────────────────────────────────────────────────────
    GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
    DB_SERVER      = os.getenv("DB_SERVER", "localhost")
    DB_NAME        = os.getenv("DB_NAME")
    DB_DRIVER      = os.getenv("DB_DRIVER", "ODBC+Driver+17+for+SQL+Server")
    DB_URI         = f"mssql+pyodbc://@{DB_SERVER}/{DB_NAME}?driver={DB_DRIVER}&trusted_connection=yes"

    os.makedirs("cache", exist_ok=True)
    TABLE_CACHE_FILE = "cache/allowed_tables.json"
    VECTORSTORE_PATH = "cache/faiss_index"
    QUERY_LOG_FILE   = "cache/verified_queries.json"

    # ── Toggles ───────────────────────────────────────────────────────────────
    USE_LOGICAL_PLAN = True
    EMBED_TOKEN_LIMIT = 1800

    # ── Token counter ─────────────────────────────────────────────────────────
    def count_tokens(text):
        try:
            enc = tiktoken.get_encoding("cl100k_base")
            return len(enc.encode(text))
        except Exception:
            return len(text.split()) * 4 // 3

    # ── LLM ───────────────────────────────────────────────────────────────────
    _exhausted_models = set()
    candidates = [
        {"name": "Gemini 2.5 Flash",      "provider": "gemini", "model": "gemini-2.5-flash"},
        {"name": "Groq (llama-3.3-70b)",   "provider": "groq"},
        {"name": "Gemini 2.5 Flash-Lite",  "provider": "gemini", "model": "gemini-2.5-flash-lite"},
    ]

    def get_sql_llm():
        for c in candidates:
            if c["name"] in _exhausted_models:
                continue
            if c["provider"] == "groq":
                return ChatGroq(model="llama-3.3-70b-versatile",
                                api_key=os.getenv("GROQ_API_KEY"), temperature=0), c["name"]
            else:
                return ChatGoogleGenerativeAI(model=c["model"],
                                              google_api_key=GOOGLE_API_KEY, temperature=0), c["name"]
        return None, None

    # ── Table discovery ───────────────────────────────────────────────────────
    BAD_PREFIXES = ("tmp", "temp", "rpt", "wp", "zz", "pro",
                    "tmprecon", "tmpvoucher", "test", "bak", "backup", "old", "arch")

    def _has_bad_prefix(name):
        return any(name.lower().startswith(p) for p in BAD_PREFIXES)

    def _load_table_cache():
        if os.path.exists(TABLE_CACHE_FILE):
            with open(TABLE_CACHE_FILE) as f:
                return json.load(f)
        return {}

    def _save_table_cache(data):
        with open(TABLE_CACHE_FILE, "w") as f:
            json.dump(data, f, indent=2)

    def discover_allowed_tables():
        engine    = create_engine(DB_URI)
        inspector = inspect(engine)
        all_tables = inspector.get_table_names()
        total = len(all_tables)
        cache = _load_table_cache()
        if ("allowed_tables" in cache and cache.get("db_table_count") == total):
            return sorted(cache["allowed_tables"])
        allowed  = [t for t in all_tables if not _has_bad_prefix(t)]
        allowed  = sorted(allowed)
        _save_table_cache({"db_table_count": total, "allowed_tables": allowed,
                           "excluded_tables": [t for t in all_tables if _has_bad_prefix(t)],
                           "overrides": {"force_include": [], "force_exclude": []}})
        return allowed

    ALLOWED_TABLES = discover_allowed_tables()
    db = SQLDatabase.from_uri(DB_URI, sample_rows_in_table_info=0, include_tables=ALLOWED_TABLES)

    # ── Schema helpers ────────────────────────────────────────────────────────
    NOISE_COLUMNS = {"createuser","createdate","recorddate","username","updateuser",
                     "updatedate","modifyuser","modifydate","isactive","isdeleted",
                     "rowversion","timestamp"}

    def _prune_schema_text(schema_text):
        pruned = []
        for line in schema_text.split("\n"):
            if line.strip().startswith("-"):
                col_name = line.strip().lstrip("- ").split(" ")[0].lower()
                if col_name in NOISE_COLUMNS:
                    continue
            pruned.append(line)
        return "\n".join(pruned)

    _schema_cache = [None]

    def get_schema(_=None):
        if _schema_cache[0]:
            return _schema_cache[0]
        tables = db.get_usable_table_names()
        schema_text = ""
        for table in tables:
            columns = db._inspector.get_columns(table)
            schema_text += f"\nTable: {table}\nColumns:\n"
            for col in columns:
                schema_text += f"- {col['name']} ({str(col['type'])})\n"
        _schema_cache[0] = schema_text
        return schema_text

    def get_table_columns(table_name):
        try:
            return [col["name"] for col in db._inspector.get_columns(table_name)]
        except Exception:
            return []

    def get_table_schemas_text():
        tables = db.get_usable_table_names()
        result = []
        for table in tables:
            try:
                columns = db._inspector.get_columns(table)
                text = f"Table: {table}\nColumns:\n"
                for col in columns:
                    text += f"  - {col['name']} ({str(col['type'])})\n"
            except Exception:
                text = f"Table: {table}\n(schema unavailable)\n"
            result.append(text)
        return result

    # ── Vectorstore ───────────────────────────────────────────────────────────
    def _truncate_for_embedding(table_name, schema_text):
        if count_tokens(schema_text) <= EMBED_TOKEN_LIMIT:
            return schema_text
        lines = [l for l in schema_text.split("\n") if not l.strip().lower().startswith("sample")]
        pruned = "\n".join(lines).strip()
        if count_tokens(pruned) <= EMBED_TOKEN_LIMIT:
            return pruned
        return pruned[:EMBED_TOKEN_LIMIT * 4]

    def get_or_build_vectorstore():
        embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
        if os.path.exists(VECTORSTORE_PATH):
            return FAISS.load_local(VECTORSTORE_PATH, embeddings,
                                    allow_dangerous_deserialization=True)
        raw_schemas = get_table_schemas_text()
        texts = [_truncate_for_embedding(
                    re.search(r'Table:\s*(\w+)', s).group(1) if re.search(r'Table:\s*(\w+)', s) else "?",
                    _prune_schema_text(s)) for s in raw_schemas]
        store = FAISS.from_texts(texts=texts, embedding=embeddings)
        store.save_local(VECTORSTORE_PATH)
        return store

    schema_store = get_or_build_vectorstore()

    # ── Table relationships ───────────────────────────────────────────────────
    def build_table_relationship_map():
        tables = db.get_usable_table_names()
        rels = {}
        for table in tables:
            info = db.get_table_info([table])
            fks  = re.findall(r'FOREIGN KEY\("(.*?)"\) REFERENCES "(.*?)"', info)
            rels[table] = [ref for _, ref in fks]
        return rels

    table_relationships = build_table_relationship_map()

    # ── Domain keywords ───────────────────────────────────────────────────────
    DOMAIN_KEYWORDS = {
    "loan":          ["LoanRegister", "DailyDisburse", "LoanApproval"],
    "loanee":        ["Loanee", "LoanRegister"],
    "member":        ["Loanee", "Center"],
    "borrower":      ["Loanee", "LoanRegister"],
    "branch":        ["BranchCode", "Summary"],
    "staff":         ["BranchStaff", "StaffPosition"],
    "employee":      ["BranchStaff", "StaffMonthlySalary"],
    "center":        ["Center", "CenterSummary"],
    "savings":       ["AccCloseRegister", "WeeklySavingsMonitoring"],
    "saving":        ["AccCloseRegister", "WeeklySavingsMonitoring"],
    "gps":           ["AccCloseRegister", "GPSSuspendRemove"],
    "deposit":       ["AccCloseRegister", "WeeklySavingsMonitoring"],
    "disburse":      ["DailyDisburse", "LoanApproval"],
    "disbursement":  ["DailyDisburse", "LoanApproval"],
    "collection":    ["DailyLoanCollection", "SummaryRegister"],
    "repaid":        ["DailyLoanCollection", "LoanRegister"],
    "outstanding":   ["LoanRegister", "DailyLoanCollection"],
    "overdue":       ["LoanRegister", "ContractibleLoan2"],
    "overdue":       ["LoanRegister", "ContractibleLoan2", "BadDebt"],
    "bad debt":      ["BadDebt", "ContractibleLoan2"],
    "provision":     ["WeeklyProvisionTmp", "ProvisionRegisterStaffWise"],
    "interest":      ["DailyLoanCollection", "LoanRegister", "ItemCode"],
    "balance":       ["LoanRegister", "AccCloseRegister", "Summary"],
    "closed":        ["UpdateLoan"],
    "approval":      ["LoanApproval"],
    "salary":        ["StaffMonthlySalary", "StaffPosition"],
    "weekly":        ["WeeklyLoanMonitoring", "WeekNo"],
    "week":          ["WeekNo", "WeeklyLoanMonitoring"],
    "monthly":       ["SummaryRegister", "WeeklySavingsMonitoring"],
    "cashbook":      ["Summary", "SummaryRegister"],
    "summary":       ["Summary", "SummaryRegister"],
    "installment":   ["DailyLoanCollection", "LoanRegister"],
    "drop":          ["DailyLoanCollection", "Loanee"],
    "reschedule":    ["ReSchedule", "RescheduleRegister"],
    "holiday":       ["HolidayDeclaration", "HolidayLoanCollection"],
    "share":         ["ShareRegister"],
    "stipend":       ["StipendApproval", "StipendDisburse"],
    "zone":          ["ZoneCode", "AreaCode"],
    "area":          ["AreaCode", "BranchCode"],
    "region":        ["Region", "ZoneCode"],
}

    DB_DOMAIN_KEYWORDS = {
        "loan","loanee","borrower","member","branch","staff","employee","center",
        "savings","saving","deposit","disburse","repaid","overdue","outstanding",
        "interest","balance","collection","closed","drop","approval","salary",
        "designation","region","district","zone","village","installment","payment",
        "voucher","share","fund","recovery","schedule","register","total","count",
        "show","list","top","highest","lowest","weekly","monthly","yearly","daily",
        "amount","rate",
    }

    def is_irrelevant_query(question):
        return not any(kw in question.lower() for kw in DB_DOMAIN_KEYWORDS)

    # ── Dynamic k & schema retrieval ──────────────────────────────────────────
    def _get_dynamic_k(question):
        wc = len(question.split())
        if wc < 6:  return 2
        elif wc < 12: return 3
        else:        return 4

    def retrieve_relevant_schema(question):
        question_lower = question.lower()
        k = _get_dynamic_k(question)
        extra_tables = []
        for keyword, tables in DOMAIN_KEYWORDS.items():
            if keyword in question_lower:
                extra_tables.extend(tables)
        docs = schema_store.similarity_search(question, k=k)
        retrieved_tables, retrieved_texts = [], []
        for d in docs:
            text  = d.page_content
            match = re.search(r'Table:\s*(\w+)', text)
            if match:
                retrieved_tables.append(match.group(1))
                retrieved_texts.append(_prune_schema_text(text))
        for table in extra_tables:
            if table not in retrieved_tables:
                results = schema_store.similarity_search(table, k=1)
                for r in results:
                    if r.page_content not in retrieved_texts:
                        retrieved_texts.append(_prune_schema_text(r.page_content))
                        m = re.search(r'Table:\s*(\w+)', r.page_content)
                        if m:
                            retrieved_tables.append(m.group(1))
        return "\n\n".join(retrieved_texts)

    # ── Verified queries ──────────────────────────────────────────────────────
    _VQ_CACHE = [None]

    def load_verified_queries():
        if _VQ_CACHE[0] is None:
            if os.path.exists(QUERY_LOG_FILE):
                with open(QUERY_LOG_FILE) as f:
                    _VQ_CACHE[0] = json.load(f)
            else:
                _VQ_CACHE[0] = []
        return _VQ_CACHE[0]

    def save_verified_query(question, sql):
        queries = load_verified_queries()
        for q in queries:
            if q["question"].lower() == question.lower():
                q["sql"] = sql
                with open(QUERY_LOG_FILE, "w") as f:
                    json.dump(queries, f, indent=2)
                return
        queries.append({"question": question, "sql": sql})
        with open(QUERY_LOG_FILE, "w") as f:
            json.dump(queries, f, indent=2)

    def get_relevant_examples(question, n=3):
        from rapidfuzz import fuzz as rfuzz
        queries = load_verified_queries()
        if not queries:
            return "No verified examples yet."
        ql = question.lower().strip()
        exact, fuzzy = [], []
        for i, q in enumerate(queries):
            sl = q["question"].lower().strip()
            if ql == sl or ql in sl or sl in ql:
                exact.append(q)
            else:
                fuzzy.append((rfuzz.WRatio(ql, sl), i, q))
        fuzzy.sort(reverse=True)
        results = (exact + [q for _, _, q in fuzzy])[:n]
        if not results:
            return "No relevant examples found."
        return "\n".join(f"Question: {q['question']}\nSQL:\n{q['sql']}" for q in results)

    # Seed verified queries
    _seeds = [
    ("List all approved loans with loan amount and approval date",
     "SELECT TOP 20 la.LoaneeNo, la.ItemCode, ic.ItemName, la.AppliedAmt, la.ApprovedDate, la.DisbursedDate\nFROM dbo.LoanApproval la\nLEFT JOIN dbo.ItemCode ic ON la.ItemCode = ic.ItemCode\nWHERE la.ApprovedDate IS NOT NULL\nORDER BY la.ApprovedDate DESC;"),

    ("Show loanee names and their branch names",
     "SELECT TOP 20 l.LoaneeNo, l.LoaneeName, l.BranchCode, b.BranchName, l.CenterCode\nFROM dbo.Loanee l\nINNER JOIN dbo.BranchCode b ON l.BranchCode = b.BranchCode\nWHERE l.ActiveOrDrop = 'A'\nORDER BY l.BranchCode, l.LoaneeNo;"),

    ("Show top 10 loanees by highest loan amount",
     "SELECT TOP 10 dd.LoaneeNo, l.LoaneeName, dd.BranchCode, SUM(dd.PrincipalLoan) AS TotalDisbursed\nFROM dbo.DailyDisburse dd\nINNER JOIN dbo.Loanee l ON dd.LoaneeNo = l.LoaneeNo AND dd.BranchCode = l.BranchCode\nGROUP BY dd.LoaneeNo, l.LoaneeName, dd.BranchCode\nORDER BY TotalDisbursed DESC;"),

    ("Show loanees with overdue installments",
     "SELECT TOP 50 lr.LoaneeNo, l.LoaneeName, lr.BranchCode, lr.ItemCode,\n       ISNULL(lr.DueLoanInstallment,0) AS OverdueLoan,\n       ISNULL(lr.DueInterestInstallment,0) AS OverdueInterest,\n       ISNULL(lr.DueLoanInstallment,0) + ISNULL(lr.DueInterestInstallment,0) AS TotalOverdue\nFROM dbo.LoanRegister lr\nINNER JOIN dbo.Loanee l ON lr.LoaneeNo = l.LoaneeNo AND lr.BranchCode = l.BranchCode\nWHERE ISNULL(lr.DueLoanInstallment,0) + ISNULL(lr.DueInterestInstallment,0) > 0\nORDER BY TotalOverdue DESC;"),

    ("Show closed or fully repaid loans",
     "SELECT TOP 20 u.LoaneeNo, l.LoaneeName, u.ItemCode, u.PrincipalLoan, u.LoanRepaid, u.DisburseDate\nFROM dbo.UpdateLoan u\nLEFT JOIN dbo.Loanee l ON u.LoaneeNo = l.LoaneeNo AND u.BranchCode = l.BranchCode\nWHERE LTRIM(RTRIM(ISNULL(u.Status,''))) = 'R' OR ISNULL(u.LoanRepaid,0) >= ISNULL(u.PrincipalLoan,0)\nORDER BY u.DisburseDate DESC;"),

    ("Show outstanding loan balance per loanee",
     "SELECT TOP 20 lr.LoaneeNo, l.LoaneeName, lr.BranchCode, lr.ItemCode,\n       ISNULL(lr.PrincipalLoan,0) AS PrincipalLoan,\n       ISNULL(lr.LoanRepaid,0) AS TotalRepaid,\n       ISNULL(lr.PrincipalLoan,0) - ISNULL(lr.LoanRepaid,0) AS OutstandingPrincipal\nFROM dbo.LoanRegister lr\nINNER JOIN dbo.Loanee l ON lr.LoaneeNo = l.LoaneeNo\nWHERE ISNULL(lr.PrincipalLoan,0) - ISNULL(lr.LoanRepaid,0) > 0\nORDER BY OutstandingPrincipal DESC;"),

    ("Total loan disbursement per branch",
     "SELECT b.BranchCode, b.BranchName, COUNT(DISTINCT dd.LoaneeNo) AS TotalLoanees,\n       SUM(ISNULL(dd.PrincipalLoan,0)) AS TotalDisbursed\nFROM dbo.DailyDisburse dd\nINNER JOIN dbo.BranchCode b ON dd.BranchCode = b.BranchCode\nGROUP BY b.BranchCode, b.BranchName\nORDER BY TotalDisbursed DESC;"),

    ("Weekly loan collection summary for current week",
     "SELECT dlc.BranchCode, b.BranchName,\n       SUM(ISNULL(dlc.LoanRepaid,0)) AS TotalPrincipalCollected,\n       SUM(ISNULL(dlc.CurInterestPaid,0)) AS TotalCurrentInterest,\n       SUM(ISNULL(dlc.PreInterestPaid,0)) AS TotalArrearInterest,\n       COUNT(CASE WHEN ISNULL(dlc.DropWeek,0) = 0 THEN 1 END) AS RegularLoanees,\n       COUNT(CASE WHEN ISNULL(dlc.DropWeek,0) > 0 THEN 1 END) AS DropLoanees\nFROM dbo.DailyLoanCollection dlc\nINNER JOIN dbo.BranchCode b ON dlc.BranchCode = b.BranchCode\nWHERE CAST(dlc.InstallmentDate AS DATE) = CAST(GETDATE() AS DATE)\nGROUP BY dlc.BranchCode, b.BranchName\nORDER BY TotalPrincipalCollected DESC;"),

    ("Loan recovery rate per branch",
     "SELECT b.BranchCode, b.BranchName,\n       SUM(ISNULL(lr.PrincipalLoan,0)) AS TotalDisbursed,\n       SUM(ISNULL(lr.LoanRepaid,0)) AS TotalRepaid,\n       CAST(SUM(ISNULL(lr.LoanRepaid,0)) * 100.0 / NULLIF(SUM(ISNULL(lr.PrincipalLoan,0)),0) AS DECIMAL(5,2)) AS RecoveryRate\nFROM dbo.LoanRegister lr\nINNER JOIN dbo.BranchCode b ON lr.BranchCode = b.BranchCode\nGROUP BY b.BranchCode, b.BranchName\nORDER BY RecoveryRate DESC;"),
]
    for q, s in _seeds:
        save_verified_query(q, s)

    # ── DATABASE OVERVIEW ─────────────────────────────────────────────────────
    DATABASE_OVERVIEW = """
DATABASE: gBanker — Microfinance Banking System (MS SQL Server)

== ORGANIZATIONAL HIERARCHY ==
Region → Zone → Area → Branch → Center → Loanee (member)
Join chain: ZoneCode.RegionCode, AreaCode.ZoneCode, BranchCode.AreaCode, Center.BranchCode, Loanee.CenterCode+BranchCode

== CRITICAL FIELD MEANINGS (do not guess these) ==
- LoanTerm       : installment sequence number (1st, 2nd... nth payment) — NOT loan duration
- Duration       : total number of installments/weeks for the loan
- WeekPassed     : number of installments elapsed since disbursement
- DropWeek       : number of missed/skipped installments
- gbYear         : GB fiscal year (NOT calendar year)
- gbWeekNo       : GB week number within gbYear (NOT ISO week)
- ActiveOrDrop   : 'A' = active member, 'D' = dropped member
- TransType      : transaction type code ('TR'=transfer, 'RE'=regular)
- PrincipalLoan  : total loan disbursed amount
- LoanRepaid     : total principal repaid so far
- LoanBalance    : outstanding principal = PrincipalLoan - LoanRepaid
- CurInterest    : current week interest charged
- PreInterest    : prior arrear interest (unpaid from previous weeks)
- InterestClosingBalance : total accrued unpaid interest
- Regular/Drop/Token : loanee payment status at weekly collection

== LOAN PRODUCT CODES (ItemCode) ==
- '01' = Basic Loan (BL)
- '02' = Special Loan / BB Loan (SL/BB) 
- '03' = Flexible Loan (FL)
- '04' = House Loan (HL)
- '05' = Emergency Loan (EL)
- '06' = Livestock Loan
- '07' = Bridge Loan
(Always join ItemCode table to get ItemName when showing product names)

== KEY CALCULATION RULES ==
LoanBalance (outstanding principal)    = PrincipalLoan - LoanRepaid
TotalOutstanding (principal+interest)  = LoanBalance + InterestClosingBalance  
OverdueAmount                          = DueLoanInstallment + DueInterestInstallment
InstallmentPaidRate (%)                = (PaidLoanee / TotalPayableLoanee) * 100
LoanRecoveryRate (%)                   = (LoanRepaid / PrincipalLoan) * 100
WeeklyInterestInstallment              = stored in DailyDisburse.InterestInstallment (flat rate on original principal)

== CURRENT DATE / WEEK ==
Current transaction date → ApplicationSettings.TransactionDate WHERE BranchCode = <branch>
Current gbYear/gbWeekNo → WeekNo table: SELECT gbYear, gbWeekNo FROM WeekNo WHERE StartDate <= GETDATE() AND EndDate >= GETDATE()
Previous week: gbWeekNo - 1 (handle gbWeekNo=1 edge case by going to prior gbYear)

== PRIMARY TABLE GUIDE ==
TOPIC                  → USE THIS TABLE (not others)
---------------------------------------------------------------------------
Member master info     → Loanee (ActiveOrDrop, BranchCode, CenterCode, Gender)
Loan disbursements     → DailyDisburse (PrincipalLoan, DisburseDate, ItemCode, Duration)
Weekly loan collection → DailyLoanCollection (LoanRepaid, CurInterestPaid, PreInterestPaid, DueLoanInstallment, DropWeek)
Loan balance snapshot  → LoanRegister (PrincipalLoan, DueLoanInstallment, DueInterestInstallment, InstallmentDate)
Loan approvals         → LoanApproval (ApprovedDate, AppliedAmt, LoanDisbursed)
Closed/fully repaid    → UpdateLoan (Status='R' OR LoanRepaid >= PrincipalLoan)
Branch daily cashbook  → Summary / SummaryRegister (OpeningBalance, LoanDisburse, LoanRepaid, SavingsDeposit, ClosingBalance)
GPS/savings accounts   → AccCloseRegister (PersonalSavings, BankInterest, Penalty, MaturedDate, SavingStatus)
Weekly savings         → WeeklySavingsMonitoring (PreviousWeekSavingsBalance, CurrentWeekSavingsBalance)
Weekly loan KPIs       → WeeklyLoanMonitoring (gbYear, gbWeekNo, BranchCode, ItemCode)
Provision/loan loss    → WeeklyProvisionTmp / ProvisionRegisterStaffWise
Bad debt               → BadDebt, ContractibleLoan2 (BadDebtLoan, WeekPassed, Duration)
Overdue classification → ContractibleLoan2 (DueCause, BadDebtLoan, MarkLoan, ExcessInterest)
Loan rescheduling      → ReSchedule / RescheduleRegister (NewLoanIns, NewDuration, ReScheduleDate)
Week number calendar   → WeekNo (gbYear, gbWeekNo, StartDate, EndDate)
Branch master          → BranchCode (BranchName, AreaCode, ZoneCode)
Center master          → Center (CenterName, BranchCode, CollectionDay, StaffID)
Loan products          → ItemCode (ItemName, InterestRate, Duration1Year, Duration2Year)
Staff                  → BranchStaff (StaffName, StaffID, BranchCode, Designation)
HR Salary              → StaffMonthlySalary, StaffPosition
Stipends               → StipendApproval, StipendDisburse

== KEY JOIN RULES ==
Loanee ↔ LoanRegister          : ON l.LoaneeNo = lr.LoaneeNo AND l.BranchCode = lr.BranchCode
Loanee ↔ DailyLoanCollection   : ON LoaneeNo AND BranchCode AND CenterCode AND ItemCode
LoanRegister ↔ LoanApproval    : ON LoaneeNo AND ItemCode
Any table ↔ BranchCode         : ON BranchCode
Any table ↔ ItemCode           : ON ItemCode
Any table ↔ Center             : ON BranchCode AND CenterCode
Summary ↔ BranchCode           : ON BranchCode (Summary = branch-level daily snapshot)
WeekNo ↔ anything              : ON gbYear AND gbWeekNo

== OVERDUE / BAD DEBT CLASSIFICATION ==
DropWeek 1-4   = Watch (performing but at risk)
DropWeek 5-12  = Substandard
DropWeek 13-24 = Doubtful  
DropWeek 25-52 = Bad / Loss
DropWeek > 52  = Write-off candidate
(These thresholds drive ProvisionCode assignment)

== SAVINGS ACCOUNT RULES ==
SavingStatus codes: 'AC'=Active, 'CL'=Closed, 'SU'=Suspended, 'MA'=Matured
AccClosed: 'Y'=closed, 'N'=open
GPS suspension: check BranchCode.IsGPSSuspensionActive = 1

== STRICT SQL RULES ==
- Always use dbo. prefix
- Use TOP N, never LIMIT
- Wrap all nullable numerics: ISNULL(col, 0)
- Division always: col / NULLIF(denominator, 0)
- Date comparisons: CAST(col AS DATE) = CAST(GETDATE() AS DATE)
- Weekly filter: JOIN WeekNo wn ON wn.gbYear = t.gbYear AND wn.gbWeekNo = t.gbWeekNo
- For branch-wise totals: always GROUP BY BranchCode, get BranchName via JOIN BranchCode
- NEVER use rpt*, wp*, tmp* tables as primary source — they are pre-aggregated report caches
- For multi-row aggregations, always pre-aggregate in CTE or subquery before joining
- When question mentions "current week": use MAX(gbWeekNo) from WeekNo WHERE EndDate <= GETDATE()
- When question mentions "this month": use MONTH(InstallmentDate) = MONTH(GETDATE()) AND YEAR(...)
"""

    # ── SQL prompt ────────────────────────────────────────────────────────────
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_core.output_parsers import StrOutputParser

    _SYSTEM = """You are an expert Microsoft SQL Server developer for a microfinance banking database.

STRICT RULES:
- Use ONLY tables and columns that exist in the DATABASE SCHEMA below.
- NEVER invent or guess table/column names.
- Use T-SQL syntax. Use TOP instead of LIMIT. Always use dbo. prefix.
- Never use tables starting with: tmp, rpt, wp, zz, Pro.
- Return output in EXACTLY this format — nothing else:

PLAN:
{{
  "base_table": "<primary table>",
  "joins": [{{"table": "<table>", "on": "<join condition>"}}],
  "filters": ["<WHERE conditions>"],
  "aggregation": "<SUM/COUNT/AVG/etc or null>",
  "group_by": ["<columns>"]
}}
SQL:
<raw SQL query, no markdown, no backticks>

== MFI BUSINESS LOGIC — FOLLOW EXACTLY ==

OUTSTANDING BALANCE (principal only):
  PrincipalLoan - LoanRepaid  [from LoanRegister or DailyDisburse + DailyLoanCollection]

OVERDUE AMOUNT (installment arrears):
  DueLoanInstallment + DueInterestInstallment  [from LoanRegister]

TOTAL OUTSTANDING (principal + interest):
  (PrincipalLoan - LoanRepaid) + InterestClosingBalance

LOAN RECOVERY RATE:
  SUM(LoanRepaid) * 100.0 / NULLIF(SUM(PrincipalLoan), 0)

INSTALLMENT PAID RATE (weekly KPI):
  COUNT(regular loanees) * 100.0 / NULLIF(COUNT(payable loanees), 0)
  A loanee is "regular" if DropWeek = 0 in DailyLoanCollection for that week.

INTEREST INCOME (weekly):
  SUM(CurInterestPaid) + SUM(PreInterestPaid)  [from DailyLoanCollection]

GPS SAVINGS BALANCE:
  Use AccCloseRegister.Balance or PersonalSavings
  Filter: AccClosed = 'N' AND SavingStatus = 'AC'

CURRENT WEEK DATA:
  Join WeekNo ON gbYear+gbWeekNo WHERE EndDate <= GETDATE() and take MAX(gbWeekNo)
  OR filter DailyLoanCollection by InstallmentDate in current week

DROPPED MEMBER count:
  SELECT COUNT(*) FROM Loanee WHERE ActiveOrDrop = 'D'

ACTIVE MEMBER count:
  SELECT COUNT(*) FROM Loanee WHERE ActiveOrDrop = 'A'

LOAN PRODUCT FILTER:
  Always JOIN ItemCode ic ON t.ItemCode = ic.ItemCode to show ItemName

BRANCH-WISE TOTALS:
  Always GROUP BY BranchCode, JOIN BranchCode b ON t.BranchCode = b.BranchCode to show BranchName

NEVER confuse:
  - LoanTerm (installment number) with Duration (total installments)
  - WeekPassed (elapsed) with DropWeek (missed)
  - DueLoanInstallment (overdue) with LoanBalance (outstanding)
  - gbWeekNo (GB fiscal week) with DATEPART(week,...) (calendar week)

{database_overview}

RELEVANT SCHEMA:
{schema}

VERIFIED EXAMPLES:
{examples}"""

    def write_sql_query(llm):
        prompt = ChatPromptTemplate.from_messages([
            ("system", _SYSTEM),
            ("human", "{question}")
        ])
        chain = (
            {
                "database_overview": lambda x: DATABASE_OVERVIEW,
                "schema":            lambda x: retrieve_relevant_schema(x["question"]),
                "examples":          lambda x: get_relevant_examples(x["question"]),
                "question":          lambda x: x["question"],
            }
            | prompt | llm | StrOutputParser()
        )
        return chain

    def parse_plan_and_sql(llm_output):
        plan, sql = {}, llm_output.strip()
        try:
            if "PLAN:" in llm_output and "SQL:" in llm_output:
                plan_part = llm_output.split("PLAN:")[1].split("SQL:")[0].strip()
                sql_part  = llm_output.split("SQL:")[1].strip()
                sql_part  = re.sub(r"```.*?\n", "", sql_part).replace("```", "").strip()
                plan = json.loads(plan_part)
                sql  = sql_part
            else:
                m = re.search(r'(SELECT\b.*)', llm_output, re.IGNORECASE | re.DOTALL)
                if m:
                    sql = m.group(1).strip()
        except Exception:
            pass
        return plan, sql

    # ── SQL cleaner & runner ──────────────────────────────────────────────────
    def clean_sql_query(query):
        query = re.sub(r"```.*?\n", "", query).replace("```", "").strip()
        has_top = "top" in query.lower()
        is_pure_agg = (re.search(r'\b(COUNT|SUM|AVG|MIN|MAX)\s*\(', query, re.IGNORECASE)
                       and not re.search(r'\bGROUP\s+BY\b', query, re.IGNORECASE))
        is_timeseries = bool(re.search(r'GROUP\s+BY\b[^;]*(MONTH|YEAR|DATEPART|WEEK|DAY)\s*\(', query, re.IGNORECASE))
        if not has_top and not is_pure_agg and not is_timeseries:
            query = re.sub(r"select", "SELECT TOP 10", query, count=1, flags=re.IGNORECASE)
        return query

    def run_query(sql):
        cleaned = clean_sql_query(sql)
        result_str = db.run(cleaned)
        return result_str

    # ── Fuzzy fixing ──────────────────────────────────────────────────────────
    from rapidfuzz import process as rprocess, fuzz as rfuzz2

    def get_valid_tables():
        return db.get_usable_table_names()

    def find_closest_table(bad_table, threshold=65):
        valid = get_valid_tables()
        scorers = [rfuzz2.WRatio, rfuzz2.token_sort_ratio, rfuzz2.partial_ratio]
        best_match, best_score = None, 0
        for scorer in scorers:
            r = rprocess.extractOne(bad_table, valid, scorer=scorer)
            if r and r[1] > best_score:
                best_score = r[1]; best_match = r[0]
        return best_match if best_score >= threshold else None

    def find_closest_column(bad_col, valid_columns, threshold=75):
        if not valid_columns: return None
        scorers = [rfuzz2.WRatio, rfuzz2.token_sort_ratio, rfuzz2.partial_ratio]
        best_match, best_score = None, 0
        for scorer in scorers:
            r = rprocess.extractOne(bad_col, valid_columns, scorer=scorer)
            if r and r[1] > best_score:
                best_score = r[1]; best_match = r[0]
        return best_match if best_score >= threshold else None

    def extract_invalid_tables(sql_query):
        valid_lower = set(t.lower() for t in get_valid_tables())
        used = re.findall(r'\bFROM\s+(?:dbo\.)?(\w+)|\bJOIN\s+(?:dbo\.)?(\w+)', sql_query, re.IGNORECASE)
        used = [t for pair in used for t in pair if t]
        skip = {'dbo','inner','left','right','outer','cross','full'}
        return [t for t in used if t.lower() not in valid_lower and t.lower() not in skip]

    def extract_tables_from_sql(sql_query):
        pattern = r'\b(?:FROM|JOIN)\s+(?:dbo\.)?(\w+)(?:\s+(?:AS\s+)?(\w+))?'
        matches = re.findall(pattern, sql_query, re.IGNORECASE)
        alias_map = {}
        skip = {'on','where','set','and','or','inner','left','right','outer'}
        for table, alias in matches:
            alias_map[table.lower()] = table
            if alias and alias.lower() not in skip:
                alias_map[alias.lower()] = table
        return alias_map

    def validate_and_fix_sql(sql_query, llm, question, _retry=0):
        MAX_RETRIES = 2
        sql_query = clean_sql_query(sql_query)
        if not re.search(r'\bSELECT\b', sql_query, re.IGNORECASE):
            return "SELECT 'Could not generate valid SQL for this question'"
        invalid = extract_invalid_tables(sql_query)
        if not invalid:
            return sql_query
        fixed_sql, still_invalid = sql_query, []
        for bad in invalid:
            closest = find_closest_table(bad)
            if closest:
                fixed_sql = re.sub(rf'\b{re.escape(bad)}\b', closest, fixed_sql, flags=re.IGNORECASE)
            else:
                still_invalid.append(bad)
        if not still_invalid:
            return fixed_sql
        if _retry >= MAX_RETRIES:
            return "SELECT 'Could not generate valid SQL for this question'"
        hint_lines = []
        for bad in still_invalid:
            results = schema_store.similarity_search(bad, k=3)
            for r in results:
                m = re.search(r'Table:\s*(\w+)', r.page_content)
                if m:
                    hint_lines.append(f'- Instead of "{bad}", use: "{m.group(1)}"')
                    break
        corrected = f"{question}\n\nIMPORTANT: These tables do NOT exist: {', '.join(still_invalid)}\nUse these instead:\n{chr(10).join(hint_lines)}\nReturn ONLY SQL. No explanation. No markdown."
        retry_sql = write_sql_query(llm).invoke({"question": corrected})
        return validate_and_fix_sql(retry_sql, llm, question, _retry=_retry + 1)

    def validate_and_fix_columns(sql_query):
        alias_map = extract_tables_from_sql(sql_query)
        table_columns = {}
        for alias, table in alias_map.items():
            if table not in table_columns:
                table_columns[table] = get_table_columns(table)
        fixed_sql, already_fixed = sql_query, set()
        col_refs = re.findall(r'\b(\w+)\.(\w+)\b', sql_query)
        for alias, col in col_refs:
            if col in already_fixed: continue
            real_table = alias_map.get(alias.lower())
            if not real_table: continue
            valid_cols = table_columns.get(real_table, [])
            if col.lower() in [c.lower() for c in valid_cols]: continue
            for other_table, other_cols in table_columns.items():
                if other_table == real_table: continue
                if col.lower() in [c.lower() for c in other_cols]:
                    for a, t in alias_map.items():
                        if t == other_table:
                            fixed_sql = re.sub(rf'\b{re.escape(alias)}\.{re.escape(col)}\b', f'{a}.{col}', fixed_sql)
                            already_fixed.add(col)
                            break
                    break
            if col in already_fixed: continue
            all_cols = [c for cols in table_columns.values() for c in cols]
            closest = find_closest_column(col, all_cols)
            if closest:
                for t, cols in table_columns.items():
                    if closest in cols:
                        for a, tbl in alias_map.items():
                            if tbl == t:
                                fixed_sql = re.sub(rf'\b{re.escape(alias)}\.{re.escape(col)}\b', f'{a}.{closest}', fixed_sql)
                                already_fixed.add(col)
                                break
                        break
        return fixed_sql

    def check_column_exists_in_schema(sql_query):
        alias_map = extract_tables_from_sql(sql_query)
        col_refs  = re.findall(r'\b(\w+)\.(\w+)\b', sql_query)
        bad = []
        for alias, col in col_refs:
            real_table = alias_map.get(alias.lower())
            if not real_table: continue
            valid_cols = [c.lower() for c in get_table_columns(real_table)]
            if col.lower() not in valid_cols:
                bad.append(f"{alias}.{col} (table: {real_table})")
        return bad

    # ── Main pipeline ─────────────────────────────────────────────────────────
    def generate_sql(query):
        if is_irrelevant_query(query):
            return None, {}, "❌ Query rejected — not related to banking database."

        sql_llm, model_name = get_sql_llm()
        if sql_llm is None:
            return None, {}, "❌ All models exhausted. Try again later."

        try:
            raw_output = write_sql_query(sql_llm).invoke({"question": query})
        except Exception as e:
            err = str(e)
            if "429" in err or "RESOURCE_EXHAUSTED" in err or "rate_limit" in err.lower():
                _exhausted_models.add(model_name)
                return generate_sql(query)
            return None, {}, f"❌ LLM error: {err}"

        plan, generated_sql = parse_plan_and_sql(raw_output)
        validated_sql = validate_and_fix_sql(generated_sql, sql_llm, query)
        validated_sql = validate_and_fix_columns(validated_sql)
        validated_sql = clean_sql_query(validated_sql)

        bad_cols = check_column_exists_in_schema(validated_sql)
        if bad_cols:
            bad_col_names = [ref.split("(")[0].split(".")[1].strip() for ref in bad_cols]
            table_hints = []
            for ref in bad_cols:
                table_name = ref.split("table: ")[-1].rstrip(")")
                real_cols  = get_table_columns(table_name)
                table_hints.append(f"- Table '{table_name}' has NO column '{bad_col_names[0]}'. Available: {', '.join(real_cols)}")
            corrected_q = (f"{query}\n\nIMPORTANT — columns that do NOT exist:\n{chr(10).join(table_hints)}\n"
                           f"Use ONLY the columns listed. Return ONLY SQL.")
            retry_raw    = write_sql_query(sql_llm).invoke({"question": corrected_q})
            _, retry_sql = parse_plan_and_sql(retry_raw)
            retry_sql    = validate_and_fix_sql(retry_sql, sql_llm, query)
            retry_sql    = validate_and_fix_columns(retry_sql)
            retry_sql    = clean_sql_query(retry_sql)
            still_bad    = check_column_exists_in_schema(retry_sql)
            if not still_bad:
                validated_sql = retry_sql

        return validated_sql, plan, model_name

    def execute_query(sql):
        """Run SQL and return a DataFrame."""
        from sqlalchemy import text
        engine = create_engine(DB_URI)
        with engine.connect() as conn:
            result = conn.execute(text(sql))
            rows    = result.fetchall()
            columns = list(result.keys())
        return pd.DataFrame(rows, columns=columns)

    return {
        "generate_sql":       generate_sql,
        "execute_query":      execute_query,
        "run_query":          run_query,
        "save_verified_query": save_verified_query,
        "load_verified_queries": load_verified_queries,
        "get_valid_tables":   get_valid_tables,
        "model_name":         lambda: candidates[0]["name"],
        "db_name":            DB_NAME or "gBanker DB",
        "allowed_table_count": len(ALLOWED_TABLES),
    }


# ══════════════════════════════════════════════════════════════════════════════
#  SESSION STATE
# ══════════════════════════════════════════════════════════════════════════════

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []   # list of {role, content, sql, plan, df, model, elapsed}
if "last_sql" not in st.session_state:
    st.session_state.last_sql = ""
if "last_plan" not in st.session_state:
    st.session_state.last_plan = {}
if "last_df" not in st.session_state:
    st.session_state.last_df = None
if "last_model" not in st.session_state:
    st.session_state.last_model = ""
if "last_elapsed" not in st.session_state:
    st.session_state.last_elapsed = ""
if "suggestion_clicked" not in st.session_state:
    st.session_state.suggestion_clicked = ""
if "pipeline_error" not in st.session_state:
    st.session_state.pipeline_error = ""

# ── Try to load pipeline ───────────────────────────────────────────────────────
pipeline = None
try:
    pipeline = init_pipeline()
    st.session_state.pipeline_error = ""
except Exception as e:
    st.session_state.pipeline_error = str(e)


# ══════════════════════════════════════════════════════════════════════════════
#  TOP BAR
# ══════════════════════════════════════════════════════════════════════════════

db_label = pipeline["db_name"] if pipeline else "Not connected"
tbl_count = pipeline["allowed_table_count"] if pipeline else 0

st.markdown(f"""
<div class="top-bar">
  <div class="top-bar-logo">🏦 g<span>Banker</span> <span style="color:#4b5563;font-weight:400;font-size:14px">SQL Assistant</span></div>
  <div style="display:flex;gap:10px;align-items:center">
    <div class="db-badge">{'🟢 ' + db_label if pipeline else '🔴 Disconnected'}</div>
    <div class="sec-badge">🔒 {tbl_count} tables · Schema-only</div>
  </div>
</div>
""", unsafe_allow_html=True)

# ── Pipeline error banner ──────────────────────────────────────────────────────
if st.session_state.pipeline_error:
    st.error(f"⚠️ Pipeline init failed: {st.session_state.pipeline_error}\n\nCheck your `.env` file and DB connection.")
    st.stop()


# ══════════════════════════════════════════════════════════════════════════════
#  SIDEBAR
# ══════════════════════════════════════════════════════════════════════════════

with st.sidebar:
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

    st.markdown("---")
    st.markdown('<div class="section-label">🔒 Security Status</div>', unsafe_allow_html=True)
    st.markdown("""
<div class="sec-check"><span class="chk-pass">✓</span> No raw data to LLM</div>
<div class="sec-check"><span class="chk-pass">✓</span> Schema-only context</div>
<div class="sec-check"><span class="chk-pass">✓</span> Table allowlist enforced</div>
<div class="sec-check"><span class="chk-pass">✓</span> Verbose logging off</div>
<div class="sec-check"><span class="chk-pass">✓</span> .env credentials only</div>
""", unsafe_allow_html=True)

    st.markdown("---")
    st.markdown('<div class="section-label">🤖 Model Chain</div>', unsafe_allow_html=True)
    st.markdown("""
<div style="font-family:'IBM Plex Mono',monospace;font-size:10px;color:#6b7280;line-height:1.8">
1. Gemini 2.5 Flash<br>2. Groq llama-3.3-70b<br>3. Gemini 2.5 Flash-Lite
</div>
""", unsafe_allow_html=True)

    st.markdown("---")
    st.markdown('<div class="section-label">📊 Session Stats</div>', unsafe_allow_html=True)
    q_count = len([m for m in st.session_state.chat_history if m["role"] == "user"])
    st.markdown(f'<div style="font-family:\'IBM Plex Mono\',monospace;font-size:11px;color:#6b7280">Queries this session: <span style="color:#00e5a0">{q_count}</span></div>', unsafe_allow_html=True)

    if st.button("🗑 Clear Chat", use_container_width=True):
        st.session_state.chat_history = []
        st.session_state.last_sql = ""
        st.session_state.last_plan = {}
        st.session_state.last_df = None
        st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN LAYOUT — 3 columns
# ══════════════════════════════════════════════════════════════════════════════

col_chat, col_results, col_sql = st.columns([1.1, 1.7, 1.2], gap="small")

# ─────────────────────────────────────────────────────────────────────────────
# LEFT — Chat
# ─────────────────────────────────────────────────────────────────────────────
with col_chat:
    st.markdown('<div class="section-label">💬 Conversation</div>', unsafe_allow_html=True)

    # Chat scroll container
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
                st.markdown(f'<div class="msg-role-user">YOU</div><div class="msg-user">{msg["content"]}</div>', unsafe_allow_html=True)
            elif msg["role"] == "error":
                st.markdown(f'<div class="msg-error">⚠️ {msg["content"]}</div>', unsafe_allow_html=True)
            else:
                model_tag = f'<span class="model-badge">{msg.get("model","")}</span>' if msg.get("model") else ""
                elapsed   = f'<span style="color:#4b5563;font-size:9px;font-family:\'IBM Plex Mono\',monospace"> · {msg.get("elapsed","")}s</span>' if msg.get("elapsed") else ""
                st.markdown(f'<div class="msg-role-ai">gBANKER AI {model_tag}{elapsed}</div><div class="msg-ai">{msg["content"]}</div>', unsafe_allow_html=True)

    # Input row
    prefill = st.session_state.suggestion_clicked
    st.session_state.suggestion_clicked = ""

    with st.form(key="chat_form", clear_on_submit=True):
        user_input = st.text_input("", value=prefill, placeholder="Ask a banking question…", label_visibility="collapsed")
        submitted  = st.form_submit_button("Send ➤", use_container_width=True)

    if submitted and user_input.strip() and pipeline:
        query = user_input.strip()
        st.session_state.chat_history.append({"role": "user", "content": query})

        with st.spinner("🔄 Generating SQL…"):
            t0 = time.time()
            sql, plan, model_or_err = pipeline["generate_sql"](query)
            elapsed = f"{time.time() - t0:.2f}"

        if sql is None:
            # Rejected or error
            st.session_state.chat_history.append({"role": "error", "content": model_or_err})
            st.session_state.last_sql  = ""
            st.session_state.last_plan = {}
            st.session_state.last_df   = None
        else:
            # Execute against DB
            df, exec_err = None, None
            try:
                df = pipeline["execute_query"](sql)
            except Exception as e:
                exec_err = str(e)

            if exec_err:
                reply = f"SQL generated successfully but execution failed: {exec_err}"
                st.session_state.chat_history.append({"role": "error", "content": reply})
            else:
                reply = f"Found **{len(df)}** row(s). Query executed successfully."
                st.session_state.chat_history.append({
                    "role": "ai", "content": reply,
                    "sql": sql, "plan": plan, "df": df,
                    "model": model_or_err, "elapsed": elapsed
                })

            st.session_state.last_sql     = sql
            st.session_state.last_plan    = plan
            st.session_state.last_df      = df
            st.session_state.last_model   = model_or_err
            st.session_state.last_elapsed = elapsed

        st.rerun()


# ─────────────────────────────────────────────────────────────────────────────
# CENTER — Results
# ─────────────────────────────────────────────────────────────────────────────
with col_results:
    df = st.session_state.last_df

    row_count = len(df) if df is not None else 0
    elapsed   = st.session_state.last_elapsed

    meta_html = ""
    if df is not None:
        meta_html = f'<span class="metric-pill">⚡ {row_count} row{"s" if row_count != 1 else ""}</span>'
        if elapsed:
            meta_html += f'<span class="metric-pill-dim">{elapsed}s</span>'

    st.markdown(f'<div class="section-label">📋 Query Results &nbsp; {meta_html}</div>', unsafe_allow_html=True)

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
        # Dataframe
        st.dataframe(
            df,
            use_container_width=True,
            height=420,
            hide_index=True,
        )
        # CSV download
        csv = df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="⬇️ Download CSV",
            data=csv,
            file_name="gbanker_results.csv",
            mime="text/csv",
            use_container_width=True,
        )

        # Save verified query
        if st.session_state.last_sql:
            with st.expander("💾 Save as Verified Query"):
                vq_label = st.text_input("Label for this query:", key="vq_label")
                if st.button("Save", key="save_vq"):
                    if vq_label.strip():
                        pipeline["save_verified_query"](vq_label.strip(), st.session_state.last_sql)
                        st.success(f"✅ Saved: '{vq_label.strip()}'")


# ─────────────────────────────────────────────────────────────────────────────
# RIGHT — SQL + Plan
# ─────────────────────────────────────────────────────────────────────────────
with col_sql:
    st.markdown('<div class="section-label">&lt;/&gt; Generated SQL</div>', unsafe_allow_html=True)

    sql  = st.session_state.last_sql
    plan = st.session_state.last_plan

    if not sql:
        st.markdown("""
<div class="sql-block" style="color:#4b5563;height:200px">-- SQL will appear here
-- after your first query</div>
""", unsafe_allow_html=True)
    else:
        # Display SQL with syntax highlighting
        st.code(sql, language="sql", line_numbers=True)

    # Plan
    if plan:
        st.markdown('<div class="section-label" style="margin-top:12px">📋 Logical Plan</div>', unsafe_allow_html=True)
        base   = plan.get("base_table", "—")
        joins  = [j.get("table") if isinstance(j, dict) else j for j in plan.get("joins", [])]
        agg    = plan.get("aggregation") or "none"
        grpby  = plan.get("group_by", [])
        flts   = plan.get("filters", [])

        st.markdown(f"""
<div class="plan-block">
  <div class="plan-row"><span class="plan-key">base_table</span><span class="plan-val-accent">{base}</span></div>
  <div class="plan-row"><span class="plan-key">joins</span><span class="plan-val">{', '.join(joins) if joins else 'none'}</span></div>
  <div class="plan-row"><span class="plan-key">aggregation</span><span class="plan-val">{agg}</span></div>
  <div class="plan-row"><span class="plan-key">group_by</span><span class="plan-val">{', '.join(grpby) if grpby else 'none'}</span></div>
  <div class="plan-row"><span class="plan-key">filters</span><span class="plan-val">{', '.join(flts) if flts else 'none'}</span></div>
</div>
""", unsafe_allow_html=True)

    # Model used
    if st.session_state.last_model:
        st.markdown(f'<div style="margin-top:10px"><span class="model-badge">🤖 {st.session_state.last_model}</span></div>', unsafe_allow_html=True)

    # Security checks
    st.markdown('<div class="section-label" style="margin-top:16px">🔒 Security</div>', unsafe_allow_html=True)
    query_status = ("chk-pass", "✓", "Query validated") if sql else ("chk-warn", "…", "Awaiting query")
    st.markdown(f"""
<div class="sec-check"><span class="chk-pass">✓</span> No raw data to LLM</div>
<div class="sec-check"><span class="chk-pass">✓</span> Schema-only context</div>
<div class="sec-check"><span class="chk-pass">✓</span> Allowlist enforced</div>
<div class="sec-check"><span class="chk-pass">✓</span> .env credentials</div>
<div class="sec-check"><span class="{query_status[0]}">{query_status[1]}</span> {query_status[2]}</div>
""", unsafe_allow_html=True)