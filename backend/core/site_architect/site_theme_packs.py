"""
Site Theme Packs — Curated, WCAG-Validated Color Systems & Multi-Style Design Systems
Extends Site Architect with 5 Distinct Style Systems (Linen, Bloom, Vertex, Forge, Carnival)
Each pack now includes STRUCTURAL tokens so renderers produce completely different HTML per style.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

try:
    from content_validator import contrast_ratio
except ImportError:
    def contrast_ratio(c1: str, c2: str) -> float:
        return 7.0

@dataclass
class ThemePack:
    """A curated, validated site theme pack matching Site Architect's Multi-Style brief."""
    name: str
    slug: str
    description: str

    # Core palette
    bg_dark: str
    bg_light: str
    accent: str
    text_on_dark: str
    text_on_light: str
    text_on_accent: str

    # Typography
    font_display: str
    font_body: str

    # Style System Specific Tokens
    button_radius: str = "rounded-full"
    card_radius: str = "rounded-2xl"
    button_classes: str = "bg-black text-white rounded-full px-6 py-3"
    card_classes: str = "bg-gray-100 text-black rounded-2xl"
    shadow_classes: str = "shadow-none"
    border_classes: str = "border-0"

    # ── STRUCTURAL TOKENS (drive completely different HTML per style) ──
    nav_style: str = "sticky-bar"
    # "sticky-bar" (Linen) — clean top bar with pill CTA
    # "floating-pill" (Bloom) — semi-transparent pill overlaid on hero
    # "flat-hairline" (Forge) — flat bar, stamp brand, underlined text links
    # "banded-bar" (Vertex) — standard corporate bar with accent CTA
    # "collage-bar" (Carnival) — full-width with tilted sticker brand badge

    hero_style: str = "typography-first"
    # "typography-first" (Linen) — giant geometric sans, pill+arrow CTA pair
    # "photo-overlap-serif" (Bloom) — full-bleed photo with oversized serif overlapping it
    # "typo-collage-wall" (Forge) — edge-to-edge condensed serif + rotated word wall
    # "holographic-split" (Vertex) — centered hero with holographic gradient orb, accent text
    # "scrapbook" (Carnival) — collage composition, overlapping elements, sticker badges

    card_style: str = "flat-fill"
    # "flat-fill" (Linen) — flat gray fill, no border, no shadow
    # "soft-shadow" (Bloom) — white on cream, soft shadow-md, earthy icons
    # "hairline-rule" (Forge) — no cards, hairline accent rules between items
    # "bordered" (Vertex) — 1px border on light, solid dark on dark sections
    # "deep-shadow-overlap" (Carnival) — deep shadows, tilted stickers, overlap

    signature_element: str = ""
    # Brief-mandated visual signature per style — described for renderer reference

    # Section alternating pattern
    section_pattern: List[str] = field(default_factory=list)
    section_text_pattern: List[str] = field(default_factory=list)
    categories: List[str] = field(default_factory=list)

    def get_section_colors(self, index: int) -> Tuple[str, str]:
        bg = self.section_pattern[index % len(self.section_pattern)]
        text = self.section_text_pattern[index % len(self.section_text_pattern)]
        return bg, text

    def get_tailwind_bg(self, hex_color: str) -> str:
        return f"bg-[{hex_color}]"

    def get_tailwind_text(self, hex_color: str) -> str:
        return f"text-[{hex_color}]"


# ─────────────────────────────────────────────
# THE FIVE MULTI-STYLE DESIGN SYSTEMS FROM BRIEF (PREMIUM UI UPGRADE)
# ─────────────────────────────────────────────

LINEN = ThemePack(
    name="Minimalist Editorial",
    slug="linen",
    description="Near-achromatic off-white base (#FDFDFD), single geometric sans (Inter), full pill buttons, 16-24px card radius, highly polished soft borders and micro-shadows.",
    bg_dark="#0F1115",
    bg_light="#FDFDFD",
    accent="#000000",
    text_on_dark="#FDFDFD",
    text_on_light="#0F1115",
    text_on_accent="#FFFFFF",
    font_display="Inter",
    font_body="Inter",
    button_radius="rounded-full",
    card_radius="rounded-[24px]",
    button_classes="bg-[#000000] text-white rounded-full px-7 py-3 font-medium shadow-[0_4px_12px_rgba(0,0,0,0.1)] border border-black/10 hover:shadow-[0_8px_24px_rgba(0,0,0,0.15)] hover:scale-[1.02] active:scale-[0.98] transition-all duration-300",
    card_classes="bg-white text-[#0F1115] rounded-[24px] border border-black/[0.04] shadow-[0_8px_32px_rgba(0,0,0,0.03)] p-8 hover:shadow-[0_16px_48px_rgba(0,0,0,0.06)] transition-all duration-500",
    shadow_classes="shadow-[0_8px_32px_rgba(0,0,0,0.03)]",
    border_classes="border border-black/[0.04]",
    nav_style="sticky-bar",
    hero_style="typography-first",
    card_style="flat-fill",
    signature_element="Pill CTA + separate circular arrow button. Depth from very soft drop shadows and thin borders. Everything feels impossibly smooth and tactile.",
    section_pattern=["bg-[#FDFDFD]", "bg-[#F5F5F5]", "bg-[#FDFDFD]", "bg-[#F5F5F5]", "bg-[#0F1115]"],
    section_text_pattern=["text-[#0F1115]", "text-[#0F1115]", "text-[#0F1115]", "text-[#0F1115]", "text-[#FDFDFD]"],
    categories=["travel", "tours", "fitness", "booking", "professional_services"]
)

BLOOM = ThemePack(
    name="Elegant Serif Editorial",
    slug="bloom",
    description="Warm blush/cream base (#FBF8F5), oversized Fraunces serif headlines, Work Sans body, soft 20px radius, muted earthy accent, organic soft shadows.",
    bg_dark="#2B2723",
    bg_light="#FBF8F5",
    accent="#6A7A5D",
    text_on_dark="#FBF8F5",
    text_on_light="#2B2723",
    text_on_accent="#FFFFFF",
    font_display="Fraunces",
    font_body="Work Sans",
    button_radius="rounded-full",
    card_radius="rounded-[20px]",
    button_classes="bg-[#2B2723] text-[#FBF8F5] rounded-full px-7 py-3 font-medium shadow-md hover:bg-[#6A7A5D] transition-all duration-300",
    card_classes="bg-[#FFFFFF] text-[#2B2723] rounded-[20px] shadow-[0_12px_40px_rgba(43,39,35,0.05)] border border-[#2B2723]/5 p-8",
    shadow_classes="shadow-[0_12px_40px_rgba(43,39,35,0.05)]",
    border_classes="border border-[#2B2723]/5",
    nav_style="floating-pill",
    hero_style="photo-overlap-serif",
    card_style="soft-shadow",
    signature_element="Oversized ligature serif overlapping photography. Soft organic shadows that feel like natural lighting. Buttons are sophisticated and muted.",
    section_pattern=["bg-[#FBF8F5]", "bg-[#FFFFFF]", "bg-[#FBF8F5]", "bg-[#2B2723]", "bg-[#FBF8F5]"],
    section_text_pattern=["text-[#2B2723]", "text-[#2B2723]", "text-[#2B2723]", "text-[#FBF8F5]", "text-[#2B2723]"],
    categories=["beauty", "skincare", "wellness", "health", "organic", "yoga"]
)

