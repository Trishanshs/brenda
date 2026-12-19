"""
Shared Interactive Builder for Finch OS (Ledger + Draft).
Orchestrates: Clarify -> Plan (+ Sources) -> Approve -> Streamed Execute -> Undo & Follow-ups.
"""

import json
import logging
import re
import time
import uuid
from typing import Any, Dict, Generator, List, Optional

logger = logging.getLogger("InteractiveBuilder")

# In-memory stores for active plans and undo snapshots
_PLAN_STORE: Dict[str, Dict[str, Any]] = {}
_UNDO_STORE: Dict[str, Dict[str, Any]] = {}


def _extract_json(raw: str) -> Optional[Any]:
    """Extract the first valid JSON object or array from an LLM response."""
    if not raw:
        return None
    text = raw.strip()
    # Strip markdown code fences if present
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    # Try finding outermost { ... }
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except Exception:
            pass
    return None


def _gather_sources_context(
    sovereign_db: Any,
    memory_manager: Any,
    source_ids: Optional[Dict[str, List[Any]]],
    prompt: str,
) -> str:
    """Gather concise context from selected Brain docs, Ledger tables, and Draft docs."""
    if not source_ids:
        return ""
    parts: List[str] = []

    # 1. Brain docs
    brain_ids = source_ids.get("brain_doc_ids") or []
    if brain_ids and memory_manager:
        for bname in brain_ids[:5]:
            try:
                if hasattr(memory_manager, "hybrid_search"):
                    hits = memory_manager.hybrid_search(f"{prompt} {bname}", top_k=3)
                    snippets = [(h.get("content") or h.get("text") or "")[:600] for h in hits or []]
                else:
                    hits = memory_manager.search(query=f"{prompt} {bname}", n_results=3)
                    snippets = []
                    for h in hits or []:
                        meta = h.get("metadata") or {}
                        src = meta.get("source") or meta.get("filename") or ""
                        if bname.lower() in str(src).lower() or len(brain_ids) <= 2:
                            snippets.append((h.get("text") or "")[:600])
                if snippets:
                    parts.append(f"[Brain Source: {bname}]\n" + "\n---\n".join(snippets))
            except Exception as e:
                logger.warning(f"Failed to read Brain source {bname}: {e}")

    # 2. Ledger tables
    table_ids = source_ids.get("ledger_table_ids") or []
    if table_ids and sovereign_db:
        for tid in table_ids[:5]:
            try:
                tdata = sovereign_db.get_data(int(tid))
                cols = [c["name"] for c in (tdata.get("columns") or [])]
                rows = (tdata.get("data") or [])[:15]
                preview = "\n".join([", ".join(str(x) for x in r) for r in rows])
                parts.append(f"[Ledger Table #{tid}: Columns: {', '.join(cols)}]\n{preview}")
            except Exception as e:
                logger.warning(f"Failed to read Ledger table {tid}: {e}")

    # 3. Draft docs
    doc_ids = source_ids.get("draft_doc_ids") or []
    if doc_ids and sovereign_db:
        for did in doc_ids[:5]:
            try:
                if hasattr(sovereign_db, "get_draft"):
                    doc = sovereign_db.get_draft(str(did))
                    if doc:
                        parts.append(f"[Draft Doc: {doc.get('title', did)}]\n{(doc.get('content') or '')[:1500]}")
                elif hasattr(sovereign_db, "get_doc"):
                    doc = sovereign_db.get_doc(str(did))
                    if doc:
                        txt = sovereign_db.export_doc_text(str(did)) or ""
                        parts.append(f"[Draft Doc: {doc.get('title', did)}]\n{txt[:1500]}")
            except Exception as e:
                logger.warning(f"Failed to read Draft doc {did}: {e}")

    return "\n\n".join(parts)


