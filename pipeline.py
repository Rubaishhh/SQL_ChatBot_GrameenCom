"""
pipeline.py — Streamlit-cached pipeline initialiser.
Imports all sub-modules, wires them together, and returns a dict of
callable functions consumed by app.py.
"""

import os
import logging

import streamlit as st
from dotenv import load_dotenv

load_dotenv(override=True)

# Silence noisy third-party loggers
for _name in ["groq", "langchain", "langchain_core", "langchain_community", "httpx"]:
    logging.getLogger(_name).setLevel(logging.WARNING)


@st.cache_resource(show_spinner="🔧 Loading gBanker pipeline…")
def init_pipeline() -> dict:
    """
    Heavy one-time initialisation: DB helpers, vectorstore, LLM wiring.
    Cached by Streamlit — subsequent reloads are instant.
    """
    import database as db
    import schema   as sc
    import sql_engine     as se
    import sql_validator  as sv
    import verified_queries as vq

    # Ensure cache directory exists
    os.makedirs("cache", exist_ok=True)

    # Seed verified queries on first run
    vq.seed_verified_queries()

    # ── generate_sql: main NL → SQL pipeline ─────────────────────────────────
    def generate_sql(query: str, db_name: str):
        if se.is_irrelevant_query(query):
            return None, {}, "❌ Query rejected — not related to banking database."

        if db_name not in db._engines or db_name not in sc._schema_stores:
            return None, {}, f"❌ Database '{db_name}' is not connected."

        sql_llm, model_name = se.get_sql_llm()
        if sql_llm is None:
            return None, {}, "❌ All models exhausted. Try again later."

        try:
            raw_output = se.write_sql_query(sql_llm, db_name).invoke({"question": query})
        except Exception as e:
            err = str(e)
            if "429" in err or "RESOURCE_EXHAUSTED" in err or "rate_limit" in err.lower():
                se.mark_model_exhausted(model_name)
                return generate_sql(query, db_name)
            return None, {}, f"❌ LLM error: {err}"

        plan, generated_sql = se.parse_plan_and_sql(raw_output)
        validated_sql = sv.validate_and_fix_sql(generated_sql, sql_llm, query, db_name)
        validated_sql = sv.validate_and_fix_columns(validated_sql, db_name)
        validated_sql = se.clean_sql_query(validated_sql)

        # Column existence check + targeted retry
        bad_cols = sv.check_column_exists_in_schema(validated_sql, db_name)
        if bad_cols:
            affected_tables = set()
            for ref in bad_cols:
                t = ref.split("table: ")[-1].rstrip(")")
                affected_tables.add(t)

            table_hints = []
            from constants import NOISE_COLUMNS
            for table_name in affected_tables:
                real_cols = [
                    c for c in db.get_table_columns(db_name, table_name)
                    if c.lower() not in NOISE_COLUMNS
                ]
                table_hints.append(
                    f"Table '{table_name}' EXACT columns: {', '.join(real_cols)}"
                )

            bad_refs = ", ".join(ref.split(" (table:")[0] for ref in bad_cols)
            corrected_q = (
                f"{query}\n\n"
                f"CRITICAL: The following column references are INVALID and must be fixed: {bad_refs}\n"
                f"Use ONLY the exact columns listed below — no others:\n"
                f"{chr(10).join(table_hints)}\n"
                f"Return ONLY the corrected SQL. No explanation. No markdown."
            )
            retry_raw  = se.write_sql_query(sql_llm, db_name).invoke({"question": corrected_q})
            _, retry_sql = se.parse_plan_and_sql(retry_raw)
            retry_sql  = sv.validate_and_fix_sql(retry_sql, sql_llm, query, db_name)
            retry_sql  = sv.validate_and_fix_columns(retry_sql, db_name)
            retry_sql  = se.clean_sql_query(retry_sql)
            still_bad  = sv.check_column_exists_in_schema(retry_sql, db_name)
            if not still_bad:
                validated_sql = retry_sql
            # If still bad after retry, pass through — execution error is
            # more informative than a silent wrong result.

        return validated_sql, plan, model_name

    # ── connect_to_db: wires database + vectorstore ───────────────────────────
    def connect_to_db(db_name: str):
        return db.connect_to_db(db_name, sc.get_or_build_vectorstore)

    # ── Pipeline dict returned to app.py ─────────────────────────────────────
    return {
        "list_databases":        db.list_server_databases,
        "connect_to_db":         connect_to_db,
        "generate_sql":          generate_sql,
        "execute_query":         db.execute_query,
        "save_verified_query":   vq.save_verified_query,
        "load_verified_queries": vq.load_verified_queries,
        "get_valid_tables":      db.get_allowed_tables,
        "allowed_table_count":   db.allowed_table_count,
        "is_db_connected":       db.is_db_connected,
    }