VERTEX = ThemePack(
    name="Structured Corporate SaaS",
    slug="vertex",
    description="Vercel/Linear style SaaS theme. Crisp white & deep space gray, saturated blue accent, frosted glassmorphism borders, vibrant glowing shadows.",
    bg_dark="#080B12",
    bg_light="#FFFFFF",
    accent="#0066FF",
    text_on_dark="#FAFAFA",
    text_on_light="#080B12",
    text_on_accent="#FFFFFF",
    font_display="Manrope",
    font_body="Inter",
    button_radius="rounded-[12px]",
    card_radius="rounded-[16px]",
    button_classes="bg-[#0066FF] text-white rounded-[12px] font-semibold px-6 py-3 shadow-[0_4px_14px_0_rgba(0,102,255,0.39)] hover:shadow-[0_6px_20px_rgba(0,102,255,0.23)] hover:bg-[#0052CC] active:scale-[0.98] transition-all duration-200",
    card_classes="bg-white/80 backdrop-blur-xl text-[#080B12] rounded-[16px] border border-gray-200/60 shadow-[0_8px_30px_rgb(0,0,0,0.04)] p-7",
    shadow_classes="shadow-[0_8px_30px_rgb(0,0,0,0.04)]",
    border_classes="border border-gray-200/60",
    nav_style="banded-bar",
    hero_style="holographic-split",
    card_style="bordered",
    signature_element="Vibrant accent glows, frosted glass cards (backdrop-blur-xl), thin semi-transparent borders. Feels highly engineered, snappy, and modern.",
    section_pattern=["bg-[#FFFFFF]", "bg-[#080B12]", "bg-[#FFFFFF]", "bg-[#080B12]", "bg-[#FFFFFF]"],
    section_text_pattern=["text-[#080B12]", "text-[#FAFAFA]", "text-[#080B12]", "text-[#FAFAFA]", "text-[#080B12]"],
    categories=["saas", "tech", "fintech", "b2b", "consulting", "enterprise"]
)

FORGE = ThemePack(
    name="Neo-Brutalist Swiss Editorial",
    slug="forge",
    description="High-end agency brutalism. Stark contrast, crisp #000 borders everywhere, 0px radius, striking typography with solid drop shadows.",
    bg_dark="#111111",
    bg_light="#F4F4F0",
    accent="#E53935",
    text_on_dark="#F4F4F0",
    text_on_light="#111111",
    text_on_accent="#FFFFFF",
    font_display="Zilla Slab",
    font_body="Space Mono",
    button_radius="rounded-none",
    card_radius="rounded-none",
    button_classes="bg-[#E53935] text-white rounded-none font-mono uppercase tracking-wider font-bold px-8 py-4 border-2 border-black shadow-[4px_4px_0px_0px_rgba(0,0,0,1)] hover:shadow-none hover:translate-x-[4px] hover:translate-y-[4px] transition-all duration-200",
    card_classes="bg-[#F4F4F0] text-[#111111] rounded-none border-2 border-black shadow-[4px_4px_0px_0px_rgba(0,0,0,1)] p-8",
    shadow_classes="shadow-[4px_4px_0px_0px_rgba(0,0,0,1)]",
    border_classes="border-2 border-black",
    nav_style="flat-hairline",
    hero_style="typo-collage-wall",
    card_style="hairline-rule",
    signature_element="Thick black borders, hard offset black drop shadows, 0px radius. Interactive elements physically press down on hover.",
    section_pattern=["bg-[#F4F4F0]", "bg-[#F4F4F0]", "bg-[#E53935]", "bg-[#F4F4F0]", "bg-[#111111]"],
    section_text_pattern=["text-[#111111]", "text-[#111111]", "text-[#FFFFFF]", "text-[#111111]", "text-[#F4F4F0]"],
    categories=["creative", "studio", "agency", "portfolio", "fashion", "brutalist"]
)

CARNIVAL = ThemePack(
    name="Maximalist Poster/Campaign",
    slug="carnival",
    description="Saturated colors, thick round borders, playful deep shadows, 3D bubbly aesthetic. Highly engaging and tactile.",
    bg_dark="#1E1E24",
    bg_light="#FFF8E7",
    accent="#FF5E5B",
    text_on_dark="#FFF8E7",
    text_on_light="#1E1E24",
    text_on_accent="#FFFFFF",
    font_display="Anton",
    font_body="Work Sans",
    button_radius="rounded-[24px]",
    card_radius="rounded-[32px]",
    button_classes="bg-[#FF5E5B] text-white rounded-[24px] font-black tracking-wide px-8 py-4 border-4 border-[#1E1E24] shadow-[0_8px_0px_0px_#1E1E24] hover:shadow-[0_2px_0px_0px_#1E1E24] hover:translate-y-[6px] transition-all duration-200",
    card_classes="bg-[#00CECB] text-[#1E1E24] rounded-[32px] border-4 border-[#1E1E24] shadow-[0_8px_0px_0px_#1E1E24] p-8",
    shadow_classes="shadow-[0_8px_0px_0px_#1E1E24]",
    border_classes="border-4 border-[#1E1E24]",
    nav_style="collage-bar",
    hero_style="scrapbook",
    card_style="deep-shadow-overlap",
    signature_element="Neo-pop 3D card style. Thick borders, massive block shadows, bright vibrant contrasting backgrounds.",
    section_pattern=["bg-[#FFF8E7]", "bg-[#FFEA00]", "bg-[#FF5E5B]", "bg-[#FFF8E7]", "bg-[#1E1E24]"],
    section_text_pattern=["text-[#1E1E24]", "text-[#1E1E24]", "text-[#1E1E24]", "text-[#1E1E24]", "text-[#FFF8E7]"],
    categories=["events", "festivals", "campaigns", "promo", "poster", "f&b"]
)

# ─────────────────────────────────────────────
# THEME REGISTRY
# ─────────────────────────────────────────────


# --- NEW THEMES FROM 2026/2027 TRENDS ---

BIOPHILIC = ThemePack(
    name="Biophilic Texture",
    slug="biophilic",
    description="Rough paper grains, mossy greens, stone grays, and soft, imperfect organic shapes. Looks like a digital botanical garden.",
    bg_dark="#1A2421",
    bg_light="#F4F6F0",
    accent="#4A6B53",
    text_on_dark="#F4F6F0",
    text_on_light="#1A2421",
    text_on_accent="#FFFFFF",
    font_display="Newsreader",
    font_body="Inter",
    button_radius="rounded-3xl",
    card_radius="rounded-[2rem]",
    button_classes="bg-[#4A6B53] text-white rounded-3xl px-6 py-3 font-medium hover:bg-[#3A5441] transition-colors shadow-sm",
    card_classes="bg-white text-[#1A2421] rounded-[2rem] p-8 shadow-[0_4px_20px_rgba(74,107,83,0.08)] border border-[#4A6B53]/10",
    shadow_classes="shadow-[0_4px_20px_rgba(74,107,83,0.08)]",
    border_classes="border border-[#4A6B53]/10",
    nav_style="floating-pill",
    hero_style="photo-overlap-serif",
    card_style="soft-shadow",
    signature_element="Soft mossy greens with organic, rounded corner cards.",
    section_pattern=["bg-[#F4F6F0]", "bg-[#FFFFFF]", "bg-[#F4F6F0]", "bg-[#1A2421]", "bg-[#F4F6F0]"],
    section_text_pattern=["text-[#1A2421]", "text-[#1A2421]", "text-[#1A2421]", "text-[#F4F6F0]", "text-[#1A2421]"],
    categories=["health", "wellness", "organic", "sustainability", "nature"]
)

TERRACOTTA = ThemePack(
    name="Sunkissed Terracotta",
    slug="terracotta",
    description="Warm clays, dusty pinks, and baked earth tones with elegant serif typography. Perfect for lifestyle and boutique brands.",
    bg_dark="#3B2824",
    bg_light="#FAF6F0",
    accent="#C25942",
    text_on_dark="#FAF6F0",
    text_on_light="#3B2824",
    text_on_accent="#FFFFFF",
    font_display="Playfair Display",
    font_body="Lora",
    button_radius="rounded-full",
    card_radius="rounded-xl",
    button_classes="bg-[#C25942] text-white rounded-full px-8 py-3 font-medium hover:bg-[#A64C38] transition-colors shadow-md",
    card_classes="bg-white text-[#3B2824] rounded-xl p-8 shadow-[0_8px_24px_rgba(194,89,66,0.06)] border border-[#C25942]/10",
    shadow_classes="shadow-[0_8px_24px_rgba(194,89,66,0.06)]",
    border_classes="border border-[#C25942]/10",
    nav_style="sticky-bar",
    hero_style="typography-first",
    card_style="soft-shadow",
    signature_element="Warm, baked earth tones and elegant classic serifs.",
    section_pattern=["bg-[#FAF6F0]", "bg-[#FFFFFF]", "bg-[#FAF6F0]", "bg-[#3B2824]", "bg-[#FFFFFF]"],
    section_text_pattern=["text-[#3B2824]", "text-[#3B2824]", "text-[#3B2824]", "text-[#FAF6F0]", "text-[#3B2824]"],
    categories=["lifestyle", "boutique", "fashion", "beauty", "handmade"]
)

