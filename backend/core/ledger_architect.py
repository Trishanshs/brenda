"""
Ledger Architect Skill & 3-Stage Tier-2 Agent for Finch OS.
Designs and builds institutional-grade, formula-driven multi-tab spreadsheets
using the Tier-2 Reasoner model (32k context, temperature 0.1).
"""

import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("LedgerArchitect")

LEDGER_ARCHITECT_RULES = """You are a Senior Financial Modeler and Spreadsheet Architect.
Follow these non-negotiable modeling standards:
1. SEPARATION OF CONCERNS:
   - Never mix hardcoded inputs and calculated outputs in the same cell.
   - Put key drivers/assumptions in a dedicated inputs/assumptions tab (or clearly labeled input column), styled with blue text (#60a5fa) and subtle tint (rgba(59,130,246,0.08)).
   - Every derived metric, total, margin, variance, or forecast MUST use a live formula starting with `=` (`SUM`, `AVG`, `IF`, `ROUND`, `SUMPRODUCT`, or cross-sheet `'Tab Name'!B3`).
2. NO DUPLICATE HEADER ROWS:
   - The `columns` array defines the table's header row. Do NOT repeat the column names as Row 1 inside `rows`.
   - Row 1 of `rows` is the FIRST DATA ROW (which is A1, B1, C1 in A1 formula notation!).
3. CONSISTENT COLUMN FORMATTING:
   - Assign explicit `format` on every numeric column: `{"type": "currency", "decimals": 0}`, `{"type": "percent", "decimals": 1}`, or `{"type": "number", "decimals": 2}`.
   - Use raw numbers (e.g. `29`, `0.15`) in numeric cells, never `"$29"` or `"15%"` strings, so formulas calculate cleanly.
4. DARK-MODE-NATIVE PALETTE:
   - Never use bright white/light-gray backgrounds (`#ffffff`, `#f1f5f9`).
   - Editable inputs: `{"fg": "#60a5fa", "bg": "#0f172a"}`.
   - Total / Summary rows: `{"bold": true, "bg": "#1e293b", "fg": "#f8fafc"}`.
   - Section divider / sub-header rows: `{"bold": true, "bg": "#162032", "fg": "#93c5fd"}`.
5. SANITY CHECKS:
   - On financial/forecast tabs, include a validation/check row using `=IF(ROUND(..., 2)=0, "OK", "CHECK")` where appropriate."""


def _col_letter(idx: int) -> str:
    """0-indexed column index -> Excel column letter (0 -> A, 25 -> Z, 26 -> AA)."""
    res = ""
    n = idx + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        res = chr(65 + rem) + res
    return res


def _extract_json(raw: str) -> Optional[Any]:
    if not raw:
        return None
    text = raw.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    start = text.find("{")
    end = text.rfind("}")
    arr_start = text.find("[")
    arr_end = text.rfind("]")
    if arr_start != -1 and (start == -1 or arr_start < start) and arr_end > arr_start:
        try:
            return json.loads(text[arr_start : arr_end + 1])
        except Exception:
            pass
    if start != -1 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except Exception:
            pass
    return None


def build_active_ledger_context(sovereign_db: Any, active_id: Any = None, max_tables: int = 4) -> str:
    """Summarize active and recent Ledger tables with exact A1 coordinate maps."""
    if not sovereign_db:
        return ""
    try:
        tables = sovereign_db.list_tables() or []
    except Exception:
        return ""
    if not tables:
        return ""

    # Prioritize active_id, then recently updated non-empty tables
    ordered = []
    if active_id is not None:
        for t in tables:
            if str(t["id"]) == str(active_id):
                ordered.append(t)
                break
    for t in tables:
        if len(ordered) >= max_tables:
            break
        if t not in ordered and (t.get("row_count") or 0) > 0:
            ordered.append(t)

    lines = []
    for t in ordered:
        try:
            data = sovereign_db.get_data(int(t["id"]))
            cols = data.get("columns") or []
            rows = data.get("data") or []
            col_desc = ", ".join([f"{_col_letter(i)}={c['name']}" for i, c in enumerate(cols)])
            lines.append(f"Table '{t['name']}' (id={t['id']}, {len(rows)} rows) Columns: [{col_desc}]")
            for r_idx, row in enumerate(rows[:10]):
                row_num = r_idx + 1
                preview = ", ".join(
                    [f"{_col_letter(c_idx)}{row_num}={repr(val)}" for c_idx, val in enumerate(row) if str(val or "").strip()]
                )
                if preview:
                    lines.append(f"  Row {row_num}: {preview}")
        except Exception as e:
            logger.debug(f"Context read skipped for table {t.get('id')}: {e}")
    return "\n".join(lines)


