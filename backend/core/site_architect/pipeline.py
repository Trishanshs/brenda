"""Site Architect v2 pipeline stages: Brief, Plan (recipes), Content, and Assets."""
from __future__ import annotations

import logging
import random
import re
from typing import Any, Dict, List, Optional, Tuple

from core.site_architect.image_sourcer import PexelsClient, get_fallback_url
from core.site_architect.llm_client import extract_best_json, raw_chat_completion
from core.site_architect.page_spec import BriefSpec, SectionSpec, SectionType
from core.site_architect.section_registry import (
    _DEFAULT_PLACEHOLDER_IMG,
    get_variant,
    list_variants,
)

logger = logging.getLogger(__name__)

# Industry recipes (R7): required and optional section types
INDUSTRY_RECIPES: Dict[str, Dict[str, List[SectionType]]] = {
    "store": {
        "required": ["header", "hero", "products", "features", "cta", "contact", "footer"],
        "optional": ["gallery", "testimonials", "faq"],
    },
    "saas": {
        "required": ["header", "hero", "logos", "features", "pricing", "faq", "cta", "footer"],
        "optional": ["testimonials", "contact"],
    },
    "agency": {
        "required": ["header", "hero", "features", "gallery", "testimonials", "contact", "footer"],
        "optional": ["logos", "pricing", "cta"],
    },
    "portfolio": {
        "required": ["header", "hero", "gallery", "features", "contact", "footer"],
        "optional": ["testimonials", "cta"],
    },
    "local": {
        "required": ["header", "hero", "features", "testimonials", "contact", "footer"],
        "optional": ["products", "gallery", "faq"],
    },
    "general": {
        "required": ["header", "hero", "features", "cta", "contact", "footer"],
        "optional": ["faq", "testimonials"],
    },
}

_STYLING_PATTERNS = [
    r"#[0-9A-Fa-f]{3,8}\b",
    r"\b(?:fraunces|space\s+mono|inter|playfair\s+display|roboto|poppins|dm\s+sans|serif|sans-serif|monospace)\b",
    r"\b(?:border-radius|rounded-full|rounded-none|0px|pill\s+nav|hairline|thin\s+rule|glassmorphic|semi-transparent|dark\s+mode|light\s+mode|blush\s+cream|muted\s+sage|accent\s+color)\b",
]


