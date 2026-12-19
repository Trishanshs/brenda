"""Tier 2 Core: DAG Agent Chat Orchestration (extracted from api/chat.py)."""
from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional

from core.chat_parser import ParsedMention
from runtime import BrendaRuntime
from security.tool_audit import log_tool_call

_URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)

def _fill_inputs_from_schema(
    schema: List[Dict[str, Any]],
    instruction: str,
    history: Optional[List[Dict[str, str]]],
) -> tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
    """Generic input binder driven solely by trigger input_schema."""
    hist = list(history or [])[-8:]
    instr = (instruction or "").strip()
    urls_in_instr = [u.rstrip(".,);]") for u in _URL_RE.findall(instr)]
    urls_in_hist: List[str] = []
    for msg in reversed(hist):
        for u in _URL_RE.findall(str(msg.get("content") or "")):
            cleaned = u.rstrip(".,);]")
            if cleaned not in urls_in_hist:
                urls_in_hist.append(cleaned)
    all_urls: List[str] = []
    for u in urls_in_instr + urls_in_hist:
        if u not in all_urls:
            all_urls.append(u)

    ctx_lines = [f"{m.get('role', 'user')}: {str(m.get('content') or '')[:300]}" for m in hist if m.get("content")]
    if instr:
        ctx_lines.append(f"instruction: {instr}")
    chat_context = "\n".join(ctx_lines).strip()
    last_user_msg = next(
        (str(m.get("content") or "").strip() for m in reversed(hist) if m.get("role") == "user" and m.get("content")),
        "",
    )

    payload: Dict[str, Any] = {
        "instruction": instr,
        "chat_context": chat_context or "No prior chat context.",
        "input": instr or last_user_msg or (all_urls[0] if all_urls else ""),
    }

    missing_required: Optional[Dict[str, Any]] = None
    for field in schema or []:
        fname = str(field.get("name") or "").strip()
        if not fname:
            continue
        ftype = str(field.get("type") or "text").lower()
        source = str(field.get("source") or "instruction").lower()
        default = field.get("default")
        val: Any = None

        if ftype == "url_list":
            if all_urls:
                val = all_urls
        elif ftype == "url" or source == "last_url":
            val = all_urls[0] if all_urls else None
        elif source == "instruction":
            val = instr or None
        elif source == "last_message":
            val = instr or last_user_msg or chat_context or None
        else:
            val = instr or default

        if val is None or val == "" or val == []:
            val = default
        if val is None or val == "" or val == []:
            if field.get("required") and missing_required is None:
                missing_required = field
            elif fname not in payload:
                payload[fname] = ""
        else:
            payload[fname] = val

    return payload, missing_required


def _format_dag_agent_reply(wf: Dict[str, Any], res: Dict[str, Any], extra_handles: List[str]) -> str:
    handle = f"@dag-{wf.get('slug', '')}" if wf.get("slug") else wf.get("name", "DAG")
    status = res.get("status", "unknown")
    trace = res.get("trace") or []
    total_ms = sum(int(t.get("duration_ms") or 0) for t in trace)
    lines = [f"**{wf.get('name', handle)}** (`{res.get('run_id', '')}`) — `{status}` in {total_ms}ms"]
    if extra_handles:
        lines.append(f"> Note: multiple mentions detected; executed the first (`{handle}`). Skipped: {', '.join(extra_handles)}.")

    # Surface created links generically from output contract
    for lk in res.get("links") or []:
        if lk.get("kind") == "draft":
            lines.append(f"**Draft saved:** `{lk['id']}` — **{lk.get('title', 'Draft')}**")
            if lk.get("note"):
                lines.append(f"> {lk['note']}")
        elif lk.get("kind") in ("ledger_row", "ledger_rows"):
            lines.append(f"**Ledger updated:** {lk.get('title', '')}")

    if status == "awaiting_approval":
        paused_id = res.get("paused_at_node", "")
        lines.append(f"Paused at approval gate (node `{paused_id}`). Approve to finish saving.")

    out_text = str(res.get("output_text") or "").strip()
    if not out_text:
        node_results = res.get("node_results") or {}
        for t in reversed(trace):
            if t.get("status") == "completed" and t.get("type") in ("llm_generate", "output"):
                txt = str((node_results.get(t["node_id"]) or {}).get("text") or "").strip()
                if txt:
                    out_text = txt
                    break
    if out_text:
        link_titles = {str(lk.get("title") or "").strip() for lk in (res.get("links") or [])}
        if out_text.strip() not in link_titles:
            lines.append("")
            lines.append(out_text[:2000])
    return "\n".join(lines)