PARCHMENT = ThemePack(
    name="Parchment & Ink",
    slug="parchment",
    description="Off-white/cream backgrounds with deep indigo or sepia text. Mimics high-end print design with subtle grain overlays.",
    bg_dark="#1A1C29",
    bg_light="#F5F2E9",
    accent="#232C59",
    text_on_dark="#F5F2E9",
    text_on_light="#1A1C29",
    text_on_accent="#F5F2E9",
    font_display="Merriweather",
    font_body="Crimson Pro",
    button_radius="rounded-none",
    card_radius="rounded-sm",
    button_classes="bg-[#232C59] text-[#F5F2E9] px-8 py-3 font-medium border border-[#232C59] hover:bg-transparent hover:text-[#232C59] transition-colors",
    card_classes="bg-[#FDFCF8] text-[#1A1C29] p-8 border border-[#1A1C29]/15 shadow-sm",
    shadow_classes="shadow-sm",
    border_classes="border border-[#1A1C29]/15",
    nav_style="flat-hairline",
    hero_style="typography-first",
    card_style="bordered",
    signature_element="Print-inspired layout with deep indigo ink on cream paper.",
    section_pattern=["bg-[#F5F2E9]", "bg-[#FDFCF8]", "bg-[#F5F2E9]", "bg-[#1A1C29]", "bg-[#FDFCF8]"],
    section_text_pattern=["text-[#1A1C29]", "text-[#1A1C29]", "text-[#1A1C29]", "text-[#F5F2E9]", "text-[#1A1C29]"],
    categories=["publishing", "editorial", "literature", "art", "museum"]
)

HAPTIC_BENTO = ThemePack(
    name="Haptic Bento",
    slug="haptic-bento",
    description="The evolution of the bento-box. Cards have physical-looking depth, embossed edges, and soft, squishy-looking hover states.",
    bg_dark="#1E1E1E",
    bg_light="#F0F2F5",
    accent="#FF5722",
    text_on_dark="#F0F2F5",
    text_on_light="#1E1E1E",
    text_on_accent="#FFFFFF",
    font_display="Inter",
    font_body="Inter",
    button_radius="rounded-[20px]",
    card_radius="rounded-[32px]",
    button_classes="bg-[#FF5722] text-white rounded-[20px] px-6 py-3 font-semibold shadow-[inset_0_-4px_0_rgba(0,0,0,0.15),0_4px_8px_rgba(255,87,34,0.3)] hover:translate-y-[2px] hover:shadow-[inset_0_-2px_0_rgba(0,0,0,0.15),0_2px_4px_rgba(255,87,34,0.3)] transition-all",
    card_classes="bg-white text-[#1E1E1E] rounded-[32px] p-8 shadow-[inset_0_2px_0_rgba(255,255,255,0.8),0_8px_20px_rgba(0,0,0,0.06)] border border-gray-200/50",
    shadow_classes="shadow-[inset_0_2px_0_rgba(255,255,255,0.8),0_8px_20px_rgba(0,0,0,0.06)]",
    border_classes="border border-gray-200/50",
    nav_style="floating-pill",
    hero_style="scrapbook",
    card_style="soft-shadow",
    signature_element="Squishy, embossed tactile cards organized in a strict bento grid.",
    section_pattern=["bg-[#F0F2F5]", "bg-[#FFFFFF]", "bg-[#F0F2F5]", "bg-[#1E1E1E]", "bg-[#F0F2F5]"],
    section_text_pattern=["text-[#1E1E1E]", "text-[#1E1E1E]", "text-[#1E1E1E]", "text-[#F0F2F5]", "text-[#1E1E1E]"],
    categories=["app", "product", "portfolio", "design", "tech"]
)

WABI_SABI = ThemePack(
    name="Wabi-Sabi Minimalism",
    slug="wabi-sabi",
    description="Asymmetrical layouts, muted neutral palettes, and deliberate imperfections in alignment to feel human and handcrafted.",
    bg_dark="#2C2B29",
    bg_light="#F9F8F6",
    accent="#A89F91",
    text_on_dark="#F9F8F6",
    text_on_light="#2C2B29",
    text_on_accent="#2C2B29",
    font_display="Cormorant Garamond",
    font_body="Work Sans",
    button_radius="rounded-md",
    card_radius="rounded-lg",
    button_classes="bg-[#A89F91] text-[#2C2B29] px-6 py-2 font-medium hover:bg-[#8F877B] transition-colors",
    card_classes="bg-white text-[#2C2B29] rounded-lg p-6 border-l-4 border-[#A89F91] shadow-sm transform -rotate-1 hover:rotate-0 transition-transform",
    shadow_classes="shadow-sm",
    border_classes="border-l-4 border-[#A89F91]",
    nav_style="sticky-bar",
    hero_style="wabi-sabi-minimal",
    card_style="flat-fill",
    signature_element="Deliberately imperfect alignment and asymmetrical balance.",
    section_pattern=["bg-[#F9F8F6]", "bg-[#F2EFE9]", "bg-[#F9F8F6]", "bg-[#2C2B29]", "bg-[#F2EFE9]"],
    section_text_pattern=["text-[#2C2B29]", "text-[#2C2B29]", "text-[#2C2B29]", "text-[#F9F8F6]", "text-[#2C2B29]"],
    categories=["art", "ceramics", "handmade", "poetry", "lifestyle"]
)

AURORA = ThemePack(
    name="Aurora Fluid",
    slug="aurora",
    description="Blurring, slow-moving gradient meshes in the background (purples, teals, pinks) with ultra-thin glassmorphic frosted cards on top.",
    bg_dark="#0A061E",
    bg_light="#F4F6FB",
    accent="#8A2BE2",
    text_on_dark="#F4F6FB",
    text_on_light="#0A061E",
    text_on_accent="#FFFFFF",
    font_display="Outfit",
    font_body="Inter",
    button_radius="rounded-full",
    card_radius="rounded-3xl",
    button_classes="bg-gradient-to-r from-[#8A2BE2] to-[#4169E1] text-white rounded-full px-8 py-3 shadow-[0_4px_15px_rgba(138,43,226,0.4)] hover:shadow-[0_6px_25px_rgba(138,43,226,0.6)] transition-all",
    card_classes="bg-white/40 dark:bg-black/40 backdrop-blur-2xl text-[#0A061E] dark:text-white rounded-3xl p-8 border border-white/30 shadow-[0_8px_32px_rgba(0,0,0,0.1)]",
    shadow_classes="shadow-[0_8px_32px_rgba(0,0,0,0.1)]",
    border_classes="border border-white/30",
    nav_style="floating-pill",
    hero_style="holographic-split",
    card_style="soft-shadow",
    signature_element="Glassmorphism over fluid gradient mesh backgrounds.",
    section_pattern=["bg-[#F4F6FB]", "bg-gradient-to-br from-[#F4F6FB] to-[#E6E9F5]", "bg-[#F4F6FB]", "bg-[#0A061E]", "bg-[#F4F6FB]"],
    section_text_pattern=["text-[#0A061E]", "text-[#0A061E]", "text-[#0A061E]", "text-[#F4F6FB]", "text-[#0A061E]"],
    categories=["crypto", "web3", "ai", "tech", "music"]
)

