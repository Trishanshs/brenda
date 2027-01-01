"""Section Registry: schemas, variant metadata, and token-driven CanvasNode renderers."""
from __future__ import annotations

import base64
import logging
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple, Type

from pydantic import BaseModel, Field

from core.site_architect.page_spec import SectionSpec, SectionType, ThemeTokens

logger = logging.getLogger(__name__)


def _svg_data_uri(bg_hex: str, fg_hex: str) -> str:
    svg = (
        f"<svg xmlns='http://www.w3.org/2000/svg' width='800' height='600' viewBox='0 0 800 600'>"
        f"<rect width='800' height='600' fill='{bg_hex}'/>"
        f"<text x='50%' y='50%' dominant-baseline='middle' text-anchor='middle' "
        f"font-family='sans-serif' font-size='22' fill='{fg_hex}'>Image Placeholder</text></svg>"
    )
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


_DEFAULT_PLACEHOLDER_IMG = _svg_data_uri("#E5E0D8", "#57534E")


class UnknownSectionError(ValueError):
    """Raised when a section type or variant ID is not registered."""


# ---------------------------------------------------------------------------
# Per-section content schemas (R3, R12)
# ---------------------------------------------------------------------------


class HeaderContent(BaseModel):
    brand: str = "Studio"
    cta_label: str = "Contact"
    cta_href: str = "#contact"


class HeroContent(BaseModel):
    kicker: str = "Overview"
    headline: str
    subhead: str
    cta_primary: str = "Get Started"
    cta_primary_href: str = "#features"
    cta_secondary: str = "Learn More"
    cta_secondary_href: str = "#contact"
    featured_title: str = "Featured"
    featured_caption: str = ""


class LogoItem(BaseModel):
    name: str
    note: str = ""


class LogosContent(BaseModel):
    heading: str = "Trusted by teams"
    logos: List[LogoItem] = Field(default_factory=list)
    is_placeholder: bool = False


class FeatureItem(BaseModel):
    title: str
    description: str
    tag: str = ""


class FeaturesContent(BaseModel):
    heading: str = "Capabilities"
    subhead: str = ""
    items: List[FeatureItem] = Field(default_factory=list)


class ProductItem(BaseModel):
    name: str
    price: str = "Price upon request"
    description: str = ""
    badge: str = ""


class ProductsContent(BaseModel):
    heading: str = "Products"
    subhead: str = ""
    items: List[ProductItem] = Field(default_factory=list)


class GalleryItem(BaseModel):
    title: str
    caption: str = ""


class GalleryContent(BaseModel):
    heading: str = "Gallery"
    subhead: str = ""
    items: List[GalleryItem] = Field(default_factory=list)


class TestimonialItem(BaseModel):
    quote: str
    author: str
    role: str = ""


class TestimonialsContent(BaseModel):
    heading: str = "Client Feedback"
    items: List[TestimonialItem] = Field(default_factory=list)
    is_placeholder: bool = False


class PricingTier(BaseModel):
    name: str
    price: str
    period: str = "/month"
    description: str = ""
    features: List[str] = Field(default_factory=list)
    cta_label: str = "Choose Plan"
    highlighted: bool = False


class PricingContent(BaseModel):
    heading: str = "Pricing"
    subhead: str = ""
    tiers: List[PricingTier] = Field(default_factory=list)
    is_placeholder: bool = False


class FaqItem(BaseModel):
    question: str
    answer: str


class FaqContent(BaseModel):
    heading: str = "Frequently Asked Questions"
    items: List[FaqItem] = Field(default_factory=list)


class CtaContent(BaseModel):
    kicker: str = "Next Step"
    headline: str
    subhead: str
    cta_label: str = "Get in Touch"
    cta_href: str = "#contact"


class ContactContent(BaseModel):
    heading: str = "Contact"
    subhead: str = "Send a note and we will respond promptly."
    email: str = "hello@example.com"
    location: str = ""
    submit_label: str = "Send Message"


class FooterContent(BaseModel):
    brand: str = "Studio"
    tagline: str = ""
    copyright: str = ""


# ---------------------------------------------------------------------------
# Registry structure
# ---------------------------------------------------------------------------

RenderFn = Callable[[SectionSpec, ThemeTokens, List[Dict[str, str]]], Dict[str, Any]]


@dataclass(frozen=True)
class SectionVariant:
    id: str
    type: SectionType
    content_schema: Type[BaseModel]
    suitable_industries: Tuple[str, ...]
    render: RenderFn


_REGISTRY: Dict[Tuple[str, str], SectionVariant] = {}


def register_variant(variant: SectionVariant) -> SectionVariant:
    _REGISTRY[(variant.type, variant.id)] = variant
    return variant


def get_variant(section_type: str, variant_id: str) -> SectionVariant:
    key = (section_type, variant_id)
    if key not in _REGISTRY:
        logger.error("Unknown section or variant requested: type=%r variant=%r", section_type, variant_id)
        raise UnknownSectionError(f"Unknown section type/variant: {section_type}/{variant_id}")
    return _REGISTRY[key]


def list_variants(section_type: Optional[str] = None) -> List[SectionVariant]:
    if section_type is None:
        return list(_REGISTRY.values())
    return [v for (t, _), v in _REGISTRY.items() if t == section_type]


# ---------------------------------------------------------------------------
# Shared responsive / token helpers
# ---------------------------------------------------------------------------


def _container_cls(t: ThemeTokens, extra: str = "") -> str:
    return f"w-full max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 {t.spacing_section} {extra}".strip()


def _card_cls(t: ThemeTokens, extra: str = "") -> str:
    return f"bg-[{t.surface}] border border-[{t.border}] {t.radius_card} p-6 min-w-0 {extra}".strip()


