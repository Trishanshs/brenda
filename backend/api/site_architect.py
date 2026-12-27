"""Tier 2 API: Site Architect Planner & Skill-Driven CanvasNode Generator."""
from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from core.site_architect import PrompterLayer
from core.site_architect.llm_client import extract_best_json, raw_chat_completion
from runtime import BrendaRuntime, get_runtime

router = APIRouter(prefix="/api", tags=["site-architect"])
_SKILLS_DIR = Path(__file__).resolve().parent.parent / "skills" / "site"


class MultipagePlanRequest(BaseModel):
    prompt: str


class PrompterLayerRequest(BaseModel):
    prompt: str
    design_context: str = ""
    builder_mode: str = "website"


class RestyleComponentRequest(BaseModel):
    jsx_content: str
    design_context: str = ""


class GenerateToolRequest(BaseModel):
    prompt: str


def _extract_user_tokens(prompt: str) -> Dict[str, Any]:
    hexes = re.findall(r"#[0-9A-Fa-f]{6}\b", prompt or "")
    low = (prompt or "").lower()
    sharp_corners = any(k in low for k in ("0px", "zero border-radius", "sharp corner", "no border-radius", "brutalist", "swiss"))
    pill_nav = "pill" in low or "rounded-full" in low
    space_mono = "space mono" in low
    fraunces = "fraunces" in low
    hairline = any(k in low for k in ("1px", "hairline", "thin rule"))
    return {
        "hexes": list(dict.fromkeys(hexes)),
        "sharp_corners": sharp_corners,
        "pill_nav": pill_nav,
        "space_mono": space_mono,
        "fraunces": fraunces,
        "hairline": hairline,
    }


def _pick_hero_image(prompt: str) -> str:
    low = (prompt or "").lower()
    if any(k in low for k in ("skincare", "botanical", "beauty", "cosmetic", "serum", "organic")):
        return "https://images.unsplash.com/photo-1608248543803-ba4f8c70ae0b?auto=format&fit=crop&w=900&q=80"
    if any(k in low for k in ("swiss", "design", "studio", "architecture", "portfolio", "typography", "agency")):
        return "https://images.unsplash.com/photo-1513694203232-719a280e022f?auto=format&fit=crop&w=900&q=80"
    if any(k in low for k in ("coffee", "cafe", "bakery", "restaurant", "food")):
        return "https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?auto=format&fit=crop&w=900&q=80"
    if any(k in low for k in ("ai", "saas", "software", "tech", "developer", "cloud")):
        return "https://images.unsplash.com/photo-1518770660439-4636190af475?auto=format&fit=crop&w=900&q=80"
    return "https://images.unsplash.com/photo-1497366216548-37526070297c?auto=format&fit=crop&w=900&q=80"


def _extract_brand_fallback(prompt: str) -> str:
    m = re.search(r"for\s+([A-Z][A-Za-z0-9\s&'-]{2,28}?)(?:[:.,'\n]|$)", prompt or "")
    if m:
        return m.group(1).strip()
    return "Atelier"


