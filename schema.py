"""
schema.py — FAISS vectorstore lifecycle, schema pruning,
            exact schema injection, and relevant-schema retrieval.
"""

import os
import re
import json
import shutil

from constants import NOISE_COLUMNS, DOMAIN_KEYWORDS, EMBED_TOKEN_LIMIT


# ── Per-DB vectorstore registry ───────────────────────────────────────────────
_schema_stores = {}   # db_name -> FAISS vectorstore
_schema_cache  = {}   # db_name -> raw schema text (used internally)


# ── Token counting ────────────────────────────────────────────────────────────

def count_tokens(text: str) -> int:
    try:
        import tiktoken
        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text))
    except Exception:
        return len(text.split()) * 4 // 3


# ── Schema text helpers ───────────────────────────────────────────────────────

def _prune_schema_text(schema_text: str) -> str:
    pruned = []
    for line in schema_text.split("\n"):
        if line.strip().startswith("-"):
            col_name = line.strip().lstrip("- ").split(" ")[0].lower()
            if col_name in NOISE_COLUMNS:
                continue
        pruned.append(line)
    return "\n".join(pruned)


def _truncate_for_embedding(table_name: str, schema_text: str) -> str:
    if count_tokens(schema_text) <= EMBED_TOKEN_LIMIT:
        return schema_text
    lines = [l for l in schema_text.split("\n") if not l.strip().lower().startswith("sample")]
    pruned = "\n".join(lines).strip()
    if count_tokens(pruned) <= EMBED_TOKEN_LIMIT:
        return pruned
    return pruned[:EMBED_TOKEN_LIMIT * 4]


# ── FAISS paths ───────────────────────────────────────────────────────────────

def _vectorstore_path(db_name: str) -> str:
    return f"cache/faiss_index_{db_name}"


def _faiss_meta_path(db_name: str) -> str:
    return f"cache/faiss_meta_{db_name}.json"


# ── Staleness check ───────────────────────────────────────────────────────────

def _faiss_is_stale(db_name: str) -> bool:
    from database import _db_objects
    vpath = _vectorstore_path(db_name)
    mpath = _faiss_meta_path(db_name)
    if not os.path.exists(vpath) or not os.path.exists(mpath):
        return True
    try:
        with open(mpath) as f:
            meta = json.load(f)
        current_count = len(_db_objects[db_name].get_usable_table_names())
        return meta.get("table_count") != current_count
    except Exception:
        return True


def _save_faiss_meta(db_name: str) -> None:
    from database import _db_objects
    with open(_faiss_meta_path(db_name), "w") as f:
        json.dump({"table_count": len(_db_objects[db_name].get_usable_table_names())}, f)


# ── Vectorstore builder / loader ──────────────────────────────────────────────

def get_or_build_vectorstore(db_name: str):
    """
    Load FAISS index for db_name if fresh; otherwise rebuild and save.
    """
    from langchain_community.vectorstores import FAISS
    from langchain_huggingface import HuggingFaceEmbeddings
    from database import get_table_schemas_text

    embeddings = HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2"
    )
    vpath = _vectorstore_path(db_name)

    if not _faiss_is_stale(db_name):
        return FAISS.load_local(vpath, embeddings, allow_dangerous_deserialization=True)

    # Rebuild
    if os.path.exists(vpath):
        shutil.rmtree(vpath)

    raw_schemas = get_table_schemas_text(db_name)
    texts = [
        _truncate_for_embedding(
            re.search(r'Table:\s*(\w+)', s).group(1)
            if re.search(r'Table:\s*(\w+)', s) else "?",
            _prune_schema_text(s),
        )
        for s in raw_schemas
    ]
    store = FAISS.from_texts(texts=texts, embedding=embeddings)
    store.save_local(vpath)
    _save_faiss_meta(db_name)
    _schema_stores[db_name] = store
    return store


# ── Exact schema block (live column injection) ────────────────────────────────

def get_exact_schema_block(db_name: str, tables: list) -> str:
    """
    Returns a compact schema string with EXACT column names fetched live
    from the DB inspector. Noise (audit) columns are stripped.
    """
    from database import _db_objects, get_table_columns

    lines = []
    db_obj = _db_objects[db_name]
    valid_tables = set(t.lower() for t in db_obj.get_usable_table_names())
    for table in tables:
        if table.lower() not in valid_tables:
            continue
        cols = get_table_columns(db_name, table)
        if not cols:
            continue
        clean_cols = [c for c in cols if c.lower() not in NOISE_COLUMNS]
        lines.append(f"Table: {table}")
        lines.append("  Columns: " + ", ".join(clean_cols))
    return "\n".join(lines)


# ── Dynamic k ────────────────────────────────────────────────────────────────

def _get_dynamic_k(question: str) -> int:
    wc = len(question.split())
    if wc < 6:   return 2
    elif wc < 12: return 3
    else:         return 4


# ── Relevant schema retrieval ─────────────────────────────────────────────────

def retrieve_relevant_schema(question: str, db_name: str) -> str:
    """
    Combines keyword-forced tables + FAISS similarity search,
    then injects exact live column lists.
    """
    question_lower = question.lower()
    k = _get_dynamic_k(question)
    schema_store = _schema_stores[db_name]

    # Step 1: keyword-forced tables
    extra_tables = []
    for keyword, tables in DOMAIN_KEYWORDS.items():
        if keyword in question_lower:
            extra_tables.extend(tables)

    # Step 2: FAISS similarity search
    docs = schema_store.similarity_search(question, k=k)
    retrieved_tables = []
    for d in docs:
        match = re.search(r'Table:\s*(\w+)', d.page_content)
        if match:
            retrieved_tables.append(match.group(1))

    # Step 3: merge + deduplicate
    seen, all_tables = set(), []
    for t in retrieved_tables + extra_tables:
        if t.lower() not in seen:
            seen.add(t.lower())
            all_tables.append(t)

    # Step 4: inject exact columns fetched live
    return get_exact_schema_block(db_name, all_tables)
