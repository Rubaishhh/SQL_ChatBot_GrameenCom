"""
sql_validator.py — Fuzzy table/column fixing, SQL validation,
                   and column existence verification.
"""

import re

from constants import NOISE_COLUMNS


# ── Fuzzy matchers ────────────────────────────────────────────────────────────

def find_closest_table(db_name: str, bad_table: str, threshold: int = 65) -> str | None:
    from rapidfuzz import process as rprocess, fuzz as rfuzz
    from database import get_valid_tables

    valid = get_valid_tables(db_name)
    scorers = [rfuzz.WRatio, rfuzz.token_sort_ratio, rfuzz.partial_ratio]
    best_match, best_score = None, 0
    for scorer in scorers:
        r = rprocess.extractOne(bad_table, valid, scorer=scorer)
        if r and r[1] > best_score:
            best_score = r[1]
            best_match = r[0]
    return best_match if best_score >= threshold else None


def find_closest_column(bad_col: str, valid_columns: list, threshold: int = 88) -> str | None:
    """
    Fuzzy-match a hallucinated column name to a real one.
    Threshold is raised to 88 to avoid silent wrong-column substitutions.
    Returns None if no confident match found.
    """
    if not valid_columns:
        return None
    from rapidfuzz import process as rprocess, fuzz as rfuzz
    scorers = [rfuzz.WRatio, rfuzz.token_sort_ratio, rfuzz.partial_ratio]
    best_match, best_score = None, 0
    for scorer in scorers:
        r = rprocess.extractOne(bad_col, valid_columns, scorer=scorer)
        if r and r[1] > best_score:
            best_score = r[1]
            best_match = r[0]
    return best_match if best_score >= threshold else None


# ── Table extraction helpers ──────────────────────────────────────────────────

def extract_invalid_tables(sql_query: str, db_name: str) -> list:
    from database import get_valid_tables

    valid_lower = set(t.lower() for t in get_valid_tables(db_name))
    used = re.findall(
        r'\bFROM\s+(?:dbo\.)?(\w+)|\bJOIN\s+(?:dbo\.)?(\w+)',
        sql_query, re.IGNORECASE,
    )
    used = [t for pair in used for t in pair if t]
    skip = {'dbo', 'inner', 'left', 'right', 'outer', 'cross', 'full'}
    return [t for t in used if t.lower() not in valid_lower and t.lower() not in skip]


def extract_tables_from_sql(sql_query: str) -> dict:
    """Returns alias_or_name -> canonical_table_name mapping."""
    pattern = r'\b(?:FROM|JOIN)\s+(?:dbo\.)?(\w+)(?:\s+(?:AS\s+)?(\w+))?'
    matches = re.findall(pattern, sql_query, re.IGNORECASE)
    alias_map = {}
    skip = {'on', 'where', 'set', 'and', 'or', 'inner', 'left', 'right', 'outer'}
    for table, alias in matches:
        alias_map[table.lower()] = table
        if alias and alias.lower() not in skip:
            alias_map[alias.lower()] = table
    return alias_map


# ── Table-level validation + auto-fix ─────────────────────────────────────────

def validate_and_fix_sql(
    sql_query: str, llm, question: str, db_name: str, _retry: int = 0
) -> str:
    from sql_engine import clean_sql_query, write_sql_query
    from schema import _schema_stores

    MAX_RETRIES = 2
    sql_query = clean_sql_query(sql_query)
    if not re.search(r'\bSELECT\b', sql_query, re.IGNORECASE):
        return "SELECT 'Could not generate valid SQL for this question'"

    invalid = extract_invalid_tables(sql_query, db_name)
    if not invalid:
        return sql_query

    fixed_sql, still_invalid = sql_query, []
    for bad in invalid:
        closest = find_closest_table(db_name, bad)
        if closest:
            fixed_sql = re.sub(
                rf'\b{re.escape(bad)}\b', closest, fixed_sql, flags=re.IGNORECASE
            )
        else:
            still_invalid.append(bad)

    if not still_invalid:
        return fixed_sql

    if _retry >= MAX_RETRIES:
        return "SELECT 'Could not generate valid SQL for this question'"

    # Build FAISS-guided hints for tables that couldn't be fuzzy-matched
    schema_store = _schema_stores[db_name]
    hint_lines = []
    for bad in still_invalid:
        results = schema_store.similarity_search(bad, k=3)
        for r in results:
            m = re.search(r'Table:\s*(\w+)', r.page_content)
            if m:
                hint_lines.append(f'- Instead of "{bad}", use: "{m.group(1)}"')
                break

    corrected = (
        f"{question}\n\n"
        f"IMPORTANT: These tables do NOT exist: {', '.join(still_invalid)}\n"
        f"Use these instead:\n{chr(10).join(hint_lines)}\n"
        f"Return ONLY SQL. No explanation. No markdown."
    )
    retry_sql = write_sql_query(llm, db_name).invoke({"question": corrected})
    return validate_and_fix_sql(retry_sql, llm, question, db_name, _retry=_retry + 1)


