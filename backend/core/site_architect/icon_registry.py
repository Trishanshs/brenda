"""
Icon Registry — Concept-to-Tabler-Icon Mapping
Maps semantic concept keywords to Tabler icon names for consistent,
non-duplicate icon assignment across generated site sections.

Uses Tabler Icons (https://tabler.io/icons) — MIT licensed, 5400+ icons.
"""

from typing import Dict, List, Optional
import random

# ─────────────────────────────────────────────
# CONCEPT → ICON MAPPING
# ─────────────────────────────────────────────
# Each key is a semantic concept (lowercase). Value is the Tabler icon name.
# These are used by:
#   1. PrompterLayer — to feed allowed icon names to the LLM prompt
#   2. ContentValidator — to reassign duplicates from the same category
#   3. _render_section — to emit inline SVG references instead of unicode glyphs

ICON_MAP: Dict[str, str] = {
    # ── General Business ──
    "care": "heart-handshake",
    "quality": "rosette-discount-check",
    "trust": "shield-check",
    "speed": "bolt",
    "innovation": "bulb",
    "growth": "trending-up",
    "support": "headset",
    "team": "users-group",
    "global": "world",
    "local": "map-pin",
    "analytics": "chart-bar",
    "data": "database",
    "integration": "puzzle",
    "automation": "robot",
    "customization": "adjustments",
    "scalability": "arrows-maximize",
    "reliability": "server",
    "performance": "gauge",
    "savings": "piggy-bank",
    "value": "diamond",
    "award": "trophy",
    "certification": "certificate",
    "guarantee": "shield-check-filled",
    "experience": "star",
    "history": "clock",
    "milestone": "flag",

    # ── Coffee / Food / Hospitality ──
    "coffee": "coffee",
    "food": "chef-hat",
    "restaurant": "tools-kitchen-2",
    "bakery": "bread",
    "organic": "plant",
    "fresh": "leaf",
    "harvest": "plant-2",
    "roasting": "flame",
    "brewing": "coffee",
    "tasting": "glass-full",
    "menu": "menu-2",
    "reservation": "calendar-event",
    "delivery": "truck-delivery",
    "catering": "soup",

    # ── Sustainability / Environment ──
    "sustainability": "leaf",
    "eco": "recycle",
    "green": "tree",
    "renewable": "sun",
    "carbon": "cloud",
    "recycling": "recycle",
    "conservation": "trees",
    "biodiversity": "butterfly",
    "water": "droplet",
    "energy": "bolt",
    "climate": "temperature",

    # ── Community / Social ──
    "community": "users",
    "social": "message-circle",
    "network": "network",
    "collaboration": "users-group",
    "partnership": "handshake",
    "volunteering": "heart",
    "charity": "heart-handshake",
    "education": "school",
    "mentorship": "user-check",
    "events": "calendar-event",
    "feedback": "message-dots",

    # ── Tech / SaaS ──
    "security": "lock",
    "privacy": "eye-off",
    "cloud": "cloud",
    "api": "api",
    "code": "code",
    "mobile": "device-mobile",
    "desktop": "device-desktop",
    "browser": "browser",
    "deployment": "rocket",
    "monitoring": "activity",
    "testing": "test-pipe",
    "devops": "git-branch",
    "ai": "brain",
    "machine_learning": "cpu",
    "blockchain": "link",

    # ── Health / Wellness ──
    "health": "heartbeat",
    "fitness": "run",
    "yoga": "yoga",
    "meditation": "mood-smile",
    "nutrition": "apple",
    "therapy": "stethoscope",
    "mindfulness": "brain",
    "sleep": "moon",
    "recovery": "first-aid-kit",
    "wellness": "spa",

    # ── Creative / Portfolio ──
    "design": "palette",
    "photography": "camera",
    "video": "video",
    "music": "music",
    "writing": "pencil",
    "illustration": "brush",
    "branding": "brand-figma",
    "ux": "layout",
    "print": "printer",
    "animation": "movie",

    # ── Real Estate ──
    "property": "building",
    "home": "home",
    "apartment": "building-skyscraper",
    "commercial": "building-store",
    "location": "map-pin",
    "investment": "chart-line",
    "mortgage": "receipt",
    "inspection": "search",
    "virtual_tour": "360",
    "floor_plan": "layout-grid",

    # ── Fitness / Sports ──
    "training": "barbell",
    "running": "run",
    "cycling": "bike",
    "swimming": "swimming",
    "strength": "barbell",
    "cardio": "heartbeat",
    "coaching": "user-star",
    "competition": "trophy",
    "membership": "id",
    "equipment": "tool",

    # ── Legal / Professional Services ──
    "legal": "gavel",
    "consulting": "briefcase",
    "accounting": "calculator",
    "finance": "coin",
    "insurance": "shield",
    "compliance": "clipboard-check",
    "contract": "file-text",
    "advisory": "info-circle",
}