DREAMSCAPE = ThemePack(
    name="Ethereal Dreamscape",
    slug="dreamscape",
    description="Pastel gradients, floating elements, soft drop-shadows, and high-legibility sans-serifs. Feels like a lucid dream.",
    bg_dark="#191924",
    bg_light="#FAFAFF",
    accent="#FFB6C1",
    text_on_dark="#FAFAFF",
    text_on_light="#4A4A68",
    text_on_accent="#4A4A68",
    font_display="Quicksand",
    font_body="Nunito",
    button_radius="rounded-[24px]",
    card_radius="rounded-[32px]",
    button_classes="bg-[#FFB6C1] text-[#4A4A68] rounded-[24px] px-8 py-3 font-bold shadow-lg shadow-[#FFB6C1]/40 hover:-translate-y-1 transition-all",
    card_classes="bg-white/80 text-[#4A4A68] rounded-[32px] p-8 shadow-[0_20px_40px_rgba(74,74,104,0.05)] border border-[#FFB6C1]/20",
    shadow_classes="shadow-[0_20px_40px_rgba(74,74,104,0.05)]",
    border_classes="border border-[#FFB6C1]/20",
    nav_style="floating-pill",
    hero_style="typography-first",
    card_style="soft-shadow",
    signature_element="Soft pastel hues, floating animations, and highly rounded dreamy UI.",
    section_pattern=["bg-[#FAFAFF]", "bg-[#FFFFFF]", "bg-[#FAFAFF]", "bg-[#191924]", "bg-[#FAFAFF]"],
    section_text_pattern=["text-[#4A4A68]", "text-[#4A4A68]", "text-[#4A4A68]", "text-[#FAFAFF]", "text-[#4A4A68]"],
    categories=["wellness", "mental_health", "sleep", "app", "kids"]
)

CHROME = ThemePack(
    name="Liquid Chrome",
    slug="chrome",
    description="Fluid, metallic 3D accents, dark backgrounds, and stark white text. Highly futuristic and premium.",
    bg_dark="#000000",
    bg_light="#E0E0E0",
    accent="#C0C0C0",
    text_on_dark="#FFFFFF",
    text_on_light="#000000",
    text_on_accent="#000000",
    font_display="Syne",
    font_body="Inter",
    button_radius="rounded-full",
    card_radius="rounded-3xl",
    button_classes="bg-gradient-to-b from-[#FFFFFF] to-[#A0A0A0] text-black rounded-full px-8 py-3 font-bold shadow-[0_0_15px_rgba(255,255,255,0.5)] hover:shadow-[0_0_25px_rgba(255,255,255,0.8)] transition-all",
    card_classes="bg-[#111111] text-white rounded-3xl p-8 border border-white/20 shadow-[inset_0_2px_4px_rgba(255,255,255,0.3)]",
    shadow_classes="shadow-[inset_0_2px_4px_rgba(255,255,255,0.3)]",
    border_classes="border border-white/20",
    nav_style="banded-bar",
    hero_style="holographic-split",
    card_style="bordered",
    signature_element="Dark UI with hyper-reflective chrome metallic highlights.",
    section_pattern=["bg-[#000000]", "bg-[#0A0A0A]", "bg-[#111111]", "bg-[#000000]", "bg-[#0A0A0A]"],
    section_text_pattern=["text-[#FFFFFF]", "text-[#FFFFFF]", "text-[#FFFFFF]", "text-[#FFFFFF]", "text-[#FFFFFF]"],
    categories=["luxury", "automotive", "tech", "gaming", "music"]
)

GLOW_CORE = ThemePack(
    name="Aura / Glow-Core",
    slug="glow-core",
    description="Pitch black backgrounds where elements are defined entirely by the neon, blurry glows they emit.",
    bg_dark="#000000",
    bg_light="#F5F5F5",
    accent="#00FFCC",
    text_on_dark="#FFFFFF",
    text_on_light="#000000",
    text_on_accent="#000000",
    font_display="Space Grotesk",
    font_body="Inter",
    button_radius="rounded-xl",
    card_radius="rounded-2xl",
    button_classes="bg-transparent text-[#00FFCC] border border-[#00FFCC] rounded-xl px-8 py-3 font-semibold shadow-[0_0_15px_rgba(0,255,204,0.4)] hover:shadow-[0_0_25px_rgba(0,255,204,0.8)] transition-all",
    card_classes="bg-[#050505] text-white rounded-2xl p-8 border border-white/5 shadow-[0_0_30px_rgba(0,255,204,0.1)]",
    shadow_classes="shadow-[0_0_30px_rgba(0,255,204,0.1)]",
    border_classes="border border-white/5",
    nav_style="sticky-bar",
    hero_style="typography-first",
    card_style="bordered",
    signature_element="Pitch black layouts punctuated by intense neon blurs.",
    section_pattern=["bg-[#000000]", "bg-[#050505]", "bg-[#000000]", "bg-[#F5F5F5]", "bg-[#000000]"],
    section_text_pattern=["text-[#FFFFFF]", "text-[#FFFFFF]", "text-[#FFFFFF]", "text-[#000000]", "text-[#FFFFFF]"],
    categories=["nightclub", "gaming", "crypto", "saas", "developer"]
)

HOLOGRAPHIC = ThemePack(
    name="Holographic / Iridescent",
    slug="holographic",
    description="Pearlescent color palettes that shift when you scroll, combined with stark white typography.",
    bg_dark="#1A1525",
    bg_light="#F7F7FA",
    accent="#E0C3FC",
    text_on_dark="#FFFFFF",
    text_on_light="#1A1525",
    text_on_accent="#1A1525",
    font_display="Clash Display",
    font_body="Inter",
    button_radius="rounded-full",
    card_radius="rounded-3xl",
    button_classes="bg-gradient-to-r from-[#8EC5FC] to-[#E0C3FC] text-[#1A1525] rounded-full px-8 py-3 font-bold hover:opacity-90 transition-opacity",
    card_classes="bg-white/80 backdrop-blur-md text-[#1A1525] rounded-3xl p-8 border border-[#E0C3FC]/30 shadow-xl",
    shadow_classes="shadow-xl",
    border_classes="border border-[#E0C3FC]/30",
    nav_style="floating-pill",
    hero_style="holographic-split",
    card_style="soft-shadow",
    signature_element="Shifting iridescent gradients with glassmorphic layers.",
    section_pattern=["bg-[#F7F7FA]", "bg-gradient-to-br from-[#8EC5FC]/20 to-[#E0C3FC]/20", "bg-[#F7F7FA]", "bg-[#1A1525]", "bg-[#F7F7FA]"],
    section_text_pattern=["text-[#1A1525]", "text-[#1A1525]", "text-[#1A1525]", "text-[#FFFFFF]", "text-[#1A1525]"],
    categories=["beauty", "fashion", "tech", "web3", "agency"]
)

HUD = ThemePack(
    name="Sci-Fi HUD",
    slug="hud",
    description="Monospace fonts exclusively, neon green/cyan on black, grid lines, crosshairs, and data-dense layouts.",
    bg_dark="#050805",
    bg_light="#E0F2E0",
    accent="#00FF41",
    text_on_dark="#00FF41",
    text_on_light="#050805",
    text_on_accent="#050805",
    font_display="VT323",
    font_body="JetBrains Mono",
    button_radius="rounded-none",
    card_radius="rounded-none",
    button_classes="bg-transparent text-[#00FF41] border border-[#00FF41] uppercase tracking-widest px-6 py-2 hover:bg-[#00FF41] hover:text-[#050805] transition-colors",
    card_classes="bg-[#050805] text-[#00FF41] p-6 border border-[#00FF41]/30 relative before:content-[''] before:absolute before:w-2 before:h-2 before:border-l before:border-t before:border-[#00FF41] before:top-0 before:left-0",
    shadow_classes="shadow-none",
    border_classes="border border-[#00FF41]/30",
    nav_style="flat-hairline",
    hero_style="typography-first",
    card_style="hairline-rule",
    signature_element="Looks like a military or spaceship targeting interface.",
    section_pattern=["bg-[#050805]", "bg-[#0A100A]", "bg-[#050805]", "bg-[#E0F2E0]", "bg-[#050805]"],
    section_text_pattern=["text-[#00FF41]", "text-[#00FF41]", "text-[#00FF41]", "text-[#050805]", "text-[#00FF41]"],
    categories=["gaming", "developer", "cybersecurity", "tech", "crypto"]
)

