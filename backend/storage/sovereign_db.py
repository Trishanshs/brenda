"""
Tier 3: SovereignDB — SQLite DAO with FTS5 lexical search, Ledger views,
Draft documents, DAG workflows/checkpoints, MCP registry, and app settings.
All SQLite queries are encapsulated here; Tier 2 routes never write raw SQL.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from typing import Any, Dict, Iterator, List, Optional

from storage.sd_dag_ledger_mixin import SovereignDagLedgerMixin
from storage.sd_docs_mixin import SovereignDocsMixin
from storage.sd_ledger_mixin import SovereignLedgerMixin


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    return slug or "table"


class SovereignDB(SovereignLedgerMixin, SovereignDocsMixin, SovereignDagLedgerMixin):
    """Thread-safe SQLite repository for all Brenda structured & FTS5 state."""

    def __init__(self, db_path: Optional[str] = None) -> None:
        from core.app_paths import get_data_dir

        default_dir = str(get_data_dir())
        self.db_path = db_path or os.environ.get("BRENDA_DB_PATH") or os.path.join(default_dir, "sovereign.db")
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            conn = sqlite3.connect(self.db_path, timeout=10.0, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA foreign_keys=ON")
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def _init_schema(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS _system_brain_docs (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    source TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    chunk_count INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS _system_brain_chunks (
                    id TEXT PRIMARY KEY,
                    doc_id TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    parent_id TEXT DEFAULT '',
                    section_header TEXT DEFAULT '',
                    content TEXT NOT NULL,
                    parent_text TEXT DEFAULT '',
                    page_num INTEGER DEFAULT 1,
                    row_range TEXT DEFAULT '',
                    token_count INTEGER DEFAULT 0,
                    FOREIGN KEY (doc_id) REFERENCES _system_brain_docs(id) ON DELETE CASCADE
                );

                CREATE VIRTUAL TABLE IF NOT EXISTS _system_brain_fts USING fts5(
                    chunk_id UNINDEXED,
                    doc_id UNINDEXED,
                    title,
                    content
                );

                CREATE TABLE IF NOT EXISTS _system_drafts (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL DEFAULT '',
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    updated_at REAL NOT NULL,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS _system_ledger_tables (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    view_name TEXT NOT NULL UNIQUE,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS _system_ledger_columns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    table_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    col_type TEXT NOT NULL DEFAULT 'text',
                    position INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (table_id) REFERENCES _system_ledger_tables(id) ON DELETE CASCADE,
                    UNIQUE(table_id, name)
                );

                CREATE TABLE IF NOT EXISTS _system_ledger_rows (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    table_id INTEGER NOT NULL,
                    values_json TEXT NOT NULL DEFAULT '{}',
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    FOREIGN KEY (table_id) REFERENCES _system_ledger_tables(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS _system_dag_workflows (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT DEFAULT '',
                    graph_json TEXT NOT NULL,
                    archived INTEGER NOT NULL DEFAULT 0,
                    version INTEGER NOT NULL DEFAULT 1,
                    updated_at REAL NOT NULL,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS _system_dag_checkpoints (
                    run_id TEXT PRIMARY KEY,
                    workflow_id TEXT,
                    status TEXT NOT NULL,
                    state_json TEXT NOT NULL,
                    updated_at REAL NOT NULL,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS _system_mcp_servers (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    transport TEXT NOT NULL DEFAULT 'streamable_http',
                    url TEXT DEFAULT '',
                    command TEXT DEFAULT '',
                    args_json TEXT NOT NULL DEFAULT '[]',
                    trusted INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'active',
                    discovered_tools_json TEXT NOT NULL DEFAULT '[]',
                    last_checked TEXT DEFAULT '',
                    last_error TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS _system_settings (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS _system_sites (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    theme_slug TEXT NOT NULL,
                    html TEXT NOT NULL,
                    spec_json TEXT NOT NULL DEFAULT '{}',
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS _system_api_keys (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    key_hash TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    last_used REAL,
                    usage_count INTEGER NOT NULL DEFAULT 0,
                    is_active INTEGER NOT NULL DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS _system_auras (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    prompt TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );
                """
            )
            self._ensure_brain_chunk_columns(conn)
            self._init_sd_schema(conn)
            self._init_sd_docs_schema(conn)
            self._init_dag_ledger_schema(conn)
        self._backfill_agent_ledgers()

    def _backfill_agent_ledgers(self) -> None:
        """Ensure every existing DAG workflow has an Execution Ledger Sheet provisioned."""
        try:
            for wf in self.list_workflows(include_archived=True):
                if not wf.get("ledger_sheet_id"):
                    self.provision_agent_ledger(wf["id"], wf["name"], wf.get("graph"))
        except Exception:
            pass

    def _ensure_brain_chunk_columns(self, conn: sqlite3.Connection) -> None:
        existing = {row[1] for row in conn.execute("PRAGMA table_info(_system_brain_chunks)").fetchall()}
        migrations = {
            "parent_id": "TEXT DEFAULT ''",
            "parent_text": "TEXT DEFAULT ''",
            "page_num": "INTEGER DEFAULT 1",
            "row_range": "TEXT DEFAULT ''",
            "token_count": "INTEGER DEFAULT 0",
        }
        for col, ddl in migrations.items():
            if col not in existing:
                conn.execute(f"ALTER TABLE _system_brain_chunks ADD COLUMN {col} {ddl}")

    # ── Brain (Documents + FTS5) ─────────────────────────────────────────────

    def add_brain_document(
        self,
        *,
        title: str,
        source: str,
        sha256: str,
        chunks: List[Dict[str, Any]],
        doc_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        did = doc_id or f"doc_{uuid.uuid4().hex[:12]}"
        now = time.time()
        with self._conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO _system_brain_docs (id, title, source, sha256, chunk_count, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (did, title, source, sha256, len(chunks), now),
            )
            conn.execute("DELETE FROM _system_brain_chunks WHERE doc_id = ?", (did,))
            conn.execute("DELETE FROM _system_brain_fts WHERE doc_id = ?", (did,))
            for idx, ch in enumerate(chunks):
                cid = ch.get("id") or f"{did}_c{idx}"
                header = ch.get("section_header", "")
                content = ch.get("content", "")
                parent_id = ch.get("parent_id", f"{did}_p{idx // 3}")
                parent_text = ch.get("parent_text", content)
                page_num = int(ch.get("page_num") or 1)
                row_range = ch.get("row_range") or ""
                token_count = int(ch.get("token_count") or 0)
                conn.execute(
                    """
                    INSERT INTO _system_brain_chunks
                    (id, doc_id, chunk_index, parent_id, section_header, content, parent_text, page_num, row_range, token_count)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (cid, did, idx, parent_id, header, content, parent_text, page_num, row_range, token_count),
                )
                fts_text = f"{header}\n{content}".strip() if header else content
                conn.execute(
                    "INSERT INTO _system_brain_fts (chunk_id, doc_id, title, content) VALUES (?, ?, ?, ?)",
                    (cid, did, title, fts_text),
                )
        return {"id": did, "title": title, "source": source, "sha256": sha256, "chunk_count": len(chunks), "created_at": now}

    def list_brain_documents(self) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT d.id, d.title, d.source, d.sha256, d.chunk_count, d.created_at,
                       SUBSTR(COALESCE(c.content, ''), 1, 240) AS preview
                FROM _system_brain_docs d
                LEFT JOIN _system_brain_chunks c ON c.doc_id = d.id AND c.chunk_index = 0
                ORDER BY d.created_at DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def get_brain_document(self, doc_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            doc = conn.execute(
                "SELECT id, title, source, sha256, chunk_count, created_at FROM _system_brain_docs WHERE id = ?",
                (doc_id,),
            ).fetchone()
            if not doc:
                return None
            chunks = conn.execute(
                "SELECT id, chunk_index, section_header, content FROM _system_brain_chunks WHERE doc_id = ? ORDER BY chunk_index ASC",
                (doc_id,),
            ).fetchall()
            out = dict(doc)
            out["chunks"] = [dict(c) for c in chunks]
            out["content"] = "\n\n".join(c["content"] for c in chunks)
            return out

    def delete_brain_document(self, doc_id: str) -> bool:
        with self._conn() as conn:
            conn.execute("DELETE FROM _system_brain_fts WHERE doc_id = ?", (doc_id,))
            try:
                row = conn.execute(
                    "SELECT view_name, table_name FROM _system_csv_tables WHERE doc_id = ?",
                    (doc_id,),
                ).fetchone()
                if row:
                    conn.execute(f'DROP VIEW IF EXISTS "{row["view_name"]}"')
                    conn.execute(f'DROP TABLE IF EXISTS "{row["table_name"]}"')
                    conn.execute("DELETE FROM _system_csv_tables WHERE doc_id = ?", (doc_id,))
            except sqlite3.OperationalError:
                pass
            cur = conn.execute("DELETE FROM _system_brain_docs WHERE id = ?", (doc_id,))
            return cur.rowcount > 0

    def register_csv_table(self, *, doc_id: str, title: str, raw_bytes: bytes, delimiter: str = ",") -> Optional[Dict[str, Any]]:
        from core.csv_sql_router import register_csv_in_sqlite

        with self._conn() as conn:
            return register_csv_in_sqlite(
                conn,
                doc_id=doc_id,
                title=title,
                raw_bytes=raw_bytes,
                delimiter=delimiter,
            )

    def list_csv_tables(self) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            try:
                rows = conn.execute("SELECT meta_json FROM _system_csv_tables").fetchall()
                return [json.loads(r["meta_json"]) for r in rows]
            except sqlite3.OperationalError:
                return []

    def search_brain_fts(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        tokens = re.findall(r"[A-Za-z0-9_]+", query)
        if not tokens:
            return []
        from core.brain_rag_engine import _STOPWORDS
        salient = [t for t in tokens if len(t) > 1 and t.lower() not in _STOPWORDS]
        use_tokens = salient if salient else tokens
        fts_query = " OR ".join(use_tokens[:12])
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT f.chunk_id, f.doc_id, f.title,
                       COALESCE(c.content, f.content) AS content,
                       COALESCE(c.parent_id, '') AS parent_id,
                       COALESCE(c.parent_text, f.content) AS parent_text,
                       COALESCE(c.page_num, 1) AS page_num,
                       COALESCE(c.section_header, '') AS section_header,
                       COALESCE(c.row_range, '') AS row_range,
                       bm25(_system_brain_fts) AS score
                FROM _system_brain_fts f
                LEFT JOIN _system_brain_chunks c ON c.id = f.chunk_id
                WHERE _system_brain_fts MATCH ?
                ORDER BY score ASC
                LIMIT ?
                """,
                (fts_query, max(1, min(limit, 50))),
            ).fetchall()
            return [dict(r) for r in rows]

    # ── Drafts ───────────────────────────────────────────────────────────────

    def create_draft(self, title: str, content: str = "", tags: Optional[List[str]] = None) -> Dict[str, Any]:
        did = f"draft_{uuid.uuid4().hex[:10]}"
        now = time.time()
        tags_list = tags or []
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO _system_drafts (id, title, content, tags_json, updated_at, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (did, title, content, json.dumps(tags_list), now, now),
            )
        return {"id": did, "title": title, "content": content, "tags": tags_list, "updated_at": now, "created_at": now}

    def list_drafts(self) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, title, content, tags_json, updated_at, created_at FROM _system_drafts ORDER BY updated_at DESC"
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "title": r["title"],
                    "content": r["content"],
                    "tags": json.loads(r["tags_json"]),
                    "updated_at": r["updated_at"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def get_draft(self, doc_id_or_title: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT id, title, content, tags_json, updated_at, created_at FROM _system_drafts WHERE id = ? OR LOWER(title) = LOWER(?)",
                (doc_id_or_title, doc_id_or_title),
            ).fetchone()
            if not row:
                return None
            return {
                "id": row["id"],
                "title": row["title"],
                "content": row["content"],
                "tags": json.loads(row["tags_json"]),
                "updated_at": row["updated_at"],
                "created_at": row["created_at"],
            }

    def update_draft(self, doc_id: str, *, title: Optional[str] = None, content: Optional[str] = None) -> Optional[Dict[str, Any]]:
        existing = self.get_draft(doc_id)
        if not existing:
            return None
        new_title = title if title is not None else existing["title"]
        new_content = content if content is not None else existing["content"]
        now = time.time()
        with self._conn() as conn:
            conn.execute(
                "UPDATE _system_drafts SET title = ?, content = ?, updated_at = ? WHERE id = ?",
                (new_title, new_content, now, existing["id"]),
            )
        return self.get_draft(existing["id"])

    def append_draft(self, doc_id_or_title: str, addition: str) -> Optional[Dict[str, Any]]:
        existing = self.get_draft(doc_id_or_title)
        if not existing:
            return None
        sep = "\n\n" if existing["content"].strip() else ""
        return self.update_draft(existing["id"], content=f"{existing['content']}{sep}{addition}")

    def delete_draft(self, doc_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM _system_drafts WHERE id = ?", (doc_id,))
            return cur.rowcount > 0

    # ── Ledger ───────────────────────────────────────────────────────────────

    def _rebuild_ledger_view(self, conn: sqlite3.Connection, table_id: int, view_name: str) -> None:
        cols = conn.execute(
            "SELECT name FROM _system_ledger_columns WHERE table_id = ? ORDER BY position ASC, id ASC",
            (table_id,),
        ).fetchall()
        safe_view = re.sub(r"[^a-z0-9_]", "", view_name.lower())
        if not safe_view.startswith("v_"):
            safe_view = f"v_{safe_view}"
        col_exprs = ["id AS row_id"]
        for c in cols:
            cname = c["name"]
            safe_alias = re.sub(r"[^A-Za-z0-9_]", "_", cname)
            escaped_key = cname.replace("'", "''")
            col_exprs.append(f"json_extract(values_json, '$.\"{escaped_key}\"') AS \"{safe_alias}\"")
        conn.execute(f"DROP VIEW IF EXISTS {safe_view}")
        conn.execute(
            f"CREATE VIEW {safe_view} AS SELECT {', '.join(col_exprs)} FROM _system_ledger_rows WHERE table_id = {int(table_id)}"
        )

    def create_ledger_table(self, name: str, columns: List[str]) -> Dict[str, Any]:
        clean_name = name.strip()
        view_name = f"v_{_slugify(clean_name)}"
        now = time.time()
        with self._conn() as conn:
            existing = conn.execute(
                "SELECT id, name, view_name, created_at FROM _system_ledger_tables WHERE LOWER(name) = LOWER(?)",
                (clean_name,),
            ).fetchone()
            if existing:
                return dict(existing)
            cur = conn.execute(
                "INSERT INTO _system_ledger_tables (name, view_name, created_at) VALUES (?, ?, ?)",
                (clean_name, view_name, now),
            )
            table_id = int(cur.lastrowid)
            for idx, col in enumerate(columns):
                conn.execute(
                    "INSERT INTO _system_ledger_columns (table_id, name, col_type, position) VALUES (?, ?, 'text', ?)",
                    (table_id, col.strip(), idx),
                )
            self._rebuild_ledger_view(conn, table_id, view_name)
        return {"id": table_id, "name": clean_name, "view_name": view_name, "created_at": now}

    def list_ledger_tables(self) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute("SELECT id, name, view_name, created_at FROM _system_ledger_tables ORDER BY id ASC").fetchall()
            return [dict(r) for r in rows]

    def get_ledger_table(self, name_or_id: Any) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            if isinstance(name_or_id, int) or str(name_or_id).isdigit():
                row = conn.execute("SELECT id, name, view_name, created_at FROM _system_ledger_tables WHERE id = ?", (int(name_or_id),)).fetchone()
            else:
                row = conn.execute("SELECT id, name, view_name, created_at FROM _system_ledger_tables WHERE LOWER(name) = LOWER(?)", (str(name_or_id),)).fetchone()
            return dict(row) if row else None

    def get_ledger_columns(self, table_id: int) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, table_id, name, col_type, position FROM _system_ledger_columns WHERE table_id = ? ORDER BY position ASC, id ASC",
                (table_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_ledger_data(self, table_id: int) -> Dict[str, Any]:
        cols = self.get_ledger_columns(table_id)
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, values_json, created_at, updated_at FROM _system_ledger_rows WHERE table_id = ? ORDER BY id ASC",
                (table_id,),
            ).fetchall()
        row_ids = [r["id"] for r in rows]
        matrix = []
        records = []
        for r in rows:
            vals = json.loads(r["values_json"])
            matrix.append([vals.get(c["name"], "") for c in cols])
            records.append({"id": r["id"], "values": vals, "created_at": r["created_at"], "updated_at": r["updated_at"]})
        return {"columns": cols, "row_ids": row_ids, "data": matrix, "rows": records}

    def add_ledger_row(self, table_id: int, values: Dict[str, Any]) -> Dict[str, Any]:
        now = time.time()
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO _system_ledger_rows (table_id, values_json, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (table_id, json.dumps(values, ensure_ascii=False), now, now),
            )
            rid = int(cur.lastrowid)
        return {"id": rid, "table_id": table_id, "values": values, "created_at": now, "updated_at": now}

    def update_ledger_row(self, table_id: int, row_id: int, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        now = time.time()
        with self._conn() as conn:
            row = conn.execute(
                "SELECT values_json FROM _system_ledger_rows WHERE id = ? AND table_id = ?",
                (row_id, table_id),
            ).fetchone()
            if not row:
                return None
            current = json.loads(row["values_json"])
            current.update(updates)
            conn.execute(
                "UPDATE _system_ledger_rows SET values_json = ?, updated_at = ? WHERE id = ? AND table_id = ?",
                (json.dumps(current, ensure_ascii=False), now, row_id, table_id),
            )
        return {"id": row_id, "table_id": table_id, "values": current, "updated_at": now}

    def delete_ledger_row(self, table_id: int, row_id: int) -> bool:
        with self._conn() as conn:
            cur = conn.execute(
                "DELETE FROM _system_ledger_rows WHERE id = ? AND table_id = ?",
                (row_id, table_id),
            )
            return cur.rowcount > 0

    def add_ledger_column(self, table_id: int, col_name: str) -> Dict[str, Any]:
        clean = col_name.strip()
        with self._conn() as conn:
            tbl = conn.execute("SELECT id, view_name FROM _system_ledger_tables WHERE id = ?", (table_id,)).fetchone()
            if not tbl:
                raise ValueError("Table not found")
            max_pos = conn.execute(
                "SELECT COALESCE(MAX(position), -1) FROM _system_ledger_columns WHERE table_id = ?",
                (table_id,),
            ).fetchone()[0]
            cur = conn.execute(
                "INSERT INTO _system_ledger_columns (table_id, name, col_type, position) VALUES (?, ?, 'text', ?)",
                (table_id, clean, int(max_pos) + 1),
            )
            self._rebuild_ledger_view(conn, table_id, tbl["view_name"])
            return {"id": int(cur.lastrowid), "table_id": table_id, "name": clean, "col_type": "text", "position": int(max_pos) + 1}

    def delete_ledger_table(self, table_id: int) -> bool:
        with self._conn() as conn:
            tbl = conn.execute("SELECT view_name FROM _system_ledger_tables WHERE id = ?", (table_id,)).fetchone()
            if not tbl:
                return False
            safe_view = re.sub(r"[^a-z0-9_]", "", tbl["view_name"].lower())
            conn.execute(f"DROP VIEW IF EXISTS {safe_view}")
            cur = conn.execute("DELETE FROM _system_ledger_tables WHERE id = ?", (table_id,))
            return cur.rowcount > 0

    # ── DAG Workflows & Checkpoints ──────────────────────────────────────────

    def save_workflow(self, name: str, graph: Dict[str, Any], description: str = "", workflow_id: Optional[str] = None) -> Dict[str, Any]:
        wid = workflow_id or f"wf_{uuid.uuid4().hex[:10]}"
        now = time.time()
        with self._conn() as conn:
            self._ensure_wf_archived_col(conn)
            row = conn.execute("SELECT version FROM _system_dag_workflows WHERE id = ?", (wid,)).fetchone()
            next_ver = (int(row["version"]) + 1) if row else 1
            conn.execute(
                """
                INSERT INTO _system_dag_workflows (id, name, description, graph_json, version, updated_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET name=excluded.name, description=excluded.description, graph_json=excluded.graph_json, version=excluded.version, updated_at=excluded.updated_at
                """,
                (wid, name, description, json.dumps(graph), next_ver, now, now),
            )
        ledger_meta = self.provision_agent_ledger(wid, name, graph)
        return {
            "id": wid,
            "name": name,
            "description": description,
            "graph": graph,
            "version": next_ver,
            "ledger_sheet_id": ledger_meta["ledger_sheet_id"],
            "ledger_view_name": ledger_meta["view_name"],
            "updated_at": now,
        }

    def _ensure_wf_archived_col(self, conn: sqlite3.Connection) -> None:
        for stmt in (
            "ALTER TABLE _system_dag_workflows ADD COLUMN archived INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE _system_dag_workflows ADD COLUMN version INTEGER NOT NULL DEFAULT 1",
            "ALTER TABLE _system_dag_workflows ADD COLUMN ledger_sheet_id TEXT DEFAULT ''",
            "ALTER TABLE _system_dag_workflows ADD COLUMN ledger_view_name TEXT DEFAULT ''",
        ):
            try:
                conn.execute(stmt)
            except sqlite3.OperationalError:
                pass

    def set_workflow_archived(self, workflow_id: str, archived: bool) -> bool:
        with self._conn() as conn:
            self._ensure_wf_archived_col(conn)
            cur = conn.execute(
                "UPDATE _system_dag_workflows SET archived = ?, updated_at = ? WHERE id = ?",
                (1 if archived else 0, time.time(), workflow_id),
            )
            return cur.rowcount > 0

    def list_workflows(self, *, include_archived: bool = True) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            self._ensure_wf_archived_col(conn)
            sql = "SELECT id, name, description, graph_json, archived, version, ledger_sheet_id, ledger_view_name, updated_at, created_at FROM _system_dag_workflows"
            if not include_archived:
                sql += " WHERE archived = 0"
            sql += " ORDER BY updated_at DESC"
            rows = conn.execute(sql).fetchall()
            return [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "description": r["description"],
                    "graph": json.loads(r["graph_json"]),
                    "archived": bool(r["archived"]),
                    "version": int(r["version"] or 1),
                    "ledger_sheet_id": r["ledger_sheet_id"] or "",
                    "ledger_view_name": r["ledger_view_name"] or "",
                    "updated_at": r["updated_at"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def get_workflow(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            self._ensure_wf_archived_col(conn)
            r = conn.execute(
                "SELECT id, name, description, graph_json, archived, version, ledger_sheet_id, ledger_view_name, updated_at, created_at FROM _system_dag_workflows WHERE id = ? OR LOWER(name) = LOWER(?)",
                (workflow_id, workflow_id),
            ).fetchone()
            if not r:
                return None
            return {
                "id": r["id"],
                "name": r["name"],
                "description": r["description"],
                "graph": json.loads(r["graph_json"]),
                "archived": bool(r["archived"]),
                "version": int(r["version"] or 1),
                "ledger_sheet_id": r["ledger_sheet_id"] or "",
                "ledger_view_name": r["ledger_view_name"] or "",
                "updated_at": r["updated_at"],
                "created_at": r["created_at"],
            }

    def save_dag_checkpoint(self, run_id: str, status: str, state: Dict[str, Any], workflow_id: Optional[str] = None) -> None:
        now = time.time()
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO _system_dag_checkpoints (run_id, workflow_id, status, state_json, updated_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET status=excluded.status, state_json=excluded.state_json, updated_at=excluded.updated_at
                """,
                (run_id, workflow_id, status, json.dumps(state, default=str), now, now),
            )

    def get_dag_checkpoint(self, run_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            r = conn.execute(
                "SELECT run_id, workflow_id, status, state_json, updated_at, created_at FROM _system_dag_checkpoints WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            if not r:
                return None
            return {
                "run_id": r["run_id"],
                "workflow_id": r["workflow_id"],
                "status": r["status"],
                "state": json.loads(r["state_json"]),
                "updated_at": r["updated_at"],
                "created_at": r["created_at"],
            }

    def list_dag_checkpoints(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT run_id, workflow_id, status, state_json, updated_at, created_at FROM _system_dag_checkpoints ORDER BY updated_at DESC LIMIT ?",
                (max(1, min(limit, 100)),),
            ).fetchall()
            return [
                {
                    "run_id": r["run_id"],
                    "workflow_id": r["workflow_id"],
                    "status": r["status"],
                    "state": json.loads(r["state_json"]),
                    "updated_at": r["updated_at"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    # ── MCP Servers & Settings ───────────────────────────────────────────────

    def upsert_mcp_server(self, srv: Dict[str, Any]) -> Dict[str, Any]:
        sid = srv.get("id") or _slugify(srv.get("name", "mcp"))
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO _system_mcp_servers (id, name, transport, url, command, args_json, trusted, status, discovered_tools_json, last_checked, last_error)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name, transport=excluded.transport, url=excluded.url,
                    command=excluded.command, args_json=excluded.args_json, trusted=excluded.trusted,
                    status=excluded.status, discovered_tools_json=excluded.discovered_tools_json,
                    last_checked=excluded.last_checked, last_error=excluded.last_error
                """,
                (
                    sid,
                    srv.get("name", sid),
                    srv.get("transport", "streamable_http"),
                    srv.get("url", ""),
                    srv.get("command", ""),
                    json.dumps(srv.get("args", [])),
                    1 if srv.get("trusted") else 0,
                    srv.get("status", "active"),
                    json.dumps(srv.get("discovered_tools", [])),
                    srv.get("last_checked", ""),
                    srv.get("last_error", ""),
                ),
            )
        return self.get_mcp_server(sid)  # type: ignore[return-value]

    def list_mcp_servers(self) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM _system_mcp_servers ORDER BY name ASC").fetchall()
            return [self._row_to_mcp(r) for r in rows]

    def get_mcp_server(self, server_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            r = conn.execute("SELECT * FROM _system_mcp_servers WHERE id = ?", (server_id,)).fetchone()
            return self._row_to_mcp(r) if r else None

    def delete_mcp_server(self, server_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM _system_mcp_servers WHERE id = ?", (server_id,))
            return cur.rowcount > 0

    @staticmethod
    def _row_to_mcp(r: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": r["id"],
            "name": r["name"],
            "transport": r["transport"],
            "url": r["url"],
            "command": r["command"],
            "args": json.loads(r["args_json"]),
            "trusted": bool(r["trusted"]),
            "status": r["status"],
            "discovered_tools": json.loads(r["discovered_tools_json"]),
            "last_checked": r["last_checked"],
            "last_error": r["last_error"],
        }

    def get_setting(self, key: str, default: Any = None) -> Any:
        with self._conn() as conn:
            r = conn.execute("SELECT value_json FROM _system_settings WHERE key = ?", (key,)).fetchone()
            return json.loads(r["value_json"]) if r else default

    def set_setting(self, key: str, value: Any) -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO _system_settings (key, value_json, updated_at) VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json, updated_at=excluded.updated_at",
                (key, json.dumps(value), time.time()),
            )

    # ── Sites ────────────────────────────────────────────────────────────────

    def save_site(self, title: str, theme_slug: str, html: str, spec: Dict[str, Any]) -> Dict[str, Any]:
        sid = f"site_{uuid.uuid4().hex[:10]}"
        now = time.time()
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO _system_sites (id, title, theme_slug, html, spec_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (sid, title, theme_slug, html, json.dumps(spec), now),
            )
        return {"id": sid, "title": title, "theme_slug": theme_slug, "html": html, "spec": spec, "created_at": now}

    def list_sites(self) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute("SELECT id, title, theme_slug, html, spec_json, created_at FROM _system_sites ORDER BY created_at DESC").fetchall()
            return [
                {"id": r["id"], "title": r["title"], "theme_slug": r["theme_slug"], "html": r["html"], "spec": json.loads(r["spec_json"]), "created_at": r["created_at"]}
                for r in rows
            ]

    # ── API Keys (brenda_*) ──────────────────────────────────────────────────

    @staticmethod
    def _hash_api_key(raw_key: str, salt: Optional[str] = None) -> str:
        s = salt or secrets.token_hex(16)
        digest = hashlib.sha256((raw_key + s).encode("utf-8")).hexdigest()
        return f"{s}:{digest}"

    def create_api_key(self, name: str) -> Dict[str, Any]:
        key_id = str(uuid.uuid4())
        raw_key = f"brenda_{secrets.token_urlsafe(32)}"
        key_hash = self._hash_api_key(raw_key)
        now = time.time()
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO _system_api_keys (id, name, key_hash, created_at, is_active) VALUES (?, ?, ?, ?, 1)",
                (key_id, name.strip(), key_hash, now),
            )
        return {"id": key_id, "key": raw_key, "name": name.strip(), "created_at": now, "is_active": True}

    def list_api_keys(self) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, name, created_at, last_used, usage_count, is_active FROM _system_api_keys WHERE is_active = 1 ORDER BY created_at DESC"
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "created_at": r["created_at"],
                    "last_used": r["last_used"],
                    "usage_count": r["usage_count"],
                    "is_active": bool(r["is_active"]),
                }
                for r in rows
            ]

    def validate_api_key(self, raw_key: str) -> Optional[str]:
        if not raw_key or not raw_key.startswith("brenda_"):
            return None
        with self._conn() as conn:
            rows = conn.execute("SELECT id, key_hash FROM _system_api_keys WHERE is_active = 1").fetchall()
            for r in rows:
                try:
                    salt, stored = r["key_hash"].split(":", 1)
                except ValueError:
                    continue
                candidate = self._hash_api_key(raw_key, salt).split(":", 1)[1]
                if hmac.compare_digest(candidate, stored):
                    conn.execute(
                        "UPDATE _system_api_keys SET last_used = ?, usage_count = usage_count + 1 WHERE id = ?",
                        (time.time(), r["id"]),
                    )
                    return r["id"]
        return None

    def test_api_key(self, key_id: str) -> Dict[str, Any]:
        with self._conn() as conn:
            r = conn.execute(
                "SELECT id, name, is_active, usage_count, last_used FROM _system_api_keys WHERE id = ?",
                (key_id,),
            ).fetchone()
            if not r:
                return {"valid": False, "detail": "Key not found"}
            active = bool(r["is_active"])
            return {
                "valid": active,
                "id": r["id"],
                "name": r["name"],
                "is_active": active,
                "usage_count": r["usage_count"],
                "last_used": r["last_used"],
                "detail": "Key is active and ready for Brenda API authentication" if active else "Key is revoked / inactive",
            }

    def rotate_api_key(self, key_id: str) -> Optional[Dict[str, Any]]:
        raw_key = f"brenda_{secrets.token_urlsafe(32)}"
        key_hash = self._hash_api_key(raw_key)
        with self._conn() as conn:
            r = conn.execute("SELECT name FROM _system_api_keys WHERE id = ?", (key_id,)).fetchone()
            if not r:
                return None
            conn.execute(
                "UPDATE _system_api_keys SET key_hash = ?, is_active = 1, usage_count = 0 WHERE id = ?",
                (key_hash, key_id),
            )
            return {"id": key_id, "key": raw_key, "name": r["name"]}

    def revoke_api_key(self, key_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("UPDATE _system_api_keys SET is_active = 0 WHERE id = ?", (key_id,))
            return cur.rowcount > 0

    def delete_api_key(self, key_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM _system_api_keys WHERE id = ?", (key_id,))
            return cur.rowcount > 0

    # ── Auras (Writing Personas) ─────────────────────────────────────────────

    @staticmethod
    def _row_to_aura(r: sqlite3.Row) -> Dict[str, Any]:
        try:
            meta = json.loads(r["metadata_json"] or "{}")
        except Exception:
            meta = {}
        return {
            "aura_id": r["id"],
            "aura_name": r["name"],
            "prompt": r["prompt"],
            "metadata": meta,
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }

    def upsert_aura(self, aura_name: str, prompt: str, metadata: Optional[Dict[str, Any]] = None, aura_id: Optional[str] = None) -> Dict[str, Any]:
        now = time.time()
        meta = dict(metadata or {})
        aid = aura_id or meta.get("aura_id") or uuid.uuid4().hex
        meta["aura_id"] = aid
        meta_json = json.dumps(meta)
        with self._conn() as conn:
            existing = conn.execute("SELECT created_at FROM _system_auras WHERE id = ?", (aid,)).fetchone()
            created_at = existing["created_at"] if existing else now
            conn.execute(
                """
                INSERT INTO _system_auras (id, name, prompt, metadata_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    prompt = excluded.prompt,
                    metadata_json = excluded.metadata_json,
                    updated_at = excluded.updated_at
                """,
                (aid, aura_name, prompt, meta_json, created_at, now),
            )
            r = conn.execute("SELECT * FROM _system_auras WHERE id = ?", (aid,)).fetchone()
            return self._row_to_aura(r)

    def list_auras(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM _system_auras ORDER BY updated_at DESC LIMIT ?",
                (max(1, int(limit)),),
            ).fetchall()
            return [self._row_to_aura(r) for r in rows]

    def get_aura(self, aura_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            r = conn.execute("SELECT * FROM _system_auras WHERE id = ?", (aura_id,)).fetchone()
            return self._row_to_aura(r) if r else None

    def delete_aura(self, aura_id: str) -> bool:
        with self._conn() as conn:
            # Clear any dangling sd_docs references if table exists
            try:
                conn.execute("UPDATE sd_docs SET aura_id = NULL WHERE aura_id = ?", (aura_id,))
            except sqlite3.OperationalError:
                pass
            cur = conn.execute("DELETE FROM _system_auras WHERE id = ?", (aura_id,))
            return cur.rowcount > 0