def strip_styling_instructions(prompt: str) -> str:
    """Remove colors, fonts, radii, and layout styling words from content prompts (R14)."""
    cleaned = prompt or ""
    for pat in _STYLING_PATTERNS:
        cleaned = re.sub(pat, " ", cleaned, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", cleaned).strip()


def _infer_industry_fallback(prompt: str) -> str:
    low = (prompt or "").lower()
    if any(k in low for k in ("agency", "consultancy", "consulting", "marketing agency", "branding agency")):
        return "agency"
    if any(k in low for k in ("portfolio", "photographer", "illustrator", "freelance")):
        return "portfolio"
    if any(k in low for k in ("saas", "software", "platform", "api", "cloud", "analytics", "workflow", "dashboard")):
        return "saas"
    if any(k in low for k in ("cafe", "restaurant", "salon", "clinic", "dental", "gym", "yoga", "plumber", "local", "bistro", "bakery")):
        return "local"
    if any(k in low for k in ("store", "shop", "ecommerce", "skincare", "boutique", "merch", "serum", "roastery")):
        return "store"
    return "general"


def _infer_brand_fallback(prompt: str) -> str:
    m = re.search(r"(?:for|called|named)\s+([A-Z][A-Za-z0-9\s&'-]{1,28}?)(?:[:.,'\n]|$)", prompt or "")
    if m:
        return m.group(1).strip()
    return "Brand"


def extract_brief(prompt: str, seed: int = 42) -> BriefSpec:
    """Stage 1: Extract structured BriefSpec via LLM with deterministic fallback."""
    sys_msg = (
        "Extract a structured website brief as JSON.\n"
        "Allowed industry values: store, saas, agency, portfolio, local, general.\n"
        "Respond ONLY with JSON matching:\n"
        '{"brand_name": "...", "industry": "store|saas|agency|portfolio|local|general", '
        '"audience": "...", "goal": "...", "tone": "...", "explicit_requests": ["..."]}'
    )
    try:
        raw = raw_chat_completion(
            [{"role": "system", "content": sys_msg}, {"role": "user", "content": prompt}],
            tier="tier1",
            temperature=0.2,
            max_tokens=400,
            response_format={"type": "json_object"},
            seed=seed,
        )
        data = extract_best_json(raw) or {}
    except Exception as exc:
        logger.warning("Brief LLM extraction failed, using fallback: %s", exc)
        data = {}

    industry = str(data.get("industry") or "").lower().strip()
    if industry not in INDUSTRY_RECIPES:
        industry = _infer_industry_fallback(prompt)

    brand = str(data.get("brand_name") or "").strip() or _infer_brand_fallback(prompt)
    reqs = [str(x).lower() for x in (data.get("explicit_requests") or []) if x]
    return BriefSpec(
        brand_name=brand,
        industry=industry,
        audience=str(data.get("audience") or "Prospective customers"),
        goal=str(data.get("goal") or "Communicate value and convert visitors"),
        tone=str(data.get("tone") or "clear, specific, grounded"),
        explicit_requests=reqs,
    )


_SECTION_KEYWORDS: Dict[SectionType, Tuple[str, ...]] = {
    "pricing": ("pricing", "plans", "tiers", "subscription"),
    "faq": ("faq", "questions", "q&a"),
    "testimonials": ("testimonial", "testimonials", "reviews", "quotes"),
    "gallery": ("gallery", "showcase", "lookbook", "portfolio", "projects"),
    "logos": ("logos", "clients", "partners", "trusted by"),
    "products": ("products", "catalog", "shop", "store", "menu", "items"),
    "contact": ("contact", "booking", "book a call", "inquiry"),
    "features": ("features", "services", "capabilities", "benefits"),
}


def plan_sections(brief: BriefSpec, prompt: str, seed: int) -> List[SectionSpec]:
    """Stage 2: Plan ordered sections from industry recipe + explicit overrides + seeded variants (R7-R9)."""
    recipe = INDUSTRY_RECIPES.get(brief.industry, INDUSTRY_RECIPES["general"])
    ordered: List[SectionType] = list(recipe["required"])

    low = f"{prompt} {' '.join(brief.explicit_requests)}".lower()

    # R8: Explicit inclusions
    for sec_type, kws in _SECTION_KEYWORDS.items():
        if any(re.search(rf"\b{re.escape(k)}\b", low) for k in kws):
            if sec_type not in ordered:
                # Insert before trailing cta/contact/footer
                insert_idx = len(ordered)
                for idx, existing in enumerate(ordered):
                    if existing in ("cta", "contact", "footer"):
                        insert_idx = idx
                        break
                ordered.insert(insert_idx, sec_type)

    # R8: Explicit exclusions ("no pricing", "without testimonials")
    for sec_type, kws in _SECTION_KEYWORDS.items():
        if sec_type in ("header", "hero", "footer"):
            continue
        if any(re.search(rf"\b(?:no|without|skip|exclude)\s+{re.escape(k)}\b", low) for k in kws):
            if sec_type in ordered:
                ordered.remove(sec_type)

    # R9: Pick variants from stored seed, filtered by industry
    rng = random.Random(seed)
    sections: List[SectionSpec] = []
    for idx, sec_type in enumerate(ordered):
        candidates = list_variants(sec_type)
        filtered = [v for v in candidates if brief.industry in v.suitable_industries] or candidates
        chosen = rng.choice(filtered)
        sections.append(
            SectionSpec(
                id=f"sec-{sec_type}-{idx}",
                type=sec_type,
                variant=chosen.id,
                content={},
                assets={},
            )
        )
    return sections


def _prompt_has_social_proof(prompt: str, sec_type: str) -> bool:
    low = (prompt or "").lower()
    if sec_type == "testimonials":
        return '"' in prompt or "quote" in low
    if sec_type == "logos":
        return "client" in low and ("," in prompt or ":" in prompt)
    if sec_type == "pricing":
        return "$" in prompt or "€" in prompt or "£" in prompt
    return False


def _fallback_section_content(sec_type: SectionType, brief: BriefSpec, has_proof: bool) -> Dict[str, Any]:
    brand = brief.brand_name
    if sec_type == "header":
        return {"brand": brand, "cta_label": "Contact", "cta_href": "#contact"}
    if sec_type == "hero":
        return {
            "kicker": brief.industry.capitalize(),
            "headline": f"{brand} for {brief.audience}",
            "subhead": brief.goal,
            "cta_primary": "Explore",
            "cta_primary_href": "#features",
            "cta_secondary": "Contact",
            "cta_secondary_href": "#contact",
            "featured_title": brand,
            "featured_caption": brief.tone,
        }
    if sec_type == "logos":
        return {
            "heading": "Partner Logos",
            "logos": [{"name": f"Partner {i}"} for i in range(1, 5)],
            "is_placeholder": not has_proof,
        }
    if sec_type == "features":
        return {
            "heading": f"Why {brand}",
            "items": [
                {"title": "Clear Scope", "description": f"Built specifically for {brief.audience}."},
                {"title": "Reliable Delivery", "description": "Consistent execution without unnecessary complexity."},
                {"title": "Direct Support", "description": "Responsive guidance from inquiry through launch."},
            ],
        }
    if sec_type == "products":
        return {
            "heading": "Offerings",
            "items": [
                {"name": f"{brand} Core", "price": "Price upon request", "description": "Primary offering."},
                {"name": f"{brand} Plus", "price": "Price upon request", "description": "Extended edition."},
                {"name": f"{brand} Reserve", "price": "Price upon request", "description": "Small-batch release."},
            ],
        }
    if sec_type == "gallery":
        return {
            "heading": "Selected Work",
            "items": [
                {"title": f"{brand} Study 01", "caption": "Overview"},
                {"title": f"{brand} Study 02", "caption": "Detail"},
                {"title": f"{brand} Study 03", "caption": "Context"},
            ],
        }
    if sec_type == "testimonials":
        return {
            "heading": "Customer Notes",
            "items": [
                {"quote": "Add a verified customer quote here.", "author": "Customer Name", "role": "Role"},
                {"quote": "Add a second verified customer quote here.", "author": "Customer Name", "role": "Role"},
                {"quote": "Add a third verified customer quote here.", "author": "Customer Name", "role": "Role"},
            ],
            "is_placeholder": not has_proof,
        }
    if sec_type == "pricing":
        return {
            "heading": "Plans",
            "tiers": [
                {"name": "Standard", "price": "TBD", "period": "", "description": "Core access", "features": ["Core features"], "cta_label": "Inquire", "highlighted": False},
                {"name": "Pro", "price": "TBD", "period": "", "description": "Expanded capacity", "features": ["Everything in Standard"], "cta_label": "Inquire", "highlighted": True},
                {"name": "Team", "price": "TBD", "period": "", "description": "Custom scope", "features": ["Dedicated support"], "cta_label": "Contact", "highlighted": False},
            ],
            "is_placeholder": not has_proof,
        }
    if sec_type == "faq":
        return {
            "heading": "Questions",
            "items": [
                {"question": f"How do I get started with {brand}?", "answer": "Use the contact form below to share your requirements."},
                {"question": "What is the typical timeline?", "answer": "Timelines depend on scope and are confirmed upfront."},
            ],
        }
    if sec_type == "cta":
        return {"kicker": "Next Step", "headline": f"Connect with {brand}", "subhead": brief.goal, "cta_label": "Get in Touch", "cta_href": "#contact"}
    if sec_type == "contact":
        return {"heading": "Contact", "subhead": f"Reach out to {brand}.", "email": "hello@example.com", "submit_label": "Send"}
    return {"brand": brand, "copyright": f"© {brand}"}


def generate_section_content(
    sec: SectionSpec,
    brief: BriefSpec,
    clean_prompt: str,
    seed: int,
) -> Tuple[Dict[str, Any], Optional[str]]:
    """Stage 4: Generate schema-valid content for one section with 1 retry on failure (R12-R15)."""
    variant = get_variant(sec.type, sec.variant)
    schema = variant.content_schema.model_json_schema()
    has_proof = _prompt_has_social_proof(clean_prompt, sec.type)

    anti_hallucination = ""
    if sec.type in ("testimonials", "logos", "pricing") and not has_proof:
        anti_hallucination = (
            "CRITICAL: The user did NOT provide real testimonials, client logos, or prices. "
            "Do NOT invent fake quotes, company names, or prices. Set is_placeholder=true and use clear placeholder text (e.g. 'TBD' or 'Placeholder').\n"
        )
    elif sec.type == "products" and not _prompt_has_social_proof(clean_prompt, "pricing"):
        anti_hallucination = "If no prices were given in the brief, use 'Price upon request'.\n"

    sys_msg = (
        f"You are writing copy for a single '{sec.type}' section of a {brief.industry} website.\n"
        f"Brand: {brief.brand_name}. Audience: {brief.audience}. Tone: {brief.tone}.\n"
        "Never include styling words, CSS, hex codes, or placeholder lorem ipsum.\n"
        f"{anti_hallucination}"
        f"Respond ONLY with valid JSON matching this schema:\n{schema}"
    )
    messages = [
        {"role": "system", "content": sys_msg},
        {"role": "user", "content": f"Section: {sec.type}\nBrief: {clean_prompt}"},
    ]

    last_err = ""
    for attempt in range(2):
        try:
            raw = raw_chat_completion(
                messages,
                tier="tier1",
                temperature=0.35,
                max_tokens=900,
                response_format={"type": "json_schema", "json_schema": {"name": f"{sec.type}_content", "schema": schema}},
                seed=seed + attempt,
            )
            data = extract_best_json(raw)
            if not data:
                raise ValueError("Empty or invalid JSON from LLM")
            if sec.type in ("testimonials", "logos", "pricing") and not has_proof:
                data["is_placeholder"] = True
                if sec.type == "pricing" and isinstance(data.get("tiers"), list):
                    for tier in data["tiers"]:
                        if isinstance(tier, dict):
                            tier["price"] = "TBD"
                            tier["period"] = ""
            validated = variant.content_schema.model_validate(data)
            return validated.model_dump(), None
        except Exception as exc:
            last_err = str(exc)
            messages.append({"role": "user", "content": f"Previous JSON failed validation ({last_err}). Fix and return valid JSON only."})

    warning = f"Section '{sec.id}' ({sec.type}) used fallback content after retry failure: {last_err}"
    logger.warning(warning)
    return _fallback_section_content(sec.type, brief, has_proof), warning


def _map_image_category(brief: BriefSpec, query: str) -> str:
    low = f"{brief.industry} {brief.brand_name} {query}".lower()
    if any(k in low for k in ("coffee", "cafe", "bakery", "roastery")):
        return "coffee_shop"
    if any(k in low for k in ("restaurant", "bistro", "food", "dining")):
        return "restaurant"
    if any(k in low for k in ("skincare", "botanical", "wellness", "spa", "yoga", "serum")):
        return "wellness"
    if any(k in low for k in ("fitness", "gym", "workout")):
        return "fitness"
    if any(k in low for k in ("real estate", "architecture", "interior", "home")):
        return "real_estate"
    if any(k in low for k in ("law", "legal", "attorney")):
        return "law_firm"
    return {
        "store": "ecommerce",
        "saas": "saas_tech",
        "agency": "agency",
        "portfolio": "portfolio",
        "local": "agency",
    }.get(brief.industry, "saas_tech")


def populate_section_assets(
    sections: List[SectionSpec],
    brief: BriefSpec,
    pexels: Optional[PexelsClient] = None,
    seed: int = 0,
) -> Tuple[List[SectionSpec], List[str]]:
    """Stage 5: Fetch per-slot Pexels images, falling back to curated stock URLs or local SVG (R16)."""
    client = pexels or PexelsClient()
    warnings: List[str] = []
    pexels_warned = False
    slot_idx = seed

    def _fetch_or_placeholder(query: str) -> str:
        nonlocal pexels_warned, slot_idx
        slot_idx += 1
        if not client.is_available:
            if not pexels_warned:
                warnings.append("Pexels API key not set; using curated stock photography.")
                pexels_warned = True
            return get_fallback_url(_map_image_category(brief, query), slot_idx) or _DEFAULT_PLACEHOLDER_IMG
        photos = client.search_photos(query, per_page=3, min_width=800, orientation="landscape")
        if photos:
            return photos[0]["src"]
        return get_fallback_url(_map_image_category(brief, query), slot_idx) or _DEFAULT_PLACEHOLDER_IMG

    for sec in sections:
        if sec.type == "hero":
            sec.assets["hero"] = _fetch_or_placeholder(f"{brief.industry} {brief.brand_name}")
        elif sec.type == "products":
            for idx, item in enumerate(sec.content.get("items") or []):
                name = item.get("name") or brief.industry
                sec.assets[f"product_{idx}"] = _fetch_or_placeholder(f"{name} {brief.industry}")
        elif sec.type == "gallery":
            for idx, item in enumerate(sec.content.get("items") or []):
                title = item.get("title") or brief.industry
                sec.assets[f"gallery_{idx}"] = _fetch_or_placeholder(f"{title} {brief.industry}")

    return sections, warnings