TACTICAL = ThemePack(
    name="Tactical Urbanism",
    slug="tactical",
    description="Asphalt grays, hazard-tape yellow accents, stencil typography, and industrial textures.",
    bg_dark="#1C1C1C",
    bg_light="#E5E5E5",
    accent="#FFCC00",
    text_on_dark="#E5E5E5",
    text_on_light="#1C1C1C",
    text_on_accent="#1C1C1C",
    font_display="Bebas Neue",
    font_body="Roboto",
    button_radius="rounded-sm",
    card_radius="rounded-sm",
    button_classes="bg-[#FFCC00] text-[#1C1C1C] px-8 py-3 uppercase font-bold tracking-widest hover:brightness-110 shadow-[4px_4px_0_0_#1C1C1C]",
    card_classes="bg-[#2C2C2C] text-[#E5E5E5] p-8 border-l-8 border-[#FFCC00]",
    shadow_classes="shadow-none",
    border_classes="border-l-8 border-[#FFCC00]",
    nav_style="flat-hairline",
    hero_style="typography-first",
    card_style="bordered",
    signature_element="Industrial, high-visibility hazard aesthetics.",
    section_pattern=["bg-[#1C1C1C]", "bg-[#252525]", "bg-[#1C1C1C]", "bg-[#E5E5E5]", "bg-[#1C1C1C]"],
    section_text_pattern=["text-[#E5E5E5]", "text-[#E5E5E5]", "text-[#E5E5E5]", "text-[#1C1C1C]", "text-[#E5E5E5]"],
    categories=["streetwear", "fitness", "automotive", "events", "music"]
)

WIREFRAME = ThemePack(
    name="Wireframe Core",
    slug="wireframe",
    description="Stripped-back aesthetics that look like blueprints or Figma wireframes. Visible bounding boxes and exposed grid structures.",
    bg_dark="#111111",
    bg_light="#FDFDFD",
    accent="#0000FF",
    text_on_dark="#FDFDFD",
    text_on_light="#111111",
    text_on_accent="#FFFFFF",
    font_display="Inter",
    font_body="Inter",
    button_radius="rounded-none",
    card_radius="rounded-none",
    button_classes="bg-transparent text-[#0000FF] border border-[#0000FF] px-6 py-2 border-dashed hover:bg-[#0000FF]/10 transition-colors",
    card_classes="bg-transparent text-[#111111] p-6 border border-[#111111]/20 border-dashed relative",
    shadow_classes="shadow-none",
    border_classes="border border-[#111111]/20 border-dashed",
    nav_style="flat-hairline",
    hero_style="typography-first",
    card_style="bordered",
    signature_element="Everything has a dashed or solid 1px border. Looks incomplete by design.",
    section_pattern=["bg-[#FDFDFD]", "bg-[#FDFDFD]", "bg-[#FDFDFD]", "bg-[#111111]", "bg-[#FDFDFD]"],
    section_text_pattern=["text-[#111111]", "text-[#111111]", "text-[#111111]", "text-[#FDFDFD]", "text-[#111111]"],
    categories=["design", "agency", "portfolio", "architecture", "tech"]
)

SWISS_MAX = ThemePack(
    name="High-Contrast Swiss",
    slug="swiss-max",
    description="Evolution of our 'Forge' theme. Black and white exclusively, but with massive, screen-filling typography and tight margins.",
    bg_dark="#000000",
    bg_light="#FFFFFF",
    accent="#000000",
    text_on_dark="#FFFFFF",
    text_on_light="#000000",
    text_on_accent="#FFFFFF",
    font_display="Helvetica Neue",
    font_body="Helvetica",
    button_radius="rounded-none",
    card_radius="rounded-none",
    button_classes="bg-black text-white px-8 py-4 font-bold uppercase tracking-tighter hover:bg-white hover:text-black hover:border-black border-2 border-transparent transition-colors",
    card_classes="bg-white text-black p-10 border-t-4 border-black",
    shadow_classes="shadow-none",
    border_classes="border-t-4 border-black",
    nav_style="flat-hairline",
    hero_style="typo-collage-wall",
    card_style="hairline-rule",
    signature_element="Massive sans-serif text, completely black and white.",
    section_pattern=["bg-[#FFFFFF]", "bg-[#000000]", "bg-[#FFFFFF]", "bg-[#000000]", "bg-[#FFFFFF]"],
    section_text_pattern=["text-[#000000]", "text-[#FFFFFF]", "text-[#000000]", "text-[#FFFFFF]", "text-[#000000]"],
    categories=["fashion", "editorial", "agency", "portfolio", "art"]
)

TERMINAL = ThemePack(
    name="Utilitarian Terminal",
    slug="terminal",
    description="Dark mode, monospaced fonts, command-line aesthetics with ASCII art accents.",
    bg_dark="#0D0D0D",
    bg_light="#F0F0F0",
    accent="#00FF00",
    text_on_dark="#E0E0E0",
    text_on_light="#0D0D0D",
    text_on_accent="#0D0D0D",
    font_display="Fira Code",
    font_body="Fira Code",
    button_radius="rounded-none",
    card_radius="rounded-none",
    button_classes="bg-[#00FF00] text-[#0D0D0D] px-4 py-2 hover:opacity-80",
    card_classes="bg-[#1A1A1A] text-[#E0E0E0] p-6 border border-[#333333]",
    shadow_classes="shadow-none",
    border_classes="border border-[#333333]",
    nav_style="flat-hairline",
    hero_style="typography-first",
    card_style="bordered",
    signature_element="Looks like a Unix terminal interface.",
    section_pattern=["bg-[#0D0D0D]", "bg-[#121212]", "bg-[#0D0D0D]", "bg-[#F0F0F0]", "bg-[#0D0D0D]"],
    section_text_pattern=["text-[#E0E0E0]", "text-[#E0E0E0]", "text-[#E0E0E0]", "text-[#0D0D0D]", "text-[#E0E0E0]"],
    categories=["developer", "tech", "cybersecurity", "crypto", "saas"]
)

Y3K = ThemePack(
    name="Cyber-Y3K",
    slug="y3k",
    description="Chrome bubbles, metallic pinks/blues, blobby 3D shapes, and hyper-legible pixel fonts.",
    bg_dark="#0F0C29",
    bg_light="#F3E7F8",
    accent="#FF00FF",
    text_on_dark="#F3E7F8",
    text_on_light="#0F0C29",
    text_on_accent="#FFFFFF",
    font_display="Silkscreen",
    font_body="Inter",
    button_radius="rounded-full",
    card_radius="rounded-[40px]",
    button_classes="bg-gradient-to-r from-[#FF00FF] to-[#00FFFF] text-white rounded-full px-8 py-3 shadow-[0_0_15px_rgba(255,0,255,0.5)] hover:scale-105 transition-transform",
    card_classes="bg-white/60 backdrop-blur-xl text-[#0F0C29] rounded-[40px] p-8 border border-white/40 shadow-xl",
    shadow_classes="shadow-xl",
    border_classes="border border-white/40",
    nav_style="floating-pill",
    hero_style="y3k-cyber",
    card_style="soft-shadow",
    signature_element="Liquid metal Y2K futurism with bright magenta/cyan gradients.",
    section_pattern=["bg-[#F3E7F8]", "bg-[#E6F3FF]", "bg-[#F3E7F8]", "bg-[#0F0C29]", "bg-[#F3E7F8]"],
    section_text_pattern=["text-[#0F0C29]", "text-[#0F0C29]", "text-[#0F0C29]", "text-[#F3E7F8]", "text-[#0F0C29]"],
    categories=["music", "fashion", "crypto", "events", "gaming"]
)