def format_coord_map(tab_name: str, columns: List[Dict[str, Any]], rows: List[Any]) -> str:
    """Build a compact coordinate map of a newly created tab for downstream tabs."""
    col_desc = ", ".join([f"{_col_letter(i)}={c.get('name', f'Col{i+1}')}" for i, c in enumerate(columns)])
    lines = [f"Tab '{tab_name}' Columns: [{col_desc}]"]
    for r_idx, row in enumerate(rows[:20]):
        cells = row.get("cells", []) if isinstance(row, dict) else row
        row_num = r_idx + 1
        items = []
        for c_idx, cell in enumerate(cells or []):
            val = cell.get("value") if isinstance(cell, dict) else cell
            if val is not None and str(val).strip() != "":
                items.append(f"{_col_letter(c_idx)}{row_num}={val}")
        if items:
            lines.append(f"  Row {row_num}: " + ", ".join(items[:8]))
    return "\n".join(lines)


def architect_workbook(
    prompt: str,
    answers: Dict[str, Any],
    source_ctx: str,
    active_ctx: str,
    active_id: Any = None,
) -> Optional[Dict[str, Any]]:
    """Stage A: Use Tier-2 Reasoner to design the workbook architecture (tabs & columns)."""
    from core.llm_client import query_chairman

    sys_prompt = f"""{LEDGER_ARCHITECT_RULES}

TASK: Design a Project blueprint (a cohesive mini-workspace of tables and subsections tailored to the user's exact domain and request).
Respond with valid JSON ONLY matching this abstract structure:
{{
  "project_name": "<concise Project name>",
  "project_description": "<1 sentence description>",
  "title": "<concise build title>",
  "summary": "<1-2 sentence summary of the project tables, subsections, and how they link>",
  "thoughts": "<brief modeling rationale: which tables are standalone vs. combined with subsections, and what columns the user needs>",
  "follow_ups": ["<3 relevant next-step actions for this specific project>"],
  "tabs": [
    {{
      "name": "<Table Name>",
      "purpose": "<what this table tracks or calculates>",
      "subsections": ["<optional subsection names if this table groups multiple related blocks, else []>"],
      "mode": "create",
      "target_table_id": null,
      "columns": [
        {{"name": "<Column Header>", "type": "text|number", "width": 180, "format": {{"type": "auto|currency|percent|number", "decimals": 0}}}}
      ]
    }}
  ],
  "app_layout": {{
    "kpis": [
      {{"label": "<Headline KPI>", "ref": "'<Table Name>'!B1", "format": "currency|percent|number|text"}}
    ],
    "controls": [
      {{"label": "<Editable Input>", "ref": "'<Table Name>'!B2", "type": "slider|number|toggle", "min": 0, "max": 1000, "step": 10}}
    ],
    "charts": [
      {{"title": "<Chart Title>", "type": "bar|line|donut", "table": "<Table Name>", "x_col": 0, "y_cols": [1]}}
    ],
    "widgets": [
      {{"title": "<Widget Title>", "table": "<Table Name>", "kind": "status_table|subsection_cards"}}
    ]
  }}
}}
Guidelines:
- Design the exact tables, subsections, and columns that fit the user's specific request (could be any domain: finance, operations, fitness, inventory, research, events, etc.).
- Put core/foundational data in a standalone table when it deserves its own schema, and group related sub-analyses as `subsections` inside a shared table that pulls from the foundational table via `='Table Name'!Cell`.
- In `app_layout`, include 2-4 `kpis` pointing to key output/formula cells, 1-4 `controls` pointing to editable input cells, 1-2 `charts` for numeric/time-series tables, and `widgets` for status/subsection tables.
- If the user asks to modify/add to an existing table shown in Active Workspace Context, you may set `mode: "edit"` and `target_table_id` to that table's id, or create a linked table in the project.
- NEVER copy placeholder names; tailor every project, table, subsection, and column to the user's exact prompt."""

    ans_str = "\n".join([f"- {k}: {v}" for k, v in (answers or {}).items()]) or "None"
    user_msg = f"User Request: {prompt}\nClarification Answers:\n{ans_str}\nActive Table ID: {active_id}\n"
    if active_ctx:
        user_msg += f"\nExisting Ledger Tables (for linking or editing):\n{active_ctx}\n"
    if source_ctx:
        user_msg += f"\nAttached Sources:\n{source_ctx}\n"

    raw = query_chairman(user_msg, tier="tier2", system_prompt=sys_prompt, clean_response=False)
    parsed = _extract_json(raw)
    if isinstance(parsed, dict) and isinstance(parsed.get("tabs"), list) and parsed["tabs"]:
        return parsed
    return None