def _btn_primary_cls(t: ThemeTokens) -> str:
    return (
        f"inline-flex items-center justify-center bg-[{t.accent}] text-[{t.accent_text}] "
        f"px-5 py-2.5 text-sm font-medium {t.radius_btn} hover:opacity-90 transition-opacity"
    )


def _btn_secondary_cls(t: ThemeTokens) -> str:
    return (
        f"inline-flex items-center justify-center border border-[{t.border}] text-[{t.text}] "
        f"px-5 py-2.5 text-sm font-medium {t.radius_btn} hover:border-[{t.accent}] transition-colors"
    )


def _asset(sec: SectionSpec, key: str, t: Optional[ThemeTokens] = None) -> str:
    val = sec.assets.get(key)
    if val and val != _DEFAULT_PLACEHOLDER_IMG:
        return val
    if t is not None:
        return _svg_data_uri(t.bg, t.muted)
    return _DEFAULT_PLACEHOLDER_IMG


# ---------------------------------------------------------------------------
# Phase 1: One responsive variant per section type (12 total)
# ---------------------------------------------------------------------------


def _render_header(sec: SectionSpec, t: ThemeTokens, nav_links: List[Dict[str, str]]) -> Dict[str, Any]:
    c = HeaderContent.model_validate(sec.content)
    links = [
        {
            "type": "A",
            "props": {
                "href": item["href"],
                "className": f"text-xs sm:text-sm font-medium text-[{t.text}] hover:text-[{t.accent}] transition-colors whitespace-nowrap",
            },
            "content": item["label"],
        }
        for item in nav_links
    ]
    links.append({
        "type": "A",
        "props": {
            "href": c.cta_href,
            "className": f"bg-[{t.accent}] text-[{t.accent_text}] px-4 py-1.5 text-xs sm:text-sm font-medium {t.radius_btn} whitespace-nowrap",
        },
        "content": c.cta_label,
    })
    return {
        "type": "Header",
        "props": {
            "id": sec.id,
            "className": f"w-full border-b border-[{t.border}] bg-[{t.bg}]",
        },
        "children": [
            {
                "type": "Div",
                "props": {"className": "max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex flex-wrap items-center justify-between gap-4"},
                "children": [
                    {
                        "type": "Span",
                        "props": {"className": f"text-lg font-bold tracking-tight {t.font_display} text-[{t.text}]"},
                        "content": c.brand,
                    },
                    {
                        "type": "Nav",
                        "props": {
                            "className": f"flex flex-wrap items-center gap-4 sm:gap-6 px-4 py-2 border border-[{t.border}] bg-[{t.surface}] {t.radius_nav}",
                        },
                        "children": links,
                    },
                ],
            }
        ],
    }


def _render_hero_split(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = HeroContent.model_validate(sec.content)
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t, "grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-center")},
                "children": [
                    {
                        "type": "Div",
                        "props": {"className": "lg:col-span-7 flex flex-col items-start gap-5 min-w-0"},
                        "children": [
                            {"type": "Span", "props": {"className": f"text-xs uppercase tracking-widest font-semibold text-[{t.accent}]"}, "content": c.kicker},
                            {"type": "H1", "props": {"className": f"text-4xl sm:text-5xl lg:text-6xl font-semibold tracking-tight leading-[1.06] {t.font_display} break-words"}, "content": c.headline},
                            {"type": "P", "props": {"className": f"text-base sm:text-lg max-w-xl text-[{t.muted}] leading-relaxed"}, "content": c.subhead},
                            {
                                "type": "Div",
                                "props": {"className": "flex flex-wrap items-center gap-3 pt-2"},
                                "children": [
                                    {"type": "A", "props": {"href": c.cta_primary_href, "className": _btn_primary_cls(t)}, "content": c.cta_primary},
                                    {"type": "A", "props": {"href": c.cta_secondary_href, "className": _btn_secondary_cls(t)}, "content": c.cta_secondary},
                                ],
                            },
                        ],
                    },
                    {
                        "type": "Div",
                        "props": {"className": f"lg:col-span-5 {_card_cls(t, 'p-4')}"},
                        "children": [
                            {
                                "type": "Img",
                                "props": {
                                    "src": _asset(sec, "hero", t),
                                    "alt": c.featured_title,
                                    "className": f"w-full h-64 sm:h-80 object-cover {t.radius_card} mb-4",
                                },
                            },
                            {
                                "type": "Div",
                                "props": {"className": "flex flex-wrap items-center justify-between gap-2 px-1"},
                                "children": [
                                    {"type": "H3", "props": {"className": f"text-base font-semibold {t.font_display}"}, "content": c.featured_title},
                                    {"type": "Span", "props": {"className": f"text-xs text-[{t.muted}]"}, "content": c.featured_caption},
                                ],
                            },
                        ],
                    },
                ],
            }
        ],
    }


def _render_logos(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = LogosContent.model_validate(sec.content)
    items = [
        {
            "type": "Div",
            "props": {"className": f"border border-[{t.border}] bg-[{t.surface}] {t.radius_card} px-4 py-3 text-center text-sm font-medium text-[{t.muted}]"},
            "content": f"{logo.name} (Placeholder)" if c.is_placeholder and "placeholder" not in logo.name.lower() else logo.name,
        }
        for logo in c.logos
    ]
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": "w-full max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-10"},
                "children": [
                    {"type": "P", "props": {"className": f"text-xs uppercase tracking-widest text-center text-[{t.muted}] mb-6"}, "content": c.heading},
                    {"type": "Div", "props": {"className": "flex flex-wrap justify-center gap-4 items-center"}, "children": items},
                ],
            }
        ],
    }


