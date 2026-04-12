# gBanker SQL Assistant

A natural language to SQL tool built with Streamlit. You type a question in plain English — like *"Show top 10 borrowers by loan amount"* — and the app generates the correct T-SQL, runs it against your Microsoft SQL Server database, and displays the results. No SQL knowledge needed from the user's side.

---

## What It Does

- Converts natural language questions into T-SQL queries using LLMs (Gemini / Groq)
- Runs queries live against a connected gBanker MS SQL Server database
- Shows results in a table with a CSV download option
- Displays the generated SQL and a logical plan of what the query does
- Supports multiple databases — switch between them from the sidebar
- Caches schema embeddings (FAISS) so repeated connections are fast
- Has a verified query store — save queries you know work, and the LLM uses them as examples

---

## Project Structure

```
gbanker/
│
├── app.py                  ← Entry point. Run this with Streamlit.
├── ui.py                   ← All UI rendering functions (styles, sidebar, panels)
├── pipeline.py             ← Wires all modules together; cached by Streamlit
│
├── database.py             ← DB connections, engine management, query execution
├── schema.py               ← FAISS vectorstore, schema retrieval, column injection
├── sql_engine.py           ← LLM selection, prompt chain, SQL parsing & cleaning
├── sql_validator.py        ← Fuzzy table/column fixing, SQL validation
├── verified_queries.py     ← Verified query cache (load, save, seed examples)
├── constants.py            ← All static config: prompts, keywords, domain data
│
└── cache/                  ← Auto-created at runtime
    ├── faiss_index_{db}/   ← Per-database schema embeddings
    ├── allowed_tables_{db}.json
    └── verified_queries.json
```

---

## File-by-File Breakdown

### `app.py` — Entry Point
The only file Streamlit runs directly (`streamlit run app.py`). It is intentionally kept thin — just 78 lines. It handles:
- Page config (title, layout)
- Session state initialisation
- Loading the pipeline
- Calling the UI render functions in order

**If you want to add a new page or change the layout**, this is the only file you touch at the top level.

---

### `ui.py` — All UI Code
Contains every visual component of the app, split into clean functions. Each function is responsible for one section of the UI:

| Function | What it renders |
|---|---|
| `inject_styles()` | The global CSS (fonts, colours, component overrides) |
| `render_top_bar(pipeline)` | The header bar showing the connected DB and table count |
| `render_sidebar(pipeline)` | DB selector, quick query buttons, security status, model chain info, session stats |
| `render_chat_panel(pipeline)` | Left column — chat history, input box, and the main query → SQL → execute flow |
| `render_results_panel(pipeline)` | Center column — results table, CSV download, save-query expander |
| `render_sql_panel()` | Right column — generated SQL, logical plan, model badge, security checks |

**If you want to change how anything looks or add a new UI element**, this is the file.

---

### `pipeline.py` — The Orchestrator
This is where everything gets wired together. It uses Streamlit's `@st.cache_resource` decorator, which means the heavy setup (DB connections, vectorstore loading, LLM initialisation) only runs once per session — not on every page interaction.

It returns a plain Python dictionary of callable functions that `app.py` passes around:

```python
{
  "list_databases":       ...,   # discover available DBs on the server
  "connect_to_db":        ...,   # connect + build vectorstore for a DB
  "generate_sql":         ...,   # main NL → SQL pipeline
  "execute_query":        ...,   # run SQL, return a DataFrame
  "save_verified_query":  ...,   # persist a good query to the cache
  "load_verified_queries": ...,  # load the verified query cache
  "get_valid_tables":     ...,   # list of allowed tables for a DB
  "allowed_table_count":  ...,   # count of allowed tables
  "is_db_connected":      ...,   # check if a DB is already connected
}
```

**If you want to add a new callable capability to the app**, add it here.

---

### `database.py` — Database Layer
Handles everything related to connecting to and querying SQL Server. Key responsibilities:

- **`build_db_uri(db_name)`** — Builds the SQLAlchemy connection string from `.env` variables
- **`list_server_databases()`** — Connects to `master` and returns all online user databases
- **`discover_allowed_tables(db_name)`** — Gets the full table list, filters out junk tables (tmp, rpt, bak, etc.), and caches the result
- **`connect_to_db(db_name, ...)`** — Full connection setup: engine → SQLDatabase → allowed tables → vectorstore
- **`execute_query(sql, db_name)`** — Runs a SQL string and returns a pandas DataFrame
- **`get_table_columns(db_name, table_name)`** — Returns the live column list for a table