def build_tab_rows(
    tab_spec: Dict[str, Any],
    prior_maps: List[str],
    prompt: str,
    answers: Dict[str, Any],
    source_ctx: str,
    active_ctx: str,
) -> List[List[Any]]:
    """Stage B: Use Tier-2 Reasoner to populate one tab's rows & formulas with exact coordinate awareness."""
    from core.llm_client import query_chairman

    tname = tab_spec.get("name", "Sheet")
    purpose = tab_spec.get("purpose", "")
    subsections = tab_spec.get("subsections") or []
    cols = tab_spec.get("columns") or []
    col_map_str = ", ".join([f"{_col_letter(i)}={c.get('name')}" for i, c in enumerate(cols)])
    sec_hint = (
        f"\nSubsections to include inside this table: {json.dumps(subsections)}\n"
        "- Before each subsection's rows, insert ONE section banner row whose first cell is "
        '{"value": "<Subsection Name>", "style": {"section": "<Subsection Name>", "bold": true, "bg": "#162032", "fg": "#93c5fd"}} '
        "and remaining cells are empty."
        if subsections
        else ""
    )

    sys_prompt = f"""{LEDGER_ARCHITECT_RULES}

TASK: Generate the data rows for ONE table: '{tname}'.
Columns (already created as headers — DO NOT repeat them as Row 1): [{col_map_str}]
Table Purpose: {purpose}{sec_hint}

Respond with valid JSON ONLY:
{{
  "rows": [
    [
      {{"value": "<text or number or =formula>"}},
      {{"value": 100, "style": {{"fg": "#60a5fa", "bg": "#0f172a"}}}},
      {{"value": "=B1*12", "style": {{"bold": true, "bg": "#1e293b", "fg": "#f8fafc"}}}}
    ]
  ]
}}
CRITICAL RULES:
- Row 1 in `rows` is A1, B1, C1... (there is NO header row in `rows`).
- Generate 6 to 15 realistic, well-structured rows (including Totals/Summary rows where helpful).
- Use exact cell coordinates from Prior Tables or Existing Ledger Tables below for cross-sheet references like `='Table Name'!B2`.
- Every row MUST be a JSON array of {len(cols)} cell objects `{{"value": ...}}`."""

    ctx_parts = [f"Overall Goal: {prompt}"]
    if answers:
        ctx_parts.append("User Answers: " + json.dumps(answers))
    if prior_maps:
        ctx_parts.append("Already-Built Tables (exact A1 coordinates):\n" + "\n\n".join(prior_maps))
    if active_ctx:
        ctx_parts.append("Existing Ledger Tables:\n" + active_ctx)
    if source_ctx:
        ctx_parts.append("Attached Sources:\n" + source_ctx)

    raw = query_chairman("\n\n".join(ctx_parts), tier="tier2", system_prompt=sys_prompt, clean_response=False)
    parsed = _extract_json(raw)
    if isinstance(parsed, list):
        return parsed
    if isinstance(parsed, dict) and isinstance(parsed.get("rows"), list):
        return parsed["rows"]
    return []