def _render_features(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = FeaturesContent.model_validate(sec.content)
    cards = []
    for idx, item in enumerate(c.items, start=1):
        children = [
            {"type": "Span", "props": {"className": f"text-xs font-semibold tracking-widest text-[{t.accent}]"}, "content": item.tag or f"0{idx}"},
            {"type": "H3", "props": {"className": f"text-lg font-semibold {t.font_display}"}, "content": item.title},
            {"type": "P", "props": {"className": f"text-sm text-[{t.muted}] leading-relaxed"}, "content": item.description},
        ]
        cards.append({"type": "Div", "props": {"className": _card_cls(t, "flex flex-col gap-3")}, "children": children})
    header_children = [{"type": "H2", "props": {"className": f"text-2xl sm:text-3xl font-semibold tracking-tight {t.font_display}"}, "content": c.heading}]
    if c.subhead:
        header_children.append({"type": "P", "props": {"className": f"text-base text-[{t.muted}] max-w-2xl mt-2"}, "content": c.subhead})
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t)},
                "children": [
                    {"type": "Div", "props": {"className": "mb-10"}, "children": header_children},
                    {"type": "Div", "props": {"className": "grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6"}, "children": cards},
                ],
            }
        ],
    }


def _render_products(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = ProductsContent.model_validate(sec.content)
    cards = []
    for idx, item in enumerate(c.items):
        img_url = _asset(sec, f"product_{idx}", t)
        cards.append({
            "type": "Div",
            "props": {"className": _card_cls(t, "p-4 flex flex-col gap-4")},
            "children": [
                {"type": "Img", "props": {"src": img_url, "alt": item.name, "className": f"w-full h-52 object-cover {t.radius_card}"}},
                {
                    "type": "Div",
                    "props": {"className": "flex items-baseline justify-between gap-2"},
                    "children": [
                        {"type": "H3", "props": {"className": f"text-lg font-semibold {t.font_display}"}, "content": item.name},
                        {"type": "Span", "props": {"className": f"text-sm font-medium text-[{t.accent}] whitespace-nowrap"}, "content": item.price},
                    ],
                },
                {"type": "P", "props": {"className": f"text-sm text-[{t.muted}] leading-relaxed"}, "content": item.description},
            ],
        })
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t)},
                "children": [
                    {"type": "H2", "props": {"className": f"text-2xl sm:text-3xl font-semibold tracking-tight mb-8 {t.font_display}"}, "content": c.heading},
                    {"type": "Div", "props": {"className": "grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6"}, "children": cards},
                ],
            }
        ],
    }


def _render_gallery(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = GalleryContent.model_validate(sec.content)
    tiles = []
    for idx, item in enumerate(c.items):
        tiles.append({
            "type": "Figure",
            "props": {"className": _card_cls(t, "p-3 flex flex-col gap-3")},
            "children": [
                {"type": "Img", "props": {"src": _asset(sec, f"gallery_{idx}", t), "alt": item.title, "className": f"w-full h-56 object-cover {t.radius_card}"}},
                {
                    "type": "Figcaption",
                    "props": {"className": "px-1"},
                    "children": [
                        {"type": "Span", "props": {"className": f"block text-sm font-semibold {t.font_display}"}, "content": item.title},
                        {"type": "Span", "props": {"className": f"block text-xs text-[{t.muted}] mt-0.5"}, "content": item.caption},
                    ],
                },
            ],
        })
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t)},
                "children": [
                    {"type": "H2", "props": {"className": f"text-2xl sm:text-3xl font-semibold tracking-tight mb-8 {t.font_display}"}, "content": c.heading},
                    {"type": "Div", "props": {"className": "grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6"}, "children": tiles},
                ],
            }
        ],
    }


def _render_testimonials(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = TestimonialsContent.model_validate(sec.content)
    cards = []
    for item in c.items:
        author_label = f"{item.author} — {item.role}" if item.role else item.author
        if c.is_placeholder and "placeholder" not in author_label.lower():
            author_label = f"{author_label} (Sample Placeholder)"
        cards.append({
            "type": "Div",
            "props": {"className": _card_cls(t, "flex flex-col justify-between gap-4")},
            "children": [
                {"type": "P", "props": {"className": f"text-sm sm:text-base text-[{t.text}] leading-relaxed"}, "content": f"\"{item.quote}\""},
                {"type": "Span", "props": {"className": f"text-xs font-medium text-[{t.muted}]"}, "content": author_label},
            ],
        })
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t)},
                "children": [
                    {"type": "H2", "props": {"className": f"text-2xl sm:text-3xl font-semibold tracking-tight mb-8 {t.font_display}"}, "content": c.heading},
                    {"type": "Div", "props": {"className": "grid grid-cols-1 md:grid-cols-3 gap-6"}, "children": cards},
                ],
            }
        ],
    }