**If the DB connection breaks or you need to support a different driver**, this is the file.

---

### `schema.py` — Schema Retrieval & FAISS
Handles how the app finds the right tables and columns to inject into the LLM prompt. This is one of the most important files for SQL accuracy.

- **FAISS vectorstore** — Each database gets its own cached FAISS index built from its table schemas. When you ask a question, the app does a similarity search to find the most relevant tables.
- **`retrieve_relevant_schema(question, db_name)`** — The main function. Combines two strategies: keyword-forced tables (e.g. the word "loan" always pulls `LoanRegister`) and FAISS similarity search. Then injects exact, live column names from the DB.
- **`get_or_build_vectorstore(db_name)`** — Loads the FAISS index from disk if it's still valid; rebuilds it if tables have been added or changed.
- **Staleness detection** — Compares current table count against the cached count. If they differ, the vectorstore is rebuilt automatically.

**If SQL accuracy is poor for certain topics**, you likely need to update `DOMAIN_KEYWORDS` in `constants.py` or check that the right tables are being retrieved here.

---

### `sql_engine.py` — LLM & SQL Generation
Handles the LLM side of things:

- **`get_sql_llm()`** — Picks the first available LLM from the candidate list. If one is rate-limited (429 error), it marks it as exhausted and falls back to the next one automatically.
- **`write_sql_query(llm, db_name)`** — Builds the LangChain prompt chain. The prompt includes: the database overview, the relevant schema for the question, and verified examples.
- **`parse_plan_and_sql(llm_output)`** — Splits the LLM's raw response into the JSON plan block and the SQL string.
- **`clean_sql_query(query)`** — Strips markdown fences, and adds `TOP 10` automatically for queries that don't already have it and aren't pure aggregates.

**The LLM model order is defined in `constants.py` under `MODEL_CANDIDATES`.**

---

### `sql_validator.py` — SQL Fixing
After the LLM generates SQL, this module cleans it up before it hits the database:

- **`validate_and_fix_sql(...)`** — Checks if any table names in the SQL don't exist in the database. If they don't, it tries to fuzzy-match them to the closest real table name. If it still can't fix them, it asks the LLM to retry with hints.
- **`validate_and_fix_columns(...)`** — Does the same for column names — checks each `alias.column` reference and fixes wrong column names or wrong alias usage.
- **`check_column_exists_in_schema(...)`** — Final check after all fixes. Returns a list of column references that are still invalid.

**If you're seeing a lot of "table does not exist" or wrong column name errors**, check the fuzzy match thresholds here (`threshold=65` for tables, `threshold=88` for columns).

---

### `verified_queries.py` — Query Cache
A simple JSON-backed store of question → SQL pairs that are known to work correctly.

- **`seed_verified_queries()`** — Pre-loads 9 hand-written example queries on first run. These help the LLM understand the correct patterns for common questions.
- **`get_relevant_examples(question)`** — When generating SQL, the app retrieves the 3 most similar verified queries and includes them in the prompt. Uses exact matching first, then fuzzy matching.
- **`save_verified_query(question, sql)`** — Called from the UI when a user clicks "Save as Verified Query". Adds the pair to `cache/verified_queries.json`.

**The more good queries you save here over time, the better the SQL accuracy gets.**

---

### `constants.py` — All Static Configuration
The single source of truth for everything that doesn't change at runtime:

- **`DATABASE_OVERVIEW`** — A detailed description of the gBanker schema: field meanings, loan product codes, calculation rules, join patterns, and common mistakes. This gets injected into every LLM prompt.
- **`SQL_SYSTEM_PROMPT`** — The full system prompt with 11 explicit T-SQL rules the LLM must follow.
- **`DOMAIN_KEYWORDS`** — Maps plain English words to table names (e.g. `"overdue"` → `["LoanRegister", "ContractibleLoan2", "BadDebt"]`). Used for keyword-forced schema retrieval.
- **`NOISE_COLUMNS`** — Audit columns like `createdate`, `updateuser` that get stripped from schema context to save tokens.
- **`BAD_PREFIXES`** — Table name prefixes that mark junk/temp tables (`tmp`, `rpt`, `bak`, etc.) which get excluded from the allowlist.
- **`MODEL_CANDIDATES`** — The ordered list of LLMs to try: Gemini 2.5 Flash → Groq llama-3.3-70b → Gemini 2.5 Flash-Lite.

