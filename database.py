"""
database.py — Database connection management, engine registry,
              table discovery, and query execution.
"""

import os
import json
import pandas as pd
from sqlalchemy import create_engine, text, inspect
from langchain_community.utilities import SQLDatabase

from constants import BAD_PREFIXES


# ── Shared in-memory registries (populated at runtime) ────────────────────────
_engines              = {}   # db_name -> SQLAlchemy engine
_db_objects           = {}   # db_name -> LangChain SQLDatabase
_allowed_tables_per_db = {}  # db_name -> list[str]


# ── URI builder ───────────────────────────────────────────────────────────────

def build_db_uri(db_name: str = "master") -> str:
    DB_SERVER = os.getenv("DB_SERVER", "localhost")
    DB_DRIVER = os.getenv("DB_DRIVER", "ODBC+Driver+18+for+SQL+Server")
    return (
        f"mssql+pyodbc://@{DB_SERVER}/{db_name}?"
        f"driver={DB_DRIVER}&"
        "trusted_connection=yes&"
        "Encrypt=yes&"
        "TrustServerCertificate=yes"
    )


# ── Server-level DB discovery ─────────────────────────────────────────────────

def list_server_databases() -> list:
    """
    Connect to master and return all online user databases,
    excluding SQL Server system databases.
    """
    try:
        master_engine = create_engine(build_db_uri("master"))
        with master_engine.connect() as conn:
            result = conn.execute(text("""
                SELECT name FROM sys.databases
                WHERE name NOT IN ('master','tempdb','model','msdb')
                AND state_desc = 'ONLINE'
                ORDER BY name
            """))
            return [row[0] for row in result.fetchall()]
    except Exception:
        return []


# ── Table allowlist cache ─────────────────────────────────────────────────────

def _has_bad_prefix(name: str) -> bool:
    return any(name.lower().startswith(p) for p in BAD_PREFIXES)


def _load_table_cache(path: str) -> dict:
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {}


def _save_table_cache(path: str, data: dict) -> None:
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def discover_allowed_tables(db_name: str) -> list:
    engine    = create_engine(build_db_uri(db_name))
    inspector = inspect(engine)
    all_tables = inspector.get_table_names()
    total = len(all_tables)

    cache_path = f"cache/allowed_tables_{db_name}.json"
    cache = _load_table_cache(cache_path)
    if "allowed_tables" in cache and cache.get("db_table_count") == total:
        return sorted(cache["allowed_tables"])

    allowed = sorted([t for t in all_tables if not _has_bad_prefix(t)])
    _save_table_cache(cache_path, {
        "db_table_count": total,
        "allowed_tables": allowed,
        "excluded_tables": [t for t in all_tables if _has_bad_prefix(t)],
    })
    return allowed


# ── DB connection orchestrator ────────────────────────────────────────────────

def connect_to_db(db_name: str, get_or_build_vectorstore_fn) -> bool | str:
    """
    Called when the user selects a DB in the sidebar.
    Builds engine, SQLDatabase, allowed tables, and vectorstore.
    Returns True on success, or an error string on failure.

    get_or_build_vectorstore_fn is passed in to avoid a circular import
    between database.py and schema.py.
    """
    if db_name in _engines:
        return True   # already connected

    try:
        uri    = build_db_uri(db_name)
        engine = create_engine(uri)
        tables = discover_allowed_tables(db_name)

        _engines[db_name]               = engine
        _allowed_tables_per_db[db_name] = tables
        _db_objects[db_name]            = SQLDatabase.from_uri(
            uri,
            sample_rows_in_table_info=0,
            include_tables=tables,
        )
        from schema import _schema_stores
        _schema_stores[db_name] = get_or_build_vectorstore_fn(db_name)
        return True

    except Exception as e:
        return str(e)


# ── Schema column helpers ─────────────────────────────────────────────────────

def get_table_columns(db_name: str, table_name: str) -> list:
    try:
        return [col["name"] for col in _db_objects[db_name]._inspector.get_columns(table_name)]
    except Exception:
        return []


def get_table_schemas_text(db_name: str) -> list:
    db_obj = _db_objects[db_name]
    tables = db_obj.get_usable_table_names()
    result = []
    for table in tables:
        try:
            columns = db_obj._inspector.get_columns(table)
            text_   = f"Table: {table}\nColumns:\n"
            for col in columns:
                text_ += f"  - {col['name']} ({str(col['type'])})\n"
        except Exception:
            text_ = f"Table: {table}\n(schema unavailable)\n"
        result.append(text_)
    return result


def get_valid_tables(db_name: str) -> list:
    return _db_objects[db_name].get_usable_table_names()


# ── Query execution ───────────────────────────────────────────────────────────

def execute_query(sql: str, db_name: str) -> pd.DataFrame:
    with _engines[db_name].connect() as conn:
        result  = conn.execute(text(sql))
        rows    = result.fetchall()
        columns = list(result.keys())
    return pd.DataFrame(rows, columns=columns)


# ── Convenience accessors ─────────────────────────────────────────────────────

def is_db_connected(db_name: str) -> bool:
    return db_name in _engines


def allowed_table_count(db_name: str) -> int:
    return len(_allowed_tables_per_db.get(db_name, []))


def get_allowed_tables(db_name: str) -> list:
    return _allowed_tables_per_db.get(db_name, [])