def _render_pricing(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = PricingContent.model_validate(sec.content)
    tier_nodes = []
    for tier in c.tiers:
        border_cls = f"border-[{t.accent}]" if tier.highlighted else f"border-[{t.border}]"
        feat_nodes = [
            {"type": "Li", "props": {"className": f"text-sm text-[{t.muted}]"}, "content": f"• {f}"}
            for f in tier.features
        ]
        period = tier.period if tier.period and tier.period not in tier.price else ""
        price_display = f"{tier.price} {period}".strip()
        if c.is_placeholder and "placeholder" not in price_display.lower():
            price_display = f"{price_display} (Placeholder)"
        tier_nodes.append({
            "type": "Div",
            "props": {"className": f"bg-[{t.surface}] border {border_cls} {t.radius_card} p-6 flex flex-col justify-between gap-6 min-w-0"},
            "children": [
                {
                    "type": "Div",
                    "props": {"className": "flex flex-col gap-2"},
                    "children": [
                        {"type": "H3", "props": {"className": f"text-lg font-semibold {t.font_display}"}, "content": tier.name},
                        {"type": "Span", "props": {"className": f"text-2xl font-bold text-[{t.text}]"}, "content": price_display},
                        {"type": "P", "props": {"className": f"text-sm text-[{t.muted}]"}, "content": tier.description},
                    ],
                },
                {"type": "Ul", "props": {"className": "flex flex-col gap-2"}, "children": feat_nodes},
                {"type": "A", "props": {"href": "#contact", "className": _btn_primary_cls(t) if tier.highlighted else _btn_secondary_cls(t)}, "content": tier.cta_label},
            ],
        })
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t)},
                "children": [
                    {"type": "H2", "props": {"className": f"text-2xl sm:text-3xl font-semibold tracking-tight mb-8 {t.font_display}"}, "content": c.heading},
                    {"type": "Div", "props": {"className": "grid grid-cols-1 md:grid-cols-3 gap-6"}, "children": tier_nodes},
                ],
            }
        ],
    }


def _render_faq(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = FaqContent.model_validate(sec.content)
    items = [
        {
            "type": "Div",
            "props": {"className": _card_cls(t, "flex flex-col gap-2")},
            "children": [
                {"type": "H3", "props": {"className": f"text-base font-semibold {t.font_display}"}, "content": item.question},
                {"type": "P", "props": {"className": f"text-sm text-[{t.muted}] leading-relaxed"}, "content": item.answer},
            ],
        }
        for item in c.items
    ]
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t)},
                "children": [
                    {"type": "H2", "props": {"className": f"text-2xl sm:text-3xl font-semibold tracking-tight mb-8 {t.font_display}"}, "content": c.heading},
                    {"type": "Div", "props": {"className": "grid grid-cols-1 md:grid-cols-2 gap-6"}, "children": items},
                ],
            }
        ],
    }


def _render_cta(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = CtaContent.model_validate(sec.content)
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t)},
                "children": [
                    {
                        "type": "Div",
                        "props": {"className": _card_cls(t, "p-8 sm:p-12 flex flex-col md:flex-row items-start md:items-center justify-between gap-6")},
                        "children": [
                            {
                                "type": "Div",
                                "props": {"className": "flex flex-col gap-2 max-w-xl"},
                                "children": [
                                    {"type": "Span", "props": {"className": f"text-xs uppercase tracking-widest font-semibold text-[{t.accent}]"}, "content": c.kicker},
                                    {"type": "H2", "props": {"className": f"text-2xl sm:text-3xl font-semibold tracking-tight {t.font_display}"}, "content": c.headline},
                                    {"type": "P", "props": {"className": f"text-sm sm:text-base text-[{t.muted}]"}, "content": c.subhead},
                                ],
                            },
                            {"type": "A", "props": {"href": c.cta_href, "className": _btn_primary_cls(t)}, "content": c.cta_label},
                        ],
                    }
                ],
            }
        ],
    }


def _render_contact(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = ContactContent.model_validate(sec.content)
    info_children = [
        {"type": "H2", "props": {"className": f"text-2xl sm:text-3xl font-semibold tracking-tight {t.font_display}"}, "content": c.heading},
        {"type": "P", "props": {"className": f"text-sm sm:text-base text-[{t.muted}]"}, "content": c.subhead},
        {"type": "P", "props": {"className": f"text-sm font-medium text-[{t.text}]"}, "content": c.email},
    ]
    if c.location:
        info_children.append({"type": "P", "props": {"className": f"text-sm text-[{t.muted}]"}, "content": c.location})
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t, "grid grid-cols-1 md:grid-cols-2 gap-8 items-start")},
                "children": [
                    {"type": "Div", "props": {"className": "flex flex-col gap-3"}, "children": info_children},
                    {
                        "type": "Form",
                        "props": {"className": _card_cls(t, "flex flex-col gap-4")},
                        "children": [
                            {"type": "Label", "props": {"className": "text-xs font-medium"}, "content": "Email"},
                            {"type": "Input", "props": {"type": "email", "placeholder": "you@company.com", "className": f"w-full border border-[{t.border}] bg-[{t.bg}] {t.radius_btn} px-3 py-2 text-sm"}},
                            {"type": "Label", "props": {"className": "text-xs font-medium"}, "content": "Message"},
                            {"type": "Textarea", "props": {"rows": "3", "placeholder": "Tell us what you need...", "className": f"w-full border border-[{t.border}] bg-[{t.bg}] {t.radius_btn} px-3 py-2 text-sm"}},
                            {"type": "Button", "props": {"type": "submit", "className": _btn_primary_cls(t)}, "content": c.submit_label},
                        ],
                    },
                ],
            }
        ],
    }


