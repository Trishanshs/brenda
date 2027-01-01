"""Tests for Site Architect v2 Phase 1: PageSpec, SectionRegistry, Compiler, and API flag."""
from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from core.site_architect.compiler import (
    UnknownNodeTypeError,
    compile_page_spec,
    validate_canvas_tree,
)
from core.site_architect.page_spec import (
    BriefSpec,
    PageSpec,
    SectionSpec,
    ThemeTokens,
    load_page_spec,
    save_page_spec,
)
from core.site_architect.section_registry import (
    UnknownSectionError,
    get_variant,
    list_variants,
)
from main import create_app
from runtime import build_runtime, reset_runtime

ALL_SECTION_TYPES = (
    "header",
    "hero",
    "logos",
    "features",
    "products",
    "gallery",
    "testimonials",
    "pricing",
    "faq",
    "cta",
    "contact",
    "footer",
)


def _sample_sections() -> list[SectionSpec]:
    return [
        SectionSpec(id="sec-header", type="header", variant="header-bar", content={"brand": "Sage Botanicals"}),
        SectionSpec(id="sec-hero", type="hero", variant="hero-split", content={"headline": "Pure Botanical Care", "subhead": "Cold-pressed botanicals for daily skin health."}),
        SectionSpec(id="sec-logos", type="logos", variant="logos-strip", content={"logos": [{"name": "Press A"}], "is_placeholder": True}),
        SectionSpec(id="sec-features", type="features", variant="features-grid", content={"items": [{"title": "Cold-Pressed", "description": "Retains active nutrients."}]}),
        SectionSpec(id="sec-products", type="products", variant="products-grid", content={"items": [{"name": "Cedar Serum", "price": "$48", "description": "Daily facial oil."}]}),
        SectionSpec(id="sec-gallery", type="gallery", variant="gallery-grid", content={"items": [{"title": "Apothecary", "caption": "Small batch"}]}),
        SectionSpec(id="sec-testimonials", type="testimonials", variant="testimonials-grid", content={"items": [{"quote": "Gentle and effective.", "author": "M. Lin"}], "is_placeholder": True}),
        SectionSpec(id="sec-pricing", type="pricing", variant="pricing-tiers", content={"tiers": [{"name": "Starter", "price": "$29", "features": ["Cleanser"]}], "is_placeholder": True}),
        SectionSpec(id="sec-faq", type="faq", variant="faq-two-col", content={"items": [{"question": "Is it vegan?", "answer": "Yes, 100% plant-derived."}]}),
        SectionSpec(id="sec-cta", type="cta", variant="cta-banner", content={"headline": "Try the ritual", "subhead": "Explore our small-batch formulations."}),
        SectionSpec(id="sec-contact", type="contact", variant="contact-split", content={"email": "care@sage.example"}),
        SectionSpec(id="sec-footer", type="footer", variant="footer-simple", content={"brand": "Sage Botanicals"}),
    ]


def test_page_spec_persistence_roundtrip(tmp_path) -> None:
    spec = PageSpec(
        spec_id="ps_test_01",
        prompt="Sage Botanicals store",
        seed=123,
        brief=BriefSpec(brand_name="Sage Botanicals", industry="store"),
        theme=ThemeTokens(bg="#F4EDE7", accent="#7C8B6F"),
        sections=_sample_sections(),
    )
    saved_path = save_page_spec(spec, storage_dir=tmp_path)
    assert saved_path.exists()
    loaded = load_page_spec("ps_test_01", storage_dir=tmp_path)
    assert loaded.model_dump() == spec.model_dump()


def test_registry_has_all_12_types() -> None:
    registered_types = {v.type for v in list_variants()}
    assert set(ALL_SECTION_TYPES).issubset(registered_types)


def test_compiler_is_deterministic_and_renders_all_12_sections() -> None:
    spec = PageSpec(
        spec_id="ps_det_01",
        brief=BriefSpec(brand_name="Sage Botanicals"),
        sections=_sample_sections(),
    )
    tree1 = compile_page_spec(spec)
    tree2 = compile_page_spec(spec)
    assert tree1 == tree2
    assert tree1["type"] == "Div"
    assert len(tree1["children"]) == 12
    assert tree1["children"][0]["type"] == "Header"
    assert tree1["children"][-1]["type"] == "Footer"


def test_unknown_section_raises_and_logs(caplog) -> None:
    with caplog.at_level(logging.ERROR):
        with pytest.raises(UnknownSectionError):
            get_variant("nonexistent", "v1")
    assert "Unknown section or variant requested" in caplog.text


def test_unknown_canvas_node_type_raises_and_logs(caplog) -> None:
    with caplog.at_level(logging.ERROR):
        with pytest.raises(UnknownNodeTypeError):
            validate_canvas_tree({"type": "FakeWidget", "props": {}, "children": []})
    assert "Unknown CanvasNode type encountered" in caplog.text


