"""
Tier 3: Isolated Audit Log Repository (tool_audit.db).
Stored in a separate SQLite file so Ledger UI and read-only SQL queries can never access it.
"""
from __future__ import annotations

import os
import sqlite3
import threading
import time
from typing import Any, Dict, List, Optional


class AuditLogRepository:
    def __init__(self, db_path: Optional[str] = None) -> None:
        from core.app_paths import get_data_dir

        default_dir = str(get_data_dir())
        self.db_path = db_path or os.environ.get("BRENDA_AUDIT_DB_PATH") or os.path.join(default_dir, "tool_audit.db")
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        self._lock = threading.Lock()
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._lock:
            conn = sqlite3.connect(self.db_path, timeout=5.0)
            try:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS tool_audit_log (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp REAL NOT NULL,
                        session_id TEXT,
                        actor TEXT NOT NULL,
                        route_type TEXT NOT NULL,
                        tool_name TEXT NOT NULL,
                        access TEXT NOT NULL,
                        args_json TEXT NOT NULL,
                        confirm_id TEXT,
                        status TEXT NOT NULL,
                        duration_ms REAL NOT NULL,
                        result_summary TEXT
                    )
                    """
                )
                conn.commit()
            finally:
                conn.close()

    def append(
        self,
        *,
        session_id: Optional[str],
        actor: str,
        route_type: str,
        tool_name: str,
        access: str,
        args_json: str,
        status: str,
        duration_ms: float,
        result_summary: str = "",
        confirm_id: Optional[str] = None,
    ) -> int:
        with self._lock:
            conn = sqlite3.connect(self.db_path, timeout=5.0)
            try:
                cur = conn.execute(
                    """
                    INSERT INTO tool_audit_log
                    (timestamp, session_id, actor, route_type, tool_name, access, args_json, confirm_id, status, duration_ms, result_summary)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        time.time(),
                        session_id,
                        actor,
                        route_type,
                        tool_name,
                        access,
                        args_json,
                        confirm_id,
                        status,
                        round(float(duration_ms), 2),
                        result_summary[:500],
                    ),
                )
                conn.commit()
                return int(cur.lastrowid)
            finally:
                conn.close()

    def list_logs(self, limit: int = 50, session_id: Optional[str] = None) -> List[Dict[str, Any]]:
        capped = max(1, min(int(limit), 200))
        with self._lock:
            conn = sqlite3.connect(self.db_path, timeout=5.0)
            conn.row_factory = sqlite3.Row
            try:
                if session_id:
                    rows = conn.execute(
                        "SELECT * FROM tool_audit_log WHERE session_id = ? ORDER BY id DESC LIMIT ?",
                        (session_id, capped),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT * FROM tool_audit_log ORDER BY id DESC LIMIT ?",
                        (capped,),
                    ).fetchall()
                return [dict(r) for r in rows]
            finally:
                conn.close()