# ── Column-level validation + auto-fix ───────────────────────────────────────

def validate_and_fix_columns(sql_query: str, db_name: str) -> str:
    from database import get_table_columns

    alias_map = extract_tables_from_sql(sql_query)

    # Build canonical alias: prefer the shortest alias for each table
    table_to_alias: dict = {}
    for a, t in alias_map.items():
        existing = table_to_alias.get(t)
        if existing is None or len(a) < len(existing):
            table_to_alias[t] = a

    table_columns: dict = {}
    for alias, table in alias_map.items():
        if table not in table_columns:
            table_columns[table] = get_table_columns(db_name, table)

    fixed_sql, already_fixed = sql_query, set()
    col_refs = re.findall(r'\b(\w+)\.(\w+)\b', sql_query)

    for alias, col in col_refs:
        if col in already_fixed:
            continue
        real_table = alias_map.get(alias.lower())
        if not real_table:
            continue
        valid_cols = table_columns.get(real_table, [])

        if col.lower() in [c.lower() for c in valid_cols]:
            # Column is valid — fix alias mismatch if LLM used full table name
            canonical = table_to_alias.get(real_table)
            if canonical and alias.lower() != canonical.lower():
                fixed_sql = re.sub(
                    rf'\b{re.escape(alias)}\.{re.escape(col)}\b',
                    f'{canonical}.{col}',
                    fixed_sql,
                )
            continue

        # Try to find the column in another table
        for other_table, other_cols in table_columns.items():
            if other_table == real_table:
                continue
            if col.lower() in [c.lower() for c in other_cols]:
                for a, t in alias_map.items():
                    if t == other_table:
                        fixed_sql = re.sub(
                            rf'\b{re.escape(alias)}\.{re.escape(col)}\b',
                            f'{a}.{col}',
                            fixed_sql,
                        )
                        already_fixed.add(col)
                        break
                break

        if col in already_fixed:
            continue

        # Last resort: fuzzy match across all known columns
        all_cols = [c for cols in table_columns.values() for c in cols]
        closest  = find_closest_column(col, all_cols)
        if closest:
            for t, cols in table_columns.items():
                if closest in cols:
                    for a, tbl in alias_map.items():
                        if tbl == t:
                            fixed_sql = re.sub(
                                rf'\b{re.escape(alias)}\.{re.escape(col)}\b',
                                f'{a}.{closest}',
                                fixed_sql,
                            )
                            already_fixed.add(col)
                            break
                    break

    return fixed_sql


# ── Column existence check ────────────────────────────────────────────────────

def check_column_exists_in_schema(sql_query: str, db_name: str) -> list:
    from database import get_table_columns

    alias_map = extract_tables_from_sql(sql_query)
    col_refs  = re.findall(r'\b(\w+)\.(\w+)\b', sql_query)
    bad = []
    for alias, col in col_refs:
        real_table = alias_map.get(alias.lower())
        if not real_table:
            continue
        valid_cols = [c.lower() for c in get_table_columns(db_name, real_table)]
        if col.lower() not in valid_cols:
            bad.append(f"{alias}.{col} (table: {real_table})")
    return bad