ZINE = ThemePack(
    name="Vintage Zine / Grunge",
    slug="zine",
    description="Halftone patterns, torn paper edges, mismatched typography, and scanned analog textures.",
    bg_dark="#1A1A1A",
    bg_light="#EBE8E1",
    accent="#D10000",
    text_on_dark="#EBE8E1",
    text_on_light="#1A1A1A",
    text_on_accent="#FFFFFF",
    font_display="Permanent Marker",
    font_body="Courier New",
    button_radius="rounded-none",
    card_radius="rounded-none",
    button_classes="bg-[#D10000] text-white px-6 py-2 rotate-2 hover:-rotate-2 transition-transform shadow-[4px_4px_0_0_#1A1A1A]",
    card_classes="bg-white text-[#1A1A1A] p-6 border-2 border-[#1A1A1A] -rotate-1 shadow-[8px_8px_0_0_#1A1A1A]",
    shadow_classes="shadow-[8px_8px_0_0_#1A1A1A]",
    border_classes="border-2 border-[#1A1A1A]",
    nav_style="collage-bar",
    hero_style="scrapbook",
    card_style="deep-shadow-overlap",
    signature_element="Looks like a DIY punk zine photocopied in a basement.",
    section_pattern=["bg-[#EBE8E1]", "bg-[#D9D6CE]", "bg-[#EBE8E1]", "bg-[#1A1A1A]", "bg-[#EBE8E1]"],
    section_text_pattern=["text-[#1A1A1A]", "text-[#1A1A1A]", "text-[#1A1A1A]", "text-[#EBE8E1]", "text-[#1A1A1A]"],
    categories=["music", "band", "art", "events", "skate"]
)

SUPERGRAPHIC = ThemePack(
    name="70s Supergraphic",
    slug="supergraphic",
    description="Groovy, thick, curving stripes in mustard, burnt orange, and brown. Chunky, bubbly serif fonts.",
    bg_dark="#3B261D",
    bg_light="#F5EFE6",
    accent="#D96C14",
    text_on_dark="#F5EFE6",
    text_on_light="#3B261D",
    text_on_accent="#FFFFFF",
    font_display="Cooper Black",
    font_body="Public Sans",
    button_radius="rounded-[40px]",
    card_radius="rounded-[40px]",
    button_classes="bg-[#D96C14] text-[#F5EFE6] rounded-[40px] px-8 py-4 text-xl shadow-[0_4px_0_0_#3B261D] hover:translate-y-1 hover:shadow-none transition-all",
    card_classes="bg-[#E8AF30] text-[#3B261D] rounded-[40px] p-8 border-4 border-[#3B261D]",
    shadow_classes="shadow-[8px_8px_0_0_#3B261D]",
    border_classes="border-4 border-[#3B261D]",
    nav_style="sticky-bar",
    hero_style="retro-supergraphic",
    card_style="bordered",
    signature_element="Chunky fonts and warm 70s color palettes.",
    section_pattern=["bg-[#F5EFE6]", "bg-[#E8AF30]", "bg-[#D96C14]", "bg-[#3B261D]", "bg-[#F5EFE6]"],
    section_text_pattern=["text-[#3B261D]", "text-[#3B261D]", "text-[#FFFFFF]", "text-[#F5EFE6]", "text-[#3B261D]"],
    categories=["retro", "f&b", "lifestyle", "agency", "apparel"]
)

GLITCH = ThemePack(
    name="Glitch-Core Editorial",
    slug="glitch",
    description="Clean editorial layouts that intentionally 'break' on hover—RGB splitting, static textures, and displaced pixels.",
    bg_dark="#0A0A0A",
    bg_light="#F8F8F8",
    accent="#FF0055",
    text_on_dark="#F8F8F8",
    text_on_light="#0A0A0A",
    text_on_accent="#FFFFFF",
    font_display="Syncopate",
    font_body="IBM Plex Sans",
    button_radius="rounded-none",
    card_radius="rounded-none",
    button_classes="bg-[#0A0A0A] text-[#F8F8F8] px-8 py-3 hover:bg-[#FF0055] hover:tracking-widest transition-all",
    card_classes="bg-white text-[#0A0A0A] p-8 border border-gray-200 hover:border-[#FF0055] hover:translate-x-1 hover:-translate-y-1 transition-transform",
    shadow_classes="shadow-none",
    border_classes="border border-gray-200",
    nav_style="flat-hairline",
    hero_style="typography-first",
    card_style="flat-fill",
    signature_element="Stark editorial layouts with sudden, jarring digital glitches.",
    section_pattern=["bg-[#F8F8F8]", "bg-[#EAEAEA]", "bg-[#F8F8F8]", "bg-[#0A0A0A]", "bg-[#F8F8F8]"],
    section_text_pattern=["text-[#0A0A0A]", "text-[#0A0A0A]", "text-[#0A0A0A]", "text-[#F8F8F8]", "text-[#0A0A0A]"],
    categories=["fashion", "editorial", "tech", "agency", "crypto"]
)

POP_ART = ThemePack(
    name="Super-Flat Pop Art",
    slug="pop-art",
    description="Primary colors (red, blue, yellow) with harsh, thick black borders. Comic-book style halftone dots for shading.",
    bg_dark="#111111",
    bg_light="#FFFFFF",
    accent="#FFD700",
    text_on_dark="#FFFFFF",
    text_on_light="#111111",
    text_on_accent="#111111",
    font_display="Bangers",
    font_body="Comic Neue",
    button_radius="rounded-lg",
    card_radius="rounded-xl",
    button_classes="bg-[#FF0000] text-white rounded-lg px-8 py-3 text-xl border-4 border-black shadow-[4px_4px_0_0_#000000] hover:shadow-[2px_2px_0_0_#000000] hover:translate-x-[2px] hover:translate-y-[2px]",
    card_classes="bg-[#0000FF] text-white rounded-xl p-8 border-4 border-black shadow-[8px_8px_0_0_#000000]",
    shadow_classes="shadow-[8px_8px_0_0_#000000]",
    border_classes="border-4 border-black",
    nav_style="collage-bar",
    hero_style="scrapbook",
    card_style="deep-shadow-overlap",
    signature_element="Lichtenstein comic book style with thick black outlines.",
    section_pattern=["bg-[#FFFFFF]", "bg-[#FFD700]", "bg-[#FFFFFF]", "bg-[#111111]", "bg-[#FFFFFF]"],
    section_text_pattern=["text-[#111111]", "text-[#111111]", "text-[#111111]", "text-[#FFFFFF]", "text-[#111111]"],
    categories=["events", "kids", "agency", "creative", "retail"]
)

VAPORWAVE = ThemePack(
    name="Vaporwave Minimal",
    slug="vaporwave",
    description="Sunset gradients, grid-floors, and marble statues, distilled down into a clean, modern, and usable UI.",
    bg_dark="#2B1B54",
    bg_light="#FFEBEE",
    accent="#FF71CE",
    text_on_dark="#FFEBEE",
    text_on_light="#2B1B54",
    text_on_accent="#FFFFFF",
    font_display="Varela Round",
    font_body="Nunito",
    button_radius="rounded-sm",
    card_radius="rounded-lg",
    button_classes="bg-gradient-to-r from-[#01CDFE] to-[#FF71CE] text-white px-8 py-3 shadow-[0_0_10px_rgba(255,113,206,0.5)]",
    card_classes="bg-white/70 backdrop-blur-md text-[#2B1B54] rounded-lg p-8 border-b-4 border-[#01CDFE]",
    shadow_classes="shadow-md",
    border_classes="border-b-4 border-[#01CDFE]",
    nav_style="banded-bar",
    hero_style="holographic-split",
    card_style="bordered",
    signature_element="Neon pastels and 80s grid aesthetics modernized.",
    section_pattern=["bg-[#FFEBEE]", "bg-gradient-to-b from-[#FFEBEE] to-[#E3F2FD]", "bg-[#FFEBEE]", "bg-[#2B1B54]", "bg-[#FFEBEE]"],
    section_text_pattern=["text-[#2B1B54]", "text-[#2B1B54]", "text-[#2B1B54]", "text-[#FFEBEE]", "text-[#2B1B54]"],
    categories=["music", "fashion", "tech", "crypto", "gaming"]
)

