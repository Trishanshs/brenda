"""
Image Sourcer — Pexels API Integration + Local Caching + Niche Matching
Fixes Defect C: image slots rendering as solid gray rectangles.

Pipeline:
  1. Infer business category from prompt
  2. For each section needing images, build a niche-matched search query
  3. Fetch from Pexels API with resolution filtering
  4. Cache locally in storage/image-cache/ for offline-first operation
  5. Fall back to bundled offline images if network unavailable

Per PRD Section 3: Pexels is chosen over Unsplash because its attribution
model permits local caching, compatible with Finch OS's local-first thesis.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

try:
    import httpx
    HTTPX_AVAILABLE = True
except ImportError:
    HTTPX_AVAILABLE = False

try:
    from config import get_storage_path
except ImportError:
    def get_storage_path(sub: str) -> str:
        from core.app_paths import get_data_dir

        return str(get_data_dir() / "site_architect" / sub)


# ─────────────────────────────────────────────
# CONSTANTS
# ─────────────────────────────────────────────

PEXELS_API_BASE = "https://api.pexels.com/v1"
PEXELS_TIMEOUT = 5.0   # seconds per request
PEXELS_TOTAL_TIMEOUT = 15.0  # seconds total for all image fetches
MIN_HERO_RESOLUTION = 1200   # px on long edge
MIN_CARD_RESOLUTION = 600    # px on long edge

IMAGE_CACHE_DIR = Path(get_storage_path("image-cache"))
IMAGE_CACHE_DIR.mkdir(parents=True, exist_ok=True)


# ─────────────────────────────────────────────
# CATEGORY → QUERY TEMPLATES
# ─────────────────────────────────────────────
# Per PRD Section 3.1: pre-vetted query templates per category
# to avoid relying on live LLM judgment for every image call.

QUERY_TEMPLATES: Dict[str, Dict[str, List[str]]] = {
    "coffee_shop": {
        "hero": ["coffee roaster pouring beans", "barista preparing espresso", "artisan coffee shop interior"],
        "gallery": ["espresso latte art close up", "coffee beans roasting", "cafe ambiance warm lighting", "pour over coffee brewing"],
        "feature": ["coffee farm sustainable harvest", "hand crafted coffee preparation", "local cafe customers seated"],
        "footer": ["barista working counter", "coffee shop storefront"],
        "split": ["coffee cupping tasting session", "specialty coffee equipment"],
    },
    "restaurant": {
        "hero": ["fine dining restaurant interior", "chef plating gourmet dish", "elegant restaurant table setting"],
        "gallery": ["gourmet food plating", "restaurant kitchen action", "wine cellar sommelier", "farm to table ingredients"],
        "feature": ["fresh organic ingredients market", "chef cooking in kitchen", "family dining together"],
        "footer": ["restaurant exterior evening", "waiter serving food"],
        "split": ["open kitchen restaurant", "food preparation close up"],
    },
    "saas_tech": {
        "hero": ["modern office workspace technology", "team collaborating on software", "clean dashboard interface"],
        "gallery": ["developer coding workspace", "data analytics dashboard", "cloud computing servers", "mobile app design"],
        "feature": ["secure cloud infrastructure", "api integration workflow", "team meeting startup"],
        "footer": ["modern office building exterior", "tech workspace minimalist"],
        "split": ["startup team brainstorming", "laptop with analytics"],
    },
    "fitness": {
        "hero": ["athletes running sunrise urban", "group fitness training outdoors", "modern gym interior equipment"],
        "gallery": ["strength training weights", "yoga class studio", "outdoor running trail", "fitness community workout"],
        "feature": ["personal trainer coaching", "healthy nutrition meal prep", "running shoes pavement"],
        "footer": ["gym entrance modern", "sports equipment minimal"],
        "split": ["marathon runners group", "fitness transformation results"],
    },
    "agency": {
        "hero": ["creative agency workspace", "design team brainstorming whiteboard", "modern studio interior"],
        "gallery": ["graphic design process", "photography studio setup", "brand strategy meeting", "creative portfolio display"],
        "feature": ["collaborative design workshop", "digital marketing strategy", "brand identity design"],
        "footer": ["creative office exterior", "design studio minimal"],
        "split": ["client presentation meeting", "creative direction mood board"],
    },
    "law_firm": {
        "hero": ["professional law office interior", "lawyer in office consulting", "courthouse architecture"],
        "gallery": ["legal library books", "contract signing handshake", "courthouse interior", "legal team meeting"],
        "feature": ["legal consultation professional", "document review careful", "courtroom proceedings"],
        "footer": ["law firm building exterior", "professional office minimal"],
        "split": ["lawyer reviewing documents", "mediation negotiation meeting"],
    },
    "real_estate": {
        "hero": ["modern luxury home exterior", "penthouse city view interior", "architectural masterpiece house"],
        "gallery": ["luxury kitchen interior", "modern bedroom design", "swimming pool backyard", "home office contemporary"],
        "feature": ["family moving into new home", "real estate agent showing property", "neighborhood community park"],
        "footer": ["modern apartment building", "residential neighborhood aerial"],
        "split": ["open house showing", "property inspection checklist"],
    },
    "wellness": {
        "hero": ["spa wellness retreat nature", "meditation peaceful garden", "yoga sunrise mountain"],
        "gallery": ["aromatherapy essential oils", "spa treatment relaxation", "healthy smoothie bowl", "forest bathing nature"],
        "feature": ["mindfulness meditation practice", "holistic healing crystals", "nature walk wellness"],
        "footer": ["wellness center exterior", "zen garden peaceful"],
        "split": ["yoga instructor teaching", "wellness consultation"],
    },
    "ecommerce": {
        "hero": ["online shopping lifestyle", "product flat lay aesthetic", "unboxing experience premium"],
        "gallery": ["product photography studio", "fashion items display", "packaging design premium", "customer receiving delivery"],
        "feature": ["fast shipping delivery truck", "secure online payment", "customer service support"],
        "footer": ["warehouse logistics modern", "shopping bags minimal"],
        "split": ["product detail close up", "satisfied customer review"],
    },
    "portfolio": {
        "hero": ["creative workspace designer", "photography camera equipment", "artist studio paintings"],
        "gallery": ["design portfolio mockup", "photography print display", "illustration digital tablet", "web design screens"],
        "feature": ["creative process sketching", "client collaboration meeting", "award winning design"],
        "footer": ["freelancer home office", "creative tools minimal"],
        "split": ["behind the scenes photoshoot", "design iteration process"],
    },
}

# Default fallback queries for unknown categories
DEFAULT_QUERIES: Dict[str, List[str]] = {
    "hero": ["modern business professional", "workspace creative environment", "abstract gradient background"],
    "gallery": ["professional workspace", "team collaboration", "modern interior design", "creative tools"],
    "feature": ["innovation technology", "teamwork collaboration", "quality excellence"],
    "footer": ["modern building exterior", "minimalist workspace"],
    "split": ["professional meeting", "creative workspace"],
}


# ─────────────────────────────────────────────
# SECTION TYPE → IMAGE ROLE MAPPING
# ─────────────────────────────────────────────

SECTION_IMAGE_ROLES: Dict[str, str] = {
    "full-bleed-hero": "hero",
    "full-bleed-image-text": "hero",
    "gallery-grid": "gallery",
    "three-col-feature": "feature",
    "bento-mosaic": "feature",
    "split-editorial": "split",
    "footer": "footer",
}


# ─────────────────────────────────────────────
# PEXELS API CLIENT
# ─────────────────────────────────────────────

class PexelsClient:
    """Async-capable Pexels API client with local caching."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get("PEXELS_API_KEY", "")
        self.is_available = bool(self.api_key) and HTTPX_AVAILABLE

    def search_photos(
        self,
        query: str,
        per_page: int = 5,
        min_width: int = 800,
        orientation: str = "landscape",
    ) -> List[Dict[str, Any]]:
        """
        Search Pexels for photos matching the query.
        Returns a list of photo dicts with 'src', 'photographer', 'pexels_url' keys.
        """
        if not self.is_available:
            return []

        try:
            headers = {"Authorization": self.api_key}
            params = {
                "query": query,
                "per_page": per_page,
                "orientation": orientation,
            }

            with httpx.Client(timeout=PEXELS_TIMEOUT) as client:
                resp = client.get(
                    f"{PEXELS_API_BASE}/search",
                    headers=headers,
                    params=params,
                )
                resp.raise_for_status()
                data = resp.json()

            photos = []
            for photo in data.get("photos", []):
                src = photo.get("src", {})
                width = photo.get("width", 0)
                height = photo.get("height", 0)

                # Resolution filter
                long_edge = max(width, height)
                if long_edge < min_width:
                    continue

                photos.append({
                    "id": photo.get("id"),
                    "src_original": src.get("original", ""),
                    "src_large2x": src.get("large2x", ""),
                    "src_large": src.get("large", ""),
                    "src_medium": src.get("medium", ""),
                    "width": width,
                    "height": height,
                    "photographer": photo.get("photographer", "Unknown"),
                    "photographer_url": photo.get("photographer_url", ""),
                    "pexels_url": photo.get("url", ""),
                    "alt": photo.get("alt", query),
                })

            return photos

        except Exception as e:
            logger.warning(f"Pexels API error: {e}")
            return []

    def download_and_cache(self, photo: Dict[str, Any], size: str = "large") -> Optional[str]:
        """
        Download a photo and cache it locally.
        Returns the local file path, or None on failure.
        """
        # Choose the best available size
        url = photo.get(f"src_{size}", "") or photo.get("src_large", "") or photo.get("src_medium", "")
        if not url:
            return None

        # Generate cache filename from URL hash
        url_hash = hashlib.md5(url.encode()).hexdigest()
        ext = ".jpg"
        cache_path = IMAGE_CACHE_DIR / f"{url_hash}{ext}"

        # Return cached version if exists
        if cache_path.exists():
            return str(cache_path)

        if not HTTPX_AVAILABLE:
            return None

        try:
            with httpx.Client(timeout=PEXELS_TIMEOUT) as client:
                resp = client.get(url)
                resp.raise_for_status()
                cache_path.write_bytes(resp.content)

            # Save attribution metadata
            meta_path = IMAGE_CACHE_DIR / f"{url_hash}.json"
            meta_path.write_text(json.dumps({
                "photographer": photo.get("photographer", ""),
                "photographer_url": photo.get("photographer_url", ""),
                "pexels_url": photo.get("pexels_url", ""),
                "alt": photo.get("alt", ""),
                "cached_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            }, indent=2))

            logger.info(f"Cached image: {cache_path}")
            return str(cache_path)

        except Exception as e:
            logger.warning(f"Failed to cache image: {e}")
            return None


# ─────────────────────────────────────────────
# NICHE-MATCHED QUERY BUILDER
# ─────────────────────────────────────────────

def _extract_concrete_nouns(heading: str) -> List[str]:
    """
    Extract concrete nouns from a heading for image search augmentation.
    Simple heuristic: words > 3 chars that aren't common stop words.
    """
    stop_words = {
        "the", "and", "for", "with", "your", "our", "that", "this",
        "from", "into", "more", "than", "just", "have", "been",
        "will", "what", "when", "how", "why", "where", "who",
        "every", "each", "most", "some", "many", "much", "very",
        "also", "only", "even", "about", "over", "under", "between",
    }
    words = re.findall(r'\b[a-zA-Z]{4,}\b', heading.lower())
    return [w for w in words if w not in stop_words][:3]


def build_search_query(
    category: str,
    section_type: str,
    heading: str = "",
    index: int = 0,
) -> str:
    """
    Build a niche-matched Pexels search query.

    Strategy (PRD Section 3.1):
    - Start with category-specific pre-vetted template
    - Augment with concrete nouns from the section heading
    - Vary by index to avoid duplicate images across sections
    """
    templates = QUERY_TEMPLATES.get(category, DEFAULT_QUERIES)
    role = SECTION_IMAGE_ROLES.get(section_type, "feature")
    role_templates = templates.get(role, DEFAULT_QUERIES.get(role, ["professional workspace"]))

    # Pick template based on index (cycle through available templates)
    base_query = role_templates[index % len(role_templates)]

    # Augment with heading nouns if available
    if heading:
        nouns = _extract_concrete_nouns(heading)
        if nouns:
            base_query = f"{base_query} {' '.join(nouns[:2])}"

    return base_query


# ─────────────────────────────────────────────
# OFFLINE FALLBACK
# ─────────────────────────────────────────────

# Bundled fallback image URLs from Pexels (free to use, attribution included)
# These are used when the API is unavailable AND no local cache exists.
# In production, these would be downloaded at build time into data/fallback_images/
FALLBACK_URLS: Dict[str, List[str]] = {
    "coffee_shop": [
        "https://images.pexels.com/photos/302899/pexels-photo-302899.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/312418/pexels-photo-312418.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/1695052/pexels-photo-1695052.jpeg?auto=compress&cs=tinysrgb&w=1200",
    ],
    "restaurant": [
        "https://images.pexels.com/photos/67468/pexels-photo-67468.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/1267320/pexels-photo-1267320.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/262978/pexels-photo-262978.jpeg?auto=compress&cs=tinysrgb&w=1200",
    ],
    "saas_tech": [
        "https://images.pexels.com/photos/3861969/pexels-photo-3861969.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/546819/pexels-photo-546819.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/1181671/pexels-photo-1181671.jpeg?auto=compress&cs=tinysrgb&w=1200",
    ],
    "fitness": [
        "https://images.pexels.com/photos/841130/pexels-photo-841130.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/1552242/pexels-photo-1552242.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/2294361/pexels-photo-2294361.jpeg?auto=compress&cs=tinysrgb&w=1200",
    ],
    "agency": [
        "https://images.pexels.com/photos/3182812/pexels-photo-3182812.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/3184465/pexels-photo-3184465.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/1181263/pexels-photo-1181263.jpeg?auto=compress&cs=tinysrgb&w=1200",
    ],
    "wellness": [
        "https://images.pexels.com/photos/3822622/pexels-photo-3822622.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/317157/pexels-photo-317157.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/3822583/pexels-photo-3822583.jpeg?auto=compress&cs=tinysrgb&w=1200",
    ],
    "real_estate": [
        "https://images.pexels.com/photos/1396122/pexels-photo-1396122.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/1643389/pexels-photo-1643389.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/2102587/pexels-photo-2102587.jpeg?auto=compress&cs=tinysrgb&w=1200",
    ],
    "ecommerce": [
        "https://images.pexels.com/photos/5632399/pexels-photo-5632399.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/3944405/pexels-photo-3944405.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/3769747/pexels-photo-3769747.jpeg?auto=compress&cs=tinysrgb&w=1200",
    ],
    "portfolio": [
        "https://images.pexels.com/photos/1779487/pexels-photo-1779487.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/196644/pexels-photo-196644.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/1181244/pexels-photo-1181244.jpeg?auto=compress&cs=tinysrgb&w=1200",
    ],
    "law_firm": [
        "https://images.pexels.com/photos/5668858/pexels-photo-5668858.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/5669602/pexels-photo-5669602.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "https://images.pexels.com/photos/5668882/pexels-photo-5668882.jpeg?auto=compress&cs=tinysrgb&w=1200",
    ],
}


def get_fallback_url(category: str, index: int = 0) -> str:
    """Get a fallback image URL for the given category and index."""
    urls = FALLBACK_URLS.get(category, FALLBACK_URLS.get("saas_tech", []))
    if not urls:
        # Ultimate fallback: a generic professional image
        return "https://images.pexels.com/photos/3182812/pexels-photo-3182812.jpeg?auto=compress&cs=tinysrgb&w=1200"
    return urls[index % len(urls)]


# ─────────────────────────────────────────────
# MAIN IMAGE SOURCING FUNCTION
# ─────────────────────────────────────────────

def source_images_for_content(
    content_matrix: Dict[str, Any],
    category: str,
    pexels_api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Source images for all sections in the content matrix that need them.

    For each qualifying section:
    1. Build a niche-matched search query
    2. Search Pexels API
    3. Cache locally
    4. Inject image URL into the section data

    Falls back to category-specific fallback URLs if API is unavailable.
    Returns the content matrix with image_url fields populated.
    """
    client = PexelsClient(api_key=pexels_api_key)
    sections = content_matrix.get("sections", [])
    image_index = 0

    for idx, section in enumerate(sections):
        layout = section.get("layout_type", "")

        if layout not in SECTION_IMAGE_ROLES:
            continue

        heading = section.get("copy", {}).get("heading", "")

        if layout == "gallery-grid":
            # Gallery needs multiple images
            items = section.get("items", [])
            for item_idx, item in enumerate(items):
                item_title = item.get("copy", item).get("title", item.get("copy", item).get("name", ""))
                query = build_search_query(category, layout, item_title, image_index)

                image_url = _fetch_single_image(client, query, category, image_index, MIN_CARD_RESOLUTION)
                if isinstance(item.get("copy"), dict):
                    item["copy"]["image_url"] = image_url
                else:
                    item["image_url"] = image_url

                image_index += 1

        elif layout in ("full-bleed-hero", "full-bleed-image-text"):
            # Hero needs one high-res image
            query = build_search_query(category, layout, heading, image_index)
            image_url = _fetch_single_image(client, query, category, image_index, MIN_HERO_RESOLUTION)
            if "copy" not in section:
                section["copy"] = {}
            section["copy"]["image_url"] = image_url
            image_index += 1

        elif layout in ("three-col-feature", "bento-mosaic"):
            # Feature cards: one image per card (optional — can use icons instead)
            items = section.get("items", [])
            for item_idx, item in enumerate(items):
                item_copy = item.get("copy", item)
                if isinstance(item_copy, dict):
                    item_title = item_copy.get("title", "")
                    query = build_search_query(category, layout, item_title, image_index)
                    image_url = _fetch_single_image(client, query, category, image_index, MIN_CARD_RESOLUTION)
                    item_copy["image_url"] = image_url
                    image_index += 1

        elif layout == "split-editorial":
            query = build_search_query(category, layout, heading, image_index)
            image_url = _fetch_single_image(client, query, category, image_index, MIN_CARD_RESOLUTION)
            if "copy" not in section:
                section["copy"] = {}
            section["copy"]["image_url"] = image_url
            image_index += 1

    return content_matrix


def _fetch_single_image(
    client: PexelsClient,
    query: str,
    category: str,
    index: int,
    min_resolution: int,
) -> str:
    """
    Fetch a single image: try Pexels API first, fall back to cached/bundled.
    Returns a URL string (either local file path or remote URL).
    """
    if client.is_available:
        photos = client.search_photos(query, per_page=3, min_width=min_resolution)
        if photos:
            # Try to download and cache the best result
            photo = photos[0]
            local_path = client.download_and_cache(photo)
            if local_path:
                return local_path
            # If download failed, use the remote URL directly
            return photo.get("src_large", photo.get("src_medium", ""))

    # Fallback to bundled URLs
    return get_fallback_url(category, index)


def get_image_credits(site_id: Optional[str] = None) -> List[Dict[str, str]]:
    """
    Retrieve attribution metadata for all cached images.
    Used for the credits panel endpoint.
    """
    credits = []
    for meta_file in IMAGE_CACHE_DIR.glob("*.json"):
        try:
            with open(meta_file) as f:
                meta = json.load(f)
                credits.append({
                    "photographer": meta.get("photographer", "Unknown"),
                    "photographer_url": meta.get("photographer_url", ""),
                    "pexels_url": meta.get("pexels_url", ""),
                    "alt": meta.get("alt", ""),
                })
        except Exception:
            continue
    return credits
