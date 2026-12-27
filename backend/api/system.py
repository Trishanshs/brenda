"""Tier 2 API: Onboarding Plan, Resumable Download SSE Stream, and Tier 6 Risk Consent."""
from __future__ import annotations

import asyncio
import copy
import json
import os
import threading
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import Field

from api.schemas import StrictModel
from core.hardware_profiler import HardwareProfiler, apply_sequential_disk_guard
from core.model_downloader import DEFAULT_MODEL_SHA256, get_model_downloader
from core.model_manager import ensure_tier1_running, is_tier1_healthy
from runtime import BrendaRuntime, get_runtime

router = APIRouter(prefix="/api/system", tags=["system"])


class Tier6AckRequest(StrictModel):
    acknowledged: bool = True
    ram_gb: float = Field(default=8.0, ge=0.0)


class DownloadControlRequest(StrictModel):
    tier: str = Field(pattern=r"^tier_[1234]$")
    action: str = Field(pattern=r"^(start|pause|resume)$")


def _start_tier1_bg(dl: Any) -> None:
    dl._states["tier_1"] = {"tier": "tier_1", "progress": 1.0, "status": "starting"}
    dl._broadcast(dl._states["tier_1"])
    try:
        ensure_tier1_running()
        dl._states["tier_1"] = {"tier": "tier_1", "progress": 1.0, "status": "ready"}
    except Exception as exc:
        dl._states["tier_1"] = {"tier": "tier_1", "progress": 1.0, "status": "error", "error": str(exc)}
    dl._broadcast(dl._states["tier_1"])


def _build_onboarding_plan(rt: BrendaRuntime) -> Dict[str, Any]:
    plan = copy.deepcopy(rt.hardware_profile or HardwareProfiler.scan(db=rt.db))
    dl = get_model_downloader()
    states = dl.all_states()

    ack = rt.db.get_setting("tier6_ack", {}) or {}
    if plan["policy"].get("tier_6_requires_risk_ack") and ack.get("acknowledged"):
        plan["tiers"]["tier_6"]["enabled"] = True
        plan["tiers"]["tier_6"]["status"] = "on_demand"

    for tier_key in ("tier_1", "tier_2", "tier_3", "tier_4"):
        t_cfg = plan["tiers"].get(tier_key)
        if not isinstance(t_cfg, dict):
            continue
        if t_cfg.get("alias"):
            continue
        filename = t_cfg.get("filename") or ""
        live = states.get(tier_key)
        if filename and dl.is_model_present(filename):
            if tier_key == "tier_1" and not os.environ.get("PYTEST_CURRENT_TEST") and not is_tier1_healthy():
                t_cfg["healthy"] = False
                if live and live.get("status") in ("error", "starting"):
                    t_cfg["status"] = live["status"]
                    if "error" in live:
                        t_cfg["error"] = live["error"]
                else:
                    t_cfg["status"] = "starting"
                    threading.Thread(target=_start_tier1_bg, args=(dl,), daemon=True).start()
            else:
                t_cfg["status"] = "ready"
                t_cfg["progress"] = 1.0
                if tier_key == "tier_1":
                    t_cfg["healthy"] = is_tier1_healthy() if not os.environ.get("PYTEST_CURRENT_TEST") else True
        elif live:
            t_cfg["status"] = live.get("status", t_cfg.get("status", "queued"))
            if "progress" in live:
                t_cfg["progress"] = live["progress"]
            if "mb_per_sec" in live:
                t_cfg["mb_per_sec"] = live["mb_per_sec"]
            if "error" in live:
                t_cfg["error"] = live["error"]

    free_disk_gb = float((plan.get("hardware") or {}).get("free_disk_gb") or 0.0)
    if free_disk_gb > 0:
        apply_sequential_disk_guard(plan["tiers"], free_disk_gb, is_present_fn=dl.is_model_present)

    return plan


@router.get("/onboarding-plan")
def get_onboarding_plan(rt: BrendaRuntime = Depends(get_runtime)) -> Dict[str, Any]:
    return _build_onboarding_plan(rt)


@router.get("/download-stream")
async def download_stream(rt: BrendaRuntime = Depends(get_runtime)):
    """SSE stream emitting live download progress events for Tier 1-4 weights."""
    dl = get_model_downloader()
    queue = dl.subscribe()

    async def event_gen():
        try:
            # Emit current snapshot immediately on connect
            plan = _build_onboarding_plan(rt)
            for tier_key in ("tier_1", "tier_2", "tier_3", "tier_4"):
                t_cfg = plan["tiers"].get(tier_key) or {}
                if t_cfg.get("alias"):
                    continue
                snapshot = dl.get_state(tier_key) or {
                    "tier": tier_key,
                    "bytes_downloaded": 0,
                    "total_bytes": 0,
                    "mb_per_sec": 0.0,
                    "progress": t_cfg.get("progress", 0.0),
                    "status": t_cfg.get("status", "queued"),
                }
                yield f"data: {json.dumps(snapshot)}\n\n"

            while True:
                try:
                    ev = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(ev)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            dl.unsubscribe(queue)

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@router.post("/download-control")
async def control_download(
    req: DownloadControlRequest,
    rt: BrendaRuntime = Depends(get_runtime),
) -> Dict[str, Any]:
    dl = get_model_downloader()
    if req.action == "pause":
        return dl.pause(req.tier)

    plan = _build_onboarding_plan(rt)
    t_cfg: Optional[Dict[str, Any]] = plan["tiers"].get(req.tier)
    if not t_cfg or t_cfg.get("alias"):
        return {"tier": req.tier, "status": "consolidated"}
    filename = t_cfg.get("filename") or f"{t_cfg.get('model', req.tier)}.gguf"
    dl.start_download(
        tier=req.tier,
        filename=filename,
        expected_sha256=DEFAULT_MODEL_SHA256.get(filename),
        size_gb=float(t_cfg.get("size_gb") or 1.0),
    )
    return dl.get_state(req.tier) or {"tier": req.tier, "status": "downloading"}


@router.post("/tier6-acknowledge")
def acknowledge_tier6_risk(
    req: Tier6AckRequest,
    rt: BrendaRuntime = Depends(get_runtime),
) -> Dict[str, Any]:
    record = {"acknowledged": bool(req.acknowledged), "ram_gb": req.ram_gb}
    rt.db.set_setting("tier6_ack", record)
    return {"ok": True, **record}
