"""Tool Registry and per-session Rate Limiter for Brenda Action Chat."""
from __future__ import annotations

import threading
import time
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel


class ToolLimitError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class ToolSpec(BaseModel):
    name: str
    namespace: Literal["brain", "ledger", "draft", "dag", "image"]
    description: str
    args_schema: Dict[str, Any]
    access: Literal["read", "write"]
    requires_confirmation: bool = False


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: Dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        self._tools[spec.name] = spec

    def get(self, name: str) -> Optional[ToolSpec]:
        return self._tools.get(name)

    def list_tools(self) -> List[ToolSpec]:
        return list(self._tools.values())


class ToolRateLimiter:
    """Sliding-window per-minute tool-call rate limiter per session."""

    def __init__(self, max_per_minute: int = 20) -> None:
        self.max_per_minute = max_per_minute
        self._lock = threading.Lock()
        self._calls: Dict[str, List[float]] = {}

    def check_and_record(self, session_id: str) -> None:
        now = time.monotonic()
        cutoff = now - 60.0
        with self._lock:
            bucket = [t for t in self._calls.get(session_id, []) if t > cutoff]
            if len(bucket) >= self.max_per_minute:
                self._calls[session_id] = bucket
                raise ToolLimitError("RATE_LIMIT_EXCEEDED", f"Tool rate limit exceeded ({self.max_per_minute}/min).")
            bucket.append(now)
            self._calls[session_id] = bucket

    def reset(self, session_id: Optional[str] = None) -> None:
        with self._lock:
            if session_id is None:
                self._calls.clear()
            else:
                self._calls.pop(session_id, None)


tool_registry = ToolRegistry()
tool_rate_limiter = ToolRateLimiter(max_per_minute=20)

for _spec in [
    ToolSpec(
        name="brain_search",
        namespace="brain",
        description="Search local Brain documents via hybrid FTS5 + vector search.",
        args_schema={"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        access="read",
    ),
    ToolSpec(
        name="ledger_tables",
        namespace="ledger",
        description="List user Ledger tables and views (read-only).",
        args_schema={"type": "object", "properties": {}, "required": []},
        access="read",
    ),
    ToolSpec(
        name="ledger_sql",
        namespace="ledger",
        description="Run a read-only SQL SELECT against v_<table> views.",
        args_schema={"type": "object", "properties": {"sql": {"type": "string"}}, "required": ["sql"]},
        access="read",
    ),
    ToolSpec(
        name="ledger_add_row",
        namespace="ledger",
        description="Insert a row into a Ledger table (requires confirmation).",
        args_schema={"type": "object", "properties": {"table_name": {"type": "string"}, "values": {"type": "object"}}, "required": ["table_name", "values"]},
        access="write",
        requires_confirmation=True,
    ),
    ToolSpec(
        name="draft_create",
        namespace="draft",
        description="Create a new Draft document (requires confirmation).",
        args_schema={"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}}, "required": ["title"]},
        access="write",
        requires_confirmation=True,
    ),
    ToolSpec(
        name="draft_append",
        namespace="draft",
        description="Append content to an existing Draft document (requires confirmation).",
        args_schema={"type": "object", "properties": {"doc_ref": {"type": "string"}, "content": {"type": "string"}}, "required": ["doc_ref", "content"]},
        access="write",
        requires_confirmation=True,
    ),
    ToolSpec(
        name="draft_rephrase",
        namespace="draft",
        description="Rephrase or copywrite an existing Draft document in a chosen tone/mode (requires confirmation).",
        args_schema={
            "type": "object",
            "properties": {
                "doc_ref": {"type": "string"},
                "mode": {"type": "string"},
                "instruction": {"type": "string"},
                "strength": {"type": "integer"},
                "aura_id": {"type": "string"},
            },
            "required": ["doc_ref"],
        },
        access="write",
        requires_confirmation=True,
    ),
    ToolSpec(
        name="rephrase_text",
        namespace="draft",
        description="Copywrite or rephrase provided text in a chosen mode, strength, or Aura persona (read-only).",
        args_schema={
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "mode": {"type": "string"},
                "instruction": {"type": "string"},
                "strength": {"type": "integer"},
                "aura_id": {"type": "string"},
            },
            "required": ["text"],
        },
        access="read",
    ),
    ToolSpec(
        name="dag_run",
        namespace="dag",
        description="Execute a saved DAG workflow by ID or name (requires confirmation).",
        args_schema={"type": "object", "properties": {"workflow_id": {"type": "string"}}, "required": ["workflow_id"]},
        access="write",
        requires_confirmation=True,
    ),
    ToolSpec(
        name="image_generate",
        namespace="image",
        description="Generate an image or logo locally using FLUX.1-schnell or SDXL-Lightning.",
        args_schema={"type": "object", "properties": {"prompt": {"type": "string"}}, "required": ["prompt"]},
        access="read",
    ),
]:
    tool_registry.register(_spec)
