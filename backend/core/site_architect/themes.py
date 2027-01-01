"""Style presets (14 families), user/design_context overrides, and WCAG AA enforcement (R10-R11)."""
from __future__ import annotations

import random
import re
from typing import Dict, Optional, Tuple

from core.site_architect.page_spec import ThemeTokens

STYLE_PRESETS: Dict[str, ThemeTokens] = {
    "editorial-light": ThemeTokens(
        preset_id="editorial-light",
        bg="#FAF8F5",
        surface="#FFFFFF",
        text="#141413",
        muted="#57534E",
        accent="#2D4A3E",
        accent_text="#FAF8F5",
        border="#E5E0D8",
        radius_card="rounded-xl",
        radius_btn="rounded-lg",
        radius_nav="rounded-xl",
        spacing_section="py-16 md:py-20",
        font_display="font-['Fraunces',serif]",
        font_body="font-sans",
        motion="subtle",
    ),
    "midnight-saas": ThemeTokens(
        preset_id="midnight-saas",
        bg="#09090B",
        surface="#18181B",
        text="#FAFAFA",
        muted="#A1A1AA",
        accent="#0284C7",
        accent_text="#FFFFFF",
        border="#27272A",
        radius_card="rounded-xl",
        radius_btn="rounded-lg",
        radius_nav="rounded-lg",
        spacing_section="py-16 md:py-24",
        font_display="font-sans",
        font_body="font-sans",
        motion="snappy",
    ),
    "swiss-mono": ThemeTokens(
        preset_id="swiss-mono",
        bg="#F5F5F4",
        surface="#FFFFFF",
        text="#0A0A0A",
        muted="#525252",
        accent="#B91C1C",
        accent_text="#FFFFFF",
        border="#D6D3D1",
        radius_card="rounded-none",
        radius_btn="rounded-none",
        radius_nav="rounded-none",
        spacing_section="py-14 md:py-20",
        font_display="font-['Space_Mono',monospace]",
        font_body="font-['Space_Mono',monospace]",
        motion="none",
    ),
    "cyber-neon": ThemeTokens(
        preset_id="cyber-neon",
        bg="#05050A",
        surface="#10101A",
        text="#F8FAFC",
        muted="#94A3B8",
        accent="#D946EF",
        accent_text="#05050A",
        border="#2E1065",
        radius_card="rounded-lg",
        radius_btn="rounded-md",
        radius_nav="rounded-lg",
        spacing_section="py-16 md:py-24",
        font_display="font-['Space_Mono',monospace]",
        font_body="font-sans",
        motion="snappy",
    ),
    "meadow": ThemeTokens(
        preset_id="meadow",
        bg="#FFFFFF",
        surface="#F4F9FF",
        text="#161616",
        muted="#475569",
        accent="#6FB8F5",
        accent_text="#161616",
        border="#DBEAFE",
        radius_card="rounded-3xl",
        radius_btn="rounded-full",
        radius_nav="rounded-full",
        spacing_section="py-16 md:py-20",
        font_display="font-['Bricolage_Grotesque',sans-serif]",
        font_body="font-['Figtree',sans-serif]",
        motion="subtle",
    ),
    "painted": ThemeTokens(
        preset_id="painted",
        bg="#F3EFE4",
        surface="#FFFFFF",
        text="#161616",
        muted="#57534E",
        accent="#A8CFE0",
        accent_text="#161616",
        border="#E2DDD0",
        radius_card="rounded-xl",
        radius_btn="rounded-lg",
        radius_nav="rounded-xl",
        spacing_section="py-16 md:py-20",
        font_display="font-['Instrument_Serif',serif]",
        font_body="font-['Instrument_Sans',sans-serif]",
        motion="subtle",
    ),
    "fin": ThemeTokens(
        preset_id="fin",
        bg="#F7F9FF",
        surface="#FFFFFF",
        text="#161616",
        muted="#475569",
        accent="#1F6FE5",
        accent_text="#FFFFFF",
        border="#DCE5F9",
        radius_card="rounded-2xl",
        radius_btn="rounded-xl",
        radius_nav="rounded-xl",
        spacing_section="py-16 md:py-22",
        font_display="font-['Urbanist',sans-serif]",
        font_body="font-['Urbanist',sans-serif]",
        motion="snappy",
    ),
    "spiral": ThemeTokens(
        preset_id="spiral",
        bg="#F0DFC0",
        surface="#FFFBF2",
        text="#161616",
        muted="#57534E",
        accent="#0B38A8",
        accent_text="#FFFFFF",
        border="#D8C4A0",
        radius_card="rounded",
        radius_btn="rounded",
        radius_nav="rounded",
        spacing_section="py-16 md:py-20",
        font_display="font-['Newsreader',serif]",
        font_body="font-['Inter_Tight',sans-serif]",
        motion="none",
    ),
    "poster": ThemeTokens(
        preset_id="poster",
        bg="#FFF6DA",
        surface="#FFFFFF",
        text="#161616",
        muted="#57534E",
        accent="#F29A1F",
        accent_text="#161616",
        border="#EEDB9F",
        radius_card="rounded-lg",
        radius_btn="rounded-md",
        radius_nav="rounded-lg",
        spacing_section="py-14 md:py-20",
        font_display="font-['Oswald',sans-serif]",
        font_body="font-['Source_Serif_4',serif]",
        motion="subtle",
    ),
    "museum": ThemeTokens(
        preset_id="museum",
        bg="#045A2B",
        surface="#064E26",
        text="#FFFFFF",
        muted="#D1FAE5",
        accent="#2EE88A",
        accent_text="#045A2B",
        border="#15803D",
        radius_card="rounded-xl",
        radius_btn="rounded-lg",
        radius_nav="rounded-xl",
        spacing_section="py-16 md:py-24",
        font_display="font-['Anton',sans-serif]",
        font_body="font-['Lato',sans-serif]",
        motion="subtle",
    ),
    "consult": ThemeTokens(
        preset_id="consult",
        bg="#FFFFFF",
        surface="#F8FAFC",
        text="#161616",
        muted="#475569",
        accent="#B4E619",
        accent_text="#161616",
        border="#E2E8F0",
        radius_card="rounded-3xl",
        radius_btn="rounded-full",
        radius_nav="rounded-full",
        spacing_section="py-16 md:py-20",
        font_display="font-['Work_Sans',sans-serif]",
        font_body="font-['Work_Sans',sans-serif]",
        motion="snappy",
    ),
    "phone": ThemeTokens(
        preset_id="phone",
        bg="#FFFFFF",
        surface="#F7FEE7",
        text="#161616",
        muted="#4B5563",
        accent="#C8EF72",
        accent_text="#161616",
        border="#E5E7EB",
        radius_card="rounded-2xl",
        radius_btn="rounded-full",
        radius_nav="rounded-2xl",
        spacing_section="py-16 md:py-20",
        font_display="font-['DM_Sans',sans-serif]",
        font_body="font-['DM_Sans',sans-serif]",
        motion="snappy",
    ),
    "burst": ThemeTokens(
        preset_id="burst",
        bg="#FAF3EA",
        surface="#FFFFFF",
        text="#161616",
        muted="#57534E",
        accent="#FF6F59",
        accent_text="#161616",
        border="#EADBC8",
        radius_card="rounded-xl",
        radius_btn="rounded-lg",
        radius_nav="rounded-xl",
        spacing_section="py-16 md:py-20",
        font_display="font-['Merriweather',serif]",
        font_body="font-['Figtree',sans-serif]",
        motion="subtle",
    ),
    "orbit": ThemeTokens(
        preset_id="orbit",
        bg="#FFFFFF",
        surface="#FAF5FF",
        text="#161616",
        muted="#52525B",
        accent="#A855F7",
        accent_text="#FFFFFF",
        border="#E9D5FF",
        radius_card="rounded-2xl",
        radius_btn="rounded-full",
        radius_nav="rounded-full",
        spacing_section="py-16 md:py-20",
        font_display="font-['Poppins',sans-serif]",
        font_body="font-['Poppins',sans-serif]",
        motion="snappy",
    ),
}


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return (20, 20, 19)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _relative_luminance(hex_color: str) -> float:
    r, g, b = _hex_to_rgb(hex_color)
    channels = []
    for c in (r / 255.0, g / 255.0, b / 255.0):
        channels.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(hex1: str, hex2: str) -> float:
    """Compute WCAG 2.x contrast ratio between two hex colors."""
    l1 = _relative_luminance(hex1)
    l2 = _relative_luminance(hex2)
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def _ensure_aa_pair(fg: str, bg: str, min_ratio: float = 4.5) -> str:
    if contrast_ratio(fg, bg) >= min_ratio:
        return fg
    dark_choice, light_choice = "#111111", "#FAFAFA"
    return dark_choice if contrast_ratio(dark_choice, bg) >= contrast_ratio(light_choice, bg) else light_choice