_FOLLOWUP_REUSE_RE = re.compile(r"\b(again|redo|re-?run|shorter|longer|punchier|formal|casual|simpler|tone)\b", re.IGNORECASE)


def _find_reusable_source_nodes(rt: BrendaRuntime, workflow_id: str, graph: Dict[str, Any]) -> Optional[Dict[str, Dict[str, Any]]]:
    """Generic reuse: cache ANY completed read-only source node from the latest run of this workflow."""
    from core.dag_executor import READ_ONLY_SOURCE_TYPES

    source_ids = [
        str(n["id"]) for n in (graph.get("nodes") or [])
        if n.get("type") in READ_ONLY_SOURCE_TYPES
    ]
    if not source_ids:
        return None
    for cp in rt.db.list_dag_checkpoints(limit=20):
        if cp.get("workflow_id") != workflow_id:
            continue
        nr = (cp.get("state") or {}).get("node_results") or {}
        cached = {sid: nr[sid] for sid in source_ids if sid in nr and isinstance(nr[sid], dict)}
        if cached:
            return cached
    return None


_QUOTED_EMAIL_RE = re.compile(
    r"(^\s*>|\b(?:from|subject|sent|forwarded message)\s*:|\bpasted\s+email\b|<untrusted)",
    re.IGNORECASE | re.MULTILINE,
)


_LONG_MSG_THRESHOLD = 400


def _classify_chat_taint(
    instruction: str,
    history: Optional[List[Dict[str, Any]]],
    *,
    pasted: bool = False,
    has_attachments: bool = False,
) -> tuple[bool, str]:
    """Provenance-first taint classification; regex is strictly a fallback."""
    if pasted:
        return True, "user_pasted"
    if has_attachments:
        return True, "file_attachment"
    if len(instruction or "") > _LONG_MSG_THRESHOLD:
        return True, "long_message"
    for item in history or []:
        if item.get("pasted"):
            return True, "history_pasted"
        if item.get("has_attachments"):
            return True, "history_attachment"
        role = str(item.get("role") or "").lower()
        if role in ("tool", "rag", "web", "document", "mcp"):
            return True, f"tool_output:{role}"
        if item.get("tainted"):
            return True, "history_tainted"
        content = str(item.get("content") or "")
        if len(content) > _LONG_MSG_THRESHOLD:
            return True, "history_long_message"
        if _QUOTED_EMAIL_RE.search(content):
            return True, "quoted_history"
    if _QUOTED_EMAIL_RE.search(instruction or ""):
        return True, "quoted_input"
    return False, ""