def _norm_key(s: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def _map_dict_row_to_cells(row: Dict[str, Any], norm_cols: List[str]) -> List[Any]:
    """Map dict-keyed row to column order using exact normalized, substring, then positional fallback."""
    norm_entries = [(_norm_key(k), v) for k, v in row.items()]
    used = set()
    cells: List[Any] = []
    for nc in norm_cols:
        matched_idx = None
        if nc:
            for idx, (nk, _) in enumerate(norm_entries):
                if idx not in used and nk == nc:
                    matched_idx = idx
                    break
            if matched_idx is None and len(nc) >= 2:
                for idx, (nk, _) in enumerate(norm_entries):
                    if idx not in used and len(nk) >= 2 and (nc in nk or nk in nc):
                        matched_idx = idx
                        break
        if matched_idx is not None:
            used.add(matched_idx)
            cells.append(norm_entries[matched_idx][1])
        else:
            cells.append(None)

    # Positional fallback for any unmatched columns using remaining dict values in order
    remaining = [v for idx, (_, v) in enumerate(norm_entries) if idx not in used]
    rem_iter = iter(remaining)
    return [next(rem_iter, "") if c is None else c for c in cells]


def audit_and_repair_tab(columns: List[Dict[str, Any]], rows: List[Any]) -> List[List[Any]]:
    """Stage C: Deterministic auditor — normalizes row shapes, strips duplicate headers, enforces dark-mode contrast."""
    if not rows:
        return []

    col_names = [str(c.get("name", "")).strip().lower() for c in columns]
    norm_cols = [_norm_key(c.get("name", "")) for c in columns]
    num_cols = len(columns)
    cleaned: List[List[Any]] = []

    for r_idx, row in enumerate(rows):
        # Support: list of cells, {"cells": [...]}, or dict keyed by column name
        if isinstance(row, dict):
            if isinstance(row.get("cells"), list):
                cells = row["cells"]
            else:
                cells = _map_dict_row_to_cells(row, norm_cols)
        elif isinstance(row, list):
            cells = row
        else:
            continue

        # Never strip a section banner row; only strip Row 0 if it duplicates column header names
        first_cell_style = cells[0].get("style", {}) if cells and isinstance(cells[0], dict) else {}
        is_section = isinstance(first_cell_style, dict) and bool(first_cell_style.get("section"))
        if r_idx == 0 and num_cols > 0 and not is_section:
            row_texts = [
                str(c.get("value") if isinstance(c, dict) else c or "").strip().lower()
                for c in cells[:num_cols]
            ]
            matches = sum(1 for a, b in zip(row_texts, col_names) if a and b and a == b)
            if matches >= max(2, num_cols // 2 + 1):
                continue

        norm_row: List[Any] = []
        for c_idx in range(num_cols):
            cell = cells[c_idx] if c_idx < len(cells) else {"value": ""}
            if isinstance(cell, dict):
                val = "" if cell.get("value") is None else cell.get("value")
                st = dict(cell.get("style") or {})
                bg = str(st.get("bg") or "").lower()
                # Replace harsh light backgrounds with dark-mode-native slate
                if bg.startswith("#") and len(bg) == 7 and bg[1] in "cdef":
                    st["bg"] = "#1e293b"
                    if not st.get("fg") or str(st.get("fg")).lower() in ("#0f172a", "#000000"):
                        st["fg"] = "#f8fafc"
                norm_row.append({"value": val, "style": st} if st else {"value": val})
            else:
                norm_row.append({"value": "" if cell is None else cell})
        cleaned.append(norm_row)

    return cleaned
