"""Tier 2 API: Site Architect Planner & PageSpec CanvasNode Generator."""
from __future__ import annotations

import asyncio
import json
import re
import zlib
from typing import Any, AsyncIterator, Dict, List, Optional

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from core.site_architect import PrompterLayer
from core.site_architect.compiler import compile_page_spec
from core.site_architect.llm_client import extract_best_json, raw_chat_completion
from core.site_architect.page_spec import (
    PageSpec,
    load_page_spec,
    save_page_spec,
)
from core.site_architect.pipeline import (
    _fallback_section_content,
    _prompt_has_social_proof,
    extract_brief,
    generate_section_content,
    plan_sections,
    populate_section_assets,
    strip_styling_instructions,
)
from core.site_architect.qa_gate import run_qa_gate
from core.site_architect.section_registry import get_variant
from core.site_architect.themes import resolve_theme
from runtime import BrendaRuntime, get_runtime

router = APIRouter(prefix="/api", tags=["site-architect"])


class MultipagePlanRequest(BaseModel):
    prompt: str


class PrompterLayerRequest(BaseModel):
    prompt: str
    design_context: str = ""
    builder_mode: str = "website"
    preset_id: Optional[str] = None
    seed: Optional[int] = None


class RegenerateSectionRequest(BaseModel):
    spec_id: str
    section_id: str
    variant: Optional[str] = None
    instruction: str = ""


class RestylePageRequest(BaseModel):
    spec_id: str
    preset_id: Optional[str] = None
    design_context: str = ""
    prompt_overrides: str = ""


class RestyleComponentRequest(BaseModel):
    jsx_content: str
    design_context: str = ""


class GenerateToolRequest(BaseModel):
    prompt: str


def _effective_seed(prompt: str, seed: Optional[int]) -> int:
    return seed if seed is not None else (zlib.crc32((prompt or "").encode("utf-8")) or 42)


def _generate_v2_pipeline(
    prompt: str,
    design_context: str,
    preset_id: Optional[str] = None,
    seed: Optional[int] = None,
) -> Dict[str, Any]:
    """Execute full v2 pipeline: Brief -> Plan -> Theme -> Content -> Assets -> QA -> Compile."""
    use_seed = _effective_seed(prompt, seed)
    brief = extract_brief(prompt, seed=use_seed)
    sections = plan_sections(brief, prompt, seed=use_seed)
    theme = resolve_theme(
        prompt=prompt,
        design_context=design_context,
        preset_id=preset_id,
        industry=brief.industry,
        seed=use_seed,
    )
    clean_prompt = strip_styling_instructions(prompt)
    warnings: List[str] = []

    for sec in sections:
        content, warn = generate_section_content(sec, brief, clean_prompt, seed=use_seed)
        sec.content = content
        if warn:
            warnings.append(warn)

    sections, asset_warnings = populate_section_assets(sections, brief, seed=use_seed)
    warnings.extend(asset_warnings)

    spec = PageSpec(
        prompt=prompt,
        seed=use_seed,
        brief=brief,
        theme=theme,
        sections=sections,
    )
    spec, qa_warnings = run_qa_gate(spec)
    warnings.extend(qa_warnings)

    save_page_spec(spec)
    payload = compile_page_spec(spec)
    return {"payload": payload, "page_spec": spec.model_dump(), "warnings": warnings}


@router.post("/generate-multipage-plan")
async def generate_multipage_plan(req: MultipagePlanRequest) -> dict:
    try:
        system_prompt = (
            "You are an expert web architecture planner.\n"
            "Given a prompt to generate a website, determine the necessary pages to build the complete site.\n"
            "Always include a 'Home' page. Extract 1-2 other relevant pages (e.g., About, Contact).\n"
            "Respond ONLY with a valid JSON object:\n"
            '{"pages": [{"name": "Home", "path": "/", "filename": "pages/Home.jsx", "prompt": "..."}]}\n'
            "Preserve all user-specified colors, hex codes, fonts, border-radius, and layout rules in every page prompt."
        )
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Generate a site plan for: {req.prompt}"},
        ]
        content = await asyncio.to_thread(raw_chat_completion, messages, "tier1", True, 0.5, 1024)
        plan = extract_best_json(content)
        if not plan or "pages" not in plan:
            plan = {"pages": [{"name": "Home", "path": "/", "filename": "pages/Home.jsx", "prompt": req.prompt}]}
        else:
            plan["pages"] = plan["pages"][:3]
        return {"status": "success", "plan": plan}
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


@router.post("/generate-from-prompt")
async def generate_from_prompt(req: PrompterLayerRequest) -> dict:
    try:
        result = await asyncio.to_thread(
            _generate_v2_pipeline,
            req.prompt,
            req.design_context,
            req.preset_id,
            req.seed,
        )
        return {"status": "success", **result}
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


