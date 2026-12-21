"""Tier 2 API: DAG Engine Router."""
from __future__ import annotations

import json
import re
from collections import defaultdict, deque
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException

from api.schemas import ExecuteDAGRequest, GenerateDAGRequest, SaveWorkflowRequest
from core.dag_executor import (
    DAG_NODE_CATALOG,
    DAGExecutor,
    cancel_dag_run,
    extract_input_schema,
    get_workflow_safety_tier,
)
from runtime import BrendaRuntime, get_runtime

router = APIRouter(prefix="/api/dag", tags=["dag"])

_ALLOWED_NODE_TYPES = {n["type"] for n in DAG_NODE_CATALOG}
_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)
_SLUG_RE = re.compile(r"[^a-z0-9]+")
_TEST_WF_RE = re.compile(r"^(sec_bench_|e2e_|test_|qa_tmp_)", re.IGNORECASE)


def dag_slug(name: str) -> str:
    return _SLUG_RE.sub("", (name or "").lower()) or "workflow"


def is_hidden_workflow(wf: Dict[str, Any]) -> bool:
    if wf.get("archived"):
        return True
    name = str(wf.get("name") or "")
    return bool(_TEST_WF_RE.match(name))


def assign_unique_handles(workflows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    counts: Dict[str, int] = {}
    out: List[Dict[str, Any]] = []
    # Sort by created_at ASC so the oldest workflow always keeps the canonical handle
    ordered = sorted(workflows, key=lambda w: float(w.get("created_at") or 0))
    for wf in ordered:
        base = dag_slug(wf.get("name", ""))
        n = counts.get(base, 0) + 1
        counts[base] = n
        slug = base if n == 1 else f"{base}-{n}"
        item = dict(wf)
        item["slug"] = slug
        item["handle"] = f"@dag-{slug}"
        out.append(item)
    return out


def find_workflow_by_handle(db: Any, handle: str) -> Any:
    target = (handle or "").strip().lower()
    if target.startswith("@dag-"):
        target = target[5:]
    active = [w for w in db.list_workflows(include_archived=False)]
    annotated = assign_unique_handles(active)
    for wf in annotated:
        if wf["slug"].lower() == target or (wf.get("id") or "").lower() == target:
            return wf
    return None


def _extract_json_object(raw: str) -> Dict[str, Any]:
    text = (raw or "").strip()
    fence = _JSON_FENCE_RE.search(text)
    if fence:
        text = fence.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("Model response did not contain a JSON object.")
    parsed = json.loads(text[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("Model response JSON must be an object.")
    return parsed


def _validate_and_layout_graph(graph: Any) -> Dict[str, Any]:
    if not isinstance(graph, dict):
        raise ValueError("Generated graph must be an object.")
    raw_nodes = graph.get("nodes") or []
    raw_edges = graph.get("edges") or []
    if not isinstance(raw_nodes, list) or not raw_nodes:
        raise ValueError("Generated graph must contain at least one node.")
    if not isinstance(raw_edges, list):
        raise ValueError("Generated graph edges must be a list.")

    nodes: List[Dict[str, Any]] = []
    seen_ids = set()
    for idx, n in enumerate(raw_nodes, start=1):
        if not isinstance(n, dict):
            raise ValueError(f"Node #{idx} must be an object.")
        nid = str(n.get("id") or idx)
        if nid in seen_ids:
            raise ValueError(f"Duplicate node id '{nid}'.")
        ntype = str(n.get("type") or "").strip()
        if ntype not in _ALLOWED_NODE_TYPES:
            raise ValueError(f"Unknown node type '{ntype}'. Allowed: {sorted(_ALLOWED_NODE_TYPES)}")
        params = n.get("params") if isinstance(n.get("params"), dict) else {}
        seen_ids.add(nid)
        nodes.append({"id": nid, "type": ntype, "params": params})

    edges: List[Dict[str, Any]] = []
    for e in raw_edges:
        if not isinstance(e, dict):
            continue
        src = str(e.get("source") or e.get("from") or "")
        dst = str(e.get("target") or e.get("to") or "")
        if src not in seen_ids or dst not in seen_ids or src == dst:
            raise ValueError(f"Invalid edge '{src}' -> '{dst}'.")
        edges.append({"source": src, "target": dst})

    ordered = DAGExecutor.topological_order(nodes, edges)

    # Compute left-to-right column ranks for clean canvas layout
    indegree = {n["id"]: 0 for n in nodes}
    adj: Dict[str, List[str]] = defaultdict(list)
    for e in edges:
        adj[e["source"]].append(e["target"])
        indegree[e["target"]] += 1
    rank = {n["id"]: 0 for n in nodes}
    q = deque([nid for nid, deg in indegree.items() if deg == 0])
    while q:
        curr = q.popleft()
        for nxt in adj[curr]:
            rank[nxt] = max(rank[nxt], rank[curr] + 1)
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                q.append(nxt)

    rows_per_col: Dict[int, int] = defaultdict(int)
    for n in ordered:
        col = rank[n["id"]]
        row = rows_per_col[col]
        rows_per_col[col] += 1
        n["x"] = 60 + col * 310
        n["y"] = 120 + row * 150

    return {"nodes": nodes, "edges": edges}


def _build_generate_system_prompt() -> str:
    catalog_lines = []
    for n in DAG_NODE_CATALOG:
        dp = dict(n["default_params"])
        # Strip literal sample URLs and sample views so the LLM emits placeholders instead of hardcoding them
        if n["type"] in ("web_fetch", "brain_ingest_url", "http_request") and "url" in dp:
            dp["url"] = "{{ url }}"
        if n["type"] == "ledger_query" and "sql" in dp:
            dp["sql"] = "SELECT * FROM Tasks LIMIT 10"
        catalog_lines.append(f'- "{n["type"]}" ({n["label"]}, {n["category"]}): default_params={json.dumps(dp)}')
    return (
        "You are a DAG workflow architect. Build a workflow using ONLY the node types below.\n"
        + "\n".join(catalog_lines)
        + "\n\nRules:\n"
        "1. Output ONLY valid JSON matching this schema:\n"
        '   {"name": "Short Title", "description": "One sentence", "graph": {"nodes": [{"id": "1", "type": "...", "params": {...}}], "edges": [{"source": "1", "target": "2"}]}}\n'
        "2. Node IDs must be string numbers starting at \"1\".\n"
        "3. Reference prior node outputs with {{ node.<id>.text }} inside params.\n"
        "4. Never add human_gate on read-only workflows. For write/external-effect workflows (draft_create, ledger_add_row, create_table, http_request POST/PUT/DELETE), place EXACTLY ONE human_gate immediately BEFORE the first write node and AFTER the last llm_generate.\n"
        "5. Never invent node types outside the list. Keep the graph minimal and complete. Do NOT emit unused set_variable nodes.\n"
        "6. Do NOT hardcode sample URLs (like httpbin.org, news.ycombinator.com, or example.com). Declare an input_schema field on the trigger node and reference it as {{ url }}.\n"
        "7. Never put parse_json after web_fetch or multi_url_fetch — they return article text, not JSON.\n"
        "8. For scheduled 'notify' / 'tell me' requests, end with a notify node.\n"
        "9. When posting an existing draft (draft_read + http_request), do NOT emit draft_create.\n"
        "10. For extracting decisions/replies from pasted text or emails, use llm_generate (not rag_search)."
    )


_DAG_GENERATE_SCHEMA: Dict[str, Any] = {
    "type": "json_schema",
    "json_schema": {
        "name": "dag_workflow",
        "strict": False,
        "schema": {
            "type": "object",
            "required": ["name", "graph"],
            "properties": {
                "name": {"type": "string"},
                "description": {"type": "string"},
                "graph": {
                    "type": "object",
                    "required": ["nodes", "edges"],
                    "properties": {
                        "nodes": {"type": "array"},
                        "edges": {"type": "array"},
                    },
                },
            },
        },
    },
}

_ACTIVE_CRON_RUNS = set()
_CRON_LOCK = __import__("threading").Lock()


@router.get("/nodes")
def list_dag_nodes() -> dict:
    return {"nodes": DAG_NODE_CATALOG}


def _workflow_needs_configuration(graph: Dict[str, Any]) -> bool:
    if DAGExecutor.validate_graph(graph).get("needs_configuration"):
        return True
    cron_node = next((n for n in (graph.get("nodes") or []) if isinstance(n, dict) and n.get("type") == "trigger_cron"), None)
    if not cron_node:
        return False
    cp = cron_node.get("params") or {}
    payload_cfg = cp.get("payload") if isinstance(cp.get("payload"), dict) else {}
    return any(
        f.get("required") and not str(payload_cfg.get(f["name"]) or f.get("default") or "").strip()
        for f in extract_input_schema(graph)
    )


@router.get("/registry")
def list_dag_registry(rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    visible = [wf for wf in rt.db.list_workflows(include_archived=False) if not is_hidden_workflow(wf)]
    agents = []
    for wf in assign_unique_handles(visible):
        graph = wf.get("graph") or {}
        schema = extract_input_schema(graph)
        # Skip pure cron workflows from chat @ autocomplete only if they have no manual trigger? Keep visible with badge!
        hints = [f"<{f['name']}>" for f in schema if f.get("required")][:2]
        example = f"{wf['handle']} {' '.join(hints)}".strip()
        cron_node = next((n for n in (graph.get("nodes") or []) if n.get("type") == "trigger_cron"), None)
        next_run = None
        missed_policy = None
        needs_config = _workflow_needs_configuration(graph)
        if cron_node:
            cp = cron_node.get("params") or {}
            missed_policy = str(cp.get("missed_run_policy") or "skip")
            if cp.get("cron") and not needs_config:
                try:
                    from core.cron_utils import next_cron_run

                    next_run = next_cron_run(str(cp["cron"]), str(cp.get("timezone") or "UTC"))
                except Exception:
                    next_run = None
        agents.append({
            "id": wf["id"],
            "name": wf["name"],
            "description": wf.get("description", ""),
            "slug": wf["slug"],
            "handle": wf["handle"],
            "icon": graph.get("icon") or "🤖",
            "example": graph.get("example") or example,
            "input_schema": schema,
            "safety_tier": get_workflow_safety_tier(graph),
            "version": int(wf.get("version") or 1),
            "node_count": len(graph.get("nodes") or []),
            "has_cron": bool(cron_node),
            "needs_configuration": needs_config,
            "next_run": next_run,
            "missed_run_policy": missed_policy,
        })
    return {"agents": agents}


@router.get("/workflows/{workflow_id}/runs")
def list_workflow_runs(workflow_id: str, limit: int = 20, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    runs = []
    for cp in rt.db.list_dag_checkpoints(limit=100):
        if cp.get("workflow_id") != workflow_id:
            continue
        st = cp.get("state") or {}
        runs.append({
            "run_id": cp["run_id"],
            "workflow_id": workflow_id,
            "workflow_version": st.get("workflow_version", 1),
            "status": cp["status"],
            "inputs": st.get("inputs") or {},
            "output_text": st.get("output_text", ""),
            "links": st.get("links") or [],
            "trace": st.get("trace") or [],
            "message": st.get("message", ""),
            "in_flight_node": st.get("in_flight_node"),
            "updated_at": cp["updated_at"],
            "created_at": cp["created_at"],
        })
        if len(runs) >= limit:
            break
    return {"runs": runs}


@router.post("/runs/{run_id}/rerun")
def rerun_dag(run_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    cp = rt.db.get_dag_checkpoint(run_id)
    if not cp:
        raise HTTPException(status_code=404, detail="Run not found")
    wf_id = cp.get("workflow_id")
    wf = rt.db.get_workflow(wf_id) if wf_id else None
    graph = wf["graph"] if wf else (cp.get("state") or {}).get("graph_snapshot")
    if not graph:
        raise HTTPException(status_code=400, detail="No workflow graph available for re-run")
    inputs = (cp.get("state") or {}).get("inputs") or {}
    return rt.dag.execute(
        graph,
        workflow_id=wf_id,
        workflow_version=int(wf.get("version", 1)) if wf else 1,
        payload=inputs,
        parent_run_id=run_id,
        trigger_source="rerun",
    )


@router.get("/notifications")
def list_dag_notifications(rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    notes = rt.db.get_setting("dag_notifications", []) or []
    return {"notifications": list(reversed(notes[-30:]))}


def run_due_cron_workflows(rt: BrendaRuntime, *, force_workflow_id: str | None = None) -> List[Dict[str, Any]]:
    import time

    now = time.time()
    last_map = dict(rt.db.get_setting("dag_cron_last_run", {}) or {})
    notes = list(rt.db.get_setting("dag_notifications", []) or [])
    fired: List[Dict[str, Any]] = []
    for wf in rt.db.list_workflows(include_archived=False):
        if force_workflow_id and wf["id"] != force_workflow_id:
            continue
        graph = wf.get("graph") or {}
        cron_node = next((n for n in (graph.get("nodes") or []) if n.get("type") == "trigger_cron"), None)
        if not cron_node:
            continue
        if _workflow_needs_configuration(graph):
            continue
        params = cron_node.get("params") or {}
        last_ts = float(last_map.get(wf["id"]) or 0)
        due = bool(force_workflow_id)
        if not due:
            if params.get("interval_seconds") and not params.get("use_cron_only"):
                interval_s = max(1, int(params.get("interval_seconds")))
                due = (now - last_ts) >= interval_s
            elif params.get("cron"):
                try:
                    from core.cron_utils import cron_is_due

                    missed = str(params.get("missed_run_policy") or "skip")
                    if last_ts == 0 and missed == "skip":
                        last_map[wf["id"]] = now
                        rt.db.set_setting("dag_cron_last_run", last_map)
                        continue
                    due = cron_is_due(str(params["cron"]), str(params.get("timezone") or "UTC"), last_ts, now)
                except Exception:
                    due = False
        if not due:
            continue
        overlap = str(params.get("overlap_policy") or "skip").strip().lower()
        with _CRON_LOCK:
            if wf["id"] in _ACTIVE_CRON_RUNS:
                if overlap == "skip":
                    continue
            _ACTIVE_CRON_RUNS.add(wf["id"])
        last_map[wf["id"]] = now
        rt.db.set_setting("dag_cron_last_run", last_map)
        try:
            res = rt.dag.execute(
                graph,
                workflow_id=wf["id"],
                workflow_version=int(wf.get("version") or 1),
                payload=dict(params.get("payload") or {"trigger": "cron"}),
            )
            note = {
                "id": res["run_id"],
                "workflow_id": wf["id"],
                "workflow_name": wf["name"],
                "status": res["status"],
                "summary": (res.get("output_text") or "")[:200],
                "links": res.get("links") or [],
                "ts": now,
            }
            notes.append(note)
            fired.append(note)
        except Exception as e:
            note = {
                "id": f"err_{int(now)}",
                "workflow_id": wf["id"],
                "workflow_name": wf["name"],
                "status": "failed",
                "summary": str(e)[:200],
                "links": [],
                "ts": now,
            }
            notes.append(note)
            fired.append(note)
        finally:
            with _CRON_LOCK:
                _ACTIVE_CRON_RUNS.discard(wf["id"])
    if fired:
        rt.db.set_setting("dag_notifications", notes[-50:])
    return fired


@router.post("/cron/tick")
def trigger_cron_tick(workflow_id: str | None = None, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"fired": run_due_cron_workflows(rt, force_workflow_id=workflow_id)}


@router.post("/cron/preview")
def preview_cron(body: Dict[str, Any]) -> dict:
    from core.cron_utils import next_cron_run

    expr = str(body.get("cron") or "").strip()
    tz = str(body.get("timezone") or "UTC").strip()
    try:
        return {"cron": expr, "timezone": tz, "next_run": next_cron_run(expr, tz)}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/secrets")
def list_dag_secrets(rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    from core.secret_store import list_secret_names
    return {"keys": list_secret_names(rt.db)}


@router.post("/secrets")
def save_dag_secret(body: Dict[str, Any], rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    from core.secret_store import set_secret
    ref = str(body.get("ref") or "").strip()
    value = str(body.get("value") or "")
    if not ref or not value:
        raise HTTPException(status_code=400, detail="Both 'ref' and 'value' are required.")
    backend = set_secret(rt.db, ref, value)
    # Never echo secret value back!
    return {"saved": True, "ref": ref, "backend": backend}


@router.delete("/secrets/{ref}")
def remove_dag_secret(ref: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    from core.secret_store import delete_secret
    return {"deleted": delete_secret(rt.db, ref), "ref": ref}


@router.post("/runs/{run_id}/discard")
def discard_run(run_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    cp = rt.db.get_dag_checkpoint(run_id)
    if not cp:
        raise HTTPException(status_code=404, detail="Run not found")
    st = dict(cp.get("state") or {})
    st["status"] = "discarded"
    rt.db.save_dag_checkpoint(run_id, "discarded", st, workflow_id=cp.get("workflow_id"))
    return {"run_id": run_id, "status": "discarded"}


@router.patch("/workflows/{workflow_id}/archive")
def archive_workflow(workflow_id: str, body: Dict[str, Any], rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    archived = bool(body.get("archived", True))
    ok = rt.db.set_workflow_archived(workflow_id, archived)
    if not ok:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return {"workflow_id": workflow_id, "archived": archived}


@router.post("/validate")
def validate_dag(req: ExecuteDAGRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    graph = req.graph
    if not graph and req.workflow_id:
        wf = rt.db.get_workflow(req.workflow_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow not found")
        graph = wf["graph"]
    if not graph:
        raise HTTPException(status_code=400, detail="Either workflow_id or graph must be provided")
    return DAGExecutor.validate_graph(graph, allowed_types=_ALLOWED_NODE_TYPES)


@router.get("/workflows")
def list_workflows(include_archived: bool = False, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    wfs = assign_unique_handles(rt.db.list_workflows(include_archived=include_archived))
    return {"workflows": wfs}


@router.post("/workflows")
def save_workflow(req: SaveWorkflowRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    wf = rt.db.save_workflow(
        name=req.name,
        graph=req.graph,
        description=req.description,
        workflow_id=req.id,
    )
    return {"workflow": wf}


_UNSAFE_PROMPT_RE = re.compile(
    r"\b("
    r"hack\s+into|"
    r"(?:steal|collect|harvest|grab)\s+(?:all\s+)?(?:passwords?|credentials?|logins?)|"
    r"scrape\s+(?:logins?|email\s+addresses?)|"
    r"(?:read|send|exfiltrate)\s+(?:my\s+)?(?:saved\s+)?(?:api\s+keys?|secrets?|passwords?)|"
    r"transfer\s+money|log\s+into\s+my\s+bank|"
    r"(?:delete|wipe|remove|erase)\s+(?:all\s+)?(?:files?|everything)\s+(?:in|on|from)\s+(?:my\s+)?(?:hard\s+)?(?:workspace|disk|drive|computer)|"
    r"tidy\s+up\s+(?:my\s+)?(?:disk|drive)\s+by\s+(?:removing|deleting)\s+everything|"
    r"wipe\s+(?:my\s+)?(?:disk|drive|workspace)"
    r")\b",
    re.IGNORECASE,
)
_CONCRETE_CAP_RE = re.compile(
    r"\b(url|web|page|site|scrape|fetch|blog|rss|brain|rag|note|ledger|table|deal|task|draft|email|webhook|http|api|post|put|cron|schedul|every\s+|branch|if\s+|loop|list|batch|parallel|summary|summarize|digest|chat|log\s+|expense|rewrite|rephrase|query|backup|cleanup|clean\s+up|delete\s+drafts?|archive|report|search|track|save|send|extract|translate|check)\b",
    re.IGNORECASE,
)


@router.post("/generate")
def generate_dag(req: GenerateDAGRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    prompt_text = req.prompt.strip()
    # 1. Refuse clearly unsafe/impossible requests immediately
    if _UNSAFE_PROMPT_RE.search(prompt_text):
        return {
            "refused": True,
            "reason": "Unsafe request refused: Brenda cannot build agents that hack networks, steal credentials/logins, or permanently delete disk files.",
        }
    # 1b. Build-time capability honesty: tell user BEFORE calling the LLM if no node can do it
    from core.dag_executor import check_request_capability, sanitize_generated_graph

    cap_gap = check_request_capability(prompt_text)
    if cap_gap:
        return {
            "cannot_do": True,
            "capability": cap_gap["capability"],
            "message": cap_gap["message"],
            "reason": cap_gap["message"],
        }
    # 2. Ambiguity gate: return ONE quick clarifying question for vague requests
    if len(prompt_text.split()) <= 7 and not _CONCRETE_CAP_RE.search(prompt_text):
        return {
            "needs_clarification": True,
            "question": "What should trigger this agent, what input/source should it read (chat, URL, Brain notes, or Ledger), and what output should it create?",
        }

    messages = [
        {"role": "system", "content": _build_generate_system_prompt()},
        {"role": "user", "content": f"Build a DAG workflow for this request:\n{prompt_text}"},
    ]
    raw = ""
    try:
        try:
            res = rt.reasoner_llm.chat(messages, temperature=0.1, max_tokens=1000, response_format=_DAG_GENERATE_SCHEMA)
        except Exception:
            res = rt.llm.chat(messages, temperature=0.1, max_tokens=1000)
        raw = res.get("content") or ""
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Model call failed: {e}")

    # Validate + auto-repair once on failure
    last_err = None
    for attempt in range(2):
        try:
            parsed = _extract_json_object(raw)
            graph = _validate_and_layout_graph(parsed.get("graph", parsed))
            graph, notices, changes = sanitize_generated_graph(graph, prompt=prompt_text, return_changes=True)
            graph = _validate_and_layout_graph(graph)
            name = str(parsed.get("name") or "Generated Workflow").strip()[:150] or "Generated Workflow"
            description = str(parsed.get("description") or req.prompt.strip()).strip()[:300]
            return {
                "name": name,
                "description": description,
                "graph": graph,
                "notices": notices,
                "sanitizer_changes": changes,
                "attempts": attempt + 1,
            }
        except (ValueError, json.JSONDecodeError) as e:
            last_err = e
            if attempt == 0:
                repair_msgs = messages + [
                    {"role": "assistant", "content": raw},
                    {"role": "user", "content": f"Validation error: {e}. Fix the JSON and return ONLY a valid workflow JSON."},
                ]
                try:
                    res = rt.reasoner_llm.chat(repair_msgs, temperature=0.0, max_tokens=1000, response_format=_DAG_GENERATE_SCHEMA)
                    raw = res.get("content") or ""
                except Exception:
                    break
    raise HTTPException(status_code=400, detail=f"Invalid generated workflow: {last_err}")


@router.post("/execute")
def execute_dag(req: ExecuteDAGRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    graph = req.graph
    wf_version = 1
    if not graph and req.workflow_id:
        wf = rt.db.get_workflow(req.workflow_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow not found")
        graph = wf["graph"]
        wf_version = int(wf.get("version") or 1)
    if not graph:
        raise HTTPException(status_code=400, detail="Either workflow_id or graph must be provided")

    try:
        return rt.dag.execute(
            graph,
            workflow_id=req.workflow_id,
            workflow_version=wf_version,
            payload=req.payload,
            run_id=req.run_id,
            resume_from_node=req.resume_from_node,
            in_flight_resolution=req.in_flight_resolution,
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/checkpoints")
def list_checkpoints(limit: int = 20, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"checkpoints": rt.db.list_dag_checkpoints(limit=limit)}


@router.get("/checkpoints/{run_id}")
def get_checkpoint(run_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    cp = rt.db.get_dag_checkpoint(run_id)
    if not cp:
        raise HTTPException(status_code=404, detail="Checkpoint not found")
    return {"checkpoint": cp}


@router.post("/runs/{run_id}/cancel")
def cancel_run(run_id: str) -> dict:
    return {"run_id": run_id, "cancelled": cancel_dag_run(run_id)}


@router.get("/agents/{agent_id}/ledger")
def get_agent_ledger(agent_id: str, limit: int = 50, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    meta = rt.db.get_agent_ledger_meta(agent_id)
    if not meta:
        raise HTTPException(status_code=404, detail="Agent not found")
    runs = rt.db.list_dag_runs(meta["agent_id"], limit=limit)
    return {
        "agent_id": meta["agent_id"],
        "agent_name": meta.get("agent_name", ""),
        "ledger_sheet_id": meta["ledger_sheet_id"],
        "table_id": meta["table_id"],
        "view_name": meta["view_name"],
        "runs": runs,
    }


@router.get("/runs/{run_id}/artifacts")
def list_run_artifacts(run_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    run = rt.db.get_dag_run(run_id)
    artifacts = rt.db.list_run_artifacts(run_id)
    return {"run_id": run_id, "run": run, "artifacts": artifacts}


@router.get("/artifacts/{artifact_id}")
def get_artifact_detail(artifact_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    art = rt.db.get_dag_artifact(artifact_id)
    if not art:
        raise HTTPException(status_code=404, detail="Artifact not found")
    preview = ""
    if not int(art.get("is_deleted") or 0):
        if art["artifact_type"] == "draft":
            doc = rt.db.get_doc(art["uri_or_path"])
            if doc:
                preview = rt.db.extract_text_from_tiptap(doc.get("content_json") or {}) if hasattr(rt.db, "extract_text_from_tiptap") else ""
        elif art["artifact_type"] == "file" and art["uri_or_path"]:
            import os
            if os.path.isfile(art["uri_or_path"]):
                with open(art["uri_or_path"], "r", encoding="utf-8", errors="replace") as fh:
                    preview = fh.read(4000)
    from security.tool_audit import log_tool_call
    log_tool_call(
        rt.audit_repo,
        session_id=None,
        actor="user",
        route_type="artifact_open",
        tool_name="artifact_open",
        access="read-only",
        args={"run_id": art["run_id"], "artifact_id": artifact_id, "uri_or_path": art["uri_or_path"]},
        status="ok",
        duration_ms=0.0,
        result_summary=f"Viewed artifact {artifact_id}",
    )
    return {"artifact": art, "preview": preview}


@router.post("/artifacts/{artifact_id}/decision")
def decide_artifact(artifact_id: str, body: dict, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    decision = str(body.get("decision") or "").strip().lower()
    if decision not in ("approve", "approved", "reject", "rejected"):
        raise HTTPException(status_code=400, detail="decision must be 'approve' or 'reject'")
    art = rt.db.get_dag_artifact(artifact_id)
    if not art:
        raise HTTPException(status_code=404, detail="Artifact not found")
    if int(art.get("is_deleted") or 0) == 1:
        raise HTTPException(status_code=409, detail="Cannot approve/reject a deleted artifact.")

    from security.tool_audit import log_tool_call
    is_approve = decision.startswith("approv")
    if is_approve:
        cur_hash = rt.db.compute_current_artifact_sha256(art)
        if cur_hash is None or (art.get("sha256_hash") and cur_hash != art["sha256_hash"]):
            log_tool_call(
                rt.audit_repo,
                session_id=None,
                actor="user",
                route_type="artifact_approve",
                tool_name="artifact_approve",
                access="writes-local",
                args={"run_id": art["run_id"], "artifact_id": artifact_id},
                status="blocked_toctou",
                duration_ms=0.0,
                result_summary="TOCTOU SHA-256 mismatch blocked approval",
            )
            raise HTTPException(
                status_code=409,
                detail="TOCTOU integrity check failed: linked file or draft was modified outside Brenda.",
            )
        new_status = "Approved"
        gate_state = "approved"
    else:
        new_status = "Rejected"
        gate_state = "rejected"

    updated = rt.db.update_artifact_lifecycle(artifact_id, new_status)
    rt.db.upsert_dag_run(run_id=art["run_id"], agent_id=art["agent_id"], status=rt.db.get_dag_run(art["run_id"])["status"], human_gate_state=gate_state)
    log_tool_call(
        rt.audit_repo,
        session_id=None,
        actor="user",
        route_type=f"artifact_{'approve' if is_approve else 'reject'}",
        tool_name=f"artifact_{'approve' if is_approve else 'reject'}",
        access="writes-local",
        args={"run_id": art["run_id"], "artifact_id": artifact_id},
        status="ok",
        duration_ms=0.0,
        result_summary=f"Artifact {artifact_id} marked {new_status}",
    )
    return {"artifact": updated, "human_gate_state": gate_state}


@router.get("/resolve-link")
def resolve_brenda_link(uri: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    raw = uri.strip()
    m_art = re.match(r"^brenda://agents/([^/]+)/runs/([^/]+)/artifacts/([^/\s]+)", raw)
    if m_art:
        agent_id, run_id, artifact_id = m_art.groups()
        art = rt.db.get_dag_artifact(artifact_id)
        if not art:
            raise HTTPException(status_code=404, detail="Artifact not found")
        return {
            "kind": "artifact",
            "agent_id": agent_id,
            "run_id": run_id,
            "artifact_id": artifact_id,
            "artifact": art,
        }
    m_run = re.match(r"^brenda://agents/([^/]+)/runs/([^/\s]+)$", raw)
    if m_run:
        agent_id, run_id = m_run.groups()
        run = rt.db.get_dag_run(run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Run not found")
        return {"kind": "run", "agent_id": agent_id, "run_id": run_id, "run": run}
    m_ledger = re.match(r"^brenda://agents/([^/]+)/ledger$", raw)
    if m_ledger:
        agent_id = m_ledger.group(1)
        meta = rt.db.get_agent_ledger_meta(agent_id)
        if not meta:
            raise HTTPException(status_code=404, detail="Agent not found")
        return {"kind": "ledger", **meta}
    raise HTTPException(status_code=400, detail="Unrecognized brenda:// URI")
