"""Deterministic PageSpec -> CanvasNode compiler with strict node-type validation."""
from __future__ import annotations

import logging
from typing import Any, Dict, List

from core.site_architect.page_spec import PageSpec, SectionSpec
from core.site_architect.section_registry import get_variant

logger = logging.getLogger(__name__)

# Must stay in sync with apps/sovereign-studio/server/ast-engine.js validTags
VALID_CANVAS_NODE_TYPES = frozenset({
    "div", "section", "main", "header", "footer", "nav",
    "h1", "h2", "h3", "h4", "h5", "h6",
    "p", "span", "a", "button", "img",
    "ul", "ol", "li",
    "article", "aside", "figure", "figcaption",
    "form", "input", "label", "textarea", "select", "option",
    "motiondiv", "motionsection",
})


class UnknownNodeTypeError(ValueError):
    """Raised when a compiled CanvasNode uses an unsupported node type."""


def validate_canvas_tree(node: Dict[str, Any]) -> None:
    """Recursively verify every CanvasNode type is supported; raise & log on unknown."""
    if not isinstance(node, dict) or "type" not in node:
        logger.error("Invalid CanvasNode structure: %r", node)
        raise UnknownNodeTypeError("CanvasNode must be a dict with a 'type' key")

    node_type = str(node["type"]).lower()
    if node_type not in VALID_CANVAS_NODE_TYPES:
        logger.error("Unknown CanvasNode type encountered: %r", node["type"])
        raise UnknownNodeTypeError(f"Unsupported CanvasNode type: {node['type']}")

    for child in node.get("children") or []:
        if isinstance(child, dict):
            validate_canvas_tree(child)


def _derive_nav_links(sections: List[SectionSpec]) -> List[Dict[str, str]]:
    """Build anchor nav links from planned body sections (never hardcoded sample labels)."""
    label_map = {
        "features": "Features",
        "products": "Products",
        "gallery": "Gallery",
        "pricing": "Pricing",
        "testimonials": "Testimonials",
        "faq": "FAQ",
        "logos": "Clients",
    }
    links: List[Dict[str, str]] = []
    for sec in sections:
        if sec.type in ("header", "footer", "hero", "cta", "contact"):
            continue
        label = label_map.get(sec.type, sec.type.capitalize())
        links.append({"label": label, "href": f"#{sec.id}"})
        if len(links) >= 4:
            break
    return links


def compile_page_spec(spec: PageSpec) -> Dict[str, Any]:
    """Deterministically compile a PageSpec into a validated CanvasNode tree."""
    nav_links = _derive_nav_links(spec.sections)
    children: List[Dict[str, Any]] = []

    for sec in spec.sections:
        variant = get_variant(sec.type, sec.variant)
        rendered = variant.render(sec, spec.theme, nav_links)
        validate_canvas_tree(rendered)
        children.append(rendered)

    root = {
        "type": "Div",
        "props": {
            "className": (
                f"min-h-screen w-full overflow-x-hidden "
                f"bg-[{spec.theme.bg}] text-[{spec.theme.text}] {spec.theme.font_body}"
            ),
        },
        "children": children,
    }
    validate_canvas_tree(root)
    return root