def list_available_sources(sovereign_db: Any, memory_manager: Any) -> Dict[str, List[Dict[str, Any]]]:
    """Return available Brain docs, Ledger tables, and Draft docs for the + Add sources picker."""
    brain_docs: List[Dict[str, Any]] = []
    ledger_tables: List[Dict[str, Any]] = []
    draft_docs: List[Dict[str, Any]] = []

    if sovereign_db and hasattr(sovereign_db, "list_brain_documents"):
        try:
            for d in sovereign_db.list_brain_documents() or []:
                brain_docs.append({
                    "id": d.get("title") or d.get("id"),
                    "title": d.get("title") or d.get("id"),
                    "folder": d.get("source", "Brain"),
                })
        except Exception as e:
            logger.warning(f"list_available_sources brain error: {e}")
    elif memory_manager and hasattr(memory_manager, "list_files"):
        try:
            for f in memory_manager.list_files() or []:
                brain_docs.append({
                    "id": f.get("name"),
                    "title": f.get("name"),
                    "folder": f.get("folder", "General"),
                })
        except Exception as e:
            logger.warning(f"list_available_sources brain error: {e}")

    if sovereign_db:
        try:
            for t in sovereign_db.list_tables() or []:
                ledger_tables.append({
                    "id": t["id"],
                    "title": t["name"],
                    "row_count": t.get("row_count", 0),
                })
        except Exception as e:
            logger.warning(f"list_available_sources ledger error: {e}")
        try:
            drafts = sovereign_db.list_drafts() if hasattr(sovereign_db, "list_drafts") else (sovereign_db.list_docs() if hasattr(sovereign_db, "list_docs") else [])
            for d in drafts or []:
                draft_docs.append({
                    "id": d["id"],
                    "title": d.get("title", "Untitled"),
                    "status": d.get("status", "draft"),
                })
        except Exception as e:
            logger.warning(f"list_available_sources draft error: {e}")

    return {
        "brain_docs": brain_docs[:50],
        "ledger_tables": ledger_tables[:50],
        "draft_docs": draft_docs[:50],
    }


def clarify_request(target: str, prompt: str, active_id: Any = None) -> Dict[str, Any]:
    """Determine if a builder prompt is broad and return structured clarifying questions."""
    from core.llm_client import query_chairman

    target_desc = (
        "Ledger (multi-tab financial spreadsheets, trackers, models with formulas and styling)"
        if target == "ledger"
        else "Draft (structured rich-text documents, memos, briefs, reports with sections and tables)"
    )

    sys_prompt = (
        f"You are the Finch OS Interactive Builder for {target_desc}. "
        "Decide if the user's request is broad enough to benefit from 2-3 quick clarifying multiple-choice questions "
        "before generating a build plan. If the prompt already specifies exact columns/sections and all details, "
        "set needs_clarification to false. Otherwise set needs_clarification to true and provide 2-3 concise questions, "
        "each with 3-4 short options. Always respond with valid JSON ONLY:\n"
        '{"needs_clarification": true, "questions": [{"id": "q1", "question": "...", "options": ["...", "..."], "allow_other": true}]}'
    )

    try:
        raw = query_chairman(
            f"Target: {target}\nActive ID: {active_id}\nUser request: {prompt}",
            system_prompt=sys_prompt,
            clean_response=False,
        )
        parsed = _extract_json(raw)
        if isinstance(parsed, dict) and "needs_clarification" in parsed:
            questions = parsed.get("questions") or []
            norm_q = []
            for idx, q in enumerate(questions[:4]):
                if isinstance(q, dict) and q.get("question"):
                    norm_q.append({
                        "id": str(q.get("id") or f"q{idx+1}"),
                        "question": str(q["question"]),
                        "options": [str(o) for o in (q.get("options") or [])[:5]],
                        "allow_other": True,
                    })
            return {
                "needs_clarification": bool(parsed["needs_clarification"]) and len(norm_q) > 0,
                "questions": norm_q,
            }
    except Exception as e:
        logger.warning(f"clarify_request LLM error, using heuristic fallback: {e}")

    # Heuristic fallback if LLM is offline/unavailable
    words = len((prompt or "").split())
    if words <= 10:
        if target == "ledger":
            return {
                "needs_clarification": True,
                "questions": [
                    {
                        "id": "scope",
                        "question": "What level of detail should this spreadsheet model include?",
                        "options": ["Quick 1-tab tracker", "Multi-tab model with formulas", "Executive summary + forecast"],
                        "allow_other": True,
                    },
                    {
                        "id": "horizon",
                        "question": "What time horizon or scale?",
                        "options": ["Monthly (12 months)", "Quarterly (4 quarters)", "One-time / static"],
                        "allow_other": True,
                    },
                ],
            }
        return {
            "needs_clarification": True,
            "questions": [
                {
                    "id": "audience",
                    "question": "Who is the primary audience for this document?",
                    "options": ["Executive / Leadership", "Internal Team", "External / Investors"],
                    "allow_other": True,
                },
                {
                    "id": "length",
                    "question": "How detailed should the draft be?",
                    "options": ["Concise 1-page brief", "Comprehensive structured doc", "Detailed with data tables"],
                    "allow_other": True,
                },
            ],
        }
    return {"needs_clarification": False, "questions": []}


