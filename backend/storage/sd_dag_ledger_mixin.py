"""
Mixin for SovereignDB providing DAG Execution Ledger tables (`dag_runs`, `dag_artifacts`),
auto-provisioned SovereignDB Ledger Sheets + `v_agent_ledger_<slug>` read-only views,
and bidirectional Draft/Artifact lifecycle synchronization.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def compute_artifact_sha256(content: str | bytes) -> str:
    """Compute canonical SHA-256 hex digest for a draft or file payload."""
    data = content.encode("utf-8") if isinstance(content, str) else content
    return hashlib.sha256(data).hexdigest()


def _infer_terminal_output_columns(graph: Dict[str, Any]) -> List[Dict[str, str]]:
    """Infer optional output columns from terminal nodes in a DAG graph."""
    nodes = graph.get("nodes") or []
    edges = graph.get("edges") or []
    sources = {str(e.get("source") or e.get("from") or "") for e in edges if isinstance(e, dict)}
    cols: List[Dict[str, str]] = []
    seen = set()
    for n in nodes:
        if not isinstance(n, dict):
            continue
        nid = str(n.get("id") or "")
        if not nid or nid in sources:
            continue
        ntype = str(n.get("type") or "")
        if ntype in ("human_gate", "draft_create"):
            continue
        raw_label = str((n.get("params") or {}).get("title") or n.get("label") or f"output_{nid}").strip()
        col_name = re.sub(r"[^a-z0-9]+", "_", raw_label.lower()).strip("_") or f"output_{nid}"
        if col_name in (
            "run_id", "status", "timestamp", "trigger_source", "draft_link",
            "artifact_status", "human_gate", "taint_level", "sha256_hash",
            "parent_run_id", "version", "notes", "owner",
        ) or col_name in seen:
            continue
        seen.add(col_name)
        cols.append({"name": col_name, "type": "text", "width": 180})
        if len(cols) >= 3:
            break
    return cols


_DEFAULT_LEDGER_COLUMNS: List[Dict[str, Any]] = [
    {"name": "run_id", "type": "text", "width": 150},
    {"name": "status", "type": "text", "width": 120},
    {"name": "timestamp", "type": "text", "width": 170},
    {"name": "trigger_source", "type": "text", "width": 110},
    {"name": "draft_link", "type": "text", "width": 240},
    {"name": "artifact_status", "type": "text", "width": 130},
    {"name": "human_gate", "type": "text", "width": 120},
    {"name": "taint_level", "type": "text", "width": 100},
    {"name": "sha256_hash", "type": "text", "width": 140},
    {"name": "parent_run_id", "type": "text", "width": 140},
    {"name": "version", "type": "number", "width": 80},
    {"name": "notes", "type": "text", "width": 200},
    {"name": "owner", "type": "text", "width": 120},
]


class SovereignDagLedgerMixin:
    """Mixin for SovereignDB managing DAG execution ledgers and artifact links."""

    def _init_dag_ledger_schema(self, conn: sqlite3.Connection) -> None:
        for stmt in (
            "ALTER TABLE _system_dag_workflows ADD COLUMN ledger_sheet_id TEXT DEFAULT ''",
            "ALTER TABLE _system_dag_workflows ADD COLUMN ledger_view_name TEXT DEFAULT ''",
        ):
            try:
                conn.execute(stmt)
            except sqlite3.OperationalError:
                pass

        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS dag_runs (
                run_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                parent_run_id TEXT DEFAULT NULL,
                status TEXT NOT NULL,
                trigger_source TEXT NOT NULL DEFAULT 'manual',
                started_at REAL NOT NULL,
                finished_at REAL DEFAULT NULL,
                human_gate_state TEXT NOT NULL DEFAULT 'none',
                version INTEGER NOT NULL DEFAULT 1,
                output_summary TEXT NOT NULL DEFAULT ''
            );

            CREATE INDEX IF NOT EXISTS idx_dag_runs_agent ON dag_runs(agent_id, started_at DESC);

            CREATE TABLE IF NOT EXISTS dag_artifacts (
                artifact_id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                agent_id TEXT NOT NULL,
                node_id TEXT NOT NULL,
                artifact_type TEXT NOT NULL DEFAULT 'draft',
                title TEXT NOT NULL DEFAULT '',
                uri_or_path TEXT NOT NULL DEFAULT '',
                sha256_hash TEXT NOT NULL DEFAULT '',
                taint_level TEXT NOT NULL DEFAULT 'clean',
                lifecycle_status TEXT NOT NULL DEFAULT 'Draft Created',
                version INTEGER NOT NULL DEFAULT 1,
                is_deleted INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_dag_artifacts_run ON dag_artifacts(run_id, created_at ASC);
            CREATE INDEX IF NOT EXISTS idx_dag_artifacts_uri ON dag_artifacts(uri_or_path);
            """
        )

    def provision_agent_ledger(self, agent_id: str, agent_name: str, graph: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Auto-provision a SovereignDB table and v_agent_ledger_<slug> view for a DAG agent."""
        with self._conn() as conn:
            self._ensure_wf_archived_col(conn)
            wf_row = conn.execute(
                "SELECT id, name, ledger_sheet_id, ledger_view_name FROM _system_dag_workflows WHERE id = ?",
                (agent_id,),
            ).fetchone()

        existing_sheet_id = (wf_row["ledger_sheet_id"] if wf_row else "") or ""
        inferred_cols = _infer_terminal_output_columns(graph or {})
        desired_cols = list(_DEFAULT_LEDGER_COLUMNS) + inferred_cols

        table_id: Optional[int] = None
        if existing_sheet_id.isdigit():
            with self._conn() as conn:
                t_row = conn.execute("SELECT id, name FROM sd_tables WHERE id = ?", (int(existing_sheet_id),)).fetchone()
                if t_row:
                    table_id = int(t_row["id"])
                    table_name = str(t_row["name"])

        if table_id is None:
            base_slug = self._slugify(agent_name or agent_id)
            short_id = re.sub(r"[^a-z0-9]", "", agent_id.lower())[-6:] or "agent"
            table_name = f"agent_ledger_{base_slug}"
            with self._conn() as conn:
                clash = conn.execute(
                    "SELECT id FROM sd_tables WHERE LOWER(name) = LOWER(?)", (table_name,)
                ).fetchone()
            if clash:
                table_name = f"agent_ledger_{base_slug}_{short_id}"
            created = self.create_table(table_name, desired_cols)
            table_id = int(created["id"])
        else:
            # Append any newly inferred terminal output columns without touching existing ones
            with self._conn() as conn:
                existing_cols = {
                    r["name"].lower()
                    for r in conn.execute("SELECT name FROM sd_columns WHERE table_id = ?", (table_id,)).fetchall()
                }
                max_order_row = conn.execute(
                    "SELECT COALESCE(MAX(col_order), -1) AS m FROM sd_columns WHERE table_id = ?", (table_id,)
                ).fetchone()
                next_order = int(max_order_row["m"]) + 1
                added = False
                for col in desired_cols:
                    if col["name"].lower() not in existing_cols:
                        conn.execute(
                            "INSERT INTO sd_columns (table_id, name, col_type, col_order, width, format_json) VALUES (?, ?, ?, ?, ?, '{}')",
                            (table_id, col["name"], col.get("type", "text"), next_order, col.get("width", 150)),
                        )
                        next_order += 1
                        added = True
            if added:
                self._rebuild_table_view(table_id)

        view_name = f"v_{self._slugify(table_name)}"
        with self._conn() as conn:
            conn.execute(
                "UPDATE _system_dag_workflows SET ledger_sheet_id = ?, ledger_view_name = ? WHERE id = ?",
                (str(table_id), view_name, agent_id),
            )
        return {
            "agent_id": agent_id,
            "ledger_sheet_id": str(table_id),
            "table_id": table_id,
            "table_name": table_name,
            "view_name": view_name,
        }

    def get_agent_ledger_meta(self, agent_id: str) -> Optional[Dict[str, Any]]:
        wf = self.get_workflow(agent_id)
        if not wf:
            return None
        sheet_id = wf.get("ledger_sheet_id") or ""
        if not sheet_id:
            return self.provision_agent_ledger(wf["id"], wf["name"], wf.get("graph"))
        return {
            "agent_id": wf["id"],
            "agent_name": wf["name"],
            "ledger_sheet_id": sheet_id,
            "table_id": int(sheet_id) if sheet_id.isdigit() else None,
            "view_name": wf.get("ledger_view_name") or "",
        }

    def upsert_dag_run(
        self,
        *,
        run_id: str,
        agent_id: str,
        status: str,
        parent_run_id: Optional[str] = None,
        trigger_source: str = "manual",
        started_at: Optional[float] = None,
        finished_at: Optional[float] = None,
        human_gate_state: Optional[str] = None,
        version: Optional[int] = None,
        output_summary: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = time.time()
        with self._conn() as conn:
            existing = conn.execute("SELECT * FROM dag_runs WHERE run_id = ?", (run_id,)).fetchone()
            if existing:
                next_parent = parent_run_id if parent_run_id is not None else existing["parent_run_id"]
                next_gate = human_gate_state if human_gate_state is not None else existing["human_gate_state"]
                next_ver = version if version is not None else existing["version"]
                next_fin = finished_at if finished_at is not None else existing["finished_at"]
                next_sum = output_summary if output_summary is not None else existing["output_summary"]
                conn.execute(
                    """
                    UPDATE dag_runs
                    SET status = ?, parent_run_id = ?, finished_at = ?, human_gate_state = ?, version = ?, output_summary = ?
                    WHERE run_id = ?
                    """,
                    (status, next_parent, next_fin, next_gate, next_ver, next_sum, run_id),
                )
            else:
                ver = version if version is not None else 1
                if parent_run_id and version is None:
                    p_row = conn.execute("SELECT version FROM dag_runs WHERE run_id = ?", (parent_run_id,)).fetchone()
                    if p_row:
                        ver = int(p_row["version"]) + 1
                conn.execute(
                    """
                    INSERT INTO dag_runs (
                        run_id, agent_id, parent_run_id, status, trigger_source,
                        started_at, finished_at, human_gate_state, version, output_summary
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        agent_id,
                        parent_run_id,
                        status,
                        trigger_source or "manual",
                        started_at or now,
                        finished_at,
                        human_gate_state or "none",
                        ver,
                        output_summary or "",
                    ),
                )
        row = self.get_dag_run(run_id)
        if agent_id:
            self.sync_run_to_ledger_sheet(run_id)
        return row or {"run_id": run_id, "agent_id": agent_id, "status": status}

    def get_dag_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            r = conn.execute("SELECT * FROM dag_runs WHERE run_id = ?", (run_id,)).fetchone()
            return dict(r) if r else None

    def list_dag_runs(self, agent_id: str, *, limit: int = 50) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM dag_runs WHERE agent_id = ? ORDER BY started_at DESC LIMIT ?",
                (agent_id, max(1, min(limit, 200))),
            ).fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d["artifacts"] = self.list_run_artifacts(d["run_id"])
                result.append(d)
            return result

    def register_dag_artifact(
        self,
        *,
        run_id: str,
        agent_id: str,
        node_id: str,
        artifact_type: str,
        title: str,
        uri_or_path: str,
        sha256_hash: str = "",
        taint_level: str = "clean",
        lifecycle_status: str = "Draft Created",
        version: int = 1,
        artifact_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = time.time()
        aid = artifact_id or f"art_{uuid.uuid4().hex[:10]}"
        with self._conn() as conn:
            existing = conn.execute(
                "SELECT artifact_id, version FROM dag_artifacts WHERE run_id = ? AND node_id = ? AND uri_or_path = ?",
                (run_id, node_id, uri_or_path),
            ).fetchone()
            if existing:
                aid = existing["artifact_id"]
                conn.execute(
                    """
                    UPDATE dag_artifacts
                    SET title = ?, sha256_hash = ?, taint_level = ?, lifecycle_status = ?, is_deleted = 0, updated_at = ?
                    WHERE artifact_id = ?
                    """,
                    (title, sha256_hash, taint_level, lifecycle_status, now, aid),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO dag_artifacts (
                        artifact_id, run_id, agent_id, node_id, artifact_type, title,
                        uri_or_path, sha256_hash, taint_level, lifecycle_status, version, is_deleted, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                    """,
                    (
                        aid, run_id, agent_id, node_id, artifact_type, title,
                        uri_or_path, sha256_hash, taint_level, lifecycle_status, version, now, now,
                    ),
                )
        art = self.get_dag_artifact(aid)
        if agent_id:
            self.sync_run_to_ledger_sheet(run_id)
        return art or {"artifact_id": aid, "run_id": run_id}

    def get_dag_artifact(self, artifact_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            r = conn.execute("SELECT * FROM dag_artifacts WHERE artifact_id = ?", (artifact_id,)).fetchone()
            return dict(r) if r else None

    def list_run_artifacts(self, run_id: str) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM dag_artifacts WHERE run_id = ? ORDER BY created_at ASC",
                (run_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_artifacts_by_doc_id(self, doc_id: str) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM dag_artifacts WHERE artifact_type = 'draft' AND uri_or_path = ? ORDER BY created_at DESC",
                (doc_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def update_artifact_lifecycle(
        self,
        artifact_id: str,
        lifecycle_status: str,
        *,
        sha256_hash: Optional[str] = None,
        is_deleted: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        now = time.time()
        with self._conn() as conn:
            art = conn.execute("SELECT * FROM dag_artifacts WHERE artifact_id = ?", (artifact_id,)).fetchone()
            if not art:
                return None
            next_hash = sha256_hash if sha256_hash is not None else art["sha256_hash"]
            next_del = is_deleted if is_deleted is not None else art["is_deleted"]
            conn.execute(
                "UPDATE dag_artifacts SET lifecycle_status = ?, sha256_hash = ?, is_deleted = ?, updated_at = ? WHERE artifact_id = ?",
                (lifecycle_status, next_hash, next_del, now, artifact_id),
            )
            run_id = art["run_id"]
        self.sync_run_to_ledger_sheet(run_id)
        return self.get_dag_artifact(artifact_id)

    def soft_delete_artifacts_for_doc(self, doc_id: str) -> int:
        arts = self.get_artifacts_by_doc_id(doc_id)
        if not arts:
            return 0
        now = time.time()
        run_ids = set()
        with self._conn() as conn:
            for a in arts:
                conn.execute(
                    "UPDATE dag_artifacts SET is_deleted = 1, lifecycle_status = 'Deleted', updated_at = ? WHERE artifact_id = ?",
                    (now, a["artifact_id"]),
                )
                run_ids.add(a["run_id"])
        for rid in run_ids:
            self.sync_run_to_ledger_sheet(rid)
        return len(arts)

    def sync_artifacts_on_doc_edit(self, doc_id: str, new_sha256: str) -> int:
        arts = self.get_artifacts_by_doc_id(doc_id)
        if not arts:
            return 0
        now = time.time()
        run_ids = set()
        with self._conn() as conn:
            for a in arts:
                if int(a.get("is_deleted") or 0) == 1:
                    continue
                conn.execute(
                    "UPDATE dag_artifacts SET lifecycle_status = 'Edited', sha256_hash = ?, updated_at = ? WHERE artifact_id = ?",
                    (new_sha256, now, a["artifact_id"]),
                )
                run_ids.add(a["run_id"])
        for rid in run_ids:
            self.sync_run_to_ledger_sheet(rid)
        return len(arts)

    def compute_current_artifact_sha256(self, artifact: Dict[str, Any]) -> Optional[str]:
        """Recompute current SHA-256 of the backing TipTap doc or local file, or None if missing."""
        atype = artifact.get("artifact_type")
        uri = artifact.get("uri_or_path") or ""
        if atype == "draft":
            doc = self.get_doc(uri) if hasattr(self, "get_doc") else None
            if not doc:
                return None
            payload = json.dumps({"title": doc.get("title", ""), "content_json": doc.get("content_json", {})}, sort_keys=True)
            return compute_artifact_sha256(payload)
        if atype == "file" and uri and os.path.isfile(uri):
            with open(uri, "rb") as f:
                return compute_artifact_sha256(f.read())
        if atype == "json":
            return artifact.get("sha256_hash") or ""
        return None

    def sync_run_to_ledger_sheet(self, run_id: str) -> Optional[int]:
        """Project a dag_runs + dag_artifacts state into the agent's SovereignDB Ledger table."""
        run = self.get_dag_run(run_id)
        if not run or not run.get("agent_id"):
            return None
        meta = self.get_agent_ledger_meta(run["agent_id"])
        if not meta or not meta.get("table_id"):
            return None
        table_id = int(meta["table_id"])
        artifacts = self.list_run_artifacts(run_id)

        ts_iso = datetime.fromtimestamp(float(run["started_at"]), tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        if not artifacts:
            draft_link = ""
            artifact_status = "None"
            taint_level = "clean"
            sha256_hash = ""
        else:
            active_arts = [a for a in artifacts if not int(a.get("is_deleted") or 0)]
            primary = active_arts[0] if active_arts else artifacts[0]
            canonical_uri = f"brenda://agents/{run['agent_id']}/runs/{run_id}/artifacts/{primary['artifact_id']}"
            extra = len(artifacts) - 1
            if not active_arts:
                draft_link = f"Draft deleted ({primary.get('title') or primary['artifact_id']})"
                artifact_status = "Draft deleted"
            elif extra > 0:
                draft_link = f"{canonical_uri} (+{extra} more)"
                artifact_status = primary.get("lifecycle_status") or "Draft Created"
            else:
                draft_link = canonical_uri
                artifact_status = primary.get("lifecycle_status") or "Draft Created"
            taint_rank = {"clean": 0, "low": 1, "tainted": 2, "high": 3}
            worst = max(artifacts, key=lambda a: taint_rank.get(str(a.get("taint_level") or "clean").lower(), 0))
            taint_level = str(worst.get("taint_level") or "clean")
            sha256_hash = str(primary.get("sha256_hash") or "")

        row_values: Dict[str, Any] = {
            "run_id": run_id,
            "status": run.get("status") or "",
            "timestamp": ts_iso,
            "trigger_source": run.get("trigger_source") or "manual",
            "draft_link": draft_link,
            "artifact_status": artifact_status,
            "human_gate": run.get("human_gate_state") or "none",
            "taint_level": taint_level,
            "sha256_hash": sha256_hash,
            "parent_run_id": run.get("parent_run_id") or "",
            "version": str(run.get("version") or 1),
        }

        with self._conn() as conn:
            cols = conn.execute(
                "SELECT id, name FROM sd_columns WHERE table_id = ?", (table_id,)
            ).fetchall()
            col_id_by_name = {c["name"].lower(): int(c["id"]) for c in cols}
            run_col_id = col_id_by_name.get("run_id")
            if not run_col_id:
                return None

            existing_row = conn.execute(
                """
                SELECT r.id AS row_id
                FROM sd_rows r
                JOIN sd_cells c ON c.row_id = r.id
                WHERE r.table_id = ? AND c.col_id = ? AND c.value = ?
                LIMIT 1
                """,
                (table_id, run_col_id, run_id),
            ).fetchone()

            if existing_row:
                row_id = int(existing_row["row_id"])
                for cname, cval in row_values.items():
                    cid = col_id_by_name.get(cname)
                    if not cid:
                        continue
                    cell = conn.execute(
                        "SELECT 1 FROM sd_cells WHERE row_id = ? AND col_id = ?", (row_id, cid)
                    ).fetchone()
                    if cell:
                        conn.execute(
                            "UPDATE sd_cells SET value = ? WHERE row_id = ? AND col_id = ?",
                            (str(cval), row_id, cid),
                        )
                    else:
                        conn.execute(
                            "INSERT INTO sd_cells (row_id, col_id, value) VALUES (?, ?, ?)",
                            (row_id, cid, str(cval)),
                        )
                return row_id

        # Insert new row using SovereignLedgerMixin.add_row (preserves row_order and rebuilds view)
        return self.add_row(table_id, row_values)