def test_generate_from_prompt_v2_and_restyle_regenerate(tmp_path, monkeypatch) -> None:
    rt = build_runtime(
        db_path=str(tmp_path / "sovereign.db"),
        chroma_dir=str(tmp_path / "chroma"),
        audit_db_path=str(tmp_path / "audit.db"),
    )
    reset_runtime(rt)
    monkeypatch.setattr("core.site_architect.page_spec._DEFAULT_STORAGE_DIR", tmp_path / "specs")
    monkeypatch.setattr(
        "core.site_architect.pipeline.raw_chat_completion",
        lambda *a, **kw: '{"brand_name": "Sage Botanicals", "industry": "store", "headline": "Pure Botanical Care"}',
    )
    client = TestClient(create_app())

    r_v2 = client.post("/api/generate-from-prompt", json={"prompt": "Skincare store for Sage Botanicals #F4EDE7 #7C8B6F"})
    assert r_v2.status_code == 200
    d_v2 = r_v2.json()
    assert d_v2["status"] == "success"
    assert d_v2["payload"]["type"] == "Div"
    assert d_v2["page_spec"]["version"] == "2.0"
    assert isinstance(d_v2["warnings"], list)

    spec_id = d_v2["page_spec"]["spec_id"]
    orig_contents = [s["content"] for s in d_v2["page_spec"]["sections"]]

    # Restyle page leaves all copy unchanged (R20)
    r_restyle = client.post("/api/restyle-page", json={"spec_id": spec_id, "preset_id": "midnight-saas"})
    assert r_restyle.status_code == 200
    d_restyle = r_restyle.json()
    assert d_restyle["status"] == "success"
    assert d_restyle["page_spec"]["theme"]["preset_id"] == "midnight-saas"
    assert [s["content"] for s in d_restyle["page_spec"]["sections"]] == orig_contents

    # Regenerate a single section updates only that section (R20)
    target_sec = d_v2["page_spec"]["sections"][1]["id"]
    r_regen = client.post("/api/regenerate-section", json={"spec_id": spec_id, "section_id": target_sec, "variant": "hero-centered"})
    assert r_regen.status_code == 200
    d_regen = r_regen.json()
    assert d_regen["status"] == "success"
    assert d_regen["page_spec"]["sections"][1]["variant"] == "hero-centered"


def test_phase3_presets_wcag_aa_and_variants() -> None:
    from core.site_architect.themes import STYLE_PRESETS, contrast_ratio, resolve_theme

    assert len(STYLE_PRESETS) >= 3
    for sec_type in ("hero", "features", "products"):
        assert len(list_variants(sec_type)) >= 3

    # Force low-contrast user hexes and verify WCAG AA >= 4.5:1 is enforced
    theme = resolve_theme(prompt="Site with #FFFFFF #EEEEEE", design_context="")
    assert contrast_ratio(theme.text, theme.bg) >= 4.5
    assert contrast_ratio(theme.muted, theme.bg) >= 4.5
    assert contrast_ratio(theme.accent_text, theme.accent) >= 4.5


def test_phase4_qa_gate_and_streaming(tmp_path, monkeypatch) -> None:
    from core.site_architect.qa_gate import run_qa_gate

    spec = PageSpec(
        spec_id="ps_qa_01",
        prompt="SaaS platform",
        brief=BriefSpec(brand_name="FlowOps", industry="saas"),
        sections=[
            SectionSpec(id="sec-header-0", type="header", variant="header-bar", content={"brand": "FlowOps", "cta_href": "#nonexistent"}),
            SectionSpec(id="sec-hero-1", type="hero", variant="hero-split", content={"headline": "FlowOps #F4EDE7 Fraunces", "cta_primary_href": "#broken"}),
        ],
    )
    repaired, warnings = run_qa_gate(spec, allow_llm_repair=False)
    types = [s.type for s in repaired.sections]
    assert "features" in types
    assert "pricing" in types
    assert repaired.sections[1].assets.get("hero")
    assert "#F4EDE7" not in repaired.sections[1].content["headline"]
    assert repaired.sections[0].content["cta_href"] != "#nonexistent"
    assert len(warnings) >= 1

    # Streaming endpoint emits skeleton first, then section events, then done
    rt = build_runtime(
        db_path=str(tmp_path / "sovereign2.db"),
        chroma_dir=str(tmp_path / "chroma2"),
        audit_db_path=str(tmp_path / "audit2.db"),
    )
    reset_runtime(rt)
    monkeypatch.setattr("core.site_architect.page_spec._DEFAULT_STORAGE_DIR", tmp_path / "specs2")
    monkeypatch.setattr(
        "core.site_architect.pipeline.raw_chat_completion",
        lambda *a, **kw: '{"brand_name": "FlowOps", "industry": "saas"}',
    )
    client = TestClient(create_app())
    r_stream = client.post("/api/generate-from-prompt/stream", json={"prompt": "SaaS platform for FlowOps"})
    assert r_stream.status_code == 200
    events = [line for line in r_stream.text.splitlines() if line.startswith("data: ")]
    assert '"event": "skeleton"' in events[0]
    assert any('"event": "section"' in e for e in events)
    assert '"event": "done"' in events[-1]