def _execute_dag_build(prompt: str, rt: BrendaRuntime) -> Dict[str, Any]:
    from api.dag import _build_generate_system_prompt, _extract_json_object, _validate_and_layout_graph
    from core.dag_executor import DAG_NODE_CATALOG, DAGExecutor, get_workflow_safety_tier

    messages = [
        {"role": "system", "content": _build_generate_system_prompt()},
        {"role": "user", "content": f"Build a DAG workflow for this request:\n{prompt.strip()}"},
    ]
    try:
        res = rt.reasoner_llm.chat(messages, temperature=0.2, max_tokens=1000)
        raw = res.get("content") or ""
        parsed = _extract_json_object(raw)
        graph = _validate_and_layout_graph(parsed.get("graph", parsed))
    except Exception as e:
        return {"role": "assistant", "reply": f"Could not generate draft agent: {e}", "kind": "error"}

    # Auto-drop parse_json nodes that directly consume web_fetch text (HTML/article text is not JSON)
    nodes = graph.get("nodes") or []
    edges = graph.get("edges") or []
    wf_ids = {str(n.get("id") or "") for n in nodes if isinstance(n, dict) and n.get("type") == "web_fetch"}
    if wf_ids:
        drop_ids = set()
        for n in nodes:
            if isinstance(n, dict) and n.get("type") == "parse_json":
                raw_ref = str((n.get("params") or {}).get("raw") or "")
                if any(f"node.{wid}." in raw_ref for wid in wf_ids):
                    drop_ids.add(str(n.get("id") or ""))
        if drop_ids:
            for did in drop_ids:
                srcs = [e.get("source") for e in edges if str(e.get("target") or "") == did]
                tgts = [e.get("target") for e in edges if str(e.get("source") or "") == did]
                edges = [e for e in edges if str(e.get("source") or "") != did and str(e.get("target") or "") != did]
                for s in srcs:
                    for t in tgts:
                        if s and t and s != t:
                            edges.append({"source": s, "target": t})
            nodes = [n for n in nodes if str(n.get("id") or "") not in drop_ids]
            graph["nodes"] = nodes
            graph["edges"] = edges

    # Auto-insert a human_gate before any external-effect node if the model forgot one!
    safety_tier = get_workflow_safety_tier(graph)
    nodes = graph.get("nodes") or []
    edges = graph.get("edges") or []
    ext_types = {"http_request", "email_send", "webhook_post", "shell_exec", "mcp_call"}
    has_ext = any(n.get("type") in ext_types for n in nodes) or any(
        k in prompt.lower() for k in ("email", "webhook", "slack", "post to", "send ", "delete ")
    )
    has_gate = any(n.get("type") == "human_gate" for n in nodes)
    if has_ext and not has_gate:
        gate_id = str(max([int(n["id"]) for n in nodes if str(n["id"]).isdigit()] or [0]) + 1)
        gate_node = {"id": gate_id, "type": "human_gate", "x": 360, "y": 120, "params": {"prompt": "Approve external action?"}}
        target_ext = next((n for n in nodes if n.get("type") in ext_types), None)
        nodes.append(gate_node)
        if target_ext:
            # Rewire incoming edge of target_ext through gate_id
            for e in edges:
                if e.get("target") == target_ext["id"]:
                    e["target"] = gate_id
            edges.append({"source": gate_id, "target": target_ext["id"]})
        elif nodes:
            edges.append({"source": nodes[0]["id"], "target": gate_id})
        graph["nodes"] = nodes
        graph["edges"] = edges

    allowed = {n["type"] for n in DAG_NODE_CATALOG}
    validation = DAGExecutor.validate_graph(graph, allowed_types=allowed)
    name = str(parsed.get("name") or "Draft Agent").strip()[:100]
    desc = str(parsed.get("description") or prompt.strip()).strip()[:240]
    return {
        "role": "assistant",
        "kind": "dag_draft",
        "reply": (
            f"**Draft Agent ready for review:** **{name}** (`{safety_tier}` · {len(nodes)} nodes)\n"
            f"{desc}\n\n"
            f"Validation: `{'valid' if validation['valid'] else 'invalid'}`"
            + (f" · Warnings: {'; '.join(validation['warnings'])}" if validation.get("warnings") else "")
            + "\nReview it in Agent Maker and save when ready (not auto-saved)."
        ),
        "draft_agent": {
            "name": name,
            "description": desc,
            "graph": graph,
            "validation": validation,
            "safety_tier": get_workflow_safety_tier(graph),
            "saved": False,
        },
    }


