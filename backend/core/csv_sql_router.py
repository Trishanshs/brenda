"""Read-only SQL routing for CSV totals, counts, and filtered aggregations."""
from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from security.sql_guard import SQLGuardError, execute_guarded_readonly_sql

_AGG_CUE_RE = re.compile(
    r"\b(total|sum|how many|count|average|avg|mean|highest|lowest|max|maximum|min|minimum|combined|across all|all deals|all services)\b",
    re.IGNORECASE,
)
_TIME_COUNT_RE = re.compile(
    r"\bhow many\s+(?:business\s+)?(days|hours|minutes|seconds|weeks|months|years|iterations|times)\b",
    re.IGNORECASE,
)


def _safe_ident(name: str, fallback: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_]", "_", name.strip().lower()).strip("_")
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"c_{cleaned}" if cleaned else fallback
    return cleaned[:48]


def _infer_col_type(values: List[str]) -> str:
    non_empty = [v.strip() for v in values if v is not None and v.strip() != ""]
    if not non_empty:
        return "TEXT"
    is_int = True
    is_real = True
    for v in non_empty[:200]:
        v_num = v.replace(",", "").lstrip("$")
        try:
            int(v_num)
        except ValueError:
            is_int = False
        try:
            float(v_num)
        except ValueError:
            is_real = False
    if is_int:
        return "INTEGER"
    if is_real:
        return "REAL"
    return "TEXT"


def _coerce_val(v: str, col_type: str) -> Any:
    s = (v or "").strip()
    if s == "":
        return None
    if col_type == "INTEGER":
        try:
            return int(s.replace(",", "").lstrip("$"))
        except ValueError:
            return None
    if col_type == "REAL":
        try:
            return float(s.replace(",", "").lstrip("$"))
        except ValueError:
            return None
    return s


