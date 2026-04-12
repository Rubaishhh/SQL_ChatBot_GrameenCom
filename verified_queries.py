"""
verified_queries.py — Persistent cache of verified (human-approved) SQL examples.
Includes seed queries pre-loaded for the gBanker schema.
"""

import os
import json

QUERY_LOG_FILE = "cache/verified_queries.json"

# ── In-memory cache (lazy-loaded) ─────────────────────────────────────────────
_VQ_CACHE = [None]   # mutable list so closures can rebind it


# ── Load / save ───────────────────────────────────────────────────────────────

def load_verified_queries() -> list:
    if _VQ_CACHE[0] is None:
        if os.path.exists(QUERY_LOG_FILE):
            with open(QUERY_LOG_FILE) as f:
                _VQ_CACHE[0] = json.load(f)
        else:
            _VQ_CACHE[0] = []
    return _VQ_CACHE[0]


def save_verified_query(question: str, sql: str) -> None:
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


# ── Fuzzy example retrieval ───────────────────────────────────────────────────

def get_relevant_examples(question: str, n: int = 3) -> str:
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


# ── Seed queries ──────────────────────────────────────────────────────────────

_SEEDS = [
    (
        "List all approved loans with loan amount and approval date",
        "SELECT TOP 20 la.LoaneeNo, la.ItemCode, ic.ItemName, la.AppliedAmt, la.ApprovedDate, la.DisbursedDate\n"
        "FROM dbo.LoanApproval la\n"
        "LEFT JOIN dbo.ItemCode ic ON la.ItemCode = ic.ItemCode\n"
        "WHERE la.ApprovedDate IS NOT NULL\n"
        "ORDER BY la.ApprovedDate DESC;",
    ),
    (
        "Show loanee names and their branch names",
        "SELECT TOP 20 l.LoaneeNo, l.LoaneeName, l.BranchCode, b.BranchName, l.CenterCode\n"
        "FROM dbo.Loanee l\n"
        "INNER JOIN dbo.BranchCode b ON l.BranchCode = b.BranchCode\n"
        "WHERE l.ActiveOrDrop = 'A'\n"
        "ORDER BY l.BranchCode, l.LoaneeNo;",
    ),
    (
        "Show top 10 loanees by highest loan amount",
        "SELECT TOP 10 dd.LoaneeNo, l.LoaneeName, dd.BranchCode, SUM(dd.PrincipalLoan) AS TotalDisbursed\n"
        "FROM dbo.DailyDisburse dd\n"
        "INNER JOIN dbo.Loanee l ON dd.LoaneeNo = l.LoaneeNo AND dd.BranchCode = l.BranchCode\n"
        "GROUP BY dd.LoaneeNo, l.LoaneeName, dd.BranchCode\n"
        "ORDER BY TotalDisbursed DESC;",
    ),
    (
        "Show loanees with overdue installments",
        "SELECT TOP 50 lr.LoaneeNo, l.LoaneeName, lr.BranchCode, lr.ItemCode,\n"
        "       ISNULL(lr.DueLoanInstallment,0) AS OverdueLoan,\n"
        "       ISNULL(lr.DueInterestInstallment,0) AS OverdueInterest,\n"
        "       ISNULL(lr.DueLoanInstallment,0) + ISNULL(lr.DueInterestInstallment,0) AS TotalOverdue\n"
        "FROM dbo.LoanRegister lr\n"
        "INNER JOIN dbo.Loanee l ON lr.LoaneeNo = l.LoaneeNo AND lr.BranchCode = l.BranchCode\n"
        "WHERE ISNULL(lr.DueLoanInstallment,0) + ISNULL(lr.DueInterestInstallment,0) > 0\n"
        "ORDER BY TotalOverdue DESC;",
    ),
    (
        "Show closed or fully repaid loans",
        "SELECT TOP 20 u.LoaneeNo, l.LoaneeName, u.ItemCode, u.PrincipalLoan, u.LoanRepaid, u.DisburseDate\n"
        "FROM dbo.UpdateLoan u\n"
        "LEFT JOIN dbo.Loanee l ON u.LoaneeNo = l.LoaneeNo AND u.BranchCode = l.BranchCode\n"
        "WHERE LTRIM(RTRIM(ISNULL(u.Status,''))) = 'R' OR ISNULL(u.LoanRepaid,0) >= ISNULL(u.PrincipalLoan,0)\n"
        "ORDER BY u.DisburseDate DESC;",
    ),
    (
        "Show outstanding loan balance per loanee",
        "SELECT TOP 20 lr.LoaneeNo, l.LoaneeName, lr.BranchCode, lr.ItemCode,\n"
        "       ISNULL(lr.PrincipalLoan,0) AS PrincipalLoan,\n"
        "       ISNULL(lr.LoanRepaid,0) AS TotalRepaid,\n"
        "       ISNULL(lr.PrincipalLoan,0) - ISNULL(lr.LoanRepaid,0) AS OutstandingPrincipal\n"
        "FROM dbo.LoanRegister lr\n"
        "INNER JOIN dbo.Loanee l ON lr.LoaneeNo = l.LoaneeNo\n"
        "WHERE ISNULL(lr.PrincipalLoan,0) - ISNULL(lr.LoanRepaid,0) > 0\n"
        "ORDER BY OutstandingPrincipal DESC;",
    ),
    (
        "Total loan disbursement per branch",
        "SELECT b.BranchCode, b.BranchName, COUNT(DISTINCT dd.LoaneeNo) AS TotalLoanees,\n"
        "       SUM(ISNULL(dd.PrincipalLoan,0)) AS TotalDisbursed\n"
        "FROM dbo.DailyDisburse dd\n"
        "INNER JOIN dbo.BranchCode b ON dd.BranchCode = b.BranchCode\n"
        "GROUP BY b.BranchCode, b.BranchName\n"
        "ORDER BY TotalDisbursed DESC;",
    ),
    (
        "Weekly loan collection summary for current week",
        "SELECT dlc.BranchCode, b.BranchName,\n"
        "       SUM(ISNULL(dlc.LoanRepaid,0)) AS TotalPrincipalCollected,\n"
        "       SUM(ISNULL(dlc.CurInterestPaid,0)) AS TotalCurrentInterest,\n"
        "       SUM(ISNULL(dlc.PreInterestPaid,0)) AS TotalArrearInterest,\n"
        "       COUNT(CASE WHEN ISNULL(dlc.DropWeek,0) = 0 THEN 1 END) AS RegularLoanees,\n"
        "       COUNT(CASE WHEN ISNULL(dlc.DropWeek,0) > 0 THEN 1 END) AS DropLoanees\n"
        "FROM dbo.DailyLoanCollection dlc\n"
        "INNER JOIN dbo.BranchCode b ON dlc.BranchCode = b.BranchCode\n"
        "WHERE CAST(dlc.InstallmentDate AS DATE) = CAST(GETDATE() AS DATE)\n"
        "GROUP BY dlc.BranchCode, b.BranchName\n"
        "ORDER BY TotalPrincipalCollected DESC;",
    ),
    (
        "Loan recovery rate per branch",
        "SELECT b.BranchCode, b.BranchName,\n"
        "       SUM(ISNULL(lr.PrincipalLoan,0)) AS TotalDisbursed,\n"
        "       SUM(ISNULL(lr.LoanRepaid,0)) AS TotalRepaid,\n"
        "       CAST(SUM(ISNULL(lr.LoanRepaid,0)) * 100.0 / NULLIF(SUM(ISNULL(lr.PrincipalLoan,0)),0) AS DECIMAL(5,2)) AS RecoveryRate\n"
        "FROM dbo.LoanRegister lr\n"
        "INNER JOIN dbo.BranchCode b ON lr.BranchCode = b.BranchCode\n"
        "GROUP BY b.BranchCode, b.BranchName\n"
        "ORDER BY RecoveryRate DESC;",
    ),
]


def seed_verified_queries() -> None:
    """Insert seed queries if not already present."""
    for question, sql in _SEEDS:
        save_verified_query(question, sql)
