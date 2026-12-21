"""Shared spreadsheet import pipeline for Ledger and Brain (.xlsx, .csv, optional .xls)."""
from __future__ import annotations

import csv
import io
import os
import re
from typing import Any, Optional

import openpyxl

SUPPORTED_EXTENSIONS = {".xlsx", ".csv", ".xls"}
RESERVED_COL_NAMES = {"row_id", "row_order", "created_at", "table_id"}


def get_max_import_bytes() -> int:
    """Return configured max upload size in bytes (default 25 MB)."""
    raw = os.getenv("LEDGER_IMPORT_MAX_BYTES", str(25 * 1024 * 1024))
    try:
        return max(1024, int(raw))
    except ValueError:
        return 25 * 1024 * 1024


class ConflictError(Exception):
    """Raised when a target table already exists and conflict_mode is 'error'."""


def sanitize_identifier(
    raw: str,
    *,
    fallback: str = "sheet",
    prefix: str = "t_",
    max_len: int = 64,
) -> str:
    """Sanitize a table or column identifier to lowercase [a-z0-9_], max 64 chars."""
    slug = re.sub(r"[^a-z0-9]+", "_", str(raw or "").strip().lower()).strip("_")
    if not slug:
        slug = fallback
    if slug[0].isdigit():
        slug = f"{prefix}{slug}"
    slug = slug[:max_len].strip("_")
    return slug or fallback


def sanitize_headers(raw_headers: list[str]) -> list[dict[str, str]]:
    """Sanitize and deduplicate column headers, returning [{title, name}, ...]."""
    used: set[str] = set()
    cols: list[dict[str, str]] = []
    for idx, raw in enumerate(raw_headers):
        title = str(raw).strip() if raw is not None and str(raw).strip() else f"col_{idx + 1}"
        base = sanitize_identifier(title, fallback=f"col_{idx + 1}", prefix="c_", max_len=64)
        slug = base
        counter = 1
        while slug in used or slug in RESERVED_COL_NAMES:
            suffix = f"_{counter}"
            slug = f"{base[: 64 - len(suffix)].rstrip('_')}{suffix}"
            counter += 1
        used.add(slug)
        cols.append({"title": title, "name": slug})
    return cols


def _trim_trailing_empty_rows(rows: list[list[str]]) -> list[list[str]]:
    while rows and not any(cell.strip() for cell in rows[-1]):
        rows.pop()
    return rows


def _parse_xlsx(raw_bytes: bytes, sheet_name: Optional[str]) -> tuple[list[str], str, list[list[str]]]:
    try:
        wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
    except Exception as exc:
        raise ValueError(f"Invalid .xlsx workbook: {exc}") from exc
    try:
        sheets = list(wb.sheetnames)
        if not sheets:
            raise ValueError("Workbook contains no sheets.")
        selected = sheet_name if sheet_name else sheets[0]
        if selected not in sheets:
            raise ValueError(f"Sheet '{selected}' not found in workbook.")
        ws = wb[selected]
        rows: list[list[str]] = []
        for row in ws.iter_rows(values_only=True):
            rows.append(["" if v is None else str(v) for v in row])
        return sheets, selected, _trim_trailing_empty_rows(rows)
    finally:
        wb.close()


def _parse_csv(raw_bytes: bytes) -> tuple[list[str], str, list[list[str]]]:
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw_bytes.decode("latin-1")
    rows = [[str(c) for c in row] for row in csv.reader(io.StringIO(text))]
    return ["Sheet1"], "Sheet1", _trim_trailing_empty_rows(rows)


def _parse_xls(raw_bytes: bytes, sheet_name: Optional[str]) -> tuple[list[str], str, list[list[str]]]:
    try:
        import xlrd  # type: ignore
    except ImportError as exc:
        raise ValueError("Legacy .xls support requires xlrd; please save as .xlsx or .csv.") from exc
    try:
        wb = xlrd.open_workbook(file_contents=raw_bytes)
    except Exception as exc:
        raise ValueError(f"Invalid .xls workbook: {exc}") from exc
    sheets = wb.sheet_names()
    if not sheets:
        raise ValueError("Workbook contains no sheets.")
    selected = sheet_name if sheet_name else sheets[0]
    if selected not in sheets:
        raise ValueError(f"Sheet '{selected}' not found in workbook.")
    ws = wb.sheet_by_name(selected)
    rows = [["" if ws.cell_value(r, c) is None else str(ws.cell_value(r, c)) for c in range(ws.ncols)] for r in range(ws.nrows)]
    return sheets, selected, _trim_trailing_empty_rows(rows)


