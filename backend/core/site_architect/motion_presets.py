"""
Motion Presets — Curated Framer Motion Animation Configurations
Adds the polish layer (Stage 5) to generated sites.

Per PRD Section 4.5:
- Animation is applied as a final, separable pass using Framer Motion
- NOT Magic MCP's unshipped enhancement feature
- Every animation respects prefers-reduced-motion
- Capped at ~300ms for interactions, ~600ms for entrances
- Motion presets are a fixed, curated set (not freeform AI-generated)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Any, List, Optional


@dataclass
class MotionPreset:
    """A curated Framer Motion animation preset."""
    name: str
    slug: str
    description: str

    # Framer Motion props to apply
    initial: Dict[str, Any]      # Starting state
    animate: Dict[str, Any]      # Animated-to state (for whileInView)
    transition: Dict[str, Any]   # Timing and easing
    viewport: Dict[str, Any]     # Viewport trigger settings

    # Whether this is a container that staggers its children
    stagger_children: bool = False
    stagger_delay: float = 0.0

    def to_motion_props(self) -> Dict[str, Any]:
        """Convert to a dict of props for a motion.div wrapper."""
        props = {
            "initial": self.initial,
            "animate": self.animate,
            "transition": self.transition,
        }
        if self.stagger_children:
            props["transition"]["staggerChildren"] = self.stagger_delay
        return props

    def to_component_tree_wrapper(self, children: List[Dict]) -> Dict[str, Any]:
        """
        Wrap a Component Tree node's children in a motion container.
        Returns a new node dict that represents a Framer Motion wrapper.
        """
        motion_props = self.to_motion_props()
        return {
            "type": "MotionDiv",
            "props": {
                "className": "",
                "motion": motion_props,
            },
            "children": children,
        }


# ─────────────────────────────────────────────
# THE SIX CURATED PRESETS
# ─────────────────────────────────────────────

FADE_UP = MotionPreset(
    name="Fade Up",
    slug="fade-up",
    description="Elements fade in and slide up from below. The most common, least gimmicky entrance pattern.",
    initial={"opacity": 0, "y": 24},
    animate={"opacity": 1, "y": 0},
    transition={"duration": 0.5, "ease": "easeOut"},
    viewport={"once": True, "margin": "-50px"},
)

SCALE_IN = MotionPreset(
    name="Scale In",
    slug="scale-in",
    description="Elements scale up from slightly smaller while fading in. Good for gallery items and cards.",
    initial={"opacity": 0, "scale": 0.95},
    animate={"opacity": 1, "scale": 1},
    transition={"duration": 0.4, "ease": "easeOut"},
    viewport={"once": True, "margin": "-30px"},
)

SLIDE_LEFT = MotionPreset(
    name="Slide from Left",
    slug="slide-left",
    description="Elements slide in from the left. Good for split-editorial content blocks.",
    initial={"opacity": 0, "x": -40},
    animate={"opacity": 1, "x": 0},
    transition={"duration": 0.5, "ease": "easeOut"},
    viewport={"once": True, "margin": "-50px"},
)

SLIDE_RIGHT = MotionPreset(
    name="Slide from Right",
    slug="slide-right",
    description="Elements slide in from the right. Good for split-editorial image blocks.",
    initial={"opacity": 0, "x": 40},
    animate={"opacity": 1, "x": 0},
    transition={"duration": 0.5, "ease": "easeOut"},
    viewport={"once": True, "margin": "-50px"},
)

STAGGER_CHILDREN = MotionPreset(
    name="Stagger Children",
    slug="stagger-children",
    description="Parent container that staggers its children 100ms apart. Good for feature card grids.",
    initial={"opacity": 0, "y": 16},
    animate={"opacity": 1, "y": 0},
    transition={"duration": 0.4, "ease": "easeOut"},
    viewport={"once": True, "margin": "-30px"},
    stagger_children=True,
    stagger_delay=0.1,
)

COUNT_UP = MotionPreset(
    name="Count Up",
    slug="count-up",
    description="Stat bar numbers count from 0 on first viewport entry. Uses a lightweight count-up hook.",
    initial={"opacity": 0, "y": 12},
    animate={"opacity": 1, "y": 0},
    transition={"duration": 0.6, "ease": "easeOut"},
    viewport={"once": True, "margin": "-20px"},
)


# ─────────────────────────────────────────────
# PRESET REGISTRY
# ─────────────────────────────────────────────

ALL_PRESETS: Dict[str, MotionPreset] = {
    "fade-up": FADE_UP,
    "scale-in": SCALE_IN,
    "slide-left": SLIDE_LEFT,
    "slide-right": SLIDE_RIGHT,
    "stagger-children": STAGGER_CHILDREN,
    "count-up": COUNT_UP,
}


# ─────────────────────────────────────────────
# SECTION → DEFAULT PRESET MAPPING
# ─────────────────────────────────────────────

SECTION_PRESET_MAP: Dict[str, str] = {
    "full-bleed-hero": "fade-up",
    "full-bleed-image-text": "fade-up",
    "split-editorial": "slide-left",       # Left content slides in
    "bento-mosaic": "stagger-children",
    "three-col-feature": "stagger-children",
    "stats-ticker": "count-up",
    "gallery-grid": "scale-in",
    "marquee-statement": "fade-up",
    "cta-band": "fade-up",
    "footer": "fade-up",
}


# ─────────────────────────────────────────────
# HOVER MICRO-INTERACTIONS
# ─────────────────────────────────────────────
# These are applied to interactive elements (buttons, cards)
# via Tailwind classes rather than Framer Motion.

HOVER_BUTTON = "hover:scale-[1.02] hover:shadow-lg active:scale-[0.98] transition-all duration-200 ease-out"
HOVER_CARD = "hover:scale-[1.02] hover:shadow-xl transition-all duration-200 ease-out"
HOVER_LINK = "hover:opacity-80 transition-opacity duration-150"


# ─────────────────────────────────────────────
# MOTION PASS API
# ─────────────────────────────────────────────

def get_preset_for_section(layout_type: str) -> Optional[MotionPreset]:
    """Get the default motion preset for a section layout type."""
    slug = SECTION_PRESET_MAP.get(layout_type)
    if slug:
        return ALL_PRESETS.get(slug)
    return None


def apply_motion_to_component_tree(
    component_tree: Dict[str, Any],
    enabled: bool = True,
) -> Dict[str, Any]:
    """
    Stage 5: Apply motion presets to the component tree.

    Wraps each section's children with a MotionDiv that contains
    the appropriate Framer Motion props for that section type.

    This is a pure transformation — it adds motion wrappers without
    changing the existing structure or content.
    """
    if not enabled:
        return component_tree

    children = component_tree.get("children", [])
    enhanced_children = []

    for section in children:
        section_id = section.get("id", "")
        # Infer layout type from section ID or props
        layout_type = _infer_layout_type(section)
        preset = get_preset_for_section(layout_type)

        if preset:
            # Add motion data to the section's props
            section_props = section.get("props", {})
            section_props["data-motion"] = preset.slug
            section_props["data-motion-config"] = preset.to_motion_props()
            section["props"] = section_props

            # For stagger-children presets, also tag child elements
            if preset.stagger_children:
                _tag_stagger_children(section)

        enhanced_children.append(section)

    component_tree["children"] = enhanced_children
    return component_tree


def _infer_layout_type(section: Dict[str, Any]) -> str:
    """Infer the layout type from a rendered section node."""
    section_id = section.get("id", "")

    # Try to match from the section ID
    if section_id.startswith("hero"):
        return "full-bleed-hero"
    elif section_id == "footer":
        return "footer"
    elif "stats" in section_id:
        return "stats-ticker"
    elif "gallery" in section_id:
        return "gallery-grid"
    elif "feature" in section_id or "three-col" in section_id:
        return "three-col-feature"
    elif "bento" in section_id:
        return "bento-mosaic"
    elif "split" in section_id:
        return "split-editorial"
    elif "marquee" in section_id:
        return "marquee-statement"
    elif "cta" in section_id:
        return "cta-band"

    # Fallback: check className for layout patterns
    class_name = section.get("props", {}).get("className", "")
    if "min-h-screen" in class_name:
        return "full-bleed-hero"
    elif "grid-cols-3" in class_name or "grid-cols-1 md:grid-cols-3" in class_name:
        return "three-col-feature"

    return "unknown"


def _tag_stagger_children(section: Dict[str, Any]):
    """Tag direct children of a section for stagger animation."""
    children = section.get("children", [])
    for child in children:
        # Look for the grid container that holds the cards
        grandchildren = child.get("children", [])
        for i, gc in enumerate(grandchildren):
            gc_props = gc.get("props", {})
            gc_props["data-stagger-index"] = i
            gc["props"] = gc_props


def list_presets() -> List[Dict[str, str]]:
    """List all available motion presets (for property editor UI)."""
    return [
        {
            "name": p.name,
            "slug": p.slug,
            "description": p.description,
        }
        for p in ALL_PRESETS.values()
    ]