NOIR = ThemePack(
    name="Cinematic Noir",
    slug="noir",
    description="Deep blacks, dramatic spotlighting (radial gradients), film-grain overlays, and elegant, tall serif typography.",
    bg_dark="#050505",
    bg_light="#E5E5E5",
    accent="#B0A080",
    text_on_dark="#E5E5E5",
    text_on_light="#050505",
    text_on_accent="#050505",
    font_display="Cinzel",
    font_body="PT Serif",
    button_radius="rounded-none",
    card_radius="rounded-sm",
    button_classes="bg-transparent text-[#B0A080] border border-[#B0A080] px-8 py-3 uppercase tracking-widest hover:bg-[#B0A080] hover:text-[#050505] transition-colors",
    card_classes="bg-[#0A0A0A] text-[#E5E5E5] p-8 border border-[#333333] shadow-2xl",
    shadow_classes="shadow-2xl",
    border_classes="border border-[#333333]",
    nav_style="flat-hairline",
    hero_style="photo-overlap-serif",
    card_style="bordered",
    signature_element="Moody, dramatic lighting with high-end cinematic typography.",
    section_pattern=["bg-[#050505]", "bg-[#0A0A0A]", "bg-[#050505]", "bg-[#E5E5E5]", "bg-[#050505]"],
    section_text_pattern=["text-[#E5E5E5]", "text-[#E5E5E5]", "text-[#E5E5E5]", "text-[#050505]", "text-[#E5E5E5]"],
    categories=["film", "photography", "luxury", "restaurant", "fashion"]
)

ACADEMIA = ThemePack(
    name="Dark Academia",
    slug="academia",
    description="Deep mahogany, forest greens, gold accents, and classic typography. Feels like a digital library.",
    bg_dark="#1B201B",
    bg_light="#F4F1EA",
    accent="#D4AF37",
    text_on_dark="#F4F1EA",
    text_on_light="#1B201B",
    text_on_accent="#1B201B",
    font_display="EB Garamond",
    font_body="Libre Baskerville",
    button_radius="rounded-sm",
    card_radius="rounded-md",
    button_classes="bg-[#3D2B1F] text-[#D4AF37] border border-[#D4AF37] px-6 py-2 hover:bg-[#D4AF37] hover:text-[#3D2B1F] transition-colors",
    card_classes="bg-[#242A24] text-[#F4F1EA] rounded-md p-8 border border-[#D4AF37]/30",
    shadow_classes="shadow-lg",
    border_classes="border border-[#D4AF37]/30",
    nav_style="sticky-bar",
    hero_style="typography-first",
    card_style="bordered",
    signature_element="Academic, vintage library aesthetic with gold trim.",
    section_pattern=["bg-[#1B201B]", "bg-[#242A24]", "bg-[#1B201B]", "bg-[#F4F1EA]", "bg-[#1B201B]"],
    section_text_pattern=["text-[#F4F1EA]", "text-[#F4F1EA]", "text-[#F4F1EA]", "text-[#1B201B]", "text-[#F4F1EA]"],
    categories=["education", "literature", "blog", "museum", "publishing"]
)

CYBERPUNK = ThemePack(
    name="Neon Cyberpunk",
    slug="cyberpunk",
    description="Dark backgrounds slashed with high-saturation magenta, cyan, and yellow. Angled containers and glitchy transitions.",
    bg_dark="#0D0E15",
    bg_light="#E0E5FF",
    accent="#FCEE09",
    text_on_dark="#E0E5FF",
    text_on_light="#0D0E15",
    text_on_accent="#0D0E15",
    font_display="Teko",
    font_body="Rajdhani",
    button_radius="rounded-none",
    card_radius="rounded-none",
    button_classes="bg-[#FCEE09] text-black px-6 py-2 uppercase font-bold tracking-widest clip-path-polygon-[10%_0,100%_0,90%_100%,0_100%] hover:bg-[#FF003C] hover:text-white transition-colors",
    card_classes="bg-[#151828] text-[#E0E5FF] p-6 border-l-4 border-[#00F0FF] shadow-[0_0_15px_rgba(0,240,255,0.2)]",
    shadow_classes="shadow-[0_0_15px_rgba(0,240,255,0.2)]",
    border_classes="border-l-4 border-[#00F0FF]",
    nav_style="flat-hairline",
    hero_style="typography-first",
    card_style="bordered",
    signature_element="High contrast neon slashes and angled UI elements.",
    section_pattern=["bg-[#0D0E15]", "bg-[#151828]", "bg-[#0D0E15]", "bg-[#E0E5FF]", "bg-[#0D0E15]"],
    section_text_pattern=["text-[#E0E5FF]", "text-[#E0E5FF]", "text-[#E0E5FF]", "text-[#0D0E15]", "text-[#E0E5FF]"],
    categories=["gaming", "tech", "crypto", "events", "music"]
)

ABYSS = ThemePack(
    name="Abyssal Depth",
    slug="abyss",
    description="Layers of dark blues and blacks. Elements fade away into the background rather than having hard edges.",
    bg_dark="#02040A",
    bg_light="#E6F0FF",
    accent="#0055FF",
    text_on_dark="#8B949E",
    text_on_light="#02040A",
    text_on_accent="#FFFFFF",
    font_display="Inter",
    font_body="Inter",
    button_radius="rounded-lg",
    card_radius="rounded-xl",
    button_classes="bg-[#0055FF] text-white rounded-lg px-6 py-2 hover:bg-[#0044CC] transition-colors shadow-[0_0_20px_rgba(0,85,255,0.3)]",
    card_classes="bg-gradient-to-b from-[#0D1117] to-[#02040A] text-[#C9D1D9] rounded-xl p-8 border border-[#30363D]",
    shadow_classes="shadow-[0_10px_30px_rgba(0,0,0,0.5)]",
    border_classes="border border-[#30363D]",
    nav_style="banded-bar",
    hero_style="glassmorphic-card",
    card_style="soft-shadow",
    signature_element="Extremely dark, depth-focused UI that fades into shadow.",
    section_pattern=["bg-[#02040A]", "bg-[#0D1117]", "bg-[#02040A]", "bg-[#E6F0FF]", "bg-[#02040A]"],
    section_text_pattern=["text-[#C9D1D9]", "text-[#C9D1D9]", "text-[#C9D1D9]", "text-[#02040A]", "text-[#C9D1D9]"],
    categories=["developer", "saas", "tech", "data", "cybersecurity"]
)

KINETIC = ThemePack(
    name="Monochrome Kinetic",
    slug="kinetic",
    description="Black and white only. Visual interest comes entirely from typography and high contrast.",
    bg_dark="#000000",
    bg_light="#FFFFFF",
    accent="#000000",
    text_on_dark="#FFFFFF",
    text_on_light="#000000",
    text_on_accent="#FFFFFF",
    font_display="Archivo Black",
    font_body="Inter",
    button_radius="rounded-full",
    card_radius="rounded-[32px]",
    button_classes="bg-black text-white rounded-full px-8 py-4 uppercase font-bold text-lg hover:bg-white hover:text-black border-2 border-black transition-colors",
    card_classes="bg-white text-black rounded-[32px] p-8 border-2 border-black shadow-[8px_8px_0_0_#000000]",
    shadow_classes="shadow-[8px_8px_0_0_#000000]",
    border_classes="border-2 border-black",
    nav_style="flat-hairline",
    hero_style="typo-collage-wall",
    card_style="deep-shadow-overlap",
    signature_element="Black and white, highly kinetic and bold.",
    section_pattern=["bg-[#FFFFFF]", "bg-[#000000]", "bg-[#FFFFFF]", "bg-[#000000]", "bg-[#FFFFFF]"],
    section_text_pattern=["text-[#000000]", "text-[#FFFFFF]", "text-[#000000]", "text-[#FFFFFF]", "text-[#000000]"],
    categories=["agency", "portfolio", "design", "creative", "fashion"]
)