def _generate_page_copy(prompt: str) -> Dict[str, Any]:
    """Ask the local LLM for structured domain copy only (never raw Tailwind JSON)."""
    short_prompt = re.sub(r"\s+", " ", prompt or "").strip()[:550]
    brand_hint = _extract_brand_fallback(prompt)
    sys_msg = (
        "You are a senior copywriter (taste-skill: plain, specific, zero clichés).\n"
        "Banned phrases: 'OFFICIAL // COLLECTION', 'Signature Series', 'Unrivaled Quality', 'Seamless Experience', 'Lorem ipsum'.\n"
        "Respond ONLY with valid JSON matching this schema:\n"
        "{\n"
        '  "brand": "Brand Name",\n'
        '  "nav": ["Work", "Practice", "Journal", "Contact"],\n'
        '  "hero_kicker": "Short 2-3 word label",\n'
        '  "hero_headline": "4-7 word strong headline",\n'
        '  "hero_subhead": "One concise 12-18 word sentence.",\n'
        '  "cta_primary": "2-3 word action",\n'
        '  "cta_secondary": "2-3 word action",\n'
        '  "featured_title": "Short card title",\n'
        '  "featured_caption": "One short line",\n'
        '  "section_heading": "3-4 word section title",\n'
        '  "cards": [\n'
        '    {"title": "Card 1", "desc": "One concise sentence."},\n'
        '    {"title": "Card 2", "desc": "One concise sentence."},\n'
        '    {"title": "Card 3", "desc": "One concise sentence."}\n'
        "  ],\n"
        '  "metrics": [\n'
        '    {"value": "100%", "label": "Short label"},\n'
        '    {"value": "24+", "label": "Short label"},\n'
        '    {"value": "2026", "label": "Short label"}\n'
        "  ]\n"
        "}"
    )
    messages = [
        {"role": "system", "content": sys_msg},
        {"role": "user", "content": f"Write specific copy for:\n{short_prompt}"},
    ]
    raw = raw_chat_completion(messages, tier="tier1", clean_response=True, temperature=0.35, max_tokens=900)
    data = extract_best_json(raw) or {}

    cards = data.get("cards") if isinstance(data.get("cards"), list) and len(data["cards"]) >= 3 else [
        {"title": "Form & Material", "desc": "Crafted with pure inputs and deliberate proportion."},
        {"title": "Small-Batch Precision", "desc": "Measured execution with zero unnecessary ornament."},
        {"title": "Lasting Utility", "desc": "Built for everyday clarity and enduring performance."},
    ]
    metrics = data.get("metrics") if isinstance(data.get("metrics"), list) and len(data["metrics"]) >= 3 else [
        {"value": "100%", "label": "Traceable Origin"},
        {"value": "48h", "label": "Small-Batch Turnaround"},
        {"value": "01", "label": "Unified Design System"},
    ]
    nav = data.get("nav") if isinstance(data.get("nav"), list) and len(data["nav"]) >= 3 else ["Collection", "Practice", "Journal", "Contact"]

    return {
        "brand": str(data.get("brand") or brand_hint),
        "nav": [str(x) for x in nav[:4]],
        "hero_kicker": str(data.get("hero_kicker") or "Selected Release"),
        "hero_headline": str(data.get("hero_headline") or f"{brand_hint} — Intentional Craft"),
        "hero_subhead": str(data.get("hero_subhead") or "Thoughtful objects and systems shaped with restraint, clarity, and tactile precision."),
        "cta_primary": str(data.get("cta_primary") or "Explore Work"),
        "cta_secondary": str(data.get("cta_secondary") or "Our Practice"),
        "featured_title": str(data.get("featured_title") or f"{brand_hint} Edition"),
        "featured_caption": str(data.get("featured_caption") or "Curated studio release"),
        "section_heading": str(data.get("section_heading") or "Core Offerings"),
        "cards": cards[:3],
        "metrics": metrics[:3],
    }


