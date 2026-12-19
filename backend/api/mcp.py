"""Tier 2 API: MCP Client/Server Bridge Router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from api.schemas import RegisterMCPServerRequest
from core.mcp_bridge import (
    handle_mcp_rpc,
    is_valid_local_host,
    is_valid_local_origin,
    list_brenda_mcp_tools,
    sanitize_mcp_server,
)
from runtime import BrendaRuntime, get_runtime

router = APIRouter(tags=["mcp"])


@router.get("/api/mcp/tools")
def get_local_mcp_tools() -> dict:
    return {"tools": list_brenda_mcp_tools()}


@router.get("/api/mcp/servers")
def list_mcp_servers(rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    servers = [sanitize_mcp_server(s) for s in rt.db.list_mcp_servers()]
    return {"servers": servers}


@router.post("/api/mcp/servers")
def register_mcp_server(req: RegisterMCPServerRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    saved = rt.db.upsert_mcp_server(req.model_dump())
    return {"server": sanitize_mcp_server(saved)}


@router.delete("/api/mcp/servers/{server_id}")
def delete_mcp_server(server_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    if not rt.db.delete_mcp_server(server_id):
        raise HTTPException(status_code=404, detail="MCP server not found")
    return {"deleted": True, "server_id": server_id}


@router.post("/mcp")
async def mcp_streamable_http(request: Request, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    origin = request.headers.get("origin", "")
    host = request.headers.get("host", "")
    if not is_valid_local_origin(origin) or (host and not is_valid_local_host(host)):
        raise HTTPException(status_code=403, detail="Blocked non-localhost Origin/Host (DNS rebinding guard)")
    body = await request.json()
    return handle_mcp_rpc(
        body,
        db=rt.db,
        rag_search_fn=rt.rag.hybrid_search,
        dag_executor=rt.dag,
    )