@router.post("/generate-from-prompt/stream")
async def generate_from_prompt_stream(req: PrompterLayerRequest) -> StreamingResponse:
    """Stream SSE progress events: themed skeleton first, then each completed section, then done (R19)."""

    async def _event_stream() -> AsyncIterator[str]:
        def _sse(data: Dict[str, Any]) -> str:
            return f"data: {json.dumps(data)}\n\n"

        use_seed = _effective_seed(req.prompt, req.seed)
        brief = await asyncio.to_thread(extract_brief, req.prompt, use_seed)
        sections = await asyncio.to_thread(plan_sections, brief, req.prompt, use_seed)
        theme = resolve_theme(
            prompt=req.prompt,
            design_context=req.design_context,
            preset_id=req.preset_id,
            industry=brief.industry,
            seed=use_seed,
        )
        clean_prompt = strip_styling_instructions(req.prompt)
        has_proof = _prompt_has_social_proof(clean_prompt, "pricing")

        for sec in sections:
            sec.content = _fallback_section_content(sec.type, brief, has_proof)

        skeleton_spec = PageSpec(
            prompt=req.prompt,
            seed=use_seed,
            brief=brief,
            theme=theme,
            sections=sections,
        )
        skeleton_payload = compile_page_spec(skeleton_spec)
        yield _sse({"event": "skeleton", "page_spec": skeleton_spec.model_dump(), "payload": skeleton_payload})

        warnings: List[str] = []
        total = len(sections)
        for idx, sec in enumerate(sections):
            content, warn = await asyncio.to_thread(
                generate_section_content, sec, brief, clean_prompt, use_seed
            )
            sec.content = content
            if warn:
                warnings.append(warn)
            yield _sse({
                "event": "section",
                "section_id": sec.id,
                "index": idx,
                "total": total,
                "section": sec.model_dump(),
            })

        sections, asset_warnings = await asyncio.to_thread(populate_section_assets, sections, brief, None, use_seed)
        warnings.extend(asset_warnings)
        skeleton_spec.sections = sections
        final_spec, qa_warnings = await asyncio.to_thread(run_qa_gate, skeleton_spec)
        warnings.extend(qa_warnings)
        save_page_spec(final_spec)
        final_payload = compile_page_spec(final_spec)
        yield _sse({
            "event": "done",
            "status": "success",
            "payload": final_payload,
            "page_spec": final_spec.model_dump(),
            "warnings": warnings,
        })

    return StreamingResponse(_event_stream(), media_type="text/event-stream")


@router.post("/regenerate-section")
async def regenerate_section(req: RegenerateSectionRequest) -> dict:
    """Regenerate a single section inside a persisted PageSpec without rebuilding the page (R20)."""
    try:
        spec = await asyncio.to_thread(load_page_spec, req.spec_id)
        target = next((s for s in spec.sections if s.id == req.section_id), None)
        if target is None:
            return {"status": "error", "message": f"Section '{req.section_id}' not found"}

        if req.variant:
            get_variant(target.type, req.variant)
            target.variant = req.variant

        clean_prompt = strip_styling_instructions(
            f"{spec.prompt}\n{req.instruction}".strip() if req.instruction else spec.prompt
        )
        new_seed = spec.seed + 1
        content, warn = await asyncio.to_thread(
            generate_section_content, target, spec.brief, clean_prompt, new_seed
        )
        target.content = content
        warnings: List[str] = [warn] if warn else []

        _, asset_warnings = await asyncio.to_thread(populate_section_assets, [target], spec.brief)
        warnings.extend(asset_warnings)

        spec, qa_warnings = await asyncio.to_thread(run_qa_gate, spec)
        warnings.extend(qa_warnings)

        save_page_spec(spec)
        payload = compile_page_spec(spec)
        return {"status": "success", "payload": payload, "page_spec": spec.model_dump(), "warnings": warnings}
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


@router.post("/restyle-page")
async def restyle_page(req: RestylePageRequest) -> dict:
    """Restyle a persisted PageSpec without changing any section content or assets (R20)."""
    try:
        spec = await asyncio.to_thread(load_page_spec, req.spec_id)
        spec.theme = resolve_theme(
            prompt=req.prompt_overrides,
            design_context=req.design_context,
            preset_id=req.preset_id,
            industry=spec.brief.industry,
        )
        save_page_spec(spec)
        payload = compile_page_spec(spec)
        return {"status": "success", "payload": payload, "page_spec": spec.model_dump(), "warnings": []}
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