def parse_spreadsheet(
    filename: str,
    raw_bytes: bytes,
    sheet_name: Optional[str] = None,
) -> dict[str, Any]:
    """Parse .xlsx, .csv, or optional .xls bytes into normalized headers and rows."""
    clean_name = os.path.basename(filename or "upload")
    ext = os.path.splitext(clean_name)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type '{ext}'. Supported formats: .xlsx, .csv")

    if ext == ".xlsx":
        sheets, selected, rows = _parse_xlsx(raw_bytes, sheet_name)
    elif ext == ".csv":
        sheets, selected, rows = _parse_csv(raw_bytes)
    else:
        sheets, selected, rows = _parse_xls(raw_bytes, sheet_name)

    if not rows or not any(cell.strip() for cell in rows[0]):
        raise ValueError("Sheet is empty or missing headers.")

    max_cols = max(len(r) for r in rows)
    headers_raw = rows[0] + [""] * (max_cols - len(rows[0]))
    columns = sanitize_headers(headers_raw)
    data_rows = [r + [""] * (max_cols - len(r)) for r in rows[1:]]

    return {
        "filename": clean_name,
        "ext": ext,
        "sheets": sheets,
        "selected_sheet": selected,
        "columns": columns,
        "rows": data_rows,
    }


def _suggested_table_name(filename: str, ext: str, selected_sheet: str) -> str:
    stem = os.path.splitext(os.path.basename(filename))[0]
    if ext in (".xlsx", ".xls"):
        return sanitize_identifier(f"{stem}_{selected_sheet}")
    return sanitize_identifier(stem)


def _table_exists(conn: Any, table_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM ledger_sheets WHERE LOWER(table_name) = LOWER(?) "
        "UNION ALL SELECT 1 FROM sd_tables WHERE LOWER(name) = LOWER(?) LIMIT 1",
        (table_name, table_name),
    ).fetchone()
    return row is not None


def preview_spreadsheet(
    db: Any,
    filename: str,
    raw_bytes: bytes,
    sheet_name: Optional[str] = None,
) -> dict[str, Any]:
    """Parse spreadsheet and return preview metadata + conflict check."""
    parsed = parse_spreadsheet(filename, raw_bytes, sheet_name=sheet_name)
    suggested = _suggested_table_name(parsed["filename"], parsed["ext"], parsed["selected_sheet"])
    conn = db._raw_conn()
    try:
        exists = _table_exists(conn, suggested)
    finally:
        conn.close()
    return {
        "filename": parsed["filename"],
        "sheets": parsed["sheets"],
        "selected_sheet": parsed["selected_sheet"],
        "suggested_table_name": suggested,
        "table_exists": exists,
        "headers": [c["title"] for c in parsed["columns"]],
        "row_count": len(parsed["rows"]),
        "sample_rows": parsed["rows"][:5],
    }


def _insert_rows_batch(
    conn: Any,
    table_id: int,
    col_ids: list[int],
    rows: list[list[str]],
    start_order: int = 0,
) -> None:
    if not rows or not col_ids:
        return
    # Reserve contiguous row IDs cleanly via executemany + last_insert_rowid or per-row insert
    row_id_start = conn.execute("SELECT COALESCE(MAX(id), 0) FROM sd_rows").fetchone()[0] + 1
    row_tuples = [(row_id_start + i, table_id, start_order + i) for i in range(len(rows))]
    conn.executemany(
        "INSERT INTO sd_rows (id, table_id, row_order) VALUES (?, ?, ?)",
        row_tuples,
    )
    cell_tuples = [
        (row_id_start + r_idx, col_ids[c_idx], val)
        for r_idx, row in enumerate(rows)
        for c_idx, val in enumerate(row[: len(col_ids)])
    ]
    conn.executemany(
        "INSERT OR REPLACE INTO sd_cells (row_id, col_id, value) VALUES (?, ?, ?)",
        cell_tuples,
    )


