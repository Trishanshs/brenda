"""
Sovereign Ledger Mixin — Ported from Bonsai Ledger (projects, tables, columns, rows, cells, formulas, exports, triggers).
"""
from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import time
import uuid
from typing import Any, Optional

logger = logging.getLogger(__name__)


class SovereignLedgerMixin:
    """Mixin for SovereignDB providing full Ledger (sd_*) project/spreadsheet/formula/export support."""

    def _init_sd_schema(self, conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sd_projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                app_layout_json TEXT DEFAULT '{}',
                created_at TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS sd_builder_runs (
                id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS sd_tables (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                project_id INTEGER DEFAULT NULL,
                app_layout_json TEXT DEFAULT '{}',
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS sd_columns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                table_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                col_type TEXT DEFAULT 'text',
                col_order INTEGER DEFAULT 0,
                width INTEGER DEFAULT 150,
                format_json TEXT DEFAULT '{}',
                FOREIGN KEY (table_id) REFERENCES sd_tables(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS sd_rows (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                table_id INTEGER NOT NULL,
                row_order INTEGER DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (table_id) REFERENCES sd_tables(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS sd_cells (
                row_id INTEGER NOT NULL,
                col_id INTEGER NOT NULL,
                value TEXT DEFAULT '',
                style_json TEXT DEFAULT '{}',
                PRIMARY KEY (row_id, col_id),
                FOREIGN KEY (row_id) REFERENCES sd_rows(id) ON DELETE CASCADE,
                FOREIGN KEY (col_id) REFERENCES sd_columns(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS sd_ledger_triggers (
                id TEXT PRIMARY KEY,
                table_id INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                condition_json TEXT DEFAULT '{}',
                action_type TEXT NOT NULL,
                action_config_json TEXT DEFAULT '{}',
                enabled INTEGER DEFAULT 1,
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (table_id) REFERENCES sd_tables(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS ledger_sheets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                table_name TEXT UNIQUE NOT NULL,
                display_name TEXT NOT NULL,
                source_filename TEXT NOT NULL,
                sheet_name TEXT NOT NULL,
                row_count INTEGER NOT NULL,
                col_count INTEGER NOT NULL,
                brain_doc_id TEXT,
                imported_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            """
        )
        cols = {r[1] for r in conn.execute("PRAGMA table_info(sd_tables)").fetchall()}
        if "app_layout_json" not in cols:
            conn.execute("ALTER TABLE sd_tables ADD COLUMN app_layout_json TEXT DEFAULT '{}'")

    def _dispatch_post_commit_events(self, table_id: int, event_type: str, **kwargs: Any) -> None:
        return None

    def _raw_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    @staticmethod
    def _slugify(name: str) -> str:
        s = str(name).strip().lower()
        has_leading = s.startswith('_')
        slug = re.sub(r'[^a-zA-Z0-9_]+', '_', s).strip('_')
        if has_leading:
            slug = f"_{slug}"
        if not slug or slug == "_":
            slug = "table"
        if slug[0].isdigit():
            slug = f"t_{slug}"
        return slug

    @staticmethod
    def _col_slug(name: str, used_names: set) -> str:
        slug = re.sub(r'[^a-zA-Z0-9]+', '_', str(name).strip().lower()).strip('_')
        if not slug:
            slug = "col"
        if slug[0].isdigit():
            slug = f"c_{slug}"
        base = slug
        counter = 1
        while slug in used_names or slug in ("row_id", "row_order", "created_at", "table_id"):
            slug = f"{base}_{counter}"
            counter += 1
        used_names.add(slug)
        return slug

    def _rebuild_table_view(self, table_id: int):
        """
        Generate or replace a sanitized SQLite VIEW named v_<slug> (e.g. v_leads, v_invoices)
        for the given table_id. Numeric columns are cast to REAL with currency symbols stripped.
        """
        try:
            with self._conn() as conn:
                table = conn.execute("SELECT id, name FROM sd_tables WHERE id=?", (table_id,)).fetchone()
                if not table:
                    return
                
                table_name = table["name"]
                table_slug = self._slugify(table_name)
                view_name = f"v_{table_slug}"
                
                columns = conn.execute(
                    "SELECT id, name, col_type, col_order FROM sd_columns WHERE table_id=? ORDER BY col_order",
                    (table_id,)
                ).fetchall()
                
                conn.execute(f"DROP VIEW IF EXISTS {view_name}")
                
                if not columns:
                    conn.execute(f"""
                        CREATE VIEW {view_name} AS
                        SELECT id AS row_id, row_order, created_at
                        FROM sd_rows
                        WHERE table_id = {table_id}
                    """)
                    conn.commit()
                    return

                used_cols = set()
                select_parts = [
                    "r.id AS row_id",
                    "r.row_order AS row_order",
                    "r.created_at AS created_at"
                ]
                
                for col in columns:
                    cid = col["id"]
                    cname = col["name"]
                    ctype = (col["col_type"] or "text").lower()
                    cslug = self._col_slug(cname, used_cols)
                    
                    if ctype in ("numeric", "number", "currency", "float", "int", "integer"):
                        expr = (
                            f"MAX(CASE WHEN c.col_id = {cid} THEN "
                            f"CAST(REPLACE(REPLACE(REPLACE(REPLACE(c.value, '$', ''), ',', ''), ' ', ''), '%', '') AS REAL) "
                            f"END) AS {cslug}"
                        )
                    else:
                        expr = f"MAX(CASE WHEN c.col_id = {cid} THEN c.value END) AS {cslug}"
                    select_parts.append(expr)
                    
                cols_clause = ",\n                    ".join(select_parts)
                view_sql = f"""
                    CREATE VIEW {view_name} AS
                    SELECT
                        {cols_clause}
                    FROM sd_rows r
                    LEFT JOIN sd_cells c ON r.id = c.row_id
                    WHERE r.table_id = {table_id}
                    GROUP BY r.id, r.row_order, r.created_at
                """
                
                conn.execute(view_sql)
                conn.commit()
                logger.info(f"Rebuilt SQLite view {view_name} for table {table_id} ({table_name})")
        except Exception as e:
            logger.error(f"Error rebuilding view for table {table_id}: {e}")

    def _rebuild_all_views(self):
        """Rebuild materialized/relational SQLite views for all registered sd_tables."""
        try:
            with self._conn() as conn:
                tables = conn.execute("SELECT id FROM sd_tables").fetchall()
            for t in tables:
                self._rebuild_table_view(t["id"])
        except Exception as e:
            logger.error(f"Error rebuilding all views: {e}")

    # ═══════════════════════════════════════════
    # Table CRUD
    # ═══════════════════════════════════════════

    def create_project(self, name: str, description: str = "", app_layout: dict = None) -> dict:
        layout_str = json.dumps(app_layout or {})
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO sd_projects (name, description, app_layout_json) VALUES (?, ?, ?)",
                (name, description or "", layout_str)
            )
            pid = cur.lastrowid
            conn.commit()
        return {"id": pid, "name": name, "description": description or "", "app_layout": app_layout or {}}

    def update_project_layout(self, project_id: int, app_layout: dict) -> bool:
        with self._conn() as conn:
            conn.execute(
                "UPDATE sd_projects SET app_layout_json=? WHERE id=?",
                (json.dumps(app_layout or {}), project_id)
            )
            conn.commit()
        return True

    def get_table_app_layout(self, table_id: int) -> dict:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COALESCE(app_layout_json, '{}') AS app_layout_json FROM sd_tables WHERE id=?",
                (table_id,),
            ).fetchone()
            if not row:
                return {}
            try:
                val = json.loads(row["app_layout_json"] or "{}")
                return val if isinstance(val, dict) else {}
            except Exception:
                return {}

    def update_table_app_layout(self, table_id: int, app_layout: dict) -> dict:
        clean = app_layout if isinstance(app_layout, dict) else {}
        with self._conn() as conn:
            conn.execute(
                "UPDATE sd_tables SET app_layout_json=?, updated_at=datetime('now') WHERE id=?",
                (json.dumps(clean), table_id),
            )
            conn.commit()
        return clean

    def save_builder_run(self, run_id: str, kind: str, payload: dict) -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO sd_builder_runs (id, kind, payload_json) VALUES (?, ?, ?)",
                (str(run_id), str(kind), json.dumps(payload))
            )
            conn.commit()

    def get_builder_run(self, run_id: str, kind: str) -> Optional[dict]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT payload_json FROM sd_builder_runs WHERE id=? AND kind=?",
                (str(run_id), str(kind))
            ).fetchone()
            if not row:
                return None
            try:
                return json.loads(row["payload_json"])
            except Exception:
                return None

    def delete_builder_run(self, run_id: str, kind: str) -> None:
        with self._conn() as conn:
            conn.execute(
                "DELETE FROM sd_builder_runs WHERE id=? AND kind=?",
                (str(run_id), str(kind))
            )
            conn.commit()

    def list_projects(self) -> list:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, name, description, COALESCE(app_layout_json, '{}') AS app_layout_json, created_at FROM sd_projects ORDER BY id DESC"
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                try:
                    d["app_layout"] = json.loads(d.pop("app_layout_json", "{}") or "{}")
                except Exception:
                    d["app_layout"] = {}
                out.append(d)
            return out

    def delete_project(self, project_id: int) -> list:
        """Delete a project and all tables belonging to it."""
        with self._conn() as conn:
            tids = [r["id"] for r in conn.execute("SELECT id FROM sd_tables WHERE project_id=?", (project_id,)).fetchall()]
        for tid in tids:
            self.delete_table(tid)
        with self._conn() as conn:
            conn.execute("DELETE FROM sd_projects WHERE id=?", (project_id,))
            conn.commit()
        return tids

    def list_tables(self) -> list:
        with self._conn() as conn:
            tables = conn.execute(
                """
                SELECT t.id, t.name, t.project_id, p.name AS project_name, t.created_at, t.updated_at
                FROM sd_tables t
                LEFT JOIN sd_projects p ON t.project_id = p.id
                ORDER BY t.id
                """
            ).fetchall()
            result = []
            for t in tables:
                row_count = conn.execute(
                    "SELECT COUNT(*) FROM sd_rows WHERE table_id=?", (t["id"],)
                ).fetchone()[0]
                sec_rows = conn.execute(
                    """
                    SELECT r.row_order, c.value, c.style_json
                    FROM sd_rows r
                    JOIN sd_cells c ON r.id = c.row_id
                    WHERE r.table_id=? AND c.style_json LIKE '%"section"%'
                    ORDER BY r.row_order
                    """,
                    (t["id"],)
                ).fetchall()
                subsections = []
                seen_orders = set()
                for sr in sec_rows:
                    if sr["row_order"] in seen_orders:
                        continue
                    try:
                        st = json.loads(sr["style_json"] or "{}")
                        sec_title = st.get("section") or sr["value"]
                        if sec_title:
                            seen_orders.add(sr["row_order"])
                            subsections.append({"row_idx": sr["row_order"], "title": str(sec_title)})
                    except Exception:
                        pass
                result.append({
                    "id": t["id"], "name": t["name"],
                    "project_id": t["project_id"],
                    "project_name": t["project_name"],
                    "subsections": subsections,
                    "row_count": row_count,
                    "created_at": t["created_at"], "updated_at": t["updated_at"]
                })
            return result

    def create_table(self, name: str, columns: list = None, project_id: int = None) -> dict:
        with self._conn() as conn:
            cur = conn.execute("INSERT INTO sd_tables (name, project_id) VALUES (?, ?)", (name, project_id))
            table_id = cur.lastrowid

            if not columns:
                columns = [
                    {"name": "Column 1", "type": "text"},
                    {"name": "Column 2", "type": "text"},
                    {"name": "Column 3", "type": "text"},
                ]

            for i, col in enumerate(columns):
                if isinstance(col, str):
                    col = {"name": col, "type": "text"}
                fmt_json = json.dumps(col["format"]) if isinstance(col.get("format"), dict) else (col.get("format_json") or "{}")
                conn.execute(
                    "INSERT INTO sd_columns (table_id, name, col_type, col_order, width, format_json) VALUES (?, ?, ?, ?, ?, ?)",
                    (table_id, col.get("name", f"Column {i+1}"), col.get("type", "text"), i, col.get("width", 150), fmt_json)
                )

            conn.commit()
        self._rebuild_table_view(table_id)
        return {"id": table_id, "name": name}

    def get_or_create_table(self, name: str, columns: list = None) -> int:
        """Return the ID of a table by name, creating it if it doesn't exist."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT id FROM sd_tables WHERE LOWER(name)=LOWER(?)", (name,)
            ).fetchone()
        
        if row:
            return row["id"]
        result = self.create_table(name, columns)
        return result["id"]

    def get_row_count(self, table_id: int) -> int:
        """Return the number of rows in a table."""
        with self._conn() as conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM sd_rows WHERE table_id=?", (table_id,)
            ).fetchone()[0]
            return count

    def rename_table(self, table_id: int, name: str) -> dict:
        conn = self._raw_conn()
        old_table = conn.execute("SELECT name FROM sd_tables WHERE id=?", (table_id,)).fetchone()
        old_slug = self._slugify(old_table["name"]) if old_table else None
        conn.execute("UPDATE sd_tables SET name=?, updated_at=datetime('now') WHERE id=?", (name, table_id))
        if old_slug:
            conn.execute(f"DROP VIEW IF EXISTS v_{old_slug}")
        conn.commit()
        conn.close()
        self._rebuild_table_view(table_id)
        return {"id": table_id, "name": name}

    def delete_table(self, table_id: int):
        conn = self._raw_conn()
        old_table = conn.execute("SELECT name FROM sd_tables WHERE id=?", (table_id,)).fetchone()
        old_slug = self._slugify(old_table["name"]) if old_table else None
        conn.execute("DELETE FROM sd_tables WHERE id=?", (table_id,))
        if old_table:
            conn.execute("DELETE FROM ledger_sheets WHERE table_name=?", (old_table["name"],))
        if old_slug:
            conn.execute(f"DROP VIEW IF EXISTS v_{old_slug}")
        conn.commit()
        conn.close()

    # ═══════════════════════════════════════════
    # Column CRUD
    # ═══════════════════════════════════════════

    def get_columns(self, table_id: int) -> list:
        conn = self._raw_conn()
        cols = conn.execute(
            "SELECT id, name, col_type, col_order, width FROM sd_columns WHERE table_id=? ORDER BY col_order",
            (table_id,)
        ).fetchall()
        conn.close()
        return [dict(c) for c in cols]

    def add_column(self, table_id: int, name: str, col_type: str = "text") -> dict:
        conn = self._raw_conn()
        max_order = conn.execute(
            "SELECT COALESCE(MAX(col_order), -1) FROM sd_columns WHERE table_id=?", (table_id,)
        ).fetchone()[0]
        cur = conn.execute(
            "INSERT INTO sd_columns (table_id, name, col_type, col_order) VALUES (?, ?, ?, ?)",
            (table_id, name, col_type, max_order + 1)
        )
        conn.commit()
        col_id = cur.lastrowid
        conn.close()
        self._rebuild_table_view(table_id)
        return {"id": col_id, "name": name, "col_type": col_type}

    def rename_column(self, col_id: int, name: str = None, col_type: str = None, format_dict: dict = None):
        conn = self._raw_conn()
        row = conn.execute("SELECT table_id FROM sd_columns WHERE id=?", (col_id,)).fetchone()
        table_id = row["table_id"] if row else None
        if name is not None:
            conn.execute("UPDATE sd_columns SET name=? WHERE id=?", (name, col_id))
        if col_type is not None:
            conn.execute("UPDATE sd_columns SET col_type=? WHERE id=?", (col_type, col_id))
        if format_dict is not None:
            conn.execute("UPDATE sd_columns SET format_json=? WHERE id=?", (json.dumps(format_dict), col_id))
        conn.commit()
        conn.close()
        if table_id:
            self._rebuild_table_view(table_id)

    def delete_column(self, col_id: int):
        conn = self._raw_conn()
        row = conn.execute("SELECT table_id FROM sd_columns WHERE id=?", (col_id,)).fetchone()
        table_id = row["table_id"] if row else None
        conn.execute("DELETE FROM sd_cells WHERE col_id=?", (col_id,))
        conn.execute("DELETE FROM sd_columns WHERE id=?", (col_id,))
        conn.commit()
        conn.close()
        if table_id:
            self._rebuild_table_view(table_id)

    # ═══════════════════════════════════════════
    # Row & Cell CRUD
    # ═══════════════════════════════════════════

    def get_table_schema(self, table_id: int) -> dict:
        """Get full schema for a table."""
        with self._conn() as conn:
            table = conn.execute(
                "SELECT * FROM sd_tables WHERE id=?", (table_id,)
            ).fetchone()
            if not table:
                return None
            
            columns = conn.execute(
                "SELECT * FROM sd_columns WHERE table_id=? ORDER BY col_order", (table_id,)
            ).fetchall()
            
            return {
                "id": table["id"],
                "name": table["name"],
                "columns": [dict(c) for c in columns]
            }

    def get_rows(self, table_id: int, limit: int = 100, offset: int = 0) -> list:
        """Get rows and their cell values for a table."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, row_order, created_at FROM sd_rows WHERE table_id=? ORDER BY row_order LIMIT ? OFFSET ?",
                (table_id, limit, offset)
            ).fetchall()
            
            result = []
            for r in rows:
                cells = conn.execute(
                    "SELECT col_id, value FROM sd_cells WHERE row_id=?", (r["id"],)
                ).fetchall()
                
                row_data = {"id": r["id"], "row_order": r["row_order"], "created_at": r["created_at"], "cells": {}}
                for c in cells:
                    row_data["cells"][c["col_id"]] = c["value"]
                result.append(row_data)
                
            return result

    def get_data(self, table_id: int, search: str = None) -> dict:
        """Get all data for a table — columns, rows, cells. Returns jspreadsheet-compatible format."""
        conn = self._raw_conn()
        columns = conn.execute(
            "SELECT id, name, col_type, col_order, width, COALESCE(format_json, '{}') AS format_json FROM sd_columns WHERE table_id=? ORDER BY col_order",
            (table_id,)
        ).fetchall()

        rows = conn.execute(
            "SELECT id, row_order FROM sd_rows WHERE table_id=? ORDER BY row_order",
            (table_id,)
        ).fetchall()

        col_list = []
        for c in columns:
            cd = dict(c)
            try:
                cd["format"] = json.loads(cd.pop("format_json", "{}") or "{}")
            except Exception:
                cd["format"] = {}
            col_list.append(cd)
        col_ids = [c["id"] for c in col_list]

        data = []
        row_ids = []
        cell_styles = {}
        for row in rows:
            cells = conn.execute(
                "SELECT col_id, value, COALESCE(style_json, '{}') AS style_json FROM sd_cells WHERE row_id=?", (row["id"],)
            ).fetchall()
            cell_map = {c["col_id"]: c["value"] for c in cells}
            row_data = [cell_map.get(cid, "") for cid in col_ids]

            # Search filter
            if search:
                if not any(search.lower() in str(v).lower() for v in row_data):
                    continue

            r_styles = {}
            for c in cells:
                raw_st = c["style_json"]
                if raw_st and raw_st != "{}":
                    try:
                        parsed_st = json.loads(raw_st)
                        if parsed_st:
                            r_styles[str(c["col_id"])] = parsed_st
                    except Exception:
                        pass
            if r_styles:
                cell_styles[str(row["id"])] = r_styles

            data.append(row_data)
            row_ids.append(row["id"])

        conn.close()
        return {
            "columns": col_list,
            "data": data,
            "row_ids": row_ids,
            "cell_styles": cell_styles,
            "total": len(data)
        }

    def add_row(self, table_id: int, values: list | dict | str = None) -> int:
        conn = self._raw_conn()
        max_order = conn.execute(
            "SELECT COALESCE(MAX(row_order), -1) FROM sd_rows WHERE table_id=?", (table_id,)
        ).fetchone()[0]
        cur = conn.execute(
            "INSERT INTO sd_rows (table_id, row_order) VALUES (?, ?)",
            (table_id, max_order + 1)
        )
        row_id = cur.lastrowid

        if values is not None and values != "":
            columns = conn.execute(
                "SELECT id, name FROM sd_columns WHERE table_id=? ORDER BY col_order", (table_id,)
            ).fetchall()
            col_list = [dict(c) for c in columns]
            
            import re
            def _norm(s):
                return re.sub(r'[^a-z0-9]', '', str(s).lower())

            SYNONYMS = {
                "category": ["category", "issuecategory", "type", "topic", "subject", "kind"],
                "priority": ["priority", "urgency", "level", "severity", "status", "importance"],
                "description": ["description", "problemdescription", "details", "message", "body", "summary", "content", "issue", "notes"],
                "submission date": ["submissiondate", "date", "createdat", "time", "timestamp", "submittedat", "submitteddate"],
                "email": ["email", "customeremail", "useremail", "contact", "user"],
            }

            col_norm_to_id = {}
            for col in col_list:
                c_name = col["name"]
                c_norm = _norm(c_name)
                col_norm_to_id[c_norm] = col["id"]
                for std_key, syns in SYNONYMS.items():
                    if _norm(std_key) == c_norm or any(s == c_norm for s in syns):
                        for s in syns:
                            if s not in col_norm_to_id:
                                col_norm_to_id[s] = col["id"]

            if isinstance(values, str):
                import json
                try:
                    parsed = json.loads(values)
                    if isinstance(parsed, (dict, list)):
                        values = parsed
                except Exception:
                    pass

            if isinstance(values, dict):
                used_col_ids = set()
                for key, val in values.items():
                    k_norm = _norm(key)
                    col_id = None

                    if k_norm in col_norm_to_id:
                        col_id = col_norm_to_id[k_norm]
                    else:
                        for col in col_list:
                            c_norm = _norm(col["name"])
                            if c_norm and (c_norm in k_norm or k_norm in c_norm):
                                col_id = col["id"]
                                break

                    if not col_id:
                        pretty_name = str(key).replace('_', ' ').title()
                        cur_col = conn.execute(
                            "INSERT INTO sd_columns (table_id, name, col_type, col_order) VALUES (?, ?, 'text', (SELECT COALESCE(MAX(col_order), -1) + 1 FROM sd_columns WHERE table_id=?))",
                            (table_id, pretty_name, table_id)
                        )
                        col_id = cur_col.lastrowid
                        col_norm_to_id[k_norm] = col_id
                        col_list.append({"id": col_id, "name": pretty_name})

                    used_col_ids.add(col_id)
                    conn.execute(
                        "INSERT OR REPLACE INTO sd_cells (row_id, col_id, value) VALUES (?, ?, ?)",
                        (row_id, col_id, str(val) if val is not None else "")
                    )

                import datetime
                for col in col_list:
                    c_norm = _norm(col["name"])
                    if c_norm in ["submissiondate", "date", "createdat", "timestamp"] and col["id"] not in used_col_ids:
                        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        conn.execute(
                            "INSERT OR REPLACE INTO sd_cells (row_id, col_id, value) VALUES (?, ?, ?)",
                            (row_id, col["id"], now_str)
                        )

            elif isinstance(values, (list, tuple)):
                if len(values) == 1 and col_list:
                    val_str = str(values[0])
                    target_col_id = col_list[0]["id"]
                    for col in col_list:
                        c_norm = _norm(col["name"])
                        if c_norm in ["description", "message", "body", "content", "details", "data", "notes"]:
                            target_col_id = col["id"]
                            break
                    conn.execute(
                        "INSERT OR REPLACE INTO sd_cells (row_id, col_id, value) VALUES (?, ?, ?)",
                        (row_id, target_col_id, val_str)
                    )
                else:
                    for i, col in enumerate(col_list):
                        if i < len(values):
                            conn.execute(
                                "INSERT OR REPLACE INTO sd_cells (row_id, col_id, value) VALUES (?, ?, ?)",
                                (row_id, col["id"], str(values[i]) if values[i] is not None else "")
                            )
            elif values:
                if col_list:
                    conn.execute(
                        "INSERT OR REPLACE INTO sd_cells (row_id, col_id, value) VALUES (?, ?, ?)",
                        (row_id, col_list[0]["id"], str(values))
                    )

        conn.execute("UPDATE sd_tables SET updated_at=datetime('now') WHERE id=?", (table_id,))
        conn.commit()
        conn.close()
        self._dispatch_post_commit_events(table_id, "row_inserted", row_id=row_id)
        return row_id

    def bulk_insert_styled_rows(self, table_id: int, rows: list, clear_existing: bool = False) -> list:
        """Insert multiple rows with values and per-cell styles in a single transaction.

        Each item in `rows` can be:
          - a list of cell values or dicts `{"value": ..., "style": {...}}`
          - a dict `{"cells": [...]}` where each element is a value or `{"value": ..., "style": {...}}`
        """
        if not rows and not clear_existing:
            return []
        inserted_ids = []
        with self._conn() as conn:
            if clear_existing:
                conn.execute("DELETE FROM sd_cells WHERE row_id IN (SELECT id FROM sd_rows WHERE table_id=?)", (table_id,))
                conn.execute("DELETE FROM sd_rows WHERE table_id=?", (table_id,))
            cols = conn.execute(
                "SELECT id FROM sd_columns WHERE table_id=? ORDER BY col_order", (table_id,)
            ).fetchall()
            col_ids = [c["id"] for c in cols]
            max_order = conn.execute(
                "SELECT COALESCE(MAX(row_order), -1) FROM sd_rows WHERE table_id=?", (table_id,)
            ).fetchone()[0]
            cell_batch = []
            for idx, row_spec in enumerate(rows or []):
                cells = row_spec.get("cells", []) if isinstance(row_spec, dict) else row_spec
                cur = conn.execute(
                    "INSERT INTO sd_rows (table_id, row_order) VALUES (?, ?)",
                    (table_id, max_order + 1 + idx)
                )
                row_id = cur.lastrowid
                inserted_ids.append(row_id)
                for col_idx, cell in enumerate(cells or []):
                    if col_idx >= len(col_ids):
                        break
                    if isinstance(cell, dict):
                        val = "" if cell.get("value") is None else str(cell.get("value"))
                        style = cell.get("style")
                        style_str = json.dumps(style) if isinstance(style, dict) and style else "{}"
                    else:
                        val = "" if cell is None else str(cell)
                        style_str = "{}"
                    cell_batch.append((row_id, col_ids[col_idx], val, style_str))
            if cell_batch:
                conn.executemany(
                    "INSERT OR REPLACE INTO sd_cells (row_id, col_id, value, style_json) VALUES (?, ?, ?, ?)",
                    cell_batch
                )
            conn.execute("UPDATE sd_tables SET updated_at=datetime('now') WHERE id=?", (table_id,))
            conn.commit()
        return inserted_ids

    def update_cell(self, row_id: int, col_id: int, value: str = None, style: dict = None):
        conn = self._raw_conn()
        existing = conn.execute(
            "SELECT value, COALESCE(style_json, '{}') FROM sd_cells WHERE row_id=? AND col_id=?",
            (row_id, col_id)
        ).fetchone()
        new_val = value if value is not None else (existing[0] if existing else "")
        new_style = json.dumps(style) if style is not None else (existing[1] if existing else "{}")
        conn.execute(
            "INSERT OR REPLACE INTO sd_cells (row_id, col_id, value, style_json) VALUES (?, ?, ?, ?)",
            (row_id, col_id, new_val, new_style)
        )
        # Update parent table timestamp
        table_row = conn.execute(
            "SELECT table_id FROM sd_rows WHERE id=?", (row_id,)
        ).fetchone()
        table_id = table_row[0] if table_row else None
        if table_id:
            conn.execute("UPDATE sd_tables SET updated_at=datetime('now') WHERE id=?", (table_id,))
        conn.commit()
        conn.close()
        if table_id and value is not None:
            self._dispatch_post_commit_events(table_id, "row_updated", row_id=row_id, col_id=col_id, value=new_val)

    def delete_row(self, row_id: int, force: bool = False):
        """Delete a single row."""
        with self._conn() as conn:
            conn.execute("DELETE FROM sd_rows WHERE id=?", (row_id,))
        return {"allowed": True, "deleted": True}

    def batch_update(self, table_id: int, updates: list, force: bool = False):
        """Batch update cells. Each update: {row_id, col_id, value}"""
        with self._conn() as conn:
            for u in updates:
                conn.execute(
                    "INSERT OR REPLACE INTO sd_cells (row_id, col_id, value) VALUES (?, ?, ?)",
                    (u["row_id"], u["col_id"], str(u.get("value", ""))),
                )
            conn.execute("UPDATE sd_tables SET updated_at=datetime('now') WHERE id=?", (table_id,))
        self._dispatch_post_commit_events(table_id, "row_updated", updates=updates)
        return {"allowed": True, "updated": len(updates)}

    # ═══════════════════════════════════════════
    # NL Query (via Finch Chairman)
    # ═══════════════════════════════════════════

    def nl_query(self, table_id: int, question: str) -> dict:
        """Natural language query using Chairman."""
        from core.llm_client import query_chairman

        table_data = self.get_data(table_id)
        col_names = [c["name"] for c in table_data["columns"]]

        # Build a text preview of the data
        preview_rows = table_data["data"][:30]
        preview_text = f"Columns: {', '.join(col_names)}\n"
        for row in preview_rows:
            preview_text += " | ".join(str(v) for v in row) + "\n"

        prompt = f"""Answer this question about the data below.

Question: "{question}"

Data ({table_data['total']} total rows, showing first {len(preview_rows)}):
{preview_text}

Give a concise, data-driven answer."""

        try:
            answer = query_chairman(prompt)
            return {"query": question, "answer": answer, "total_rows": table_data["total"]}
        except Exception as e:
            return {"query": question, "answer": f"Could not query: {e}", "total_rows": 0}

    # ═══════════════════════════════════════════
    # Sovereign NL2SQL & Read-Only Query Sandbox
    # ═══════════════════════════════════════════

    def execute_readonly_sql(self, sql: str) -> dict:
        """
        Execute read-only SQL queries against SQLite views/tables using a read-only URI connection.
        Enforces LIMIT 500, rejects mutations, and returns execution metrics.
        """
        start_time = time.time()
        
        clean_sql = sql.strip().rstrip(';').strip()
        if not clean_sql:
            raise ValueError("Empty SQL query")
            
        import re
        statements = [s.strip() for s in clean_sql.split(';') if s.strip()]
        if len(statements) > 1:
            raise ValueError("Multiple SQL statements are not permitted in read-only sandbox")
            
        first_word = clean_sql.split()[0].upper()
        if first_word not in ("SELECT", "WITH"):
            raise ValueError(f"Only SELECT or WITH statements allowed (received '{first_word}')")
            
        forbidden = [
            r"\bINSERT\b", r"\bUPDATE\b", r"\bDELETE\b", r"\bDROP\b",
            r"\bALTER\b", r"\bCREATE\b", r"\bATTACH\b", r"\bDETACH\b",
            r"\bPRAGMA\b", r"\bVACUUM\b", r"\bREINDEX\b", r"\bREPLACE\b"
        ]
        for pattern in forbidden:
            if re.search(pattern, clean_sql, re.IGNORECASE):
                raise ValueError(f"Forbidden keyword in read-only query: {pattern}")

        wrapped_sql = f"SELECT * FROM ({clean_sql}) AS _ro_sandbox LIMIT 500"
        
        db_path_resolved = os.path.abspath(self.db_path)
        ro_uri = f"file:{db_path_resolved}?mode=ro"
        
        conn = sqlite3.connect(ro_uri, uri=True, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA query_only = ON")
            cursor = conn.execute(wrapped_sql)
            rows = cursor.fetchall()
            col_names = [d[0] for d in cursor.description] if cursor.description else []
            
            rows_data = [dict(r) for r in rows]
            execution_ms = round((time.time() - start_time) * 1000, 2)
            
            return {
                "columns": col_names,
                "rows": rows_data,
                "row_count": len(rows_data),
                "execution_ms": execution_ms,
                "sql": wrapped_sql
            }
        finally:
            conn.close()

    def nl2sql_query(self, question: str, table_id: Optional[int] = None) -> dict:
        """
        Natural Language to SQL translator.
        Inspects all v_* view schemas + sample rows, prompts query_chairman,
        executes via execute_readonly_sql, and automatically retries once if a syntax error occurs.
        """
        from core.llm_client import query_chairman
        
        with self._conn() as conn:
            views = conn.execute("SELECT name, sql FROM sqlite_master WHERE type='view' AND name LIKE 'v_%'").fetchall()
            
            schemas_context = []
            active_view_name = None
            target_marker = f"table_id = {int(table_id)}" if table_id is not None else None
            for v in views:
                vname = v["name"]
                vlow = vname.lower()
                if vlow.startswith(("v__system_", "v_app_", "v_sqlite_", "v_tool_audit", "v_img_")):
                    continue
                try:
                    cols_info = conn.execute(f"PRAGMA table_info({vname})").fetchall()
                    cols_list = [f"{c['name']} ({c['type']})" for c in cols_info]
                    sample_rows = conn.execute(f"SELECT * FROM {vname} LIMIT 1").fetchall()
                    sample_dict = [
                        {k: (str(val)[:100] + "…" if len(str(val or "")) > 100 else val) for k, val in dict(r).items()}
                        for r in sample_rows
                    ]
                    entry = (
                        f"View: {vname}\n"
                        f"Columns: {', '.join(cols_list)}\n"
                        f"Sample: {json.dumps(sample_dict, default=str)}\n"
                    )
                    if target_marker and target_marker in (v["sql"] or ""):
                        active_view_name = vname
                        schemas_context.insert(0, entry)
                    else:
                        schemas_context.append(entry)
                except Exception as e:
                    logger.debug(f"Could not inspect view {vname}: {e}")
                    
        schema_text = "\n".join(schemas_context)[:10000] if schemas_context else "No active views found."
        active_hint = f"\nPrimary active view (prefer this when applicable): {active_view_name}" if active_view_name else ""
        
        system_prompt = f"""You are Finch OS's Sovereign NL2SQL Engine.
Translate the user's question into a single, valid, safe SQLite SELECT query using the views below.
{active_hint}
Available SQLite Views:
{schema_text}

Rules:
1. ONLY query the 'v_*' views (e.g. v_leads, v_expenses, v_tasks, etc.). Do not query base tables directly.
2. Numeric columns have already been cast to REAL.
3. For comparisons or joins, use the column names listed above.
4. Return ONLY the raw SQLite query. DO NOT wrap with markdown, backticks, or write explanations.
5. Do NOT include semicolons at the end.
"""
        user_prompt = f"Question: {question}\nSQLite Query:"
        
        def _clean_sql_response(raw_resp: str) -> str:
            cleaned = re.sub(r'```(?:sql)?', '', raw_resp, flags=re.IGNORECASE).strip('`\n\r ')
            lines = [l.strip() for l in cleaned.splitlines() if l.strip() and not l.strip().startswith('--')]
            joined = " ".join(lines)
            m = re.search(r'\b(SELECT|WITH)\b', joined, re.IGNORECASE)
            if m:
                joined = joined[m.start():]
            if ';' in joined:
                joined = joined.split(';', 1)[0].strip()
            return joined

        candidate_sql = ""
        last_err: Optional[Exception] = None
        for tier_name in ("tier1", "tier2"):
            try:
                raw_sql = query_chairman(f"{system_prompt}\n\n{user_prompt}", tier=tier_name, clean_response=False)
                candidate_sql = _clean_sql_response(raw_sql)
                try:
                    result = self.execute_readonly_sql(candidate_sql)
                    return {
                        "status": "success",
                        "sql": candidate_sql,
                        "result": result,
                        "columns": result.get("columns", []),
                        "rows": result.get("rows", []),
                        "row_count": result.get("row_count", 0),
                        "execution_ms": result.get("execution_ms", 0),
                        "question": question
                    }
                except Exception as sql_err:
                    last_err = sql_err
                    logger.warning(f"NL2SQL {tier_name} attempt 1 failed ({sql_err}), retrying...")
                    retry_prompt = f"""{system_prompt}

The previous query you generated failed with SQLite error:
Query: {candidate_sql}
Error: {str(sql_err)}

Please fix the query. Return ONLY the corrected SQLite SELECT statement without markdown:"""
                    raw_sql2 = query_chairman(retry_prompt, tier=tier_name, clean_response=False)
                    candidate_sql2 = _clean_sql_response(raw_sql2)
                    result2 = self.execute_readonly_sql(candidate_sql2)
                    return {
                        "status": "success",
                        "sql": candidate_sql2,
                        "result": result2,
                        "columns": result2.get("columns", []),
                        "rows": result2.get("rows", []),
                        "row_count": result2.get("row_count", 0),
                        "execution_ms": result2.get("execution_ms", 0),
                        "question": question,
                        "retried": True
                    }
            except Exception as e:
                last_err = e
                logger.warning(f"NL2SQL {tier_name} failed: {e}")
        logger.error(f"NL2SQL failed: {last_err}")
        return {
            "status": "error",
            "error": str(last_err or "NL2SQL failed"),
            "sql": candidate_sql,
            "question": question
        }

    # ═══════════════════════════════════════════
    # Multi-Format Export (Excel .xlsx & Branded PDF)
    # ═══════════════════════════════════════════

    def export_xlsx(self, table_id: int) -> bytes:
        """
        Export table data as a beautifully styled Excel workbook (.xlsx).
        Features dark charcoal header (#1E1E24) with #FF4F01 accent font,
        proper numeric cell types, and auto-fitted column widths.
        """
        import io
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter

        data = self.get_data(table_id)
        table_name = "Sheet1"
        with self._conn() as conn:
            t = conn.execute("SELECT name FROM sd_tables WHERE id=?", (table_id,)).fetchone()
            if t and t["name"]:
                table_name = t["name"][:31]

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = table_name

        header_fill = PatternFill(start_color="1E1E24", end_color="1E1E24", fill_type="solid")
        header_font = Font(name="Segoe UI", size=11, bold=True, color="FF4F01")
        header_align = Alignment(horizontal="left", vertical="center")
        
        row_font = Font(name="Segoe UI", size=10, color="222222")
        num_font = Font(name="Segoe UI", size=10, color="111111")
        thin_border = Border(
            left=Side(style='thin', color='E5E7EB'),
            right=Side(style='thin', color='E5E7EB'),
            top=Side(style='thin', color='E5E7EB'),
            bottom=Side(style='thin', color='E5E7EB')
        )

        columns = data.get("columns", [])
        col_names = [c["name"] for c in columns]
        col_types = [c.get("col_type", "text") for c in columns]

        ws.append(col_names)
        for col_idx in range(1, len(col_names) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = header_align
            cell.border = thin_border
            ws.row_dimensions[1].height = 28

        for r_idx, row in enumerate(data.get("data", []), start=2):
            converted_row = []
            for c_idx, val in enumerate(row):
                ctype = col_types[c_idx] if c_idx < len(col_types) else "text"
                if ctype == "numeric" and val is not None and str(val).strip() != "":
                    clean_str = str(val).replace("$", "").replace(",", "").replace(" ", "").replace("%", "")
                    try:
                        converted_row.append(float(clean_str) if "." in clean_str else int(clean_str))
                    except ValueError:
                        converted_row.append(val)
                else:
                    converted_row.append(val if val is not None else "")
            ws.append(converted_row)
            
            ws.row_dimensions[r_idx].height = 20
            for col_idx in range(1, len(converted_row) + 1):
                cell = ws.cell(row=r_idx, column=col_idx)
                cell.font = num_font if isinstance(cell.value, (int, float)) else row_font
                cell.border = thin_border
                cell.alignment = Alignment(horizontal="right" if isinstance(cell.value, (int, float)) else "left", vertical="center")

        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                val_str = str(cell.value or "")
                if len(val_str) > max_len:
                    max_len = len(val_str)
            ws.column_dimensions[col_letter].width = max(max_len + 4, 12)

        out = io.BytesIO()
        wb.save(out)
        return out.getvalue()

    def export_pdf(self, title: str, subtitle: str = "", table_headers: list = None, table_data: list = None, summary_metrics: dict = None) -> bytes:
        """
        Generate a branded, high-fidelity PDF document (e.g. Invoices, Executive Reports)
        with an obsidian dark theme header, safety-orange (#FF4F01) accents,
        and cleanly formatted data tables using ReportLab.
        """
        import io
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36
        )

        elements = []
        styles = getSampleStyleSheet()

        brand_color = colors.HexColor("#FF4F01")
        dark_bg = colors.HexColor("#121215")
        text_muted = colors.HexColor("#6B7280")

        title_style = ParagraphStyle(
            'BrandTitle',
            parent=styles['Heading1'],
            fontName='Helvetica-Bold',
            fontSize=20,
            leading=24,
            textColor=brand_color,
            spaceAfter=4
        )
        subtitle_style = ParagraphStyle(
            'BrandSubtitle',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=10,
            leading=14,
            textColor=text_muted,
            spaceAfter=12
        )

        elements.append(Paragraph(title, title_style))
        if subtitle:
            elements.append(Paragraph(subtitle, subtitle_style))
        elements.append(HRFlowable(width="100%", thickness=1.5, color=brand_color, spaceAfter=15))

        if summary_metrics:
            metric_data = []
            curr_row = []
            for k, v in summary_metrics.items():
                cell_p = Paragraph(f"<b>{k}:</b> {v}", styles['Normal'])
                curr_row.append(cell_p)
                if len(curr_row) == 3:
                    metric_data.append(curr_row)
                    curr_row = []
            if curr_row:
                while len(curr_row) < 3:
                    curr_row.append("")
                metric_data.append(curr_row)
            
            if metric_data:
                m_table = Table(metric_data, colWidths=[180, 180, 180])
                m_table.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F9FAFB")),
                    ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
                    ('PADDING', (0,0), (-1,-1), 8),
                    ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                ]))
                elements.append(m_table)
                elements.append(Spacer(1, 15))

        if table_headers and table_data:
            from xml.sax.saxutils import escape as _xml_escape
            formatted_data = [[Paragraph(f"<b>{_xml_escape(str(h))}</b>", ParagraphStyle('H', textColor=colors.white, fontSize=9, fontName='Helvetica-Bold')) for h in table_headers]]
            for row in table_data:
                row_cells = []
                for val in row:
                    row_cells.append(Paragraph(_xml_escape(str(val or "")), ParagraphStyle('Cell', fontSize=8, leading=10, fontName='Helvetica')))
                formatted_data.append(row_cells)

            col_width = (doc.width) / max(len(table_headers), 1)
            t = Table(formatted_data, colWidths=[col_width] * len(table_headers))
            t.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), dark_bg),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                ('BOTTOMPADDING', (0,0), (-1,-1), 6),
                ('TOPPADDING', (0,0), (-1,-1), 6),
                ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E5E7EB")),
                ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F9FAFB")]),
            ]))
            elements.append(t)

        doc.build(elements)
        return buffer.getvalue()

    # ═══════════════════════════════════════════
    # Export for RAG (Brain) Integration
    # ═══════════════════════════════════════════

    def export_table_text(self, table_id: int) -> str:
        """Export a table as human-readable text for RAG indexing."""
        conn = self._raw_conn()
        table = conn.execute(
            "SELECT name FROM sd_tables WHERE id=?", (table_id,)
        ).fetchone()
        if not table:
            conn.close()
            return ""

        table_name = table["name"]
        data = self.get_data(table_id)
        col_names = [c["name"] for c in data["columns"]]
        rows = data["data"]

        lines = [
            f"Ledger Spreadsheet: {table_name}",
            f"Total Rows: {len(rows)}",
            f"Columns: {' | '.join(col_names)}",
            "---",
        ]

        for i, row in enumerate(rows):
            row_str = " | ".join(str(v) if v else "" for v in row)
            if row_str.strip(" |"):
                lines.append(f"Row {i+1}: {row_str}")

        conn.close()
        return "\n".join(lines)

    # ═══════════════════════════════════════════
    # Reactive Trigger Engine & Post-Commit Dispatcher
    # ═══════════════════════════════════════════

    def list_triggers(self, table_id: int = None) -> list:
        """List active triggers for a table or globally."""
        with self._conn() as conn:
            if table_id:
                rows = conn.execute(
                    "SELECT id, table_id, event_type, condition_json, action_type, action_config_json, enabled, created_at "
                    "FROM sd_ledger_triggers WHERE table_id=? ORDER BY created_at DESC",
                    (table_id,)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id, table_id, event_type, condition_json, action_type, action_config_json, enabled, created_at "
                    "FROM sd_ledger_triggers ORDER BY created_at DESC"
                ).fetchall()
            
            res = []
            for r in rows:
                res.append({
                    "id": r["id"],
                    "table_id": r["table_id"],
                    "event_type": r["event_type"],
                    "condition": json.loads(r["condition_json"] or "{}"),
                    "action_type": r["action_type"],
                    "action_config": json.loads(r["action_config_json"] or "{}"),
                    "enabled": r["enabled"] in (1, True, "1", "true", "True"),
                    "created_at": r["created_at"],
                })
            return res

    def create_trigger(self, table_id: int, event_type: str, action_type: str, condition: dict = None, action_config: dict = None) -> dict:
        """Create a trigger on a table."""
        tid = f"trig_{uuid.uuid4().hex[:10]}"
        c_json = json.dumps(condition or {})
        a_json = json.dumps(action_config or {})
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO sd_ledger_triggers (id, table_id, event_type, condition_json, action_type, action_config_json, enabled) "
                "VALUES (?, ?, ?, ?, ?, ?, 1)",
                (tid, table_id, event_type, c_json, action_type, a_json)
            )
            conn.commit()
        return {
            "id": tid,
            "table_id": table_id,
            "event_type": event_type,
            "action_type": action_type,
            "condition": condition or {},
            "action_config": action_config or {},
            "enabled": True
        }

    def delete_trigger(self, trigger_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM sd_ledger_triggers WHERE id=?", (trigger_id,))
            conn.commit()
            return cur.rowcount > 0

    def toggle_trigger(self, trigger_id: str, enabled: bool) -> bool:
        with self._conn() as conn:
            cur = conn.execute("UPDATE sd_ledger_triggers SET enabled=? WHERE id=?", (1 if enabled else 0, trigger_id))
            conn.commit()
            return cur.rowcount > 0


    def export_csv(self, table_id: int) -> str:
        """Export table data as CSV string with formula-injection neutralization."""
        import csv, io
        data = self.get_data(table_id)
        col_names = [c["name"] for c in data["columns"]]
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(col_names)
        for row in data["data"]:
            safe_row = [
                f"'{v}" if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v
                for v in row
            ]
            writer.writerow(safe_row)
        return output.getvalue()

    def import_csv(self, table_id: int, csv_text: str, has_header: bool = True) -> dict:
        """Import CSV data into an existing table. Auto-maps columns by name or position."""
        import csv, io
        reader = csv.reader(io.StringIO(csv_text))
        rows_list = list(reader)
        if not rows_list:
            return {"imported": 0}

        columns = self.get_columns(table_id)
        col_ids = [c["id"] for c in columns]
        col_names_lower = [c["name"].lower().strip() for c in columns]

        start_row = 0
        col_mapping = list(range(len(col_ids)))  # default: positional

        if has_header and len(rows_list) > 0:
            header = [h.strip().lower() for h in rows_list[0]]
            start_row = 1
            # Try to map CSV header columns to table columns by name
            col_mapping = []
            for h in header:
                found = -1
                for i, cn in enumerate(col_names_lower):
                    if cn == h:
                        found = i
                        break
                col_mapping.append(found)

            # Auto-create columns for unmatched headers
            for i, h in enumerate(header):
                if col_mapping[i] == -1 and h:
                    new_col = self.add_column(table_id, rows_list[0][i].strip())
                    columns.append(new_col)
                    col_ids.append(new_col["id"])
                    col_names_lower.append(h)
                    col_mapping[i] = len(col_ids) - 1

        imported = 0
        conn = self._raw_conn()
        for row in rows_list[start_row:]:
            if not any(cell.strip() for cell in row):
                continue
            max_order = conn.execute(
                "SELECT COALESCE(MAX(row_order), -1) FROM sd_rows WHERE table_id=?", (table_id,)
            ).fetchone()[0]
            cur = conn.execute(
                "INSERT INTO sd_rows (table_id, row_order) VALUES (?, ?)",
                (table_id, max_order + 1)
            )
            row_id = cur.lastrowid
            for csv_col_idx, table_col_idx in enumerate(col_mapping):
                if table_col_idx >= 0 and csv_col_idx < len(row) and table_col_idx < len(col_ids):
                    conn.execute(
                        "INSERT OR REPLACE INTO sd_cells (row_id, col_id, value) VALUES (?, ?, ?)",
                        (row_id, col_ids[table_col_idx], row[csv_col_idx].strip())
                    )
            imported += 1

        conn.execute("UPDATE sd_tables SET updated_at=datetime('now') WHERE id=?", (table_id,))
        conn.commit()
        conn.close()
        return {"imported": imported}

    def import_csv_new_table(self, name: str, csv_text: str) -> dict:
        """Create a new table from CSV data."""
        import csv, io
        reader = csv.reader(io.StringIO(csv_text))
        rows_list = list(reader)
        if not rows_list:
            return {"error": "Empty CSV"}

        header = rows_list[0]
        columns = [{"name": h.strip() or f"Column {i+1}", "type": "text", "width": 150} for i, h in enumerate(header)]
        table = self.create_table(name, columns)
        table_id = table["id"]

        result = self.import_csv(table_id, csv_text, has_header=True)
        return {"table_id": table_id, "name": name, "imported": result["imported"]}

    # ═══════════════════════════════════════════
    # Column Operations (Rename, Delete, Reorder)
    # ═══════════════════════════════════════════

    def reorder_column(self, col_id: int, new_order: int):
        """Move a column to a new position."""
        conn = self._raw_conn()
        col = conn.execute("SELECT table_id, col_order FROM sd_columns WHERE id=?", (col_id,)).fetchone()
        if not col:
            conn.close()
            return
        table_id = col["table_id"]
        old_order = col["col_order"]

        if new_order > old_order:
            conn.execute(
                "UPDATE sd_columns SET col_order = col_order - 1 WHERE table_id=? AND col_order > ? AND col_order <= ?",
                (table_id, old_order, new_order)
            )
        elif new_order < old_order:
            conn.execute(
                "UPDATE sd_columns SET col_order = col_order + 1 WHERE table_id=? AND col_order >= ? AND col_order < ?",
                (table_id, new_order, old_order)
            )
        conn.execute("UPDATE sd_columns SET col_order=? WHERE id=?", (new_order, col_id))
        conn.commit()
        conn.close()
        self._rebuild_table_view(table_id)

    # ═══════════════════════════════════════════
    # Advanced Filtering
    # ═══════════════════════════════════════════

    def filter_data(self, table_id: int, filters: list) -> dict:
        """
        Filter table data by multiple criteria.
        Each filter: {"column": "col_name", "op": "eq|neq|contains|gt|lt|gte|lte|empty|notempty", "value": "..."}
        """
        data = self.get_data(table_id)
        col_names = [c["name"] for c in data["columns"]]
        filtered_data = []
        filtered_row_ids = []

        # Only apply valid filters (skip criteria where value is empty unless checking for empty/notempty)
        valid_filters = [
            f for f in filters
            if f.get("op") in ("empty", "notempty") or str(f.get("value", "")).strip() != ""
        ]

        if not valid_filters:
            return data

        for i, row in enumerate(data["data"]):
            match = True
            for f in valid_filters:
                col_name = f.get("column", "")
                op = f.get("op", "eq")
                val = str(f.get("value", "")).strip()
                col_idx = -1
                for j, cn in enumerate(col_names):
                    if cn.lower() == col_name.lower():
                        col_idx = j
                        break
                if col_idx == -1:
                    continue

                cell_val = str(row[col_idx]) if col_idx < len(row) else ""
                if op == "eq" and cell_val.lower() != val.lower():
                    match = False
                elif op == "neq" and cell_val.lower() == val.lower():
                    match = False
                elif op == "contains" and val.lower() not in cell_val.lower():
                    match = False
                elif op == "empty" and cell_val.strip():
                    match = False
                elif op == "notempty" and not cell_val.strip():
                    match = False
                elif op in ("gt", "lt", "gte", "lte"):
                    try:
                        cv = float(cell_val) if cell_val else 0
                        fv = float(val) if val else 0
                        if op == "gt" and cv <= fv: match = False
                        elif op == "lt" and cv >= fv: match = False
                        elif op == "gte" and cv < fv: match = False
                        elif op == "lte" and cv > fv: match = False
                    except ValueError:
                        match = False
                if not match:
                    break

            if match:
                filtered_data.append(row)
                if i < len(data["row_ids"]):
                    filtered_row_ids.append(data["row_ids"][i])

        return {
            "columns": data["columns"],
            "data": filtered_data,
            "row_ids": filtered_row_ids,
            "total": len(filtered_data)
        }

    # ═══════════════════════════════════════════
    # LLM-Powered Formula Computation
    # ═══════════════════════════════════════════

    def compute_formula(self, table_id: int, formula_nl: str) -> dict:
        """
        Use LLM to compute a formula described in natural language.
        Returns the computed result and optionally writes it to cells.
        """
        from core.llm_client import query_chairman

        data = self.get_data(table_id)
        col_names = [c["name"] for c in data["columns"]]
        preview_rows = data["data"][:50]

        # Build data preview
        preview = f"Columns: {', '.join(col_names)}\n"
        for i, row in enumerate(preview_rows):
            preview += f"Row {i+1}: " + " | ".join(str(v) for v in row) + "\n"

        prompt = f"""You are a spreadsheet formula engine. The user wants to compute something on this data.

User request: "{formula_nl}"

Data ({data['total']} total rows, showing first {len(preview_rows)}):
{preview}

INSTRUCTIONS:
- If it's a simple aggregate (SUM, AVG, COUNT, MIN, MAX), compute the exact numeric result.
- If it's conditional (SUMIF, COUNTIF), apply the filter and compute.
- If it's a lookup or cross-reference, find and return the matching value.
- If it's a per-row computation, describe what each row's value would be.

Respond in this exact JSON format:
{{"result": "<the computed value>", "explanation": "<brief explanation>", "type": "single|column"}}

For "result", provide ONLY the clean final value or summary text.
Return ONLY the JSON, no other text."""

        try:
            answer = query_chairman(prompt, tier="tier1", clean_response=False)
            import re
            json_match = re.search(r'\{.*\}', answer, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group())
                res_val = parsed.get("result", "")
                if isinstance(res_val, (dict, list)):
                    res_val = str(res_val)
                return {
                    "status": "success",
                    "result": str(res_val),
                    "explanation": str(parsed.get("explanation", "")),
                    "type": parsed.get("type", "single")
                }
            return {"status": "success", "result": answer.strip(), "explanation": "", "type": "single"}
        except Exception as e:
            logger.error(f"Formula computation failed: {e}")
            return {"status": "error", "result": str(e), "explanation": "LLM computation failed"}

    # ═══════════════════════════════════════════
    # Chart Data Aggregation
    # ═══════════════════════════════════════════

    def generate_chart_config(self, table_id: int, chart_request: str) -> dict:
        """Generate a Chart.js configuration from table data (hybrid deterministic + LLM fallback)."""
        data = self.get_data(table_id)
        if not data["columns"] or not data["data"]:
            return {"status": "error", "error": "Table is empty"}

        col_names = [c["name"] for c in data["columns"]]
        req_lower = chart_request.lower()

        # 1. Determine Chart Type
        chart_type = "bar"
        if "pie" in req_lower: chart_type = "pie"
        elif "doughnut" in req_lower or "donut" in req_lower: chart_type = "doughnut"
        elif "line" in req_lower: chart_type = "line"
        elif "scatter" in req_lower: chart_type = "scatter"

        # 2. Identify candidate columns for categories and numeric values
        target_col_idx = -1
        numeric_col_idx = -1

        for i, col in enumerate(col_names):
            cn_lower = col.lower()
            if cn_lower in req_lower or any(w in req_lower for w in cn_lower.split() if len(w) > 2):
                if target_col_idx == -1:
                    target_col_idx = i

        if target_col_idx == -1:
            target_col_idx = 0

        def _parse_num(raw):
            s = str(raw or "").replace("$", "").replace(",", "").replace("%", "").strip()
            return float(s)

        for i, col in enumerate(data["columns"]):
            if col.get("col_type") == "numeric" or i != target_col_idx:
                has_num = False
                for r in data["data"][:10]:
                    if i < len(r):
                        try:
                            _parse_num(r[i])
                            has_num = True
                            break
                        except (ValueError, TypeError):
                            pass
                if has_num and i != target_col_idx:
                    numeric_col_idx = i
                    break

        # 3. Deterministic aggregation
        try:
            groups = {}
            for r in data["data"]:
                cat_val = str(r[target_col_idx]).strip() if target_col_idx < len(r) and str(r[target_col_idx]).strip() else "Other"
                val = 1.0
                if numeric_col_idx != -1 and numeric_col_idx < len(r):
                    try:
                        val = _parse_num(r[numeric_col_idx])
                    except (ValueError, TypeError):
                        val = 1.0
                groups[cat_val] = groups.get(cat_val, 0.0) + val

            if groups:
                sorted_groups = sorted(groups.items(), key=lambda x: x[1], reverse=True)[:12]
                labels = [g[0] for g in sorted_groups]
                values = [round(g[1], 2) for g in sorted_groups]

                colors = ["#3B82F6", "#10B981", "#F59E0B", "#8B5CF6", "#EC4899", "#14B8A6", "#F97316", "#06B6D4", "#6366F1", "#84CC16", "#EAB308", "#D946EF"]
                bg_colors = [colors[i % len(colors)] for i in range(len(labels))]

                value_label = col_names[numeric_col_idx] if numeric_col_idx != -1 else "Count"
                cat_label = col_names[target_col_idx]

                config = {
                    "type": chart_type,
                    "data": {
                        "labels": labels,
                        "datasets": [{
                            "label": value_label,
                            "data": values,
                            "backgroundColor": bg_colors,
                            "borderColor": "transparent",
                            "borderWidth": 1
                        }]
                    },
                    "options": {
                        "responsive": True,
                        "maintainAspectRatio": False,
                        "plugins": {
                            "title": {
                                "display": True,
                                "text": f"{cat_label} by {value_label}",
                                "color": "#e0e0e0",
                                "font": {"size": 14, "weight": "bold"}
                            },
                            "legend": {
                                "display": chart_type in ("pie", "doughnut"),
                                "position": "right",
                                "labels": {"color": "#cccccc"}
                            }
                        }
                    }
                }
                return {"status": "success", "config": config}
        except Exception as e:
            logger.warning(f"Deterministic chart agg failed: {e}, falling back to LLM")

        # 4. LLM Fallback
        from core.llm_client import query_chairman
        preview_rows = data["data"][:30]
        preview = f"Columns: {', '.join(col_names)}\n"
        for i, row in enumerate(preview_rows):
            preview += " | ".join(str(v) for v in row) + "\n"

        prompt = f"""Generate a Chart.js configuration for this data based on the user's request.

User request: "{chart_request}"

Data ({data['total']} rows, first {len(preview_rows)} shown):
{preview}

Return ONLY valid JSON in this format:
{{"type": "bar|line|pie|doughnut|scatter", "data": {{"labels": [...], "datasets": [{{"label": "...", "data": [...], "backgroundColor": [...]}}]}}, "options": {{"responsive": true, "plugins": {{"title": {{"display": true, "text": "..."}}}}}}}}"""

        try:
            answer = query_chairman(prompt, tier="tier1", clean_response=False)
            import re
            cleaned_answer = re.sub(r'```(?:json)?\s*', '', answer).strip('`\n\r ')
            json_match = re.search(r'\{.*\}', cleaned_answer, re.DOTALL)
            if json_match:
                config = json.loads(json_match.group())
                return {"status": "success", "config": config}
            return {"status": "error", "error": "Could not parse chart config"}
        except Exception as e:
            logger.error(f"Chart generation failed: {e}")
            return {"status": "error", "error": str(e)}

    # ═══════════════════════════════════════════
    # Find & Replace
    # ═══════════════════════════════════════════

    def find_replace(self, table_id: int, find_text: str, replace_text: str, column_name: str = None, case_sensitive: bool = False) -> dict:
        """Find and replace text across all cells in a table (or specific column)."""
        conn = self._raw_conn()
        columns = conn.execute(
            "SELECT id, name FROM sd_columns WHERE table_id=? ORDER BY col_order", (table_id,)
        ).fetchall()
        col_ids = [c["id"] for c in columns]

        # Filter to specific column if requested
        if column_name:
            col_ids = [c["id"] for c in columns if c["name"].lower() == column_name.lower()]
            if not col_ids:
                conn.close()
                return {"replaced": 0, "error": f"Column '{column_name}' not found"}

        rows = conn.execute(
            "SELECT id FROM sd_rows WHERE table_id=? ORDER BY row_order", (table_id,)
        ).fetchall()
        row_ids = [r["id"] for r in rows]

        replaced = 0
        for row_id in row_ids:
            for col_id in col_ids:
                cell = conn.execute(
                    "SELECT value FROM sd_cells WHERE row_id=? AND col_id=?", (row_id, col_id)
                ).fetchone()
                if not cell:
                    continue
                old_val = cell["value"] or ""
                if case_sensitive:
                    if find_text in old_val:
                        new_val = old_val.replace(find_text, replace_text)
                        conn.execute(
                            "UPDATE sd_cells SET value=? WHERE row_id=? AND col_id=?",
                            (new_val, row_id, col_id)
                        )
                        replaced += 1
                else:
                    import re as _re
                    if _re.search(_re.escape(find_text), old_val, _re.IGNORECASE):
                        new_val = _re.sub(_re.escape(find_text), replace_text, old_val, flags=_re.IGNORECASE)
                        conn.execute(
                            "UPDATE sd_cells SET value=? WHERE row_id=? AND col_id=?",
                            (new_val, row_id, col_id)
                        )
                        replaced += 1

        if replaced > 0:
            conn.execute("UPDATE sd_tables SET updated_at=datetime('now') WHERE id=?", (table_id,))
        conn.commit()
        conn.close()
        return {"replaced": replaced}

    # ═══════════════════════════════════════════
    # Column Statistics (for status bar)
    # ═══════════════════════════════════════════

    def column_stats(self, table_id: int, col_name: str) -> dict:
        """Get quick statistics for a numeric column."""
        data = self.get_data(table_id)
        col_names = [c["name"] for c in data["columns"]]
        col_idx = -1
        for i, cn in enumerate(col_names):
            if cn.lower() == col_name.lower():
                col_idx = i
                break
        if col_idx == -1:
            return {"error": f"Column '{col_name}' not found"}

        values = []
        for row in data["data"]:
            if col_idx < len(row):
                try:
                    v = float(row[col_idx])
                    values.append(v)
                except (ValueError, TypeError):
                    pass

        if not values:
            return {"count": len(data["data"]), "numeric_count": 0}

        return {
            "count": len(data["data"]),
            "numeric_count": len(values),
            "sum": round(sum(values), 2),
            "average": round(sum(values) / len(values), 2),
            "min": min(values),
            "max": max(values),
        }

    # ═══════════════════════════════════════════
    # Brain 2.0: Sovereign RAG & Memory Storage
    # ═══════════════════════════════════════════

