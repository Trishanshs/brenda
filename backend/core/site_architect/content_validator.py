"""
Content Validator — QA Gate for Generated Site Content
Implements the automated checks from PRD Section 4.4:
  - Placeholder-token scanner (catches Defect A)
  - Numeric plausibility checker (catches Defect B)
  - Duplicate-icon scanner (catches Defect E)
  - WCAG contrast ratio checker (catches Defect D)
  - Empty-content scanner (catches Defect C partially)

Each check returns a ValidationResult. On failure, the caller can
regenerate the failing field or auto-fix it (e.g. contrast adjustment).
"""

from __future__ import annotations

import re
import math
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field

from icon_registry import get_icon_name, get_unique_icons, ICON_MAP


# ─────────────────────────────────────────────
# VALIDATION RESULT
# ─────────────────────────────────────────────

@dataclass
class ValidationIssue:
    """A single validation failure."""
    defect: str            # e.g. "A", "B", "C", "D", "E"
    check: str             # e.g. "placeholder_token", "plausibility"
    section_index: int     # which section (0-indexed)
    field_path: str        # e.g. "copy.heading" or "items[0].icon"
    message: str           # human-readable description
    auto_fixable: bool     # can the validator fix this itself?
    fix_value: Optional[Any] = None  # the auto-fix value, if applicable


@dataclass
class ValidationResult:
    """Aggregate validation result for an entire content matrix."""
    is_valid: bool = True
    issues: List[ValidationIssue] = field(default_factory=list)

    def add(self, issue: ValidationIssue):
        self.issues.append(issue)
        self.is_valid = False

    @property
    def blocking_issues(self) -> List[ValidationIssue]:
        """Issues that block injection (require regeneration)."""
        return [i for i in self.issues if not i.auto_fixable]

    @property
    def auto_fixable_issues(self) -> List[ValidationIssue]:
        """Issues that can be auto-fixed without regeneration."""
        return [i for i in self.issues if i.auto_fixable]


# ─────────────────────────────────────────────
# PLACEHOLDER TOKEN SCANNER (Defect A)
# ─────────────────────────────────────────────

# These literal strings should NEVER appear in shipped output.
# Matched case-insensitively as whole words or standalone tokens.
PLACEHOLDER_BLOCKLIST = [
    "link",
    "text",
    "lorem",
    "ipsum",
    "placeholder",
    "todo",
    "tbd",
    "xxx",
    "your text here",
    "insert text",
    "add text",
    "sample text",
    "edit this",
    "change this",
    "replace this",
    "heading here",
    "title here",
    "description here",
    "your brand",
    "company name",
    "brand name",
]

# Patterns that indicate a placeholder when repeated (e.g. "link / link / link")
REPEATED_TOKEN_PATTERN = re.compile(
    r'\b(\w+)\s*[/|,]\s*\1(?:\s*[/|,]\s*\1)+',
    re.IGNORECASE
)


def _is_placeholder(text: str) -> Optional[str]:
    """
    Check if a text string contains placeholder tokens.
    Returns the matched placeholder token, or None if clean.
    """
    if not text or not text.strip():
        return None

    text_lower = text.lower().strip()

    # Check exact matches from blocklist
    for token in PLACEHOLDER_BLOCKLIST:
        # Match as whole content or as "word / word / word" pattern
        if text_lower == token:
            return token
        # Match "link / link / link" or "text, text, text" patterns
        parts = re.split(r'\s*[/|,]\s*', text_lower)
        if len(parts) >= 2 and all(p.strip() == token for p in parts):
            return token

    # Check repeated token pattern ("link / link / link / link")
    match = REPEATED_TOKEN_PATTERN.search(text)
    if match:
        return match.group(0)

    return None


