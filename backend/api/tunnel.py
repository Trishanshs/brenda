"""Tier 2 API: Public Tunnel (bore.pub) Router."""
from __future__ import annotations

import os

from fastapi import APIRouter, HTTPException

from api.schemas import StrictModel
from core.tunnel_manager import TunnelManager

router = APIRouter(prefix="/api/tunnel", tags=["tunnel"])
_tunnel_manager = TunnelManager()


class StartTunnelRequest(StrictModel):
    port: int = 18765
    confirmed: bool = False


@router.post("/start")
def start_tunnel(req: StartTunnelRequest) -> dict:
    raise HTTPException(status_code=403, detail="Public tunnel start is disabled")


@router.post("/stop")
def stop_tunnel() -> dict:
    return _tunnel_manager.stop_tunnel()


@router.get("/status")
def tunnel_status() -> dict:
    return {"status": "success", **_tunnel_manager.get_status()}
