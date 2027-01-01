"""Versioned PageSpec schema and JSON persistence for Site Architect v2."""
from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from core.app_paths import get_data_dir

SectionType = Literal[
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
]

# Never inside the package: in the installed app that is the read-only, signed Brenda.app.
_DEFAULT_STORAGE_DIR = get_data_dir() / "site_architect" / "page_specs"


class BriefSpec(BaseModel):
    """Structured brief extracted from the user prompt."""

    brand_name: str = "Studio"
    industry: str = "general"
    audience: str = "Customers and teams"
    goal: str = "Inform and convert visitors"
    tone: str = "clear, specific, grounded"
    explicit_requests: List[str] = Field(default_factory=list)


class ThemeTokens(BaseModel):
    """Design tokens consumed by section renderers (no hardcoded hexes in variants)."""

    preset_id: str = "editorial-light"
    bg: str = "#FAF8F5"
    surface: str = "#FFFFFF"
    text: str = "#141413"
    muted: str = "#57534E"
    accent: str = "#1F2937"
    accent_text: str = "#FAF8F5"
    border: str = "#E5E0D8"
    radius_card: str = "rounded-xl"
    radius_btn: str = "rounded-lg"
    radius_nav: str = "rounded-xl"
    spacing_section: str = "py-16 md:py-20"
    font_display: str = "font-sans"
    font_body: str = "font-sans"
    motion: str = "none"


class SectionSpec(BaseModel):
    """Single ordered section inside a PageSpec."""

    id: str
    type: SectionType
    variant: str
    content: Dict[str, Any] = Field(default_factory=dict)
    assets: Dict[str, str] = Field(default_factory=dict)


class PageSpec(BaseModel):
    """Versioned source-of-truth specification for a generated page."""

    version: str = "2.0"
    spec_id: str = Field(default_factory=lambda: f"ps_{uuid.uuid4().hex[:12]}")
    prompt: str = ""
    seed: int = 42
    brief: BriefSpec = Field(default_factory=BriefSpec)
    theme: ThemeTokens = Field(default_factory=ThemeTokens)
    sections: List[SectionSpec] = Field(default_factory=list)


def _safe_spec_id(spec_id: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "", spec_id or "")
    if not cleaned:
        raise ValueError("Invalid spec_id")
    return cleaned


def save_page_spec(spec: PageSpec, storage_dir: Optional[Path] = None) -> Path:
    """Persist a PageSpec as JSON and return the written path."""
    target_dir = storage_dir or _DEFAULT_STORAGE_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_id = _safe_spec_id(spec.spec_id)
    path = target_dir / f"{safe_id}.json"
    path.write_text(spec.model_dump_json(indent=2), encoding="utf-8")
    return path


def load_page_spec(spec_id: str, storage_dir: Optional[Path] = None) -> PageSpec:
    """Load a persisted PageSpec by ID."""
    target_dir = storage_dir or _DEFAULT_STORAGE_DIR
    safe_id = _safe_spec_id(spec_id)
    path = target_dir / f"{safe_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"PageSpec '{safe_id}' not found")
    data = json.loads(path.read_text(encoding="utf-8"))
    return PageSpec.model_validate(data)