def create_plan(
    sovereign_db: Any,
    memory_manager: Any,
    target: str,
    prompt: str,
    answers: Optional[Dict[str, Any]] = None,
    source_ids: Optional[Dict[str, List[Any]]] = None,
    active_id: Any = None,
) -> Dict[str, Any]:
    """Generate and store an execution plan (+ full build spec) for Ledger or Draft."""
    from core.llm_client import query_chairman

    answers = answers or {}
    source_ctx = _gather_sources_context(sovereign_db, memory_manager, source_ids, prompt)
    answers_text = "\n".join([f"- {k}: {v}" for k, v in answers.items()]) if answers else "None"

    parsed = None
    active_ctx = ""

    if target == "ledger":
        from core import ledger_architect as la

        active_ctx = la.build_active_ledger_context(sovereign_db, active_id)
        try:
            arch = la.architect_workbook(prompt, answers, source_ctx, active_ctx, active_id)
            if arch and arch.get("tabs"):
                tabs = arch["tabs"]
                steps = [
                    {
                        "id": f"s{i+1}",
                        "title": f"{'Update' if t.get('mode') == 'edit' else 'Create'} {t.get('name', f'Tab {i+1}')}",
                        "detail": str(t.get("purpose") or ""),
                    }
                    for i, t in enumerate(tabs)
                ]
                parsed = {
                    "title": arch.get("title") or "Financial Model",
                    "summary": arch.get("summary") or f"Builds {len(tabs)} linked Ledger tab(s).",
                    "thoughts": arch.get("thoughts") or "Designed with Tier-2 Reasoner.",
                    "steps": steps,
                    "follow_ups": arch.get("follow_ups") or [],
                    "spec": {
                        "project_name": arch.get("project_name") or arch.get("title") or "Project",
                        "project_description": arch.get("project_description") or "",
                        "app_layout": arch.get("app_layout") if isinstance(arch.get("app_layout"), dict) else {},
                        "tabs": tabs,
                        "active_ctx": active_ctx,
                        "source_ctx": source_ctx,
                    },
                }
        except Exception as e:
            logger.warning(f"Tier-2 architect_workbook failed, using fallback: {e}")
    else:
        schema_hint = """Return valid JSON ONLY matching this schema:
{
  "title": "Document title",
  "summary": "1-2 sentence overview of the document structure",
  "thoughts": "Brief reasoning about audience, tone, and sections",
  "steps": [
    {"id": "s1", "title": "Draft Executive Summary", "detail": "Core thesis and key takeaways"},
    {"id": "s2", "title": "Build Key Metrics & Plan Table", "detail": "Structured GFM table and milestones"}
  ],
  "follow_ups": ["Tighten executive summary", "Add risk & mitigation table", "Convert to investor update"],
  "spec": {
    "mode": "create",
    "doc_id": null,
    "title": "Document Title",
    "sections": [
      {"heading": "Executive Summary", "level": 2, "markdown": "Concise paragraph..."},
      {"heading": "Key Milestones", "level": 2, "markdown": "| Phase | Owner | Target |\\n|---|---|---|\\n| Launch | Product | Q2 |"}
    ]
  }
}
Rules for Draft:
- If an active_id is provided and the user wants to update/expand the current doc, set `mode` to `"update"` and `doc_id` to the active_id; otherwise set `mode` to `"create"`.
- Include rich Markdown in `sections`: bullet lists, blockquotes (`> Callout`), and at least one GFM table where appropriate."""

        user_msg = (
            f"Target: {target}\n"
            f"Active ID: {active_id}\n"
            f"User Request: {prompt}\n"
            f"Clarification Answers:\n{answers_text}\n"
        )
        if source_ctx:
            user_msg += f"\nAttached Sources Context:\n{source_ctx}\n"

        try:
            raw = query_chairman(user_msg, tier="tier2", system_prompt=schema_hint, clean_response=False)
            parsed = _extract_json(raw)
        except Exception as e:
            logger.warning(f"create_plan LLM error, using fallback plan: {e}")

    if not isinstance(parsed, dict) or not parsed.get("spec"):
        parsed = _fallback_plan(target, prompt, active_id)

    plan_id = str(uuid.uuid4())
    steps = []
    for idx, s in enumerate(parsed.get("steps") or []):
        if isinstance(s, dict):
            steps.append({
                "id": str(s.get("id") or f"s{idx+1}"),
                "title": str(s.get("title") or f"Step {idx+1}"),
                "detail": str(s.get("detail") or ""),
            })
    if not steps:
        steps = [{"id": "s1", "title": "Generate output", "detail": "Build requested artifact"}]

    plan = {
        "plan_id": plan_id,
        "target": target,
        "prompt": prompt,
        "answers": answers,
        "source_ids": source_ids or {},
        "active_id": active_id,
        "title": str(parsed.get("title") or "Interactive Build Plan"),
        "summary": str(parsed.get("summary") or f"Build {target} artifact for: {prompt}"),
        "thoughts": str(parsed.get("thoughts") or "Structuring output with clean formatting and formulas."),
        "steps": steps,
        "follow_ups": [str(f) for f in (parsed.get("follow_ups") or [])[:3]],
        "spec": parsed["spec"],
        "created_at": time.time(),
    }
    _PLAN_STORE[plan_id] = plan
    if sovereign_db and hasattr(sovereign_db, "save_builder_run"):
        try:
            sovereign_db.save_builder_run(plan_id, "plan", plan)
        except Exception as e:
            logger.debug(f"Failed persisting plan {plan_id}: {e}")
    return {
        "plan_id": plan_id,
        "title": plan["title"],
        "summary": plan["summary"],
        "thoughts": plan["thoughts"],
        "steps": plan["steps"],
        "spec": plan["spec"],
    }