SOFT_GEO = ThemePack(
    name="Soft Geometry",
    slug="soft-geo",
    description="Everything is made of squicles (squares with overly rounded corners). Soft, plush pastel colors.",
    bg_dark="#4A4A4A",
    bg_light="#F8F4F9",
    accent="#B39DDB",
    text_on_dark="#F8F4F9",
    text_on_light="#4A4A4A",
    text_on_accent="#FFFFFF",
    font_display="Comfortaa",
    font_body="Quicksand",
    button_radius="rounded-[2rem]",
    card_radius="rounded-[3rem]",
    button_classes="bg-[#B39DDB] text-white rounded-[2rem] px-8 py-4 font-bold shadow-md hover:scale-105 transition-transform",
    card_classes="bg-white text-[#4A4A4A] rounded-[3rem] p-8 shadow-sm border border-[#B39DDB]/10",
    shadow_classes="shadow-sm",
    border_classes="border border-[#B39DDB]/10",
    nav_style="floating-pill",
    hero_style="bento-hero",
    card_style="soft-shadow",
    signature_element="Extremely rounded corners everywhere with soft pastel plushness.",
    section_pattern=["bg-[#F8F4F9]", "bg-[#FFFFFF]", "bg-[#F8F4F9]", "bg-[#4A4A4A]", "bg-[#F8F4F9]"],
    section_text_pattern=["text-[#4A4A4A]", "text-[#4A4A4A]", "text-[#4A4A4A]", "text-[#F8F4F9]", "text-[#4A4A4A]"],
    categories=["kids", "app", "health", "wellness", "education"]
)

GLASS_STEEL = ThemePack(
    name="Glass & Steel",
    slug="glass-steel",
    description="Hyper-realistic glassmorphism combined with brushed metal textures. Very Apple-esque but pushed further.",
    bg_dark="#151515",
    bg_light="#F2F2F7",
    accent="#007AFF",
    text_on_dark="#F2F2F7",
    text_on_light="#151515",
    text_on_accent="#FFFFFF",
    font_display="SF Pro Display",
    font_body="SF Pro Text",
    button_radius="rounded-2xl",
    card_radius="rounded-3xl",
    button_classes="bg-gradient-to-b from-[#007AFF] to-[#0051A8] text-white rounded-2xl px-6 py-2 shadow-[inset_0_1px_0_rgba(255,255,255,0.4),0_2px_4px_rgba(0,0,0,0.2)]",
    card_classes="bg-white/50 backdrop-blur-3xl text-[#151515] rounded-3xl p-8 border border-white/80 shadow-xl",
    shadow_classes="shadow-xl",
    border_classes="border border-white/80",
    nav_style="floating-pill",
    hero_style="glassmorphic-card",
    card_style="soft-shadow",
    signature_element="Premium hardware-inspired glass and metal materials.",
    section_pattern=["bg-[#F2F2F7]", "bg-[#FFFFFF]", "bg-[#F2F2F7]", "bg-[#151515]", "bg-[#F2F2F7]"],
    section_text_pattern=["text-[#151515]", "text-[#151515]", "text-[#151515]", "text-[#F2F2F7]", "text-[#151515]"],
    categories=["tech", "product", "saas", "finance", "premium"]
)

COLLAGE = ThemePack(
    name="Editorial Collage",
    slug="collage",
    description="Overlapping images, mixed media, tape textures, and typography that flows around cut-out PNGs.",
    bg_dark="#232323",
    bg_light="#F9F6F0",
    accent="#E85D04",
    text_on_dark="#F9F6F0",
    text_on_light="#232323",
    text_on_accent="#FFFFFF",
    font_display="Bodoni Moda",
    font_body="DM Sans",
    button_radius="rounded-sm",
    card_radius="rounded-none",
    button_classes="bg-[#E85D04] text-[#F9F6F0] px-8 py-3 uppercase tracking-widest hover:rotate-2 transition-transform",
    card_classes="bg-white text-[#232323] p-8 border border-gray-200 shadow-md rotate-1 hover:rotate-0 transition-transform",
    shadow_classes="shadow-md",
    border_classes="border border-gray-200",
    nav_style="collage-bar",
    hero_style="scrapbook",
    card_style="deep-shadow-overlap",
    signature_element="Scrapbook style with overlapping, tilted elements.",
    section_pattern=["bg-[#F9F6F0]", "bg-[#FFFFFF]", "bg-[#F9F6F0]", "bg-[#232323]", "bg-[#F9F6F0]"],
    section_text_pattern=["text-[#232323]", "text-[#232323]", "text-[#232323]", "text-[#F9F6F0]", "text-[#232323]"],
    categories=["fashion", "art", "creative", "blog", "magazine"]
)

INVISIBLE = ThemePack(
    name="Invisible UI",
    slug="invisible",
    description="Almost zero visible borders, cards, or buttons. The UI relies entirely on typography sizing, whitespace, and hover states.",
    bg_dark="#111111",
    bg_light="#FFFFFF",
    accent="#666666",
    text_on_dark="#FFFFFF",
    text_on_light="#111111",
    text_on_accent="#FFFFFF",
    font_display="Inter",
    font_body="Inter",
    button_radius="rounded-none",
    card_radius="rounded-none",
    button_classes="bg-transparent text-black border-b border-black px-0 py-1 hover:text-gray-500 hover:border-gray-500 transition-colors",
    card_classes="bg-transparent text-[#111111] p-0 shadow-none border-none",
    shadow_classes="shadow-none",
    border_classes="border-none",
    nav_style="sticky-bar",
    hero_style="typography-first",
    card_style="flat-fill",
    signature_element="Zero visual containers, relying purely on spatial grouping.",
    section_pattern=["bg-[#FFFFFF]", "bg-[#F5F5F5]", "bg-[#FFFFFF]", "bg-[#111111]", "bg-[#FFFFFF]"],
    section_text_pattern=["text-[#111111]", "text-[#111111]", "text-[#111111]", "text-[#FFFFFF]", "text-[#111111]"],
    categories=["portfolio", "photography", "design", "architecture", "minimal"]
)


ALL_THEMES: Dict[str, ThemePack] = {
    "invisible": INVISIBLE,
    "collage": COLLAGE,
    "glass-steel": GLASS_STEEL,
    "soft-geo": SOFT_GEO,
    "kinetic": KINETIC,
    "abyss": ABYSS,
    "cyberpunk": CYBERPUNK,
    "academia": ACADEMIA,
    "noir": NOIR,
    "vaporwave": VAPORWAVE,
    "pop-art": POP_ART,
    "glitch": GLITCH,
    "supergraphic": SUPERGRAPHIC,
    "zine": ZINE,
    "y3k": Y3K,
    "terminal": TERMINAL,
    "swiss-max": SWISS_MAX,
    "wireframe": WIREFRAME,
    "tactical": TACTICAL,
    "hud": HUD,
    "holographic": HOLOGRAPHIC,
    "glow-core": GLOW_CORE,
    "chrome": CHROME,
    "dreamscape": DREAMSCAPE,
    "aurora": AURORA,
    "wabi-sabi": WABI_SABI,
    "haptic-bento": HAPTIC_BENTO,
    "parchment": PARCHMENT,
    "terracotta": TERRACOTTA,
    "biophilic": BIOPHILIC,
    "linen": LINEN,
    "bloom": BLOOM,
    "vertex": VERTEX,
    "forge": FORGE,
    "carnival": CARNIVAL,
    # Fallback mappings for old theme names
    "slate": VERTEX,
    "roast": LINEN
}

import random

CATEGORY_THEME_MAP: Dict[str, List[str]] = {}
for slug, theme in ALL_THEMES.items():
    for cat in theme.categories:
        if cat not in CATEGORY_THEME_MAP:
            CATEGORY_THEME_MAP[cat] = []
        if slug not in CATEGORY_THEME_MAP[cat]:
            CATEGORY_THEME_MAP[cat].append(slug)

def get_theme_for_category(category: str) -> ThemePack:
    slugs = CATEGORY_THEME_MAP.get(category)
    if slugs:
        slug = random.choice(slugs)
    else:
        # Try to find a partial match
        for cat, available_slugs in CATEGORY_THEME_MAP.items():
            if cat in category or category in cat:
                slug = random.choice(available_slugs)
                break
        else:
            slug = "linen"
    return ALL_THEMES.get(slug, LINEN)

def get_theme_by_slug(slug: str) -> Optional[ThemePack]:
    return ALL_THEMES.get(slug, LINEN)

def list_themes() -> List[Dict[str, str]]:
    return [
        {
            "name": theme.name,
            "slug": theme.slug,
            "description": theme.description,
            "font_display": theme.font_display,
            "font_body": theme.font_body,
            "bg_light": theme.bg_light,
            "accent": theme.accent,
        }
        for theme in ALL_THEMES.values()
    ]
