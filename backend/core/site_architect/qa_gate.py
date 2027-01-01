"""QA Gate for Site Architect v2: checks and targeted per-section repair (R17)."""
from __future__ import annotations

import logging
import re
from typing import Any, List, Set, Tuple

from core.site_architect.page_spec import PageSpec, SectionSpec
from core.site_architect.pipeline import (
    INDUSTRY_RECIPES,
    _fallback_section_content,
    _prompt_has_social_proof,
    generate_section_content,
    strip_styling_instructions,
)
from core.site_architect.section_registry import _DEFAULT_PLACEHOLDER_IMG, get_variant

logger = logging.getLogger(__name__)

_LEAKED_STYLE_RE = re.compile(
    r"#[0-9A-Fa-f]{6}\b|\b(?:fraunces|space\s+mono|playfair\s+display|border-radius|rounded-full|pill\s+nav|0px)\b",
    re.IGNORECASE,
)


def _iter_strings(obj: Any) -> List[str]:
    out: List[str] = []
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            out.extend(_iter_strings(v))
    elif isinstance(obj, list):
        for v in obj:
            out.extend(_iter_strings(v))
    return out


def _check_section(
    sec: SectionSpec,
    valid_ids: Set[str],
    seen_headings: Set[str],
) -> List[str]:
    """Return a list of issue codes for a single section."""
    issues: List[str] = []
    c = sec.content or {}

    if sec.type == "header" and not str(c.get("brand") or "").strip():
        issues.append("empty_slot:brand")
    if sec.type == "hero" and not str(c.get("headline") or "").strip():
        issues.append("empty_slot:headline")
    if sec.type in ("features", "products", "gallery", "testimonials", "faq") and not (c.get("items") or []):
        issues.append("empty_slot:items")
    if sec.type == "pricing" and not (c.get("tiers") or []):
        issues.append("empty_slot:tiers")
    if sec.type == "logos" and not (c.get("logos") or []):
        issues.append("empty_slot:logos")

    heading = str(c.get("headline") or c.get("heading") or "").strip().lower()
    if heading:
        if heading in seen_headings:
            issues.append("duplicate_headline")
        seen_headings.add(heading)

    for text in _iter_strings(c):
        if _LEAKED_STYLE_RE.search(text):
            issues.append("leaked_styling_word")
            break

    if sec.type == "hero" and not sec.assets.get("hero"):
        issues.append("missing_image:hero")
    elif sec.type == "products":
        for idx in range(len(c.get("items") or [])):
            if not sec.assets.get(f"product_{idx}"):
                issues.append(f"missing_image:product_{idx}")
                break
    elif sec.type == "gallery":
        for idx in range(len(c.get("items") or [])):
            if not sec.assets.get(f"gallery_{idx}"):
                issues.append(f"missing_image:gallery_{idx}")
                break

    for key in ("cta_href", "cta_primary_href", "cta_secondary_href"):
        href = str(c.get(key) or "")
        if href.startswith("#") and href[1:] not in valid_ids:
            issues.append(f"broken_anchor:{key}")

    return issues


def _repair_deterministic(sec: SectionSpec, spec: PageSpec, valid_ids: Set[str]) -> None:
    """Fix anchors, missing images, and leaked styling words without touching other sections."""
    c = dict(sec.content or {})
    fallback_target = f"#{spec.sections[-1].id}" if spec.sections else "#"
    for sec_id in valid_ids:
        if "contact" in sec_id:
            fallback_target = f"#{sec_id}"
            break

    for key in ("cta_href", "cta_primary_href", "cta_secondary_href"):
        href = str(c.get(key) or "")
        if href.startswith("#") and href[1:] not in valid_ids:
            c[key] = fallback_target

    def _clean_obj(val: Any) -> Any:
        if isinstance(val, str):
            return _LEAKED_STYLE_RE.sub("", val).strip() or val
        if isinstance(val, dict):
            return {k: _clean_obj(v) for k, v in val.items()}
        if isinstance(val, list):
            return [_clean_obj(v) for v in val]
        return val

    sec.content = _clean_obj(c)

    if sec.type == "hero" and not sec.assets.get("hero"):
        sec.assets["hero"] = _DEFAULT_PLACEHOLDER_IMG
    elif sec.type == "products":
        for idx in range(len(sec.content.get("items") or [])):
            sec.assets.setdefault(f"product_{idx}", _DEFAULT_PLACEHOLDER_IMG)
    elif sec.type == "gallery":
        for idx in range(len(sec.content.get("items") or [])):
            sec.assets.setdefault(f"gallery_{idx}", _DEFAULT_PLACEHOLDER_IMG)


def run_qa_gate(spec: PageSpec, allow_llm_repair: bool = True) -> Tuple[PageSpec, List[str]]:
    """Run QA checks and repair only failing sections (at most twice), returning warnings (R17)."""
    warnings: List[str] = []
    present_types = {s.type for s in spec.sections}
    required = INDUSTRY_RECIPES.get(spec.brief.industry, INDUSTRY_RECIPES["general"])["required"]

    for req_type in required:
        if req_type not in present_types:
            # Append missing required section before footer
            variant = "footer-simple" if req_type == "footer" else None
            if variant is None:
                from core.site_architect.section_registry import list_variants
                variant = list_variants(req_type)[0].id
            new_sec = SectionSpec(
                id=f"sec-{req_type}-qa",
                type=req_type,
                variant=variant,
                content=_fallback_section_content(req_type, spec.brief, False),
            )
            insert_at = max(0, len(spec.sections) - 1) if spec.sections and spec.sections[-1].type == "footer" else len(spec.sections)
            spec.sections.insert(insert_at, new_sec)
            warnings.append(f"QA added missing required section '{req_type}'.")

    valid_ids = {s.id for s in spec.sections}
    seen_headings: Set[str] = set()
    clean_prompt = strip_styling_instructions(spec.prompt)

    for sec in spec.sections:
        prior_headings = set(seen_headings)
        issues = _check_section(sec, valid_ids, set(prior_headings))
        if not issues:
            _check_section(sec, valid_ids, seen_headings)
            continue

        for attempt in range(2):
            _repair_deterministic(sec, spec, valid_ids)
            issues = _check_section(sec, valid_ids, set(prior_headings))
            if not issues:
                break
            if allow_llm_repair and any(i.startswith(("empty_slot", "duplicate_headline")) for i in issues):
                new_content, _ = generate_section_content(sec, spec.brief, clean_prompt, seed=spec.seed + attempt + 10)
                sec.content = new_content

        # Final check after at most 2 repair attempts -> fallback placeholder + warning
        final_issues = _check_section(sec, valid_ids, set(prior_headings))
        if final_issues:
            has_proof = _prompt_has_social_proof(clean_prompt, sec.type)
            sec.content = _fallback_section_content(sec.type, spec.brief, has_proof)
            _repair_deterministic(sec, spec, valid_ids)
            get_variant(sec.type, sec.variant).content_schema.model_validate(sec.content)
            msg = f"QA replaced section '{sec.id}' ({sec.type}) with placeholder after issues: {', '.join(final_issues)}"
            logger.warning(msg)
            warnings.append(msg)
        _check_section(sec, valid_ids, seen_headings)

    return spec, warnings