def _fallback_plan(target: str, prompt: str, active_id: Any) -> Dict[str, Any]:
    """Deterministic fallback plan if LLM is unavailable."""
    if target == "ledger":
        inp = {"fg": "#60a5fa", "bg": "#0f172a"}
        tot = {"bold": True, "bg": "#1e293b", "fg": "#f8fafc"}
        return {
            "title": "3-Tab Financial Model",
            "summary": f"Creates Assumptions, Unit Economics, and 12-Month Summary tabs for: {prompt}",
            "thoughts": "Separating editable blue inputs from formula-driven outputs across linked tabs.",
            "steps": [
                {"id": "s1", "title": "Create Assumptions & Tiers tab", "detail": "Pricing tiers and growth drivers"},
                {"id": "s2", "title": "Create Unit Economics tab", "detail": "LTV, CAC, and payback linked to Assumptions"},
                {"id": "s3", "title": "Create Annual Forecast tab", "detail": "Summary revenue and margin rollups"},
            ],
            "follow_ups": ["Adjust growth assumptions", "Add sensitivity table", "Export workbook to Downloads"],
            "spec": {
                "tables": [
                    {
                        "name": "Assumptions & Tiers",
                        "columns": [
                            {"name": "Driver", "type": "text", "width": 200},
                            {"name": "Starter", "type": "number", "width": 130, "format": {"type": "currency", "decimals": 0}},
                            {"name": "Pro", "type": "number", "width": 130, "format": {"type": "currency", "decimals": 0}},
                        ],
                        "rows": [
                            [{"value": "Monthly Price"}, {"value": 29, "style": inp}, {"value": 99, "style": inp}],
                            [{"value": "Active Customers"}, {"value": 120, "style": inp}, {"value": 45, "style": inp}],
                            [{"value": "Gross Margin %"}, {"value": 0.82, "style": inp}, {"value": 0.86, "style": inp}],
                            [{"value": "Monthly Revenue", "style": tot}, {"value": "=B1*B2", "style": tot}, {"value": "=C1*C2", "style": tot}],
                        ],
                    },
                    {
                        "name": "Unit Economics",
                        "columns": [
                            {"name": "Metric", "type": "text", "width": 220},
                            {"name": "Starter", "type": "number", "width": 130, "format": {"type": "currency", "decimals": 2}},
                            {"name": "Pro", "type": "number", "width": 130, "format": {"type": "currency", "decimals": 2}},
                        ],
                        "rows": [
                            [{"value": "ARPU (Monthly)"}, {"value": "='Assumptions & Tiers'!B1"}, {"value": "='Assumptions & Tiers'!C1"}],
                            [{"value": "Gross Profit / User"}, {"value": "=B1*'Assumptions & Tiers'!B3"}, {"value": "=C1*'Assumptions & Tiers'!C3"}],
                            [{"value": "CAC"}, {"value": 150, "style": inp}, {"value": 450, "style": inp}],
                            [{"value": "Payback (Months)", "style": tot}, {"value": "=ROUND(B3/B2, 1)", "style": tot}, {"value": "=ROUND(C3/C2, 1)", "style": tot}],
                        ],
                    },
                    {
                        "name": "12-Month Summary",
                        "columns": [
                            {"name": "Line Item", "type": "text", "width": 220},
                            {"name": "Monthly", "type": "number", "width": 140, "format": {"type": "currency", "decimals": 0}},
                            {"name": "Annualized", "type": "number", "width": 140, "format": {"type": "currency", "decimals": 0}},
                        ],
                        "rows": [
                            [{"value": "Starter MRR"}, {"value": "='Assumptions & Tiers'!B4"}, {"value": "=B1*12"}],
                            [{"value": "Pro MRR"}, {"value": "='Assumptions & Tiers'!C4"}, {"value": "=C1*12"}],
                            [{"value": "Total Revenue", "style": tot}, {"value": "=SUM(B1:B2)", "style": tot}, {"value": "=SUM(C1:C2)", "style": tot}],
                        ],
                    },
                ]
            },
        }
    return {
        "title": f"Draft: {prompt[:48]}",
        "summary": f"Creates a structured document with executive summary, key sections, and a summary table.",
        "thoughts": "Organizing into clear headings, bulleted takeaways, and a structured table.",
        "steps": [
            {"id": "s1", "title": "Create document & Executive Summary", "detail": "Initialize doc and write overview"},
            {"id": "s2", "title": "Add structured sections & table", "detail": "Populate detailed breakdown and milestones"},
        ],
        "follow_ups": ["Expand key risks section", "Make tone more concise", "Add Q3/Q4 action items"],
        "spec": {
            "mode": "create",
            "doc_id": active_id if False else None,
            "title": prompt[:60].strip().title() or "New Builder Document",
            "sections": [
                {
                    "heading": "Executive Summary",
                    "level": 2,
                    "markdown": f"> **Objective:** {prompt}\n\nThis document outlines the core strategy, key deliverables, and execution milestones.",
                },
                {
                    "heading": "Key Milestones & Ownership",
                    "level": 2,
                    "markdown": "| Milestone | Owner | Target | Status |\n|---|---|---|---|\n| Kickoff & Alignment | Lead | Week 1 | Planned |\n| Core Execution | Team | Week 2-3 | Planned |\n| Review & Launch | Stakeholders | Week 4 | Planned |",
                },
                {
                    "heading": "Next Steps",
                    "level": 2,
                    "markdown": "- Confirm scope and success metrics with stakeholders\n- Assign owners to each milestone\n- Schedule weekly progress check-in",
                },
            ],
        },
    }


