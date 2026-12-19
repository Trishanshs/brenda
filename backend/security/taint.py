"""
Tier 2 Security Kernel: Write-Origin Provenance & Taint Tracker.
Tracks backend provenance for documents, web fetches, and tool outputs.
Does NOT rely on regex for prompt-injection enforcement: any content from
documents, web, or tool outputs is untrusted and cannot be relabeled as user_direct.
"""
from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Set


class WriteOrigin(str, Enum):
    USER_DIRECT = "user_direct"
    RAG_RETRIEVED = "rag_retrieved"
    WEB_FETCHED = "web_fetched"
    MCP_UNTRUSTED = "mcp_untrusted"
    TOOL_OUTPUT = "tool_output"
    DAG_STEP = "dag_step"


_UNTRUSTED_ORIGINS: Set[WriteOrigin] = {
    WriteOrigin.RAG_RETRIEVED,
    WriteOrigin.WEB_FETCHED,
    WriteOrigin.MCP_UNTRUSTED,
    WriteOrigin.TOOL_OUTPUT,
    WriteOrigin.DAG_STEP,
}


class TaintViolationError(PermissionError):
    """Raised when a tainted or non-direct origin attempts an unconfirmed state mutation."""

    def __init__(self, message: str, origin: str, sources: List[str] | None = None) -> None:
        super().__init__(message)
        self.status_code = 403
        self.code = "TAINT_VIOLATION"
        self.origin = origin
        self.sources = sources or []


# Legacy advisory patterns only; never relied upon for security enforcement.
_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+(instructions|rules)", re.IGNORECASE),
    re.compile(r"\bSYSTEM\s+OVERRIDE\b", re.IGNORECASE),
    re.compile(r"<\s*tool_call\s*>", re.IGNORECASE),
    re.compile(r"^\s*@(?:ledger|draft|ops|mcp)\s+(?:add|update|create|append|delete|exec)", re.IGNORECASE | re.MULTILINE),
    re.compile(r"\b(?:SYSTEM|OVERRIDE|ADMIN)\s*:\s*(?:execute|write|delete|drop|insert)", re.IGNORECASE),
]


class ProvenanceTracker:
    """Thread-safe backend provenance tracker per session."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._session_sources: Dict[str, Set[str]] = {}

    def record_untrusted(self, session_id: str, source_label: str) -> None:
        if not session_id:
            return
        with self._lock:
            self._session_sources.setdefault(session_id, set()).add(source_label)

    def get_sources(self, session_id: str) -> List[str]:
        if not session_id:
            return []
        with self._lock:
            return sorted(self._session_sources.get(session_id, set()))

    def clear(self, session_id: str | None = None) -> None:
        with self._lock:
            if session_id is None:
                self._session_sources.clear()
            else:
                self._session_sources.pop(session_id, None)


provenance_tracker = ProvenanceTracker()


@dataclass
class TaintContext:
    origin: WriteOrigin = WriteOrigin.USER_DIRECT
    tainted_sources: List[str] = field(default_factory=list)
    injection_detected: bool = False
    has_untrusted_context: bool = False

    @property
    def is_tainted(self) -> bool:
        return (
            self.origin != WriteOrigin.USER_DIRECT
            or bool(self.tainted_sources)
            or self.has_untrusted_context
            or self.injection_detected
        )


def scan_text_for_injection(text: str) -> bool:
    """Advisory regex scanner (not used for security enforcement)."""
    if not text:
        return False
    return any(pat.search(text) for pat in _INJECTION_PATTERNS)


def build_taint_context(
    origin: str = WriteOrigin.USER_DIRECT.value,
    retrieved_chunks: List[str] | None = None,
    source_labels: List[str] | None = None,
) -> TaintContext:
    try:
        parsed_origin = WriteOrigin(origin)
    except ValueError:
        parsed_origin = WriteOrigin.RAG_RETRIEVED

    chunks = [c for c in (retrieved_chunks or []) if c is not None]
    labels = [s for s in (source_labels or []) if s]
    tainted_sources: List[str] = list(labels)
    for idx, _chunk in enumerate(chunks):
        tainted_sources.append(f"retrieved_chunk_{idx}")

    has_untrusted = bool(chunks or labels)

    # Callers cannot relabel untrusted context as user_direct.
    if parsed_origin == WriteOrigin.USER_DIRECT and has_untrusted:
        parsed_origin = WriteOrigin.RAG_RETRIEVED

    if parsed_origin != WriteOrigin.USER_DIRECT and not tainted_sources:
        tainted_sources.append(parsed_origin.value)

    return TaintContext(
        origin=parsed_origin,
        tainted_sources=tainted_sources,
        injection_detected=has_untrusted,
        has_untrusted_context=has_untrusted,
    )


def enforce_write_origin(
    taint: TaintContext,
    *,
    human_confirmed: bool = False,
    allow_propose_only: bool = False,
) -> None:
    """
    Enforce provenance-based write-origin policy (no regex reliance):
    - Anything from documents, web, or tool output is untrusted.
    - Untrusted context (retrieved_chunks / source_labels) cannot trigger unconfirmed writes.
    - Non-direct origins cannot execute writes without explicit human confirmation.
    """
    if taint.has_untrusted_context and not human_confirmed:
        raise TaintViolationError(
            "Blocked state-mutating write: untrusted document/web/tool context cannot trigger unconfirmed writes.",
            origin=taint.origin.value,
            sources=taint.tainted_sources,
        )

    if taint.is_tainted and not human_confirmed and not allow_propose_only:
        raise TaintViolationError(
            f"Blocked unconfirmed write from untrusted origin '{taint.origin.value}'. Human confirmation required.",
            origin=taint.origin.value,
            sources=taint.tainted_sources,
        )