def _render_footer(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = FooterContent.model_validate(sec.content)
    right = c.copyright or f"© {c.brand}"
    return {
        "type": "Footer",
        "props": {"id": sec.id, "className": "w-full"},
        "children": [
            {
                "type": "Div",
                "props": {"className": "max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-10 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 text-xs"},
                "children": [
                    {"type": "Span", "props": {"className": f"font-semibold text-sm {t.font_display}"}, "content": c.brand},
                    {"type": "Span", "props": {"className": f"text-[{t.muted}]"}, "content": c.tagline or right},
                ],
            }
        ],
    }


def _render_hero_centered(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = HeroContent.model_validate(sec.content)
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t, "flex flex-col items-center text-center gap-6")},
                "children": [
                    {"type": "Span", "props": {"className": f"text-xs uppercase tracking-widest font-semibold text-[{t.accent}]"}, "content": c.kicker},
                    {"type": "H1", "props": {"className": f"text-4xl sm:text-5xl lg:text-6xl font-semibold tracking-tight leading-[1.06] max-w-3xl {t.font_display} break-words"}, "content": c.headline},
                    {"type": "P", "props": {"className": f"text-base sm:text-lg max-w-2xl text-[{t.muted}] leading-relaxed"}, "content": c.subhead},
                    {
                        "type": "Div",
                        "props": {"className": "flex flex-wrap items-center justify-center gap-3 pt-1"},
                        "children": [
                            {"type": "A", "props": {"href": c.cta_primary_href, "className": _btn_primary_cls(t)}, "content": c.cta_primary},
                            {"type": "A", "props": {"href": c.cta_secondary_href, "className": _btn_secondary_cls(t)}, "content": c.cta_secondary},
                        ],
                    },
                    {
                        "type": "Div",
                        "props": {"className": f"w-full max-w-4xl mt-4 {_card_cls(t, 'p-3')}"},
                        "children": [
                            {"type": "Img", "props": {"src": _asset(sec, "hero", t), "alt": c.featured_title, "className": f"w-full h-64 sm:h-96 object-cover {t.radius_card}"}},
                        ],
                    },
                ],
            }
        ],
    }


def _render_hero_editorial(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = HeroContent.model_validate(sec.content)
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t, "flex flex-col gap-10")},
                "children": [
                    {
                        "type": "Div",
                        "props": {"className": "flex flex-col gap-4 max-w-4xl"},
                        "children": [
                            {"type": "Span", "props": {"className": f"text-xs uppercase tracking-widest font-semibold text-[{t.accent}]"}, "content": c.kicker},
                            {"type": "H1", "props": {"className": f"text-4xl sm:text-6xl lg:text-7xl font-semibold tracking-tight leading-[1.03] {t.font_display} break-words"}, "content": c.headline},
                        ],
                    },
                    {
                        "type": "Div",
                        "props": {"className": "grid grid-cols-1 md:grid-cols-12 gap-8 items-center"},
                        "children": [
                            {
                                "type": "Div",
                                "props": {"className": "md:col-span-5 flex flex-col items-start gap-5"},
                                "children": [
                                    {"type": "P", "props": {"className": f"text-base text-[{t.muted}] leading-relaxed"}, "content": c.subhead},
                                    {"type": "A", "props": {"href": c.cta_primary_href, "className": _btn_primary_cls(t)}, "content": c.cta_primary},
                                ],
                            },
                            {
                                "type": "Div",
                                "props": {"className": "md:col-span-7"},
                                "children": [
                                    {"type": "Img", "props": {"src": _asset(sec, "hero", t), "alt": c.featured_title, "className": f"w-full h-64 sm:h-80 object-cover {t.radius_card} border border-[{t.border}]"}},
                                ],
                            },
                        ],
                    },
                ],
            }
        ],
    }


def _render_features_list(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = FeaturesContent.model_validate(sec.content)
    rows = [
        {
            "type": "Div",
            "props": {"className": f"py-5 border-b border-[{t.border}] flex flex-col sm:flex-row sm:items-baseline gap-2 sm:gap-6"},
            "children": [
                {"type": "Span", "props": {"className": f"text-xs font-semibold tracking-widest text-[{t.accent}] shrink-0"}, "content": item.tag or f"0{idx}"},
                {
                    "type": "Div",
                    "props": {"className": "flex flex-col gap-1 min-w-0"},
                    "children": [
                        {"type": "H3", "props": {"className": f"text-lg font-semibold {t.font_display}"}, "content": item.title},
                        {"type": "P", "props": {"className": f"text-sm text-[{t.muted}] leading-relaxed"}, "content": item.description},
                    ],
                },
            ],
        }
        for idx, item in enumerate(c.items, start=1)
    ]
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t, "grid grid-cols-1 lg:grid-cols-12 gap-8 items-start")},
                "children": [
                    {
                        "type": "Div",
                        "props": {"className": "lg:col-span-4 flex flex-col gap-3"},
                        "children": [
                            {"type": "H2", "props": {"className": f"text-2xl sm:text-3xl font-semibold tracking-tight {t.font_display}"}, "content": c.heading},
                            {"type": "P", "props": {"className": f"text-sm text-[{t.muted}]"}, "content": c.subhead or "Key capabilities and workflow pillars."},
                        ],
                    },
                    {"type": "Div", "props": {"className": f"lg:col-span-8 border-t border-[{t.border}]"}, "children": rows},
                ],
            }
        ],
    }


def _render_features_bento(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = FeaturesContent.model_validate(sec.content)
    cards = []
    for idx, item in enumerate(c.items):
        span_cls = "md:col-span-2" if idx == 0 else ""
        cards.append({
            "type": "Div",
            "props": {"className": _card_cls(t, f"flex flex-col justify-between gap-4 {span_cls}")},
            "children": [
                {"type": "Span", "props": {"className": f"text-xs uppercase tracking-widest font-semibold text-[{t.accent}]"}, "content": item.tag or f"0{idx + 1}"},
                {"type": "H3", "props": {"className": f"text-xl font-semibold {t.font_display}"}, "content": item.title},
                {"type": "P", "props": {"className": f"text-sm text-[{t.muted}] leading-relaxed"}, "content": item.description},
            ],
        })
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t)},
                "children": [
                    {"type": "H2", "props": {"className": f"text-2xl sm:text-3xl font-semibold tracking-tight mb-8 {t.font_display}"}, "content": c.heading},
                    {"type": "Div", "props": {"className": "grid grid-cols-1 md:grid-cols-3 gap-6"}, "children": cards},
                ],
            }
        ],
    }


