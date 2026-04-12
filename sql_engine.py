"""
sql_engine.py — LLM selection, prompt chain, SQL generation,
                plan/SQL parsing, and basic SQL cleaning.
"""

import os
import re
import json

from constants import MODEL_CANDIDATES, DATABASE_OVERVIEW, SQL_SYSTEM_PROMPT, DB_DOMAIN_KEYWORDS


# ── Exhausted model tracker (mutable set shared within session) ───────────────
_exhausted_models: set = set()


# ── Relevance gate ────────────────────────────────────────────────────────────

def is_irrelevant_query(question: str) -> bool:
    return not any(kw in question.lower() for kw in DB_DOMAIN_KEYWORDS)


# ── LLM selector ─────────────────────────────────────────────────────────────

def get_sql_llm():
    """
    Returns (llm_instance, model_name) for the first non-exhausted candidate.
    Returns (None, None) if all are exhausted.
    """
    from langchain_groq import ChatGroq
    from langchain_google_genai import ChatGoogleGenerativeAI

    GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

    for c in MODEL_CANDIDATES:
        if c["name"] in _exhausted_models:
            continue
        if c["provider"] == "groq":
            return (
                ChatGroq(
                    model="llama-3.3-70b-versatile",
                    api_key=os.getenv("GROQ_API_KEY"),
                    temperature=0,
                ),
                c["name"],
            )
        else:
            return (
                ChatGoogleGenerativeAI(
                    model=c["model"],
                    google_api_key=GOOGLE_API_KEY,
                    temperature=0,
                ),
                c["name"],
            )
    return None, None


def mark_model_exhausted(model_name: str) -> None:
    _exhausted_models.add(model_name)


def reset_exhausted_models() -> None:
    _exhausted_models.clear()


# ── Prompt chain builder ──────────────────────────────────────────────────────

def write_sql_query(llm, db_name: str):
    """
    Returns a runnable LangChain chain that accepts {"question": str}
    and produces the raw LLM output string.
    """
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_core.output_parsers import StrOutputParser
    from schema import retrieve_relevant_schema
    from verified_queries import get_relevant_examples

    prompt = ChatPromptTemplate.from_messages([
        ("system", SQL_SYSTEM_PROMPT),
        ("human", "{question}"),
    ])
    chain = (
        {
            "database_overview": lambda x: DATABASE_OVERVIEW,
            "schema":            lambda x: retrieve_relevant_schema(x["question"], db_name),
            "examples":          lambda x: get_relevant_examples(x["question"]),
            "question":          lambda x: x["question"],
        }
        | prompt | llm | StrOutputParser()
    )
    return chain


# ── Output parser ─────────────────────────────────────────────────────────────

def parse_plan_and_sql(llm_output: str) -> tuple:
    """
    Extracts (plan_dict, sql_string) from the LLM output.
    Falls back gracefully if the PLAN block is missing or malformed.
    """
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


# ── SQL cleaner ───────────────────────────────────────────────────────────────

def clean_sql_query(query: str) -> str:
    """
    Strips markdown fences and injects TOP 10 for non-aggregate,
    non-timeseries queries that lack a TOP clause.
    """
    query = re.sub(r"```.*?\n", "", query).replace("```", "").strip()
    has_top      = "top" in query.lower()
    is_pure_agg  = (
        re.search(r'\b(COUNT|SUM|AVG|MIN|MAX)\s*\(', query, re.IGNORECASE)
        and not re.search(r'\bGROUP\s+BY\b', query, re.IGNORECASE)
    )
    is_timeseries = bool(
        re.search(
            r'GROUP\s+BY\b[^;]*(MONTH|YEAR|DATEPART|WEEK|DAY)\s*\(',
            query, re.IGNORECASE,
        )
    )
    if not has_top and not is_pure_agg and not is_timeseries:
        query = re.sub(r"select", "SELECT TOP 10", query, count=1, flags=re.IGNORECASE)
    return query