def scan_placeholders(content_matrix: Dict[str, Any]) -> List[ValidationIssue]:
    """
    Scan all text fields in the content matrix for placeholder tokens.
    Returns a list of ValidationIssues for each match.
    """
    issues = []
    sections = content_matrix.get("sections", [])

    for idx, section in enumerate(sections):
        # Scan copy fields
        copy = section.get("copy", {})
        for key, value in copy.items():
            if isinstance(value, str):
                placeholder = _is_placeholder(value)
                if placeholder:
                    fix_value = "High-performance gear crafted for athletes." if key == "subheading" else "Discover Premium Quality"
                    issues.append(ValidationIssue(
                        defect="A",
                        check="placeholder_token",
                        section_index=idx,
                        field_path=f"copy.{key}",
                        message=f"Placeholder token '{placeholder}' found in {key}",
                        auto_fixable=True,
                        fix_value=fix_value,
                    ))
            elif isinstance(value, list):
                # Handle nav arrays like [["link", "link"], ["text", "text"]]
                for i, item in enumerate(value):
                    if isinstance(item, str):
                        placeholder = _is_placeholder(item)
                        if placeholder:
                            fix_value = ["About Us", "Features", "Resources", "Legal"][i % 4]
                            issues.append(ValidationIssue(
                                defect="A",
                                check="placeholder_token",
                                section_index=idx,
                                field_path=f"copy.{key}[{i}]",
                                message=f"Placeholder token '{placeholder}' in nav item",
                                auto_fixable=True,
                                fix_value=fix_value,
                            ))
                    elif isinstance(item, list):
                        for j, sub in enumerate(item):
                            if isinstance(sub, str):
                                placeholder = _is_placeholder(sub)
                                if placeholder:
                                    good_links = [
                                        ["About Us", "Careers", "Press"],
                                        ["Products", "Features", "Pricing"],
                                        ["Support", "Contact", "Help Center"],
                                        ["Privacy Policy", "Terms of Service", "Status"]
                                    ]
                                    fix_value = good_links[i % 4][j % 3]
                                    issues.append(ValidationIssue(
                                        defect="A",
                                        check="placeholder_token",
                                        section_index=idx,
                                        field_path=f"copy.{key}[{i}][{j}]",
                                        message=f"Placeholder token '{placeholder}' in nav sub-item",
                                        auto_fixable=True,
                                        fix_value=fix_value,
                                    ))

        # Scan items
        items = section.get("items", [])
        for i, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            item_copy = item.get("copy", item)
            if isinstance(item_copy, dict):
                for key, value in item_copy.items():
                    if isinstance(value, str):
                        placeholder = _is_placeholder(value)
                        if placeholder:
                            fix_value = "Premium quality design and materials." if key in ("desc", "description") else "Key Feature"
                            issues.append(ValidationIssue(
                                defect="A",
                                check="placeholder_token",
                                section_index=idx,
                                field_path=f"items[{i}].copy.{key}" if "copy" in item else f"items[{i}].{key}",
                                message=f"Placeholder token '{placeholder}' in item {key}",
                                auto_fixable=True,
                                fix_value=fix_value,
                            ))

    return issues


# ─────────────────────────────────────────────
# NUMERIC PLAUSIBILITY CHECKER (Defect B)
# ─────────────────────────────────────────────

# Maximum plausible values per stat label keyword
PLAUSIBILITY_CAPS: Dict[str, int] = {
    "year": 150,            # "Years In Business" — no company is 1000 years old
    "decade": 15,
    "century": 2,
    "employee": 500000,
    "team": 100000,
    "member": 10000000,
    "staff": 500000,
    "location": 5000,
    "branch": 5000,
    "store": 50000,
    "outlet": 50000,
    "country": 200,         # there are ~195 countries
    "city": 10000,
    "customer": 100000000,
    "client": 10000000,
    "user": 1000000000,
    "review": 50000000,
    "rating": 5,            # star rating
    "machine": 10000,
    "cup": 100000000,       # cups served — can be very large
    "award": 500,
    "project": 100000,
    "product": 100000,
}