def _render_products_showcase(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = ProductsContent.model_validate(sec.content)
    rows = []
    for idx, item in enumerate(c.items):
        img_url = _asset(sec, f"product_{idx}", t)
        rows.append({
            "type": "Div",
            "props": {"className": _card_cls(t, "p-5 grid grid-cols-1 md:grid-cols-12 gap-6 items-center")},
            "children": [
                {"type": "Img", "props": {"src": img_url, "alt": item.name, "className": f"md:col-span-5 w-full h-56 object-cover {t.radius_card}"}},
                {
                    "type": "Div",
                    "props": {"className": "md:col-span-7 flex flex-col gap-3"},
                    "children": [
                        {"type": "Span", "props": {"className": f"text-xs uppercase tracking-widest font-semibold text-[{t.accent}]"}, "content": item.badge or f"Item 0{idx + 1}"},
                        {"type": "H3", "props": {"className": f"text-xl font-semibold {t.font_display}"}, "content": item.name},
                        {"type": "P", "props": {"className": f"text-sm text-[{t.muted}] leading-relaxed"}, "content": item.description},
                        {"type": "Span", "props": {"className": f"text-base font-semibold text-[{t.text}]"}, "content": item.price},
                    ],
                },
            ],
        })
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t)},
                "children": [
                    {"type": "H2", "props": {"className": f"text-2xl sm:text-3xl font-semibold tracking-tight mb-8 {t.font_display}"}, "content": c.heading},
                    {"type": "Div", "props": {"className": "flex flex-col gap-6"}, "children": rows},
                ],
            }
        ],
    }


def _render_products_catalog(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = ProductsContent.model_validate(sec.content)
    cards = [
        {
            "type": "Div",
            "props": {"className": _card_cls(t, "p-5 flex flex-col gap-4")},
            "children": [
                {"type": "Img", "props": {"src": _asset(sec, f"product_{idx}", t), "alt": item.name, "className": f"w-full h-60 object-cover {t.radius_card}"}},
                {
                    "type": "Div",
                    "props": {"className": "flex items-center justify-between gap-2"},
                    "children": [
                        {"type": "H3", "props": {"className": f"text-lg font-semibold {t.font_display}"}, "content": item.name},
                        {"type": "Span", "props": {"className": f"px-2.5 py-0.5 text-xs font-medium bg-[{t.bg}] border border-[{t.border}] {t.radius_btn}"}, "content": item.price},
                    ],
                },
                {"type": "P", "props": {"className": f"text-sm text-[{t.muted}] leading-relaxed"}, "content": item.description},
            ],
        }
        for idx, item in enumerate(c.items)
    ]
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t)},
                "children": [
                    {"type": "H2", "props": {"className": f"text-2xl sm:text-3xl font-semibold tracking-tight mb-8 {t.font_display}"}, "content": c.heading},
                    {"type": "Div", "props": {"className": "grid grid-cols-1 md:grid-cols-2 gap-6"}, "children": cards},
                ],
            }
        ],
    }


def _render_header_minimal(sec: SectionSpec, t: ThemeTokens, nav_links: List[Dict[str, str]]) -> Dict[str, Any]:
    c = HeaderContent.model_validate(sec.content)
    links = [
        {
            "type": "A",
            "props": {
                "href": item["href"],
                "className": f"text-sm font-medium text-[{t.muted}] hover:text-[{t.text}] transition-colors whitespace-nowrap",
            },
            "content": item["label"],
        }
        for item in nav_links
    ]
    return {
        "type": "Header",
        "props": {"id": sec.id, "className": f"w-full bg-[{t.bg}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": "max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-5 flex flex-wrap items-center justify-between gap-4"},
                "children": [
                    {"type": "Span", "props": {"className": f"text-xl font-bold tracking-tight {t.font_display} text-[{t.text}]"}, "content": c.brand},
                    {"type": "Nav", "props": {"className": "flex flex-wrap items-center gap-6"}, "children": links},
                    {"type": "A", "props": {"href": c.cta_href, "className": _btn_primary_cls(t)}, "content": c.cta_label},
                ],
            }
        ],
    }


def _render_header_centered(sec: SectionSpec, t: ThemeTokens, nav_links: List[Dict[str, str]]) -> Dict[str, Any]:
    c = HeaderContent.model_validate(sec.content)
    links = [
        {
            "type": "A",
            "props": {
                "href": item["href"],
                "className": f"text-xs sm:text-sm uppercase tracking-wider font-medium text-[{t.text}] hover:text-[{t.accent}] transition-colors whitespace-nowrap",
            },
            "content": item["label"],
        }
        for item in nav_links
    ]
    return {
        "type": "Header",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}] bg-[{t.surface}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": "max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-5 flex flex-col sm:flex-row items-center justify-between gap-4"},
                "children": [
                    {"type": "Nav", "props": {"className": "flex flex-wrap items-center gap-5"}, "children": links},
                    {"type": "Span", "props": {"className": f"text-xl font-bold tracking-tight {t.font_display} text-[{t.text}]"}, "content": c.brand},
                    {"type": "A", "props": {"href": c.cta_href, "className": _btn_secondary_cls(t)}, "content": c.cta_label},
                ],
            }
        ],
    }