def import_spreadsheet(
    db: Any,
    filename: str,
    raw_bytes: bytes,
    *,
    sheet_name: Optional[str] = None,
    table_name: Optional[str] = None,
    conflict_mode: str = "error",
    brain_doc_id: Optional[str] = None,
) -> dict[str, Any]:
    """Import parsed spreadsheet into sd_tables/sd_columns/sd_rows/sd_cells and ledger_sheets."""
    if conflict_mode not in ("error", "rename", "append", "replace"):
        raise ValueError(f"Invalid conflict_mode '{conflict_mode}'.")

    parsed = parse_spreadsheet(filename, raw_bytes, sheet_name=sheet_name)
    target_name = (
        sanitize_identifier(table_name)
        if table_name and table_name.strip()
        else _suggested_table_name(parsed["filename"], parsed["ext"], parsed["selected_sheet"])
    )
    display_name = f"{parsed['filename']} — {parsed['selected_sheet']}"
    columns = parsed["columns"]
    data_rows = parsed["rows"]

    conn = db._raw_conn()
    try:
        exists = _table_exists(conn, target_name)
        table_id: int

        if exists and conflict_mode == "error":
            raise ConflictError(f"Table '{target_name}' already exists.")

        if exists and conflict_mode == "rename":
            base = target_name
            counter = 1
            while _table_exists(conn, target_name):
                suffix = f"_{counter}"
                target_name = f"{base[: 64 - len(suffix)].rstrip('_')}{suffix}"
                counter += 1
            exists = False

        if exists and conflict_mode == "append":
            tbl_row = conn.execute(
                "SELECT id FROM sd_tables WHERE LOWER(name) = LOWER(?) LIMIT 1",
                (target_name,),
            ).fetchone()
            if not tbl_row:
                raise ValueError(f"Existing table '{target_name}' cannot be appended to.")
            table_id = int(tbl_row["id"])
            existing_cols = conn.execute(
                "SELECT id, name FROM sd_columns WHERE table_id=? ORDER BY col_order",
                (table_id,),
            ).fetchall()
            existing_slugs = [c["name"] for c in sanitize_headers([c["name"] for c in existing_cols])]
            incoming_slugs = [c["name"] for c in columns]
            if existing_slugs != incoming_slugs:
                raise ValueError("Column headers do not match existing table for append.")
            col_ids = [int(c["id"]) for c in existing_cols]
            max_order = conn.execute(
                "SELECT COALESCE(MAX(row_order), -1) FROM sd_rows WHERE table_id=?",
                (table_id,),
            ).fetchone()[0]
            _insert_rows_batch(conn, table_id, col_ids, data_rows, start_order=max_order + 1)
            conn.execute("UPDATE sd_tables SET updated_at=datetime('now') WHERE id=?", (table_id,))
            total_rows = conn.execute("SELECT COUNT(*) FROM sd_rows WHERE table_id=?", (table_id,)).fetchone()[0]
            conn.execute(
                """
                INSERT INTO ledger_sheets (table_name, display_name, source_filename, sheet_name, row_count, col_count, brain_doc_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(table_name) DO UPDATE SET
                    row_count = excluded.row_count,
                    brain_doc_id = COALESCE(excluded.brain_doc_id, ledger_sheets.brain_doc_id),
                    imported_at = datetime('now')
                """,
                (target_name, display_name, parsed["filename"], parsed["selected_sheet"], total_rows, len(col_ids), brain_doc_id),
            )
            conn.commit()
        else:
            if exists and conflict_mode == "replace":
                old_rows = conn.execute(
                    "SELECT id, name FROM sd_tables WHERE LOWER(name) = LOWER(?)",
                    (target_name,),
                ).fetchall()
                for old in old_rows:
                    conn.execute("DELETE FROM sd_tables WHERE id=?", (old["id"],))
                    conn.execute(f"DROP VIEW IF EXISTS v_{db._slugify(old['name'])}")
                conn.execute("DELETE FROM ledger_sheets WHERE LOWER(table_name) = LOWER(?)", (target_name,))

            cur = conn.execute("INSERT INTO sd_tables (name) VALUES (?)", (target_name,))
            table_id = int(cur.lastrowid)
            col_ids: list[int] = []
            for idx, col in enumerate(columns):
                ccur = conn.execute(
                    "INSERT INTO sd_columns (table_id, name, col_type, col_order, width) VALUES (?, ?, 'text', ?, 150)",
                    (table_id, col["title"], idx),
                )
                col_ids.append(int(ccur.lastrowid))
            _insert_rows_batch(conn, table_id, col_ids, data_rows, start_order=0)
            conn.execute(
                """
                INSERT INTO ledger_sheets (table_name, display_name, source_filename, sheet_name, row_count, col_count, brain_doc_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(table_name) DO UPDATE SET
                    display_name = excluded.display_name,
                    source_filename = excluded.source_filename,
                    sheet_name = excluded.sheet_name,
                    row_count = excluded.row_count,
                    col_count = excluded.col_count,
                    brain_doc_id = COALESCE(excluded.brain_doc_id, ledger_sheets.brain_doc_id),
                    imported_at = datetime('now')
                """,
                (target_name, display_name, parsed["filename"], parsed["selected_sheet"], len(data_rows), len(col_ids), brain_doc_id),
            )
            conn.commit()
    finally:
        conn.close()

    db._rebuild_table_view(table_id)
    return {
        "table_id": table_id,
        "table_name": target_name,
        "display_name": display_name,
        "sheet_name": parsed["selected_sheet"],
        "columns": columns,
        "rows": data_rows,
        "row_count": len(data_rows),
    }