def _extract_number(value: str) -> Optional[int]:
    """Extract a numeric value from a stat string like '5,000+' or '14K+'."""
    if not value:
        return None
    # Remove +, commas, spaces
    cleaned = re.sub(r'[+,\s]', '', value.strip())
    # Handle K/M/B suffixes
    multiplier = 1
    if cleaned.upper().endswith('K'):
        multiplier = 1000
        cleaned = cleaned[:-1]
    elif cleaned.upper().endswith('M'):
        multiplier = 1000000
        cleaned = cleaned[:-1]
    elif cleaned.upper().endswith('B'):
        multiplier = 1000000000
        cleaned = cleaned[:-1]

    try:
        return int(float(cleaned) * multiplier)
    except (ValueError, TypeError):
        return None


def check_stat_plausibility(items: List[Dict], section_index: int) -> List[ValidationIssue]:
    """
    Check that stat-bar numbers are plausible for their labels.
    """
    issues = []

    for i, item in enumerate(items):
        number_str = item.get("number", "")
        label = item.get("label", "").lower()
        number = _extract_number(number_str)

        if number is None:
            continue

        # Find matching plausibility cap
        # Match keyword as a substring, handling plurals (e.g. 'countries' matches 'country')
        for keyword, cap in PLAUSIBILITY_CAPS.items():
            # Build match variants: keyword itself + common plural forms
            variants = [keyword, keyword + "s", keyword + "es"]
            if keyword.endswith("y"):
                variants.append(keyword[:-1] + "ies")  # country → countries

            keyword_matches = any(v in label for v in variants)
            if keyword_matches:
                if number > cap:
                    issues.append(ValidationIssue(
                        defect="B",
                        check="plausibility",
                        section_index=section_index,
                        field_path=f"items[{i}].number",
                        message=f"Implausible stat: '{number_str} {label}' exceeds cap of {cap:,} for '{keyword}'",
                        auto_fixable=False,
                    ))
                break

    return issues


# ─────────────────────────────────────────────
# DUPLICATE ICON SCANNER (Defect E)
# ─────────────────────────────────────────────

def scan_duplicate_icons(
    items: List[Dict],
    section_index: int,
    category: str = "general"
) -> List[ValidationIssue]:
    """
    Check for duplicate icons within a single section's items.
    If > 50% of icons are identical, reassign from the category's icon set.
    """
    issues = []

    if len(items) < 2:
        return issues

    icons = []
    for item in items:
        copy = item.get("copy", item)
        icon = copy.get("icon", "")
        icons.append(icon)

    # Check if majority are identical
    from collections import Counter
    counter = Counter(icons)
    most_common_icon, most_common_count = counter.most_common(1)[0]

    if most_common_count > len(icons) / 2:
        # More than half are the same icon — reassign
        new_icons = get_unique_icons(category, count=len(icons))
        for i in range(len(icons)):
            if i < len(new_icons):
                icon_concept = new_icons[i]
                icon_name = get_icon_name(icon_concept)
            else:
                icon_name = get_icon_name("star")

            issues.append(ValidationIssue(
                defect="E",
                check="duplicate_icon",
                section_index=section_index,
                field_path=f"items[{i}].copy.icon",
                message=f"Duplicate icon '{most_common_icon}' repeated {most_common_count}/{len(icons)} times — reassigning to '{icon_name}'",
                auto_fixable=True,
                fix_value=icon_name,
            ))

    return issues


# ─────────────────────────────────────────────
# WCAG CONTRAST RATIO CHECKER (Defect D)
# ─────────────────────────────────────────────

def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    """Convert a hex color string to RGB tuple."""
    hex_color = hex_color.lstrip('#')
    if len(hex_color) == 3:
        hex_color = ''.join(c * 2 for c in hex_color)
    if len(hex_color) != 6:
        return (128, 128, 128)  # fallback gray
    try:
        return (
            int(hex_color[0:2], 16),
            int(hex_color[2:4], 16),
            int(hex_color[4:6], 16),
        )
    except ValueError:
        return (128, 128, 128)


