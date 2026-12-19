"""Tier 2 API: Agent Security Kernel Routes (Propose, Confirm, Cancel, Audit)."""
from __future__ import annotations

import time
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Request

from api.schemas import ConfirmWriteRequest, ProposeWriteRequest
from runtime import BrendaRuntime, get_runtime
from security.confirm_store import ConfirmError
from security.taint import TaintViolationError, build_taint_context
from security.toctou import resolve_and_propose_write, verify_and_execute_write
from security.tool_audit import log_tool_call

router = APIRouter(prefix="/api/security", tags=["security"])


@router.post("/propose")
def propose_write(req: ProposeWriteRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    t0 = time.monotonic()
    taint = build_taint_context(
        origin=req.origin,
        retrieved_chunks=req.retrieved_chunks,
        source_labels=req.source_labels,
    )
    try:
        rec = resolve_and_propose_write(
            tool_name=req.tool_name,
            args=req.args,
            session_id=req.session_id,
            db=rt.db,
            store=rt.confirm_store,
            taint=taint,
        )
        log_tool_call(
            rt.audit_repo,
            session_id=req.session_id,
            actor=req.origin,
            route_type="propose",
            tool_name=req.tool_name,
            access="write_propose",
            args=req.args,
            status="pending_confirm",
            duration_ms=(time.monotonic() - t0) * 1000.0,
            result_summary=rec.summary,
            confirm_id=rec.confirm_id,
        )
        return {
            "confirm_id": rec.confirm_id,
            "tool_name": rec.tool_name,
            "resolved_args": rec.resolved_args,
            "destination": rec.destination,
            "action_hash": rec.action_hash,
            "summary": rec.summary,
            "diff_before": rec.diff_before,
            "diff_after": rec.diff_after,
            "before_state_hash": rec.before_state_hash,
            "origin": rec.origin,
            "expires_at": rec.expires_at,
            "status": rec.status,
        }
    except TaintViolationError as e:
        log_tool_call(
            rt.audit_repo,
            session_id=req.session_id,
            actor=req.origin,
            route_type="propose",
            tool_name=req.tool_name,
            access="write_propose",
            args=req.args,
            status="blocked_taint",
            duration_ms=(time.monotonic() - t0) * 1000.0,
            result_summary=str(e),
        )
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/confirm/{confirm_id}")
def confirm_write(
    confirm_id: str,
    request: Request,
    req: Optional[ConfirmWriteRequest] = Body(default=None),
    rt: BrendaRuntime = Depends(get_runtime),
) -> dict:
    t0 = time.monotonic()
    header_origin = (request.headers.get("x-brenda-origin") or request.headers.get("x-write-origin") or "").strip()
    if header_origin and header_origin not in ("user", "user_direct"):
        raise HTTPException(
            status_code=403,
            detail={"code": "CONFIRM_USER_ONLY", "message": f"Confirmations can only be approved by the user, not '{header_origin}'."},
        )
    try:
        res = verify_and_execute_write(
            confirm_id=confirm_id,
            db=rt.db,
            store=rt.confirm_store,
            dag=rt.dag,
            approved_by=req.approved_by if req else "user",
            expected_tool_name=req.expected_tool_name if req else None,
            expected_resolved_args=req.expected_resolved_args if req else None,
            expected_destination=req.expected_destination if req else None,
            expected_action_hash=req.expected_action_hash if req else None,
        )
        log_tool_call(
            rt.audit_repo,
            session_id=None,
            actor="human",
            route_type="confirm",
            tool_name=res["tool_name"],
            access="write_execute",
            args={"confirm_id": confirm_id},
            status="executed",
            duration_ms=(time.monotonic() - t0) * 1000.0,
            result_summary="Confirmed and executed",
            confirm_id=confirm_id,
        )
        return res
    except ConfirmError as e:
        raise HTTPException(status_code=e.status_code, detail={"code": e.code, "message": e.message})


@router.post("/cancel/{confirm_id}")
def cancel_write(confirm_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    try:
        rec = rt.confirm_store.cancel(confirm_id)
        return {"confirm_id": rec.confirm_id, "status": rec.status}
    except ConfirmError as e:
        raise HTTPException(status_code=e.status_code, detail={"code": e.code, "message": e.message})


@router.get("/audit")
def list_audit_logs(limit: int = 50, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"logs": rt.audit_repo.list_logs(limit=limit)}