def enforce_wcag_aa(tokens: ThemeTokens) -> ThemeTokens:
    """Ensure text, muted, and accent_text meet WCAG AA (>= 4.5:1) against their surfaces."""
    text = _ensure_aa_pair(tokens.text, tokens.bg, 4.5)
    text = _ensure_aa_pair(text, tokens.surface, 4.5)
    muted = _ensure_aa_pair(tokens.muted, tokens.bg, 4.5)
    muted = _ensure_aa_pair(muted, tokens.surface, 4.5)
    accent_text = _ensure_aa_pair(tokens.accent_text, tokens.accent, 4.5)
    return tokens.model_copy(update={"text": text, "muted": muted, "accent_text": accent_text})


def _pick_preset_by_vibe(low: str, industry: str, seed: int) -> str:
    rng = random.Random(seed)
    if any(k in low for k in ("cyberpunk", "futuristic", "neon", "vr", "gaming", "sci-fi")):
        return "cyber-neon"
    if any(k in low for k in ("dark mode", "midnight", "obsidian")):
        return "midnight-saas"
    if any(k in low for k in ("swiss", "brutalist", "space mono", "0px", "zero border-radius")):
        return "swiss-mono"
    if any(k in low for k in ("playful", "pastel", "colorful", "friendly", "creative", "vibrant")):
        return rng.choice(["meadow", "poster", "burst", "orbit"])
    if any(k in low for k in ("museum", "exhibition", "gallery", "botanical", "forest")):
        return rng.choice(["museum", "painted", "editorial-light"])
    if industry == "saas":
        return rng.choice(["midnight-saas", "fin", "orbit", "phone"])
    if industry == "agency":
        return rng.choice(["consult", "spiral", "museum", "burst"])
    if industry == "portfolio":
        return rng.choice(["painted", "spiral", "editorial-light", "poster"])
    if industry == "store":
        return rng.choice(["editorial-light", "burst", "meadow", "painted"])
    return rng.choice(list(STYLE_PRESETS.keys()))