def _sse(payload: Dict[str, Any]) -> str:
    return f"data: {json.dumps(payload)}\n\n"


def execute_plan_stream(sovereign_db: Any, plan_id: str) -> Generator[str, None, None]:
    """Execute a stored plan and yield SSE progress events."""
    plan = _PLAN_STORE.get(plan_id) or (
        sovereign_db.get_builder_run(plan_id, "plan") if sovereign_db and hasattr(sovereign_db, "get_builder_run") else None
    )
    if not plan:
        yield _sse({"type": "error", "message": f"Plan '{plan_id}' not found or expired."})
        return

    target = plan["target"]
    steps = plan["steps"]
    spec = plan["spec"]
    undo_token = str(uuid.uuid4())

    try:
        if target == "ledger":
            from core import ledger_architect as la

            tabs_blueprint = spec.get("tabs")
            tables = spec.get("tables") or []
            created_table_ids: List[int] = []
            edited_tables: List[Dict[str, Any]] = []
            created_names: List[str] = []
            updated_names: List[str] = []

            if tabs_blueprint:
                prior_maps: List[str] = []
                active_ctx = spec.get("active_ctx") or ""
                source_ctx = spec.get("source_ctx") or ""
                total_steps = max(len(steps), len(tabs_blueprint))
                project_id = None
                if any(t.get("mode", "create") != "edit" for t in tabs_blueprint):
                    proj = sovereign_db.create_project(
                        name=str(spec.get("project_name") or plan.get("title") or "Ledger Project"),
                        description=str(spec.get("project_description") or ""),
                        app_layout=spec.get("app_layout") if isinstance(spec.get("app_layout"), dict) else {},
                    )
                    project_id = proj["id"]

                for idx in range(total_steps):
                    step = steps[idx] if idx < len(steps) else {"id": f"s{idx+1}", "title": f"Build tab {idx+1}"}
                    yield _sse({"type": "step_start", "step_id": step["id"], "index": idx})

                    tid = None
                    if idx < len(tabs_blueprint):
                        tab = tabs_blueprint[idx]
                        tname = str(tab.get("name") or f"Sheet {idx+1}")
                        cols = tab.get("columns") or [{"name": "Item", "type": "text"}]

                        raw_rows = la.build_tab_rows(
                            tab_spec=tab,
                            prior_maps=prior_maps,
                            prompt=plan["prompt"],
                            answers=plan.get("answers") or {},
                            source_ctx=source_ctx,
                            active_ctx=active_ctx,
                        )
                        rows = la.audit_and_repair_tab(cols, raw_rows)
                        if not any(
                            str(c.get("value", "") if isinstance(c, dict) else c or "").strip() != ""
                            for r in rows
                            for c in r
                        ):
                            logger.warning(f"Tab '{tname}' produced 0 non-empty rows; running one targeted tier2 retry.")
                            retry_raw = la.build_tab_rows(
                                tab_spec=tab,
                                prior_maps=prior_maps,
                                prompt=f"{plan['prompt']}\n[RETRY: Previous output had 0 non-empty rows. Return 6-12 populated rows as JSON arrays of {len(cols)} cell objects.]",
                                answers=plan.get("answers") or {},
                                source_ctx=source_ctx,
                                active_ctx=active_ctx,
                            )
                            rows = la.audit_and_repair_tab(cols, retry_raw)

                        if tab.get("mode") == "edit" and tab.get("target_table_id"):
                            tid = int(tab["target_table_id"])
                            prior_data = sovereign_db.get_data(tid)
                            prior_rows = []
                            for r_i, row_vals in enumerate(prior_data.get("data") or []):
                                rid = str((prior_data.get("row_ids") or [])[r_i])
                                row_st = (prior_data.get("cell_styles") or {}).get(rid, {})
                                prior_cols = prior_data.get("columns") or []
                                prior_rows.append([
                                    {"value": v, "style": row_st.get(str(prior_cols[c_i]["id"]), {})}
                                    for c_i, v in enumerate(row_vals)
                                ])
                            edited_tables.append({"table_id": tid, "prior_rows": prior_rows})
                            if rows:
                                sovereign_db.bulk_insert_styled_rows(tid, rows, clear_existing=False)
                            updated_names.append(tname)
                        else:
                            existing = {t["name"].lower() for t in (sovereign_db.list_tables() or [])}
                            if tname.lower() in existing:
                                tname = f"{tname} ({int(time.time()) % 1000})"
                            created = sovereign_db.create_table(tname, cols, project_id=project_id)
                            tid = created["id"]
                            if rows:
                                sovereign_db.bulk_insert_styled_rows(tid, rows)
                            created_table_ids.append(tid)
                            created_names.append(tname)

                        prior_maps.append(la.format_coord_map(tname, cols, rows))

                    yield _sse({"type": "step_done", "step_id": step["id"], "index": idx, "table_id": tid})

            else:
                total_steps = max(len(steps), len(tables))
                for idx in range(total_steps):
                    step = steps[idx] if idx < len(steps) else {"id": f"s{idx+1}", "title": f"Build table {idx+1}"}
                    yield _sse({"type": "step_start", "step_id": step["id"], "index": idx})

                    tid = None
                    if idx < len(tables):
                        tbl = tables[idx]
                        tname = str(tbl.get("name") or f"Sheet {idx+1}")
                        existing = {t["name"].lower() for t in (sovereign_db.list_tables() or [])}
                        if tname.lower() in existing:
                            tname = f"{tname} ({int(time.time()) % 1000})"
                        cols = tbl.get("columns") or [{"name": "Item", "type": "text"}]
                        created = sovereign_db.create_table(tname, cols)
                        tid = created["id"]
                        rows = la.audit_and_repair_tab(cols, tbl.get("rows") or [])
                        if rows:
                            sovereign_db.bulk_insert_styled_rows(tid, rows)
                        created_table_ids.append(tid)
                        created_names.append(tname)

                    yield _sse({"type": "step_done", "step_id": step["id"], "index": idx, "table_id": tid})

            _UNDO_STORE[undo_token] = {
                "target": "ledger",
                "created_project_id": locals().get("project_id"),
                "created_table_ids": created_table_ids,
                "edited_tables": edited_tables,
            }
            if sovereign_db and hasattr(sovereign_db, "save_builder_run"):
                try:
                    sovereign_db.save_builder_run(undo_token, "undo", _UNDO_STORE[undo_token])
                except Exception as e:
                    logger.debug(f"Failed persisting undo {undo_token}: {e}")
            summary_bullets = (
                [f"Created **{name}**" for name in created_names]
                + [f"Updated **{name}**" for name in updated_names]
            ) or ["Built Ledger model"]
            all_ids = created_table_ids + [e["table_id"] for e in edited_tables]
            yield _sse({
                "type": "complete",
                "undo_token": undo_token,
                "summary": summary_bullets,
                "follow_ups": plan.get("follow_ups") or ["Add a summary chart", "Export to Downloads", "Adjust assumptions"],
                "created_ids": created_table_ids,
                "active_table_id": all_ids[0] if all_ids else None,
            })

        else:
            # Draft adapter
            mode = spec.get("mode", "create")
            doc_id = spec.get("doc_id") or (plan.get("active_id") if mode == "update" else None)
            title = str(spec.get("title") or plan.get("title") or "Untitled Draft")
            sections = spec.get("sections") or []
            version_id = None
            created_new = False

            if mode == "update" and doc_id and sovereign_db.get_doc(str(doc_id)):
                snap = sovereign_db.create_doc_version(str(doc_id), source="builder_undo")
                version_id = snap["id"] if snap else None
            else:
                doc = sovereign_db.create_doc(title=title)
                doc_id = doc["id"]
                created_new = True

            # Build markdown progressively across steps
            md_parts: List[str] = [f"# {title}\n"]
            total_steps = max(len(steps), len(sections))
            for idx in range(total_steps):
                step = steps[idx] if idx < len(steps) else {"id": f"s{idx+1}", "title": f"Write section {idx+1}"}
                yield _sse({"type": "step_start", "step_id": step["id"], "index": idx})

                if idx < len(sections):
                    sec = sections[idx]
                    lvl = int(sec.get("level") or 2)
                    hashes = "#" * max(1, min(3, lvl))
                    heading = sec.get("heading") or ""
                    body = sec.get("markdown") or ""
                    if heading:
                        md_parts.append(f"{hashes} {heading}\n\n{body}\n")
                    elif body:
                        md_parts.append(f"{body}\n")

                    full_md = "\n".join(md_parts)
                    tiptap_json = sovereign_db.markdown_to_tiptap(full_md)
                    sovereign_db.update_doc(str(doc_id), title=title, content_json=tiptap_json)

                yield _sse({"type": "step_done", "step_id": step["id"], "index": idx})

            _UNDO_STORE[undo_token] = {
                "target": "draft",
                "doc_id": str(doc_id),
                "created_new": created_new,
                "version_id": version_id,
            }
            if sovereign_db and hasattr(sovereign_db, "save_builder_run"):
                try:
                    sovereign_db.save_builder_run(undo_token, "undo", _UNDO_STORE[undo_token])
                except Exception as e:
                    logger.debug(f"Failed persisting undo {undo_token}: {e}")
            summary_bullets = [
                f"{'Created' if created_new else 'Updated'} **{title}**",
                f"Added {len(sections)} structured section(s)",
            ]
            yield _sse({
                "type": "complete",
                "undo_token": undo_token,
                "summary": summary_bullets,
                "follow_ups": plan.get("follow_ups") or ["Tighten executive summary", "Add a comparison table", "Export to DOCX"],
                "created_ids": [str(doc_id)],
                "active_doc_id": str(doc_id),
            })

    except Exception as e:
        logger.exception("execute_plan_stream failed")
        yield _sse({"type": "error", "message": str(e)})