def _execute_dag_agent(
    mention: ParsedMention,
    session_id: str,
    rt: BrendaRuntime,
    *,
    history: Optional[List[Dict[str, str]]] = None,
    origin: str = "user_direct",
    pasted: bool = False,
    has_attachments: bool = False,
    on_event: Optional[Any] = None,
) -> Dict[str, Any]:
    from api.dag import assign_unique_handles, find_workflow_by_handle, is_hidden_workflow
    from core.dag_executor import extract_input_schema

    handle = mention.args["handle"]
    instruction = mention.args.get("instruction", "")
    extra_handles = mention.args.get("extra_handles") or []

    wf = find_workflow_by_handle(rt.db, handle)
    if not wf:
        visible = [w for w in rt.db.list_workflows(include_archived=False) if not is_hidden_workflow(w)]
        available = [w["handle"] for w in assign_unique_handles(visible)]
        sugg = ", ".join(f"`{h}`" for h in available[:8]) if available else "none saved yet"
        return {
            "role": "assistant",
            "reply": f"Unknown DAG agent `@dag-{handle}`. Available agents: {sugg}.",
            "kind": "hint",
        }
    wf_with_slug = dict(wf)
    wf_slug = wf_with_slug.get("slug") or handle

    # Approve a taint-blocked write run — strictly direct user + matching workflow_id!
    taint_ok_m = re.match(r"^approve-tainted\s+(run_[a-z0-9]+)$", instruction.strip(), re.IGNORECASE)
    if taint_ok_m:
        if origin != "user_direct":
            return {"role": "assistant", "reply": "Blocked approval: taint override requires a direct user action.", "kind": "error"}
        run_id = taint_ok_m.group(1)
        cp = rt.db.get_dag_checkpoint(run_id)
        if not cp:
            return {"role": "assistant", "reply": f"Run `{run_id}` not found.", "kind": "error"}
        if cp.get("workflow_id") != wf["id"]:
            return {"role": "assistant", "reply": f"Run `{run_id}` does not belong to `@dag-{wf_slug}`.", "kind": "error"}
        # Double-click / repeat approve safety: if already completed, return cached result without re-executing!
        if cp.get("status") == "completed":
            cached_res = dict(cp.get("state") or {})
            cached_res["handle"] = f"@dag-{wf_slug}"
            cached_res["idempotent_skip"] = True
            return {"role": "assistant", "reply": _format_dag_agent_reply(wf_with_slug, cached_res, []), "kind": "dag_result", "dag_result": cached_res}
        failed_node = (cp.get("state") or {}).get("failed_at_node")
        if not failed_node:
            return {"role": "assistant", "reply": f"Run `{run_id}` has no blocked node to approve.", "kind": "hint"}
        try:
            res = rt.dag.execute(
                wf["graph"],
                workflow_id=wf["id"],
                workflow_version=int(wf.get("version") or 1),
                run_id=run_id,
                resume_from_node=failed_node,
                on_event=on_event,
            )
            res["handle"] = f"@dag-{wf_slug}"
            return {"role": "assistant", "reply": _format_dag_agent_reply(wf_with_slug, res, []), "kind": "dag_result", "dag_result": res}
        except Exception as e:
            return {"role": "assistant", "reply": f"Failed to approve `{run_id}`: {e}", "kind": "error"}

    # Approve a taint-blocked write run — strictly direct user + matching workflow_id!
    taint_ok_m = re.match(r"^approve-tainted\s+(run_[a-z0-9]+)$", instruction.strip(), re.IGNORECASE)
    if taint_ok_m:
        if origin != "user_direct":
            return {"role": "assistant", "reply": "Blocked approval: taint override requires a direct user action.", "kind": "error"}
        run_id = taint_ok_m.group(1)
        cp = rt.db.get_dag_checkpoint(run_id)
        if not cp:
            return {"role": "assistant", "reply": f"Run `{run_id}` not found.", "kind": "error"}
        if cp.get("workflow_id") != wf["id"]:
            return {"role": "assistant", "reply": f"Run `{run_id}` does not belong to `@dag-{wf_slug}`.", "kind": "error"}
        # Double-click / repeat approve safety: if already completed, return cached result without re-executing!
        if cp.get("status") == "completed":
            cached_res = dict(cp.get("state") or {})
            cached_res["handle"] = f"@dag-{wf_slug}"
            cached_res["idempotent_skip"] = True
            return {"role": "assistant", "reply": _format_dag_agent_reply(wf_with_slug, cached_res, []), "kind": "dag_result", "dag_result": cached_res}
        failed_node = (cp.get("state") or {}).get("failed_at_node")
        if not failed_node:
            return {"role": "assistant", "reply": f"Run `{run_id}` has no blocked node to approve.", "kind": "hint"}
        try:
            res = rt.dag.execute(
                wf["graph"],
                workflow_id=wf["id"],
                workflow_version=int(wf.get("version") or 1),
                run_id=run_id,
                resume_from_node=failed_node,
                on_event=on_event,
            )
            res["handle"] = f"@dag-{wf_slug}"
            return {"role": "assistant", "reply": _format_dag_agent_reply(wf_with_slug, res, []), "kind": "dag_result", "dag_result": res}
        except Exception as e:
            return {"role": "assistant", "reply": f"Failed to approve `{run_id}`: {e}", "kind": "error"}

    # Resume path: "@dag-<handle> confirm <run_id>" — strictly direct user + matching workflow_id!
    confirm_m = re.match(r"^confirm\s+(run_[a-z0-9]+)$", instruction.strip(), re.IGNORECASE)
    if confirm_m:
        if origin != "user_direct":
            return {
                "role": "assistant",
                "reply": "Blocked approval: gate confirmation requires a direct user action.",
                "kind": "error",
            }
        run_id = confirm_m.group(1)
        cp = rt.db.get_dag_checkpoint(run_id)
        if not cp:
            return {"role": "assistant", "reply": f"Run `{run_id}` not found.", "kind": "error"}
        if cp.get("workflow_id") != wf["id"]:
            return {
                "role": "assistant",
                "reply": f"Run `{run_id}` does not belong to `@dag-{wf_slug}`.",
                "kind": "error",
            }
        paused_node = (cp.get("state") or {}).get("paused_at_node")
        if not paused_node:
            return {"role": "assistant", "reply": f"Run `{run_id}` is not awaiting approval (status: `{cp.get('status')}`).", "kind": "hint"}
        try:
            res = rt.dag.execute(
                wf["graph"],
                workflow_id=wf["id"],
                workflow_version=int(wf.get("version") or 1),
                run_id=run_id,
                resume_from_node=paused_node,
                on_event=on_event,
            )
            res["handle"] = f"@dag-{wf_slug}"
            return {
                "role": "assistant",
                "reply": _format_dag_agent_reply(wf_with_slug, res, []),
                "kind": "dag_result",
                "dag_result": res,
            }
        except Exception as e:
            return {"role": "assistant", "reply": f"Failed to resume `{run_id}`: {e}", "kind": "error"}

    schema = extract_input_schema(wf.get("graph") or {})
    payload, missing = _fill_inputs_from_schema(schema, instruction, history)
    seed_results = None
    has_url_in_instr = bool(_URL_RE.search(instruction or ""))
    if not has_url_in_instr and _FOLLOWUP_REUSE_RE.search(instruction or ""):
        reused = _find_reusable_source_nodes(rt, wf["id"], wf.get("graph") or {})
        if reused:
            seed_results = reused
            if missing and missing.get("name") in ("url", "urls"):
                for cached_val in reused.values():
                    if cached_val.get("url"):
                        payload["url"] = cached_val["url"]
                        missing = None
                        break

    if missing is not None:
        q = str(missing.get("description") or f"Please provide `{missing['name']}`.").strip()
        return {
            "role": "assistant",
            "reply": f"`@dag-{wf_slug}` needs `{missing['name']}`: {q}",
            "kind": "hint",
        }

    initial_tainted, initial_taint_reason = _classify_chat_taint(
        instruction, history, pasted=pasted, has_attachments=has_attachments
    )
    t0 = time.monotonic()
    try:
        res = rt.dag.execute(
            wf["graph"],
            workflow_id=wf["id"],
            workflow_version=int(wf.get("version") or 1),
            payload=payload,
            seed_results=seed_results,
            initial_tainted=initial_tainted,
            initial_taint_reason=initial_taint_reason,
            on_event=on_event,
        )
        res["handle"] = f"@dag-{wf_slug}"
    except PermissionError as e:
        err_str = str(e)
        # Find the blocked checkpoint so UI can render a one-click Approve button (user_direct only)
        blocked_cp = next(
            (cp for cp in rt.db.list_dag_checkpoints(limit=10) if cp.get("workflow_id") == wf["id"] and cp.get("status") == "failed"),
            None,
        )
        blocked_run_id = blocked_cp["run_id"] if blocked_cp else ""
        return {
            "role": "assistant",
            "reply": f"`@dag-{wf_slug}` paused for safety: {err_str}",
            "kind": "taint_blocked",
            "taint_block": {
                "run_id": blocked_run_id,
                "handle": f"@dag-{wf_slug}",
                "reason": initial_taint_reason or "untrusted_content",
                "error": err_str,
            },
        }
    except Exception as e:
        log_tool_call(
            rt.audit_repo,
            session_id=session_id,
            actor="chat",
            route_type="tool",
            tool_name="dag_agent",
            access="write",
            args={"handle": handle, "workflow_id": wf["id"]},
            status="error",
            duration_ms=(time.monotonic() - t0) * 1000,
            result_summary=str(e)[:200],
        )
        return {"role": "assistant", "reply": f"`@dag-{wf_slug}` failed: {e}", "kind": "error"}

    log_tool_call(
        rt.audit_repo,
        session_id=session_id,
        actor="chat",
        route_type="tool",
        tool_name="dag_agent",
        access="write",
        args={"handle": handle, "workflow_id": wf["id"]},
        status="success",
        duration_ms=(time.monotonic() - t0) * 1000,
        result_summary=f"{res.get('status')} ({res.get('run_id')})",
    )
    return {
        "role": "assistant",
        "reply": _format_dag_agent_reply(wf_with_slug, res, extra_handles),
        "kind": "dag_result",
        "dag_result": res,
    }