def test_acceptance_10_prompts_across_5_recipes(tmp_path, monkeypatch) -> None:
    rt = build_runtime(
        db_path=str(tmp_path / "sovereign3.db"),
        chroma_dir=str(tmp_path / "chroma3"),
        audit_db_path=str(tmp_path / "audit3.db"),
    )
    reset_runtime(rt)
    monkeypatch.setattr("core.site_architect.page_spec._DEFAULT_STORAGE_DIR", tmp_path / "specs3")
    monkeypatch.setattr(
        "core.site_architect.pipeline.raw_chat_completion",
        lambda *a, **kw: "{}",
    )
    client = TestClient(create_app())

    prompts = [
        ("store", "Organic botanical skincare store for Sage Botanicals #F4EDE7 #7C8B6F Fraunces pill nav"),
        ("store", "Small-batch ceramic coffee mug shop for Clayhouse"),
        ("saas", "B2B workflow automation SaaS platform for FlowOps"),
        ("saas", "Cloud observability software platform for TraceGrid"),
        ("agency", "Architecture and branding agency studio for Northline"),
        ("agency", "Digital product consultancy agency for Framecraft"),
        ("portfolio", "Editorial photography portfolio for Elena Vance"),
        ("portfolio", "Industrial designer portfolio for Kenji Sato"),
        ("local", "Neighborhood sourdough bakery and cafe for Hearthside"),
        ("local", "Family dental clinic in Portland for Cedar Dental"),
    ]
    orders_by_type = {}
    for industry, prompt in prompts:
        res = client.post("/api/generate-from-prompt", json={"prompt": prompt})
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "success"
        spec = data["page_spec"]
        assert spec["brief"]["industry"] == industry
        sec_types = [s["type"] for s in spec["sections"]]
        orders_by_type.setdefault(industry, sec_types)

    # Different recipe types produce visibly different section orders
    assert len({tuple(v) for v in orders_by_type.values()}) >= 4


def test_phase2_recipes_and_explicit_overrides() -> None:
    from core.site_architect.pipeline import INDUSTRY_RECIPES, plan_sections, strip_styling_instructions

    store_brief = BriefSpec(brand_name="Sage Botanicals", industry="store")
    saas_brief = BriefSpec(brand_name="FlowOps", industry="saas")

    store_types = [s.type for s in plan_sections(store_brief, "Organic skincare store", seed=42)]
    saas_types = [s.type for s in plan_sections(saas_brief, "B2B SaaS workflow platform", seed=42)]
    assert store_types != saas_types
    assert set(INDUSTRY_RECIPES["store"]["required"]).issubset(store_types)
    assert set(INDUSTRY_RECIPES["saas"]["required"]).issubset(saas_types)

    # Explicit override: add FAQ and exclude pricing on a SaaS site
    override_types = [s.type for s in plan_sections(saas_brief, "SaaS app with faq and no pricing", seed=42)]
    assert "faq" in override_types
    assert "pricing" not in override_types

    # Styling words stripped from content prompt
    cleaned = strip_styling_instructions("Skincare store #F4EDE7 Fraunces pill nav 0px")
    assert "#F4EDE7" not in cleaned
    assert "Fraunces" not in cleaned
    assert "pill nav" not in cleaned


def test_phase2_content_retry_and_pexels_fallback(monkeypatch) -> None:
    from core.site_architect.pipeline import generate_section_content, populate_section_assets

    brief = BriefSpec(brand_name="FlowOps", industry="saas")
    sec = SectionSpec(id="sec-testimonials-1", type="testimonials", variant="testimonials-grid")

    calls = {"n": 0}

    def _flaky_llm(*_a, **_kw):
        calls["n"] += 1
        if calls["n"] == 1:
            return "not json"
        return '{"heading": "Customer Notes", "items": [{"quote": "Sample", "author": "Placeholder"}], "is_placeholder": false}'

    monkeypatch.setattr("core.site_architect.pipeline.raw_chat_completion", _flaky_llm)
    content, warn = generate_section_content(sec, brief, "SaaS platform", seed=1)
    assert calls["n"] == 2
    assert warn is None
    assert content["is_placeholder"] is True

    class _NoPexels:
        is_available = False

    hero = SectionSpec(id="sec-hero-1", type="hero", variant="hero-split")
    sections, warnings = populate_section_assets([hero], brief, pexels=_NoPexels())
    assert sections[0].assets["hero"].startswith("https://images.pexels.com/") or sections[0].assets["hero"].startswith("data:image/svg+xml")
    assert any("Pexels" in w for w in warnings)
