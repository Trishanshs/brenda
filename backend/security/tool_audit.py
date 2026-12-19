"""
Tier 2 Security Kernel: Secret-Redacting Tool Audit Logger.
Delegates persistence to Tier 3 AuditLogRepository.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, Optional

from storage.audit_db import AuditLogRepository

_SENSITIVE_KEY_RE = re.compile(r"(secret|token|api_?key|password|auth|credential)", re.IGNORECASE)
_SENSITIVE_VAL_RE = re.compile(
    r"\b(brenda_[A-Za-z0-9_\-]{8,}|finch_[A-Za-z0-9_\-]{8,}|sk-[A-Za-z0-9_\-]{8,}|Bearer\s+[A-Za-z0-9._\-]+)",
    re.IGNORECASE,
)


def redact_secrets(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            k: ("[REDACTED]" if _SENSITIVE_KEY_RE.search(str(k)) else redact_secrets(v))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact_secrets(v) for v in value]
    if isinstance(value, str):
        return _SENSITIVE_VAL_RE.sub("[REDACTED]", value)
    return value


def log_tool_call(
    repo: AuditLogRepository,
    *,
    session_id: Optional[str],
    actor: str,
    route_type: str,
    tool_name: str,
    access: str,
    args: Dict[str, Any],
    status: str,
    duration_ms: float,
    result_summary: str = "",
    confirm_id: Optional[str] = None,
) -> int:
    safe_args = json.dumps(redact_secrets(args or {}), ensure_ascii=False)
    safe_summary = str(redact_secrets(result_summary or ""))[:500]
    return repo.append(
        session_id=session_id,
        actor=actor,
        route_type=route_type,
        tool_name=tool_name,
        access=access,
        args_json=safe_args,
        status=status,
        duration_ms=duration_ms,
        result_summary=safe_summary,
        confirm_id=confirm_id,
    )