def _build_skill_layout(copy: Dict[str, Any], prompt: str) -> Dict[str, Any]:
    """Assemble LLM copy into a high-craft Framer/Taste-Skill CanvasNode tree."""
    tokens = _extract_user_tokens(prompt)
    bg = tokens["hexes"][0] if len(tokens["hexes"]) >= 1 else "#FAF8F5"
    accent = tokens["hexes"][1] if len(tokens["hexes"]) >= 2 else "#1F2937"
    is_light = bg[1:2].upper() in ("A", "B", "C", "D", "E", "F")
    fg = "#141413" if is_light else "#F4F4F5"
    surface = "bg-white/60" if is_light else "bg-white/5"

    if tokens["sharp_corners"]:
        btn_radius = "rounded-none"
        card_radius = "rounded-none"
        nav_radius = "rounded-none"
    elif tokens["pill_nav"]:
        btn_radius = "rounded-full"
        card_radius = "rounded-2xl"
        nav_radius = "rounded-full"
    else:
        btn_radius = "rounded-lg"
        card_radius = "rounded-xl"
        nav_radius = "rounded-xl"

    body_font = "font-['Space_Mono',monospace]" if tokens["space_mono"] else "font-sans"
    display_font = "font-['Fraunces',serif]" if tokens["fraunces"] else body_font
    rule_cls = f"border-[{accent}]" if tokens["hairline"] else (f"border-[{accent}]/20" if is_light else "border-white/15")
    hero_img = _pick_hero_image(prompt)

    nav_items = [
        {"type": "A", "props": {"href": f"#{n.lower()}", "className": f"text-xs font-medium hover:text-[{accent}] transition-colors"}, "content": n}
        for n in copy["nav"][:-1]
    ]
    nav_items.append({
        "type": "A",
        "props": {"href": "#contact", "className": f"bg-[{accent}] text-[{bg}] px-4 py-1.5 text-xs font-medium {btn_radius}"},
        "content": copy["nav"][-1],
    })

    card_nodes = []
    for idx, c in enumerate(copy["cards"], start=1):
        card_nodes.append({
            "type": "Div",
            "props": {"className": f"border {rule_cls} {surface} p-7 {card_radius} flex flex-col justify-between gap-4"},
            "children": [
                {"type": "Span", "props": {"className": f"text-xs font-semibold tracking-widest text-[{accent}]"}, "content": f"0{idx}"},
                {"type": "H3", "props": {"className": f"text-xl font-semibold tracking-tight {display_font}"}, "content": str(c.get("title") or f"Feature {idx}")},
                {"type": "P", "props": {"className": "text-sm opacity-75 leading-relaxed"}, "content": str(c.get("desc") or "")},
            ],
        })

    metric_nodes = []
    for m in copy["metrics"]:
        metric_nodes.append({
            "type": "Div",
            "props": {"className": f"border-l {rule_cls} pl-6"},
            "children": [
                {"type": "Span", "props": {"className": f"block text-3xl md:text-4xl font-semibold tracking-tight {display_font} text-[{accent}]"}, "content": str(m.get("value") or "100%")},
                {"type": "Span", "props": {"className": "block text-xs uppercase tracking-wider opacity-70 mt-1"}, "content": str(m.get("label") or "Metric")},
            ],
        })

    return {
        "type": "Div",
        "props": {"className": f"min-h-screen bg-[{bg}] text-[{fg}] {body_font}"},
        "children": [
            {
                "type": "Header",
                "props": {"className": f"border-b {rule_cls} px-8 py-5 max-w-6xl mx-auto flex items-center justify-between gap-4"},
                "children": [
                    {"type": "Span", "props": {"className": f"text-lg font-bold tracking-tight {display_font}"}, "content": copy["brand"]},
                    {
                        "type": "Nav",
                        "props": {"className": f"flex items-center gap-6 px-4 py-2 border {rule_cls} {surface} backdrop-blur-md {nav_radius}"},
                        "children": nav_items,
                    },
                ],
            },
            {
                "type": "Section",
                "props": {"className": f"border-b {rule_cls} px-8 py-20 max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-12 items-center"},
                "children": [
                    {
                        "type": "Div",
                        "props": {"className": "lg:col-span-7 flex flex-col items-start gap-6"},
                        "children": [
                            {"type": "Span", "props": {"className": f"text-xs uppercase tracking-widest text-[{accent}] font-semibold"}, "content": copy["hero_kicker"]},
                            {"type": "H1", "props": {"className": f"text-5xl md:text-7xl font-semibold tracking-tight leading-[1.04] {display_font}"}, "content": copy["hero_headline"]},
                            {"type": "P", "props": {"className": "text-base md:text-lg max-w-xl opacity-80 leading-relaxed"}, "content": copy["hero_subhead"]},
                            {
                                "type": "Div",
                                "props": {"className": "flex flex-wrap items-center gap-4 pt-2"},
                                "children": [
                                    {"type": "A", "props": {"href": "#collection", "className": f"bg-[{accent}] text-[{bg}] px-6 py-3 text-sm font-medium {btn_radius}"}, "content": copy["cta_primary"]},
                                    {"type": "A", "props": {"href": "#practice", "className": f"border {rule_cls} px-6 py-3 text-sm font-medium {btn_radius}"}, "content": copy["cta_secondary"]},
                                ],
                            },
                        ],
                    },
                    {
                        "type": "Div",
                        "props": {"className": f"lg:col-span-5 border {rule_cls} {surface} p-4 {card_radius}"},
                        "children": [
                            {"type": "Img", "props": {"src": hero_img, "alt": copy["featured_title"], "className": f"w-full h-80 object-cover {card_radius} mb-4"}},
                            {
                                "type": "Div",
                                "props": {"className": "flex items-center justify-between px-1"},
                                "children": [
                                    {"type": "H3", "props": {"className": f"text-lg font-semibold {display_font}"}, "content": copy["featured_title"]},
                                    {"type": "Span", "props": {"className": f"text-xs text-[{accent}] font-medium"}, "content": copy["featured_caption"]},
                                ],
                            },
                        ],
                    },
                ],
            },
            {
                "type": "Section",
                "props": {"id": "collection", "className": f"border-b {rule_cls} px-8 py-20 max-w-6xl mx-auto"},
                "children": [
                    {"type": "H2", "props": {"className": f"text-3xl md:text-4xl font-semibold tracking-tight mb-10 {display_font}"}, "content": copy["section_heading"]},
                    {"type": "Div", "props": {"className": "grid grid-cols-1 md:grid-cols-3 gap-6"}, "children": card_nodes},
                ],
            },
            {
                "type": "Section",
                "props": {"id": "practice", "className": f"border-b {rule_cls} px-8 py-14 max-w-6xl mx-auto"},
                "children": [
                    {"type": "Div", "props": {"className": "grid grid-cols-1 md:grid-cols-3 gap-8"}, "children": metric_nodes},
                ],
            },
            {
                "type": "Footer",
                "props": {"id": "contact", "className": "px-8 py-12 max-w-6xl mx-auto flex flex-col md:flex-row items-start md:items-center justify-between gap-4 text-xs opacity-75"},
                "children": [
                    {"type": "Span", "props": {"className": f"font-semibold {display_font}"}, "content": f"© {copy['brand']}"},
                    {"type": "Span", "props": {}, "content": "Built with Brenda Site Architect"},
                ],
            },
        ],
    }


def _generate_skill_driven_canvas(prompt: str, design_context: str) -> Dict[str, Any]:
    copy = _generate_page_copy(prompt)
    return _build_skill_layout(copy, prompt)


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
        payload = await asyncio.to_thread(_generate_skill_driven_canvas, req.prompt, req.design_context)
        return {"status": "success", "payload": payload}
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
            # Fix LLM-generated JSON inside double-quoted JSX attributes like value="{"a": "b"}"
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