**If you want to improve SQL quality, tune prompts, add new table routing, or swap LLMs — this is the file.**

---

## Environment Setup

Create a `.env` file in the project root with the following:

```env
GOOGLE_API_KEY=your_google_api_key
GROQ_API_KEY=your_groq_api_key
DB_SERVER=your_sql_server_hostname
DB_DRIVER=ODBC+Driver+18+for+SQL+Server
```

> The `+` signs in `DB_DRIVER` are required — they encode the spaces in the driver name for the connection string.

---

## Running the App

```bash
streamlit run app.py
```

On first run for a new database, the app will:
1. Connect to SQL Server and discover available databases
2. Build the FAISS schema index for the selected DB (takes ~30–60 seconds)
3. Cache everything so subsequent loads are instant

---

## How a Query Flows Through the System

When a user types a question and hits Send, here is exactly what happens:

```
User types question
      ↓
is_irrelevant_query()       ← reject if unrelated to banking
      ↓
retrieve_relevant_schema()  ← keyword match + FAISS search → exact column list
      ↓
get_relevant_examples()     ← find similar verified queries
      ↓
LLM generates SQL + Plan    ← Gemini / Groq with full prompt
      ↓
parse_plan_and_sql()        ← split output into plan dict + SQL string
      ↓
validate_and_fix_sql()      ← fix bad table names (fuzzy match / LLM retry)
      ↓
validate_and_fix_columns()  ← fix bad column names and alias mismatches
      ↓
clean_sql_query()           ← strip markdown, inject TOP 10 if needed
      ↓
check_column_exists_in_schema() ← final column check, retry if needed
      ↓
execute_query()             ← run against SQL Server, return DataFrame
      ↓
UI renders results
```

---

## Adding Something New — Quick Guide

| What you want to do | Where to go |
|---|---|
| Change colours, fonts, layout | `ui.py` → `inject_styles()` |
| Add a new sidebar section | `ui.py` → `render_sidebar()` |
| Add a new main panel | `ui.py` → new `render_*` function + call it from `app.py` |
| Add a new pipeline capability | `pipeline.py` → add to the returned dict |
| Support a new database driver | `database.py` → `build_db_uri()` |
| Improve SQL accuracy for a topic | `constants.py` → `DOMAIN_KEYWORDS` or `DATABASE_OVERVIEW` |
| Add or change an LLM | `constants.py` → `MODEL_CANDIDATES` |
| Tune the LLM system prompt / rules | `constants.py` → `SQL_SYSTEM_PROMPT` |
| Add more seed example queries | `verified_queries.py` → `_SEEDS` list |
| Change fuzzy match aggressiveness | `sql_validator.py` → `threshold` params |
| Change how many tables FAISS retrieves | `schema.py` → `_get_dynamic_k()` |

---

## Dependencies

Install everything with:

```bash
pip install streamlit sqlalchemy pyodbc langchain langchain-community langchain-core
pip install langchain-groq langchain-google-genai langchain-huggingface
pip install faiss-cpu sentence-transformers rapidfuzz tiktoken pandas python-dotenv
```

---

## Notes for New Developers

- **Do not touch `app.py`** unless you're changing the top-level layout or adding a new panel. Everything else lives in the other files.
- **`constants.py` is the highest-leverage file** for improving SQL quality — the `DATABASE_OVERVIEW` and `SQL_SYSTEM_PROMPT` are what the LLM reads every time.
- **The FAISS cache** lives in `cache/faiss_index_{db_name}/`. If you're getting wrong schema results, delete that folder and let it rebuild.
- **Verified queries compound over time** — the more you save through the UI, the better the LLM performs on similar future questions.
- **The pipeline dict in `pipeline.py`** is the contract between the backend and the UI. If you add a new backend function, expose it through this dict so `ui.py` can call it cleanly.
