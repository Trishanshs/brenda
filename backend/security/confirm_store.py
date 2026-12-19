"""
Tier 2 Security Kernel: Server-Side Human Confirmation Store.
Enforces cryptographic confirm_id, 300s TTL expiry, atomic pending -> confirmed
transition (double-click safe), SHA-256 before_state_hash TOCTOU verification,
exact action_hash (tool + args + destination) integrity, and user-only approval.
"""
from __future__ import annotations

import hashlib
import json
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

DEFAULT_CONFIRM_TTL_SECONDS = 300.0


class ConfirmError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def compute_state_hash(state: Any) -> str:
    canonical = json.dumps(state, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compute_action_hash(tool_name: str, resolved_args: Dict[str, Any], destination: str) -> str:
    return compute_state_hash(
        {
            "tool_name": tool_name,
            "resolved_args": resolved_args,
            "destination": destination,
        }
    )


@dataclass
class ConfirmRecord:
    confirm_id: str
    session_id: str
    tool_name: str
    resolved_args: Dict[str, Any]
    summary: str
    diff_before: Dict[str, Any]
    diff_after: Dict[str, Any]
    before_state_hash: str
    origin: str
    created_at: float
    expires_at: float
    destination: str = ""
    action_hash: str = ""
    status: str = "pending"  # pending | confirmed | cancelled | expired | conflict


class ConfirmStore:
    def __init__(self, ttl_seconds: float = DEFAULT_CONFIRM_TTL_SECONDS) -> None:
        self._lock = threading.Lock()
        self._records: Dict[str, ConfirmRecord] = {}
        self.ttl_seconds = ttl_seconds

    def create_pending(
        self,
        *,
        session_id: str,
        tool_name: str,
        resolved_args: Dict[str, Any],
        summary: str,
        diff_before: Dict[str, Any],
        diff_after: Dict[str, Any],
        before_state_hash: str,
        origin: str = "user_direct",
        destination: str = "",
        ttl_seconds: Optional[float] = None,
    ) -> ConfirmRecord:
        now = time.time()
        ttl = ttl_seconds if ttl_seconds is not None else self.ttl_seconds
        cid = "conf_" + secrets.token_urlsafe(16)
        args_copy = dict(resolved_args)
        ahash = compute_action_hash(tool_name, args_copy, destination)
        rec = ConfirmRecord(
            confirm_id=cid,
            session_id=session_id,
            tool_name=tool_name,
            resolved_args=args_copy,
            summary=summary,
            diff_before=dict(diff_before),
            diff_after=dict(diff_after),
            before_state_hash=before_state_hash,
            origin=origin,
            created_at=now,
            expires_at=now + ttl,
            destination=destination,
            action_hash=ahash,
            status="pending",
        )
        with self._lock:
            self._records[cid] = rec
        return rec

    def get(self, confirm_id: str) -> Optional[ConfirmRecord]:
        with self._lock:
            return self._records.get(confirm_id)

    def claim_for_confirm(
        self,
        confirm_id: str,
        *,
        verify_hash_fn: Optional[Callable[[ConfirmRecord], str]] = None,
        approved_by: str = "user",
        expected_tool_name: Optional[str] = None,
        expected_resolved_args: Optional[Dict[str, Any]] = None,
        expected_destination: Optional[str] = None,
        expected_action_hash: Optional[str] = None,
    ) -> ConfirmRecord:
        if approved_by != "user":
            raise ConfirmError(
                403,
                "CONFIRM_USER_ONLY",
                f"Confirmations can only be approved by the user, not '{approved_by}'.",
            )

        with self._lock:
            rec = self._records.get(confirm_id)
            if not rec:
                raise ConfirmError(404, "CONFIRM_NOT_FOUND", "Confirmation ID not found.")
            if rec.status != "pending":
                raise ConfirmError(
                    409,
                    f"CONFIRM_ALREADY_{rec.status.upper()}",
                    f"Confirmation already {rec.status}.",
                )
            if time.time() > rec.expires_at:
                rec.status = "expired"
                raise ConfirmError(
                    410,
                    "CONFIRM_EXPIRED",
                    "Confirmation expired (300s limit). Please re-propose the action.",
                )

            current_action_hash = compute_action_hash(rec.tool_name, rec.resolved_args, rec.destination)
            if rec.action_hash and current_action_hash != rec.action_hash:
                rec.status = "conflict"
                raise ConfirmError(
                    409,
                    "CONFIRM_ACTION_MISMATCH",
                    "Stored action was modified after proposal; execution blocked.",
                )
            if expected_tool_name is not None and expected_tool_name != rec.tool_name:
                raise ConfirmError(
                    409,
                    "CONFIRM_ACTION_MISMATCH",
                    f"Confirmed tool '{expected_tool_name}' does not match proposed tool '{rec.tool_name}'.",
                )
            if expected_destination is not None and expected_destination != rec.destination:
                raise ConfirmError(
                    409,
                    "CONFIRM_ACTION_MISMATCH",
                    f"Confirmed destination '{expected_destination}' does not match proposed destination '{rec.destination}'.",
                )
            if expected_resolved_args is not None and expected_resolved_args != rec.resolved_args:
                raise ConfirmError(
                    409,
                    "CONFIRM_ACTION_MISMATCH",
                    "Confirmed arguments do not match proposed arguments.",
                )
            if expected_action_hash is not None and expected_action_hash != rec.action_hash:
                raise ConfirmError(
                    409,
                    "CONFIRM_ACTION_MISMATCH",
                    "Confirmed action_hash does not match proposed action.",
                )

            if verify_hash_fn is not None and rec.before_state_hash != "NEW":
                current_hash = verify_hash_fn(rec)
                if current_hash != rec.before_state_hash:
                    rec.status = "conflict"
                    raise ConfirmError(
                        409,
                        "CONFIRM_CONFLICT",
                        "Target state changed since proposal (TOCTOU conflict). Please re-propose.",
                    )
            rec.status = "confirmed"
            return rec

    def cancel(self, confirm_id: str) -> ConfirmRecord:
        with self._lock:
            rec = self._records.get(confirm_id)
            if not rec:
                raise ConfirmError(404, "CONFIRM_NOT_FOUND", "Confirmation ID not found.")
            if rec.status != "pending":
                raise ConfirmError(
                    409,
                    f"CONFIRM_ALREADY_{rec.status.upper()}",
                    f"Confirmation already {rec.status}.",
                )
            rec.status = "cancelled"
            return rec


confirm_store = ConfirmStore()