@router.post("/restyle-component")
async def restyle_component(req: RestyleComponentRequest) -> dict:
    try:
        prompter = PrompterLayer()
        result = await asyncio.to_thread(prompter.restyle_template, req.jsx_content, req.design_context)
        return {"status": "success", "jsx_content": result}
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def _create_tool_workflow(prompt: str, rt: BrendaRuntime) -> Dict[str, Any]:
    """Generate and persist a DAG workflow for an Internal Tool build."""
    graph: Optional[Dict[str, Any]] = None
    try:
        from api.dag import generate_dag
        from api.schemas import GenerateDAGRequest

        res = generate_dag(GenerateDAGRequest(prompt=prompt), rt)
        if isinstance(res, dict) and isinstance(res.get("graph"), dict) and res["graph"].get("nodes"):
            graph = res["graph"]
    except Exception:
        graph = None

    if not graph:
        graph = {
            "nodes": [
                {"id": "1", "type": "trigger_manual", "label": "Tool Trigger", "config": {}, "position": {"x": 80, "y": 140}},
                {"id": "2", "type": "llm_generate", "label": "Process Request", "config": {"prompt": prompt[:300]}, "position": {"x": 360, "y": 140}},
            ],
            "edges": [{"id": "e1-2", "source": "1", "target": "2"}],
        }

    wf_name = re.sub(r"\s+", " ", (prompt or "Internal Tool").strip())[:48] or "Internal Tool"
    return rt.db.save_workflow(name=wf_name, graph=graph, description=(prompt or "")[:200])


@router.post("/generate-tool")
async def generate_tool(req: GenerateToolRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    wf = await asyncio.to_thread(_create_tool_workflow, req.prompt, rt)
    wf_id = wf["id"]

    system_prompt = (
        "You are an expert React + Tailwind CSS internal tool UI builder.\n"
        "Return ONLY a single root JSX <div>...</div> element that implements the requested internal tool.\n"
        "Rules:\n"
        "- NO import or export statements, NO function wrapper, NO markdown code fences.\n"
        "- NO React hooks (useState, useEffect, etc.); use standard uncontrolled HTML form inputs and inline onSubmit/onClick handlers with fetch().\n"
        f"- Put data-workflow-id=\"{wf_id}\" on the primary action <button> (and/or <form>), and use workflow_id: \"{wf_id}\" when calling POST http://127.0.0.1:18765/api/dag/execute.\n"
        "- For JSON APIs, ALWAYS send headers: {'Content-Type': 'application/json'} and body: JSON.stringify(...), NEVER FormData.\n"
        "- Every element looked up by document.getElementById('foo') MUST have id=\"foo\".\n"
        "- For default values containing JSON or quotes on <input>/<textarea>, ALWAYS use defaultValue={'...'} (single-quoted JS string inside braces), NEVER value=\"{...}\" with unescaped double quotes.\n"
        "- Use clean dark-mode Tailwind classes (bg-zinc-950, bg-zinc-900, border-zinc-800, text-zinc-100)."
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": req.prompt},
    ]
    jsx_code = ""
    try:
        raw = await asyncio.to_thread(raw_chat_completion, messages, "tier3", False, 0.3, 2048)
        cleaned = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", (raw or "").strip(), flags=re.MULTILINE).strip()
        if cleaned.startswith("<") and "import " not in cleaned[:80]:
            cleaned = re.sub(
                r'\b(value|defaultValue|placeholder)="(\{[^>\n]*\})"',
                lambda m: f"{'defaultValue' if m.group(1) == 'value' else m.group(1)}={{{repr(m.group(2))}}}",
                cleaned,
            )
            jsx_code = cleaned
    except Exception:
        jsx_code = ""

    if not jsx_code:
        safe_title = re.sub(r"[<>&\"']", "", (req.prompt or "Internal Tool").strip())[:80]
        jsx_code = (
            '<div className="min-h-screen bg-zinc-950 text-zinc-100 p-8">\n'
            '  <div className="max-w-2xl mx-auto rounded-2xl border border-zinc-800 bg-zinc-900 p-6 space-y-4">\n'
            f'    <h1 className="text-xl font-semibold">{safe_title}</h1>\n'
            '    <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); }}>\n'
            '      <textarea id="payload-input" name="payload" rows={3} defaultValue={\'{"url": "https://example.com"}\'} className="w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm" />\n'
            f'      <button type="submit" data-workflow-id="{wf_id}" className="rounded-lg bg-orange-500 px-4 py-2 text-sm font-medium text-white hover:bg-orange-400">Run Workflow</button>\n'
            '    </form>\n'
            '  </div>\n'
            '</div>'
        )
    return {"status": "success", "jsx_code": jsx_code, "dag_graph": {"id": wf_id, "name": wf["name"], "graph": wf["graph"]}}