def _relative_luminance(r: int, g: int, b: int) -> float:
    """Compute WCAG 2.0 relative luminance."""
    def linearize(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
    return 0.2126 * linearize(r) + 0.7152 * linearize(g) + 0.0722 * linearize(b)


def contrast_ratio(color1: str, color2: str) -> float:
    """
    Compute WCAG contrast ratio between two hex colors.
    Returns a value between 1.0 (identical) and 21.0 (black vs white).
    """
    rgb1 = _hex_to_rgb(color1)
    rgb2 = _hex_to_rgb(color2)
    l1 = _relative_luminance(*rgb1)
    l2 = _relative_luminance(*rgb2)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def _best_text_color(bg_hex: str) -> str:
    """Given a background color, return white or a dark color for best contrast."""
    bg_rgb = _hex_to_rgb(bg_hex)
    lum = _relative_luminance(*bg_rgb)
    # If background is dark, use white text; if light, use dark text
    return "#FFFFFF" if lum < 0.4 else "#1A1A1A"


def _extract_hex_from_tailwind(tw_class: str) -> Optional[str]:
    """Extract hex color from Tailwind arbitrary value like 'bg-[#E8FF00]' or 'text-[#1A1A1A]'."""
    match = re.search(r'\[#([0-9A-Fa-f]{3,8})\]', tw_class)
    if match:
        return f"#{match.group(1)}"
    return None


def check_contrast(sections: List[Dict], section_index: int = None) -> List[ValidationIssue]:
    """
    Check WCAG AA contrast (4.5:1 minimum) for text-on-background pairs.
    Auto-fixes by suggesting a compliant text color.
    """
    issues = []

    targets = [(i, s) for i, s in enumerate(sections)] if section_index is None else [(section_index, sections[section_index])]

    for idx, section in targets:
        theme = section.get("theme", {})
        bg_class = theme.get("bg", "")
        text_class = theme.get("text", "")

        bg_hex = _extract_hex_from_tailwind(bg_class)
        text_hex = _extract_hex_from_tailwind(text_class)

        if not bg_hex or not text_hex:
            continue

        ratio = contrast_ratio(bg_hex, text_hex)
        if ratio < 4.5:
            fixed_text = _best_text_color(bg_hex)
            issues.append(ValidationIssue(
                defect="D",
                check="wcag_contrast",
                section_index=idx,
                field_path="theme.text",
                message=f"Contrast ratio {ratio:.1f}:1 (bg={bg_hex}, text={text_hex}) fails WCAG AA (4.5:1). Auto-fixing to {fixed_text}.",
                auto_fixable=True,
                fix_value=f"text-[{fixed_text}]",
            ))

        # Also check accent-on-bg if present
        accent_class = theme.get("accent", "")
        accent_text_class = theme.get("accent_text", "")
        accent_hex = _extract_hex_from_tailwind(accent_class)
        accent_text_hex = _extract_hex_from_tailwind(accent_text_class)

        if accent_hex and accent_text_hex:
            ratio = contrast_ratio(accent_hex, accent_text_hex)
            if ratio < 4.5:
                fixed = _best_text_color(accent_hex)
                issues.append(ValidationIssue(
                    defect="D",
                    check="wcag_contrast",
                    section_index=idx,
                    field_path="theme.accent_text",
                    message=f"Accent contrast ratio {ratio:.1f}:1 fails WCAG AA. Auto-fixing to {fixed}.",
                    auto_fixable=True,
                    fix_value=f"text-[{fixed}]",
                ))

    return issues


# ─────────────────────────────────────────────
# EMPTY CONTENT SCANNER (partial Defect C)
# ─────────────────────────────────────────────

def scan_empty_content(content_matrix: Dict[str, Any]) -> List[ValidationIssue]:
    """
    Scan for sections with empty or missing critical content fields.
    """
    issues = []
    sections = content_matrix.get("sections", [])

    for idx, section in enumerate(sections):
        layout = section.get("layout_type", "")
        copy = section.get("copy", {})

        # Hero must have heading
        if layout in ("full-bleed-hero", "full-bleed-image-text"):
            heading = copy.get("heading", "")
            if not heading or not heading.strip():
                issues.append(ValidationIssue(
                    defect="C",
                    check="empty_content",
                    section_index=idx,
                    field_path="copy.heading",
                    message=f"Hero section has empty heading",
                    auto_fixable=False,
                ))

        # Stats must have items
        if layout == "stats-ticker":
            items = section.get("items", [])
            if not items:
                issues.append(ValidationIssue(
                    defect="B",
                    check="empty_content",
                    section_index=idx,
                    field_path="items",
                    message="Stats section has no items",
                    auto_fixable=False,
                ))

        # Footer must have brand
        if layout == "footer":
            brand = copy.get("brand", "")
            if not brand or not brand.strip():
                issues.append(ValidationIssue(
                    defect="A",
                    check="empty_content",
                    section_index=idx,
                    field_path="copy.brand",
                    message="Footer section has empty brand name",
                    auto_fixable=False,
                ))

    return issues


# ─────────────────────────────────────────────
# FULL QA GATE
# ─────────────────────────────────────────────

def validate_content_matrix(
    content_matrix: Dict[str, Any],
    business_category: str = "general"
) -> ValidationResult:
    """
    Run all QA checks on a content matrix.
    Returns a ValidationResult with all issues found.

    This is the single highest-leverage function in the pipeline —
    every defect documented in the PRD maps to exactly one check here.
    """
    result = ValidationResult()

    # 1. Placeholder token scan (Defect A)
    for issue in scan_placeholders(content_matrix):
        result.add(issue)

    # 2. Empty content scan (Defects A, B, C)
    for issue in scan_empty_content(content_matrix):
        result.add(issue)

    # 3. Per-section checks
    sections = content_matrix.get("sections", [])
    for idx, section in enumerate(sections):
        layout = section.get("layout_type", "")

        # Numeric plausibility (Defect B) — stats sections
        if layout == "stats-ticker":
            items = section.get("items", [])
            for issue in check_stat_plausibility(items, idx):
                result.add(issue)

        # Duplicate icon scan (Defect E) — feature cards and bento sections
        if layout in ("three-col-feature", "bento-mosaic"):
            items = section.get("items", [])
            for issue in scan_duplicate_icons(items, idx, business_category):
                result.add(issue)

    return result


def validate_design_tokens(
    tokenized_layout: Dict[str, Any]
) -> ValidationResult:
    """
    Run WCAG contrast checks on the design-tokenized layout.
    Called after Stage 2 (design system injection).
    """
    result = ValidationResult()

    sections = tokenized_layout.get("sections", [])
    for issue in check_contrast(sections):
        result.add(issue)

    return result


def apply_auto_fixes(
    data: Dict[str, Any],
    issues: List[ValidationIssue]
) -> Dict[str, Any]:
    """
    Apply auto-fixable issues to the data structure.
    Currently handles:
    - Contrast fixes (theme.text, theme.accent_text)
    - Icon reassignment (items[N].copy.icon)
    """
    sections = data.get("sections", [])

    for issue in issues:
        if not issue.auto_fixable or issue.fix_value is None:
            continue

        if issue.section_index >= len(sections):
            continue

        section = sections[issue.section_index]

        if issue.check == "wcag_contrast":
            if "theme" not in section:
                section["theme"] = {}
            if issue.field_path == "theme.text":
                section["theme"]["text"] = issue.fix_value
            elif issue.field_path == "theme.accent_text":
                section["theme"]["accent_text"] = issue.fix_value

        elif issue.check == "duplicate_icon":
            # Parse items[N].copy.icon
            match = re.match(r'items\[(\d+)\]\.copy\.icon', issue.field_path)
            if match:
                item_idx = int(match.group(1))
                items = section.get("items", [])
                if item_idx < len(items):
                    copy = items[item_idx].get("copy", items[item_idx])
                    if isinstance(copy, dict):
                        copy["icon"] = issue.fix_value

        elif issue.check == "placeholder_token":
            # Handles copy.nav[i][j], copy.nav[i], copy.field, or items[i].copy.field
            if issue.field_path.startswith("copy."):
                field_name = issue.field_path[5:]
                match_nested = re.match(r'([a-zA-Z0-9_-]+)\[(\d+)\]\[(\d+)\]', field_name)
                match_flat = re.match(r'([a-zA-Z0-9_-]+)\[(\d+)\]', field_name)
                
                if match_nested:
                    arr_name = match_nested.group(1)
                    idx1 = int(match_nested.group(2))
                    idx2 = int(match_nested.group(3))
                    arr = section.get("copy", {}).get(arr_name, [])
                    if idx1 < len(arr) and idx2 < len(arr[idx1]):
                        arr[idx1][idx2] = issue.fix_value
                elif match_flat:
                    arr_name = match_flat.group(1)
                    idx1 = int(match_flat.group(2))
                    arr = section.get("copy", {}).get(arr_name, [])
                    if idx1 < len(arr):
                        arr[idx1] = issue.fix_value
                else:
                    if "copy" not in section:
                        section["copy"] = {}
                    section["copy"][field_name] = issue.fix_value
            elif issue.field_path.startswith("items["):
                # Parse items[N].copy.field or items[N].field
                match_item = re.match(r'items\[(\d+)\]\.(?:copy\.)?([a-zA-Z0-9_-]+)', issue.field_path)
                if match_item:
                    item_idx = int(match_item.group(1))
                    field_name = match_item.group(2)
                    items = section.get("items", [])
                    if item_idx < len(items):
                        item = items[item_idx]
                        if "copy" in item and isinstance(item["copy"], dict):
                            item["copy"][field_name] = issue.fix_value
                        else:
                            item[field_name] = issue.fix_value

    return data


def infer_business_category(prompt: str) -> str:
    """
    Refined whole-word based inference of business category from the user's prompt.
    Prevents substring matches (e.g. 'technology' matching 'tech').
    """
    prompt_lower = prompt.lower()

    category_keywords = {
        "travel": ["travel", "tour", "tours", "desert", "retreat", "expedition", "expeditions", "booking", "vacation"],
        "beauty": ["skincare", "botanical", "botanicals", "beauty", "wellness", "spa", "organic", "serum"],
        "saas": ["saas", "software", "tech", "app", "platform", "dashboard", "startup", "api", "fintech", "b2b", "enterprise"],
        "events": ["event", "festival", "margarita", "party", "f&b", "restaurant", "bar", "cocktail", "promo", "poster"],
        "creative": ["agency", "studio", "creative", "design", "portfolio", "fashion", "architect", "brutalist", "swiss"],
        "coffee_shop": ["coffee", "cafe", "roast", "barista", "espresso", "latte", "brew"],
        "restaurant": ["restaurant", "dining", "food", "chef", "kitchen", "bistro", "eatery", "menu"],
        "fitness": ["fitness", "gym", "workout", "training", "run club", "exercise", "sport", "running", "runner", "gear"],
        "law_firm": ["law", "attorney", "legal", "lawyer", "firm", "counsel"],
        "real_estate": ["real estate", "property", "housing", "apartment", "realty", "homes"],
        "ecommerce": ["shop", "store", "ecommerce", "e-commerce", "buy", "product", "marketplace"],
        "portfolio": ["portfolio", "freelance", "personal", "photographer", "artist", "designer"],
    }

    for category, keywords in category_keywords.items():
        for keyword in keywords:
            # Match only on whole-word boundary
            pattern = r'\b' + re.escape(keyword) + r'\b'
            if re.search(pattern, prompt_lower):
                return category

    return "general"