def undo_execution(sovereign_db: Any, undo_token: str) -> Dict[str, Any]:
    """Revert a previously executed builder action."""
    snap = _UNDO_STORE.pop(undo_token, None)
    if not snap and sovereign_db and hasattr(sovereign_db, "get_builder_run"):
        snap = sovereign_db.get_builder_run(undo_token, "undo")
    if sovereign_db and hasattr(sovereign_db, "delete_builder_run"):
        try:
            sovereign_db.delete_builder_run(undo_token, "undo")
        except Exception:
            pass
    if not snap:
        return {"status": "error", "detail": "Undo token not found or already used."}

    if snap["target"] == "ledger":
        deleted = []
        restored = []
        if snap.get("created_project_id"):
            try:
                deleted.extend(sovereign_db.delete_project(int(snap["created_project_id"])))
            except Exception as e:
                logger.warning(f"Failed to delete project during undo: {e}")
        for tid in snap.get("created_table_ids") or []:
            if tid in deleted:
                continue
            try:
                sovereign_db.delete_table(int(tid))
                deleted.append(tid)
            except Exception as e:
                logger.warning(f"Failed to delete table {tid} during undo: {e}")
        for ed in snap.get("edited_tables") or []:
            try:
                sovereign_db.bulk_insert_styled_rows(int(ed["table_id"]), ed["prior_rows"], clear_existing=True)
                restored.append(ed["table_id"])
            except Exception as e:
                logger.warning(f"Failed to restore edited table {ed.get('table_id')} during undo: {e}")
        return {"status": "ok", "target": "ledger", "deleted_table_ids": deleted, "restored_table_ids": restored}

    doc_id = snap.get("doc_id")
    if snap.get("created_new"):
        sovereign_db.delete_doc(str(doc_id))
        return {"status": "ok", "target": "draft", "deleted_doc_id": doc_id}
    if snap.get("version_id"):
        restored = sovereign_db.restore_doc_version(str(doc_id), str(snap["version_id"]))
        return {"status": "ok", "target": "draft", "restored_doc_id": doc_id, "doc": restored}
    return {"status": "error", "detail": "No snapshot available to restore."}
