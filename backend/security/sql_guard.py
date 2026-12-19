"""
Tier 2 Security Kernel: Hardened Read-Only SQL Guard for Ledger queries.
Enforces:
- SQLite URI mode=ro + PRAGMA query_only = ON
- Single SELECT statement only (rejects ';', DDL/DML, PRAGMA, ATTACH, load_extension)
- View allowlist (v_* only; blocks _system_*, sqlite_*, tool_audit*)
- Hard row cap (LIMIT 100) and query timeout (5.0s)
"""
from __future__ import annotations

import os
import re
import sqlite3
import time
from typing import Any, Dict, List, Set

_FORBIDDEN_KW_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|ATTACH|DETACH|PRAGMA|VACUUM|REINDEX|REPLACE|LOAD_EXTENSION)\b",
    re.IGNORECASE,
)
_BLOCKED_PREFIX_RE = re.compile(
    r"\b(_system_|app_|sqlite_|sd_|tool_audit)[A-Za-z0-9_]*\b",
    re.IGNORECASE,
)
_FROM_JOIN_RE = re.compile(
    r"\b(?:FROM|JOIN)\s+([`\"'\[]?[A-Za-z_][A-Za-z0-9_]*[`\"'\]]?)",
    re.IGNORECASE,
)


class SQLGuardError(ValueError):
    """Raised when SQL fails read-only security validation."""


def get_ledger_registry_map(conn: sqlite3.Connection) -> Dict[str, str]:
    """Map ledger table names (from create_ledger_table registry) to their v_* view names."""
    try:
        rows = conn.execute("SELECT name, view_name FROM _system_ledger_tables").fetchall()
    except sqlite3.OperationalError:
        return {}
    mapping: Dict[str, str] = {}
    for r in rows:
        name = str(r[0] or "").strip().lower()
        view = str(r[1] or "").strip().lower()
        if not view:
            continue
        mapping[view] = view
        if name:
            mapping[name] = view
            slug = re.sub(r"[^a-z0-9]+", "_", name).strip("_")
            if slug:
                mapping[slug] = view
    return mapping


def _rewrite_ledger_table_names(sql: str, registry_map: Dict[str, str]) -> str:
    if not registry_map:
        return sql

    def _repl(match: re.Match[str]) -> str:
        kw = match.group(1)
        raw_ident = match.group(2)
        ident = raw_ident.strip("`\"'[]").lower()
        view = registry_map.get(ident)
        return f"{kw} {view}" if view else match.group(0)

    return re.sub(
        r"\b(FROM|JOIN)\s+([`\"'\[]?[A-Za-z_][A-Za-z0-9_ ]*?[`\"'\]]?)(?=\s*(?:WHERE|JOIN|INNER|LEFT|RIGHT|CROSS|ORDER|GROUP|LIMIT|HAVING|UNION|ON|,|;|\)|$))",
        _repl,
        sql,
        flags=re.IGNORECASE,
    )


def get_allowed_user_relations(conn: sqlite3.Connection) -> Set[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type IN ('view', 'table')").fetchall()
    allowed: Set[str] = set()
    for r in rows:
        low = r[0].lower()
        if low.startswith(("_system_", "app_", "sqlite_", "sd_", "tool_audit")):
            continue
        if low.startswith("v_"):
            allowed.add(low)
    return allowed


def validate_readonly_sql(sql: str, allowed_relations: Set[str]) -> str:
    if not sql or not sql.strip():
        raise SQLGuardError("Empty SQL query")
    clean = sql.strip()
    if clean.endswith(";"):
        clean = clean[:-1].strip()
    if not clean:
        raise SQLGuardError("Empty SQL query")
    if ";" in clean:
        raise SQLGuardError("Multiple SQL statements or semicolons are not permitted")

    first_word = clean.split()[0].upper()
    if first_word != "SELECT":
        raise SQLGuardError(f"Only a single SELECT statement is allowed (got '{first_word}')")

    m_forb = _FORBIDDEN_KW_RE.search(clean)
    if m_forb:
        raise SQLGuardError(f"Forbidden SQL keyword: {m_forb.group(1).upper()}")

    m_blk = _BLOCKED_PREFIX_RE.search(clean)
    if m_blk:
        raise SQLGuardError(f"Access to internal/system table '{m_blk.group(0)}' is blocked")

    refs = _FROM_JOIN_RE.findall(clean)
    if not refs:
        raise SQLGuardError("SELECT query must reference an allowed user view (v_*)")

    for raw_ref in refs:
        ident = raw_ref.strip("`\"'[]").lower()
        if ident not in allowed_relations:
            raise SQLGuardError(f"Table or view '{ident}' is not in the user allowlist")

    return clean


def execute_guarded_readonly_sql(
    db_path: str,
    sql: str,
    row_cap: int = 100,
    timeout_s: float = 5.0,
) -> Dict[str, Any]:
    abs_path = os.path.abspath(db_path)
    ro_uri = f"file:{abs_path}?mode=ro"
    t0 = time.monotonic()

    conn = sqlite3.connect(ro_uri, uri=True, timeout=timeout_s)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA query_only = ON")
        allowed = get_allowed_user_relations(conn)
        registry_map = get_ledger_registry_map(conn)
        rewritten_sql = _rewrite_ledger_table_names(sql, registry_map)
        clean_sql = validate_readonly_sql(rewritten_sql, allowed)

        deadline = time.monotonic() + timeout_s
        conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 1000)

        wrapped = f"SELECT * FROM ({clean_sql}) AS _ro_guard LIMIT {int(row_cap) + 1}"
        cur = conn.execute(wrapped)
        rows = cur.fetchmany(int(row_cap) + 1)
        truncated = len(rows) > int(row_cap)
        if truncated:
            rows = rows[: int(row_cap)]
        cols = [d[0] for d in cur.description] if cur.description else []
        rows_data: List[List[Any]] = [[r[c] for c in cols] for r in rows]
        exec_ms = round((time.monotonic() - t0) * 1000.0, 2)
        return {
            "columns": cols,
            "rows": rows_data,
            "row_count": len(rows_data),
            "truncated": truncated,
            "execution_ms": exec_ms,
            "sql": f"SELECT * FROM ({clean_sql}) AS _ro_guard LIMIT {int(row_cap)}",
        }
    finally:
        conn.close()