# ─────────────────────────────────────────────
# CATEGORY → ICON SUBSETS
# ─────────────────────────────────────────────
# For each business category, the most relevant icon concepts.
# Used to constrain which icons the LLM can assign.

CATEGORY_ICONS: Dict[str, List[str]] = {
    "coffee_shop": [
        "coffee", "roasting", "brewing", "tasting", "organic",
        "sustainability", "community", "quality", "fresh", "harvest",
        "care", "delivery", "menu", "award",
    ],
    "restaurant": [
        "food", "chef-hat", "menu", "reservation", "delivery",
        "catering", "organic", "fresh", "quality", "tasting",
        "community", "award", "sustainability", "care",
    ],
    "saas_tech": [
        "security", "cloud", "api", "speed", "analytics",
        "integration", "automation", "scalability", "reliability",
        "performance", "deployment", "monitoring", "innovation", "code",
    ],
    "fitness": [
        "training", "running", "strength", "cardio", "coaching",
        "community", "competition", "membership", "nutrition",
        "health", "performance", "growth", "team", "award",
    ],
    "agency": [
        "design", "branding", "innovation", "collaboration",
        "photography", "video", "ux", "growth", "analytics",
        "global", "team", "award", "quality", "speed",
    ],
    "law_firm": [
        "legal", "consulting", "compliance", "contract", "trust",
        "experience", "advisory", "certification", "guarantee",
        "history", "team", "support", "global", "award",
    ],
    "real_estate": [
        "property", "home", "location", "investment", "inspection",
        "virtual_tour", "floor_plan", "trust", "experience",
        "community", "growth", "quality", "support", "guarantee",
    ],
    "wellness": [
        "health", "fitness", "yoga", "meditation", "nutrition",
        "therapy", "mindfulness", "sleep", "recovery", "wellness",
        "care", "community", "sustainability", "organic",
    ],
    "ecommerce": [
        "delivery", "quality", "savings", "value", "speed",
        "support", "guarantee", "trust", "customization",
        "global", "innovation", "analytics", "security", "growth",
    ],
    "portfolio": [
        "design", "photography", "video", "illustration", "branding",
        "writing", "ux", "animation", "innovation", "award",
        "quality", "experience", "collaboration", "code",
    ],
}


def get_icon_name(concept: str) -> str:
    """Resolve a concept keyword to its Tabler icon name."""
    return ICON_MAP.get(concept.lower().strip(), "star")


def get_allowed_icons(category: str) -> List[str]:
    """Get the list of allowed icon concepts for a business category."""
    return CATEGORY_ICONS.get(category, list(ICON_MAP.keys())[:20])


def get_unique_icons(category: str, count: int = 3, exclude: Optional[List[str]] = None) -> List[str]:
    """
    Pick `count` unique icon concepts from the category's allowed set,
    excluding any in `exclude`. Ensures resolved Tabler icon names are
    all distinct (different concepts can map to the same icon).
    """
    exclude = set(exclude or [])
    pool = [c for c in get_allowed_icons(category) if c not in exclude]
    if len(pool) < count:
        # Extend from the full icon map
        extras = [k for k in ICON_MAP if k not in exclude and k not in pool]
        pool.extend(extras)

    # Shuffle to avoid deterministic patterns
    random.shuffle(pool)

    # Pick concepts ensuring resolved icon names are unique
    selected = []
    seen_icon_names = set()
    for concept in pool:
        icon_name = ICON_MAP.get(concept, concept)
        if icon_name not in seen_icon_names:
            selected.append(concept)
            seen_icon_names.add(icon_name)
            if len(selected) == count:
                break

    return selected


def get_tabler_svg_class(concept: str) -> str:
    """
    Returns the Tabler icon CSS class for use in rendered HTML.
    Format: 'ti ti-{icon-name}'
    """
    icon_name = get_icon_name(concept)
    return f"ti ti-{icon_name}"


def get_icon_names_list() -> List[str]:
    """Return all available icon concept names (for LLM prompts)."""
    return sorted(ICON_MAP.keys())