def register_csv_in_sqlite(
    conn: sqlite3.Connection,
    *,
    doc_id: str,
    title: str,
    raw_bytes: bytes,
    delimiter: str = ",",
) -> Optional[Dict[str, Any]]:
    text = raw_bytes.decode("utf-8", errors="replace")
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    if len(rows) < 2:
        return None

    raw_headers = rows[0]
    data_rows = rows[1:5001]
    cols: List[str] = []
    seen = set()
    for i, h in enumerate(raw_headers):
        c = _safe_ident(h, f"col_{i+1}")
        while c in seen:
            c = f"{c}_{i+1}"
        seen.add(c)
        cols.append(c)

    col_types: List[str] = []
    sample_vals: Dict[str, List[str]] = {}
    for idx, c in enumerate(cols):
        vals = [r[idx] if idx < len(r) else "" for r in data_rows]
        ctype = _infer_col_type(vals)
        col_types.append(ctype)
        if ctype == "TEXT":
            uniq = []
            for v in vals:
                sv = v.strip()
                if sv and sv not in uniq:
                    uniq.append(sv)
                if len(uniq) >= 200:
                    break
            sample_vals[c] = uniq

    short = re.sub(r"[^a-zA-Z0-9_]", "_", doc_id)[:24]
    tbl_name = f"_system_csv_{short}"
    view_name = f"v_csv_{short}"

    col_defs = ", ".join(f'"{c}" {t}' for c, t in zip(cols, col_types))
    conn.execute(f'DROP VIEW IF EXISTS "{view_name}"')
    conn.execute(f'DROP TABLE IF EXISTS "{tbl_name}"')
    conn.execute(f'CREATE TABLE "{tbl_name}" ({col_defs})')

    placeholders = ", ".join("?" for _ in cols)
    insert_sql = f'INSERT INTO "{tbl_name}" VALUES ({placeholders})'
    batch = [
        tuple(_coerce_val(r[i] if i < len(r) else "", col_types[i]) for i in range(len(cols)))
        for r in data_rows
        if any(cell.strip() for cell in r)
    ]
    conn.executemany(insert_sql, batch)
    col_select = ", ".join(f'"{c}"' for c in cols)
    conn.execute(f'CREATE VIEW "{view_name}" AS SELECT {col_select} FROM "{tbl_name}"')

    meta = {
        "doc_id": doc_id,
        "title": title,
        "view_name": view_name,
        "table_name": tbl_name,
        "columns": [{"name": c, "type": t} for c, t in zip(cols, col_types)],
        "samples": sample_vals,
        "row_count": len(batch),
    }
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS _system_csv_tables (
            doc_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            view_name TEXT NOT NULL,
            table_name TEXT NOT NULL,
            meta_json TEXT NOT NULL
        )
        """
    )
    conn.execute(
        "INSERT OR REPLACE INTO _system_csv_tables (doc_id, title, view_name, table_name, meta_json) VALUES (?, ?, ?, ?, ?)",
        (doc_id, title, view_name, tbl_name, json.dumps(meta)),
    )
    return meta


def is_csv_aggregation_query(query: str) -> bool:
    return bool(_AGG_CUE_RE.search(query or ""))


def pick_target_csv_meta(query: str, metas: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not metas:
        return None
    q_low = query.lower()
    # 1. Direct filename match
    for m in metas:
        t = m["title"].lower()
        stem = t.rsplit(".", 1)[0]
        if t in q_low or stem in q_low:
            return m
    # If question asks "how many days/hours/weeks/..." without naming a CSV, never hijack to SQL
    if _TIME_COUNT_RE.search(q_low):
        return None
    # 2. Require an explicit CSV entity or column match (not generic words)
    best: Tuple[int, Optional[Dict[str, Any]]] = (0, None)
    for m in metas:
        col_hits = 0
        entity_hits = 0
        for col in m.get("columns", []):
            cname = col["name"].lower()
            if re.search(rf"(?<![a-z0-9_]){re.escape(cname)}(?![a-z0-9_])", q_low):
                col_hits += 1
        for vals in (m.get("samples") or {}).values():
            for v in vals:
                if len(v) >= 2 and re.search(rf"(?<![a-z0-9_]){re.escape(v.lower())}(?![a-z0-9_])", q_low):
                    entity_hits += 1
                    break
        score = col_hits * 2 + entity_hits * 3
        if (entity_hits >= 1 or col_hits >= 2) and score > best[0]:
            best = (score, m)
    return best[1]


def generate_sql_for_csv(query: str, meta: Dict[str, Any], llm_fn: Any) -> Optional[str]:
    cols_desc = ", ".join(f"{c['name']} ({c['type']})" for c in meta["columns"])
    samples_desc = "; ".join(f"{k}: {v[:8]}" for k, v in (meta.get("samples") or {}).items() if v)
    prompt = (
        "Write ONE valid SQLite SELECT query to answer the user's question.\n"
        f"View name: {meta['view_name']}\n"
        f"Columns: {cols_desc}\n"
        f"Sample values: {samples_desc}\n"
        "Rules:\n"
        "- Output ONLY the raw SQL SELECT statement, no markdown, no explanation, no semicolon.\n"
        "- Use exact column names and exact case-sensitive string values from Sample values.\n"
        "- For highest/lowest row, use ORDER BY col DESC/ASC LIMIT 1.\n"
        f"Question: {query}"
    )
    raw = (llm_fn(prompt) or "").strip()
    # Strip markdown fences or leading/trailing noise
    raw = re.sub(r"^```(?:sql)?\s*", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\s*```$", "", raw).strip()
    m = re.search(r"(SELECT\b[\s\S]+)", raw, flags=re.IGNORECASE)
    if not m:
        return None
    sql = m.group(1).split(";")[0].strip()
    return sql


def _build_deterministic_sql(query: str, meta: Dict[str, Any]) -> Optional[str]:
    q_low = query.lower()
    view = meta["view_name"]
    cols = meta.get("columns", [])
    samples = meta.get("samples") or {}

    # 1. Match exact categorical filters from known column sample values
    where_clauses: List[str] = []
    for col_name, vals in samples.items():
        # Prefer longest match first so e.g. 'closed_won' beats 'won'
        for v in sorted(vals, key=len, reverse=True):
            if re.search(rf"(?<![a-z0-9_]){re.escape(v.lower())}(?![a-z0-9_])", q_low):
                safe_v = v.replace("'", "''")
                where_clauses.append(f'"{col_name}" = \'{safe_v}\'')
                break
    where_sql = f" WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    # 2. Pick target numeric column
    num_cols = [c["name"] for c in cols if c["type"] in ("INTEGER", "REAL")]
    target_num = None
    for nc in num_cols:
        if nc.lower() in q_low or nc.lower().replace("_", " ") in q_low:
            target_num = nc
            break
    if not target_num and num_cols:
        # Prefer spend/usd/arr/amount/price over pct/id
        for nc in num_cols:
            if any(k in nc.lower() for k in ("usd", "arr", "spend", "cost", "amount", "price", "revenue")):
                target_num = nc
                break
        if not target_num:
            target_num = num_cols[0]

    # 3. Determine aggregation / extremum
    if re.search(r"\b(highest|largest|most expensive|max|maximum)\b", q_low) and target_num:
        return f'SELECT * FROM "{view}"{where_sql} ORDER BY "{target_num}" DESC LIMIT 1'
    if re.search(r"\b(lowest|smallest|cheapest|min|minimum)\b", q_low) and target_num:
        return f'SELECT * FROM "{view}"{where_sql} ORDER BY "{target_num}" ASC LIMIT 1'

    want_count = bool(re.search(r"\b(how many|count|number of)\b", q_low))
    want_sum = bool(re.search(r"\b(total|sum|combined)\b", q_low))
    want_avg = bool(re.search(r"\b(average|avg|mean)\b", q_low))

    select_parts: List[str] = []
    if want_count:
        select_parts.append("COUNT(*) AS row_count")
    if want_sum and target_num:
        select_parts.append(f'SUM("{target_num}") AS total_{target_num}')
    elif want_avg and target_num:
        select_parts.append(f'ROUND(AVG("{target_num}"), 2) AS avg_{target_num}')

    if not select_parts:
        return None
    return f'SELECT {", ".join(select_parts)} FROM "{view}"{where_sql}'


def try_execute_csv_sql(
    db_path: str,
    query: str,
    metas: List[Dict[str, Any]],
    llm_fn: Any,
) -> Optional[Dict[str, Any]]:
    if not metas or not is_csv_aggregation_query(query):
        return None
    meta = pick_target_csv_meta(query, metas)
    if not meta:
        return None
    sql = _build_deterministic_sql(query, meta) or generate_sql_for_csv(query, meta, llm_fn)
    if not sql:
        return None
    try:
        res = execute_guarded_readonly_sql(db_path, sql, row_cap=50, timeout_s=3.0)
        res["source_doc"] = meta["title"]
        res["doc_id"] = meta["doc_id"]
        res["view_name"] = meta["view_name"]
        res["tainted"] = True
        return res
    except SQLGuardError:
        return None
    except Exception:
        return None
