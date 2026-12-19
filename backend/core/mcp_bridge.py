"""
Tier 2 Core: MCP Client/Server Bridge (Streamable HTTP + Localhost DNS-Rebinding Guard).
"""
from __future__ import annotations

from typing import Any, Dict, List
from urllib.parse import urlparse

_LOCALHOST_HOSTS = {"localhost", "127.0.0.1", "::1"}


def is_valid_local_origin(origin: str) -> bool:
    if not origin:
        return True
    try:
        parsed = urlparse(origin)
        return (parsed.hostname or "").lower() in _LOCALHOST_HOSTS
    except Exception:
        return False


def is_valid_local_host(host: str) -> bool:
    if not host:
        return False
    h = host.strip().lower()
    hostname = h.split("]")[0].lstrip("[") if h.startswith("[") else h.split(":")[0]
    return hostname in _LOCALHOST_HOSTS


def list_brenda_mcp_tools() -> List[Dict[str, Any]]:
    return [
        {
            "name": "rag_search",
            "description": "Hybrid vector + FTS5 search over Brenda Brain documents.",
            "inputSchema": {
                "type": "object",
                "properties": {"query": {"type": "string"}, "limit": {"type": "integer"}},
                "required": ["query"],
            },
            "annotations": {"readOnlyHint": True, "destructiveHint": False},
        },
        {
            "name": "draft_list",
            "description": "List sovereign Draft documents.",
            "inputSchema": {"type": "object", "properties": {}},
            "annotations": {"readOnlyHint": True, "destructiveHint": False},
        },
        {
            "name": "ledger_list_tables",
            "description": "List Ledger tables and read-only SQL views.",
            "inputSchema": {"type": "object", "properties": {}},
            "annotations": {"readOnlyHint": True, "destructiveHint": False},
        },
        {
            "name": "run_workflow",
            "description": "Execute a saved Brenda DAG workflow by workflow_id.",
            "inputSchema": {
                "type": "object",
                "properties": {"workflow_id": {"type": "string"}, "payload": {"type": "object"}},
                "required": ["workflow_id"],
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False},
        },
    ]


def sanitize_mcp_server(srv: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": srv.get("id", ""),
        "name": srv.get("name", ""),
        "transport": srv.get("transport", "streamable_http"),
        "url": srv.get("url", ""),
        "command": srv.get("command", ""),
        "args": list(srv.get("args") or []),
        "trusted": bool(srv.get("trusted", False)),
        "status": srv.get("status", "active"),
        "discovered_tools": list(srv.get("discovered_tools") or []),
        "last_checked": srv.get("last_checked", ""),
        "last_error": srv.get("last_error", ""),
    }


def handle_mcp_rpc(body: Dict[str, Any], *, db: Any, rag_search_fn: Any, dag_executor: Any) -> Dict[str, Any]:
    rid = body.get("id", 1)
    method = body.get("method", "")
    params = body.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {"protocolVersion": "2024-11-05", "serverInfo": {"name": "brenda-mcp", "version": "1.0.0"}},
        }

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": list_brenda_mcp_tools()}}

    if method == "tools/call":
        tname = params.get("name", "")
        targs = params.get("arguments") or {}

        if tname == "rag_search":
            hits = rag_search_fn(str(targs.get("query", "")), int(targs.get("limit", 5)))
            return {"jsonrpc": "2.0", "id": rid, "result": {"hits": hits}}

        if tname == "draft_list":
            return {"jsonrpc": "2.0", "id": rid, "result": {"drafts": db.list_drafts()}}

        if tname == "ledger_list_tables":
            return {"jsonrpc": "2.0", "id": rid, "result": {"tables": db.list_ledger_tables()}}

        if tname == "run_workflow":
            wf_id = str(targs.get("workflow_id", ""))
            wf = db.get_workflow(wf_id)
            if not wf:
                return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32001, "message": f"Workflow '{wf_id}' not found"}}
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "error": {
                    "code": -32003,
                    "message": f"Confirmation required: MCP tools/call cannot execute DAG workflow '{wf['id']}' without human confirmation.",
                },
            }

        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unknown tool: {tname}"}}

    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