def _render_hero_poster(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = HeroContent.model_validate(sec.content)
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t)},
                "children": [
                    {
                        "type": "Div",
                        "props": {"className": f"bg-[{t.surface}] border-2 border-[{t.accent}] {t.radius_card} p-6 sm:p-10 lg:p-14 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center"},
                        "children": [
                            {
                                "type": "Div",
                                "props": {"className": "lg:col-span-8 flex flex-col items-start gap-5 min-w-0"},
                                "children": [
                                    {"type": "Span", "props": {"className": f"px-3 py-1 text-xs uppercase tracking-widest font-semibold bg-[{t.accent}] text-[{t.accent_text}] {t.radius_btn}"}, "content": c.kicker},
                                    {"type": "H1", "props": {"className": f"text-4xl sm:text-6xl font-bold tracking-tight leading-[1.02] {t.font_display} break-words"}, "content": c.headline},
                                    {"type": "P", "props": {"className": f"text-base sm:text-lg text-[{t.muted}] max-w-2xl leading-relaxed"}, "content": c.subhead},
                                    {
                                        "type": "Div",
                                        "props": {"className": "flex flex-wrap items-center gap-3 pt-2"},
                                        "children": [
                                            {"type": "A", "props": {"href": c.cta_primary_href, "className": _btn_primary_cls(t)}, "content": c.cta_primary},
                                            {"type": "A", "props": {"href": c.cta_secondary_href, "className": _btn_secondary_cls(t)}, "content": c.cta_secondary},
                                        ],
                                    },
                                ],
                            },
                            {
                                "type": "Div",
                                "props": {"className": "lg:col-span-4"},
                                "children": [
                                    {"type": "Img", "props": {"src": _asset(sec, "hero", t), "alt": c.featured_title, "className": f"w-full h-64 sm:h-72 object-cover {t.radius_card}"}},
                                ],
                            },
                        ],
                    }
                ],
            }
        ],
    }


def _render_hero_card_deck(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = HeroContent.model_validate(sec.content)
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}] bg-[{t.surface}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t, "grid grid-cols-1 md:grid-cols-2 gap-10 items-center")},
                "children": [
                    {
                        "type": "Div",
                        "props": {"className": f"border-l-4 border-[{t.accent}] pl-6 flex flex-col items-start gap-5 min-w-0"},
                        "children": [
                            {"type": "Span", "props": {"className": f"text-xs uppercase tracking-widest font-semibold text-[{t.accent}]"}, "content": c.kicker},
                            {"type": "H1", "props": {"className": f"text-4xl sm:text-5xl font-semibold tracking-tight leading-[1.06] {t.font_display} break-words"}, "content": c.headline},
                            {"type": "P", "props": {"className": f"text-base text-[{t.muted}] leading-relaxed"}, "content": c.subhead},
                            {"type": "A", "props": {"href": c.cta_primary_href, "className": _btn_primary_cls(t)}, "content": c.cta_primary},
                        ],
                    },
                    {
                        "type": "Div",
                        "props": {"className": f"bg-[{t.bg}] border border-[{t.border}] {t.radius_card} p-4 flex flex-col gap-3"},
                        "children": [
                            {"type": "Img", "props": {"src": _asset(sec, "hero", t), "alt": c.featured_title, "className": f"w-full h-72 object-cover {t.radius_card}"}},
                            {"type": "Span", "props": {"className": f"text-xs font-medium text-[{t.muted}]"}, "content": c.featured_caption or c.featured_title},
                        ],
                    },
                ],
            }
        ],
    }


def _render_features_alternating(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = FeaturesContent.model_validate(sec.content)
    cards = [
        {
            "type": "Div",
            "props": {"className": f"bg-[{t.surface}] border-t-4 border-t-[{t.accent}] border border-[{t.border}] {t.radius_card} p-6 flex flex-col gap-3"},
            "children": [
                {"type": "Span", "props": {"className": f"text-xs uppercase tracking-widest font-semibold text-[{t.accent}]"}, "content": item.tag or f"0{idx}"},
                {"type": "H3", "props": {"className": f"text-xl font-semibold {t.font_display}"}, "content": item.title},
                {"type": "P", "props": {"className": f"text-sm text-[{t.muted}] leading-relaxed"}, "content": item.description},
            ],
        }
        for idx, item in enumerate(c.items, start=1)
    ]
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t)},
                "children": [
                    {"type": "H2", "props": {"className": f"text-2xl sm:text-3xl font-semibold tracking-tight mb-8 {t.font_display}"}, "content": c.heading},
                    {"type": "Div", "props": {"className": "grid grid-cols-1 md:grid-cols-2 gap-6"}, "children": cards},
                ],
            }
        ],
    }


def _render_testimonials_spotlight(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = TestimonialsContent.model_validate(sec.content)
    cards = []
    for idx, item in enumerate(c.items):
        author_label = f"{item.author} — {item.role}" if item.role else item.author
        if c.is_placeholder and "placeholder" not in author_label.lower():
            author_label = f"{author_label} (Sample Placeholder)"
        span_cls = "md:col-span-2" if idx == 0 else ""
        cards.append({
            "type": "Div",
            "props": {"className": _card_cls(t, f"flex flex-col justify-between gap-4 {span_cls}")},
            "children": [
                {"type": "P", "props": {"className": f"text-base sm:text-lg text-[{t.text}] leading-relaxed"}, "content": f"\"{item.quote}\""},
                {"type": "Span", "props": {"className": f"text-xs font-medium text-[{t.accent}]"}, "content": author_label},
            ],
        })
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t)},
                "children": [
                    {"type": "H2", "props": {"className": f"text-2xl sm:text-3xl font-semibold tracking-tight mb-8 {t.font_display}"}, "content": c.heading},
                    {"type": "Div", "props": {"className": "grid grid-cols-1 md:grid-cols-2 gap-6"}, "children": cards},
                ],
            }
        ],
    }


