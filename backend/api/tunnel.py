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
    if not req.confirmed:
        raise HTTPException(status_code=400, detail="User confirmation required to start public tunnel")
    target_port = int(os.environ.get("BRENDA_PORT", req.port or 18765))
    return _tunnel_manager.start_tunnel(target_port)


@router.post("/stop")
def stop_tunnel() -> dict:
    return _tunnel_manager.stop_tunnel()


@router.get("/status")
def tunnel_status() -> dict:
    return {"status": "success", **_tunnel_manager.get_status()}