def resolve_theme(
    prompt: str = "",
    design_context: str = "",
    preset_id: Optional[str] = None,
    industry: str = "general",
    seed: int = 42,
) -> ThemeTokens:
    """Select a base preset and apply user hex, font, radius, and design_context overrides (R10-R11)."""
    combined = f"{design_context}\n{prompt}".strip()
    low = combined.lower()

    if preset_id and preset_id in STYLE_PRESETS:
        base_id = preset_id
    else:
        base_id = _pick_preset_by_vibe(low, industry, seed)

    tokens = STYLE_PRESETS[base_id].model_copy()

    prompt_hexes = list(dict.fromkeys(re.findall(r"#[0-9A-Fa-f]{6}\b", prompt or "")))
    ctx_hexes = list(dict.fromkeys(re.findall(r"#[0-9A-Fa-f]{6}\b", design_context or "")))
    hexes = prompt_hexes or ctx_hexes

    updates: Dict[str, str] = {}
    if len(hexes) >= 1:
        bg = hexes[0]
        is_light = _relative_luminance(bg) > 0.4
        updates["bg"] = bg
        updates["surface"] = "#FFFFFF" if is_light else "#18181B"
        updates["text"] = "#141413" if is_light else "#FAFAFA"
        updates["muted"] = "#57534E" if is_light else "#A1A1AA"
        updates["border"] = "#E5E0D8" if is_light else "#27272A"
    if len(hexes) >= 2:
        updates["accent"] = hexes[1]
        updates["accent_text"] = updates.get("bg", tokens.bg)

    if any(k in low for k in ("0px", "zero border-radius", "sharp corner", "no border-radius", "brutalist")):
        updates["radius_card"] = "rounded-none"
        updates["radius_btn"] = "rounded-none"
        updates["radius_nav"] = "rounded-none"
    elif "pill" in low or "rounded-full" in low:
        updates["radius_card"] = "rounded-2xl"
        updates["radius_btn"] = "rounded-full"
        updates["radius_nav"] = "rounded-full"

    if "space mono" in low:
        updates["font_body"] = "font-['Space_Mono',monospace]"
        updates["font_display"] = "font-['Space_Mono',monospace]"
    if "fraunces" in low:
        updates["font_display"] = "font-['Fraunces',serif]"
    elif "playfair" in low:
        updates["font_display"] = "font-['Playfair_Display',serif]"

    if updates:
        tokens = tokens.model_copy(update=updates)

    return enforce_wcag_aa(tokens)