def _render_cta_accent(sec: SectionSpec, t: ThemeTokens, _nav: List[Dict[str, str]]) -> Dict[str, Any]:
    c = CtaContent.model_validate(sec.content)
    return {
        "type": "Section",
        "props": {"id": sec.id, "className": f"w-full border-b border-[{t.border}] bg-[{t.accent}] text-[{t.accent_text}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": _container_cls(t, "flex flex-col md:flex-row items-start md:items-center justify-between gap-6")},
                "children": [
                    {
                        "type": "Div",
                        "props": {"className": "flex flex-col gap-2 max-w-xl"},
                        "children": [
                            {"type": "Span", "props": {"className": "text-xs uppercase tracking-widest font-semibold opacity-80"}, "content": c.kicker},
                            {"type": "H2", "props": {"className": f"text-2xl sm:text-4xl font-semibold tracking-tight {t.font_display}"}, "content": c.headline},
                            {"type": "P", "props": {"className": "text-sm sm:text-base opacity-90"}, "content": c.subhead},
                        ],
                    },
                    {"type": "A", "props": {"href": c.cta_href, "className": f"inline-flex items-center justify-center bg-[{t.bg}] text-[{t.text}] px-6 py-3 text-sm font-semibold {t.radius_btn} hover:opacity-90 transition-opacity"}, "content": c.cta_label},
                ],
            }
        ],
    }


def _render_footer_columns(sec: SectionSpec, t: ThemeTokens, nav_links: List[Dict[str, str]]) -> Dict[str, Any]:
    c = FooterContent.model_validate(sec.content)
    links = [
        {"type": "A", "props": {"href": item["href"], "className": f"text-xs text-[{t.muted}] hover:text-[{t.text}]"}, "content": item["label"]}
        for item in nav_links
    ]
    return {
        "type": "Footer",
        "props": {"id": sec.id, "className": f"w-full bg-[{t.surface}] border-t border-[{t.border}]"},
        "children": [
            {
                "type": "Div",
                "props": {"className": "max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-12 flex flex-col md:flex-row items-start md:items-center justify-between gap-6"},
                "children": [
                    {
                        "type": "Div",
                        "props": {"className": "flex flex-col gap-1"},
                        "children": [
                            {"type": "Span", "props": {"className": f"font-bold text-base {t.font_display}"}, "content": c.brand},
                            {"type": "Span", "props": {"className": f"text-xs text-[{t.muted}]"}, "content": c.tagline or c.copyright or f"© {c.brand}"},
                        ],
                    },
                    {"type": "Div", "props": {"className": "flex flex-wrap items-center gap-5"}, "children": links},
                ],
            }
        ],
    }


# Register all variants (25 total across 12 section types)
_ALL_INDUSTRIES = ("store", "saas", "agency", "portfolio", "local", "general")

for _variant in [
    SectionVariant("header-bar", "header", HeaderContent, _ALL_INDUSTRIES, _render_header),
    SectionVariant("header-minimal", "header", HeaderContent, _ALL_INDUSTRIES, _render_header_minimal),
    SectionVariant("header-centered", "header", HeaderContent, ("portfolio", "agency", "store", "local", "general"), _render_header_centered),
    SectionVariant("hero-split", "hero", HeroContent, _ALL_INDUSTRIES, _render_hero_split),
    SectionVariant("hero-centered", "hero", HeroContent, ("saas", "store", "general"), _render_hero_centered),
    SectionVariant("hero-editorial", "hero", HeroContent, ("agency", "portfolio", "store", "local"), _render_hero_editorial),
    SectionVariant("hero-poster", "hero", HeroContent, _ALL_INDUSTRIES, _render_hero_poster),
    SectionVariant("hero-card-deck", "hero", HeroContent, ("saas", "agency", "local", "store"), _render_hero_card_deck),
    SectionVariant("logos-strip", "logos", LogosContent, ("saas", "agency", "general"), _render_logos),
    SectionVariant("features-grid", "features", FeaturesContent, _ALL_INDUSTRIES, _render_features),
    SectionVariant("features-list", "features", FeaturesContent, ("saas", "agency", "portfolio", "local"), _render_features_list),
    SectionVariant("features-bento", "features", FeaturesContent, ("saas", "store", "agency"), _render_features_bento),
    SectionVariant("features-alternating", "features", FeaturesContent, _ALL_INDUSTRIES, _render_features_alternating),
    SectionVariant("products-grid", "products", ProductsContent, ("store", "local", "general"), _render_products),
    SectionVariant("products-showcase", "products", ProductsContent, ("store", "portfolio", "local"), _render_products_showcase),
    SectionVariant("products-catalog", "products", ProductsContent, ("store", "local", "general"), _render_products_catalog),
    SectionVariant("gallery-grid", "gallery", GalleryContent, ("portfolio", "store", "agency", "local"), _render_gallery),
    SectionVariant("testimonials-grid", "testimonials", TestimonialsContent, _ALL_INDUSTRIES, _render_testimonials),
    SectionVariant("testimonials-spotlight", "testimonials", TestimonialsContent, _ALL_INDUSTRIES, _render_testimonials_spotlight),
    SectionVariant("pricing-tiers", "pricing", PricingContent, ("saas", "agency", "local", "general"), _render_pricing),
    SectionVariant("faq-two-col", "faq", FaqContent, _ALL_INDUSTRIES, _render_faq),
    SectionVariant("cta-banner", "cta", CtaContent, _ALL_INDUSTRIES, _render_cta),
    SectionVariant("cta-accent", "cta", CtaContent, _ALL_INDUSTRIES, _render_cta_accent),
    SectionVariant("contact-split", "contact", ContactContent, _ALL_INDUSTRIES, _render_contact),
    SectionVariant("footer-simple", "footer", FooterContent, _ALL_INDUSTRIES, _render_footer),
    SectionVariant("footer-columns", "footer", FooterContent, _ALL_INDUSTRIES, _render_footer_columns),
]:
    register_variant(_variant)
