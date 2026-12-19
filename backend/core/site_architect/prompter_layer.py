import json
import re
from typing import Dict, Any, List

try:
    from llm_client import raw_chat_completion
except ImportError:
    def raw_chat_completion(messages, tier="tier2", clean_response=True, temperature=0.7):
        return "{}"

try:
    from content_validator import (
        validate_content_matrix,
        validate_design_tokens,
        apply_auto_fixes,
        infer_business_category,
    )
    from icon_registry import (
        get_icon_name,
        get_allowed_icons,
        get_unique_icons,
        ICON_MAP,
    )
    from site_theme_packs import get_theme_for_category
    from image_sourcer import source_images_for_content
    from motion_presets import apply_motion_to_component_tree
    QA_GATE_AVAILABLE = True
except ImportError:
    QA_GATE_AVAILABLE = False

class PrompterLayer:
    """
    Agentic Design Layer (Prompter Layer).
    Multi-stage LLM pipeline that transforms low-context prompts into high-fidelity Canvas Node JSON payloads.
    """

    def __init__(self):
        pass

    def _extract_json(self, response: str, prompt_hint: str = "") -> dict:
        """Helper to extract JSON from LLM response, with aggressive repair."""
        response_str = response.strip() if response else ""

        # Try robust extract_best_json from llm_client first
        try:
            from llm_client import extract_best_json
            best = extract_best_json(response_str)
            if best and isinstance(best, dict) and "sections" in best:
                return best
        except Exception as e:
            print(f"PrompterLayer: extract_best_json failed: {e}")

        # Strip markdown code fences
        match = re.search(r'```(?:json)?\n(.*?)```', response_str, re.DOTALL | re.IGNORECASE)
        if match:
            response_str = match.group(1).strip()

        # Remove trailing commas before ] or }
        response_str = re.sub(r',\s*([\]}])', r'\1', response_str)

        try:
            return json.loads(response_str)
        except json.JSONDecodeError:
            pass

        # Try bounding to the outermost { ... }
        start = response_str.find('{')
        end = response_str.rfind('}')
        if start != -1 and end != -1 and end > start:
            candidate = response_str[start:end+1]
            candidate = re.sub(r',\s*([\]}])', r'\1', candidate)
            try:
                return json.loads(candidate)
            except json.JSONDecodeError as e:
                try:
                    truncated = candidate[:e.pos]
                    open_braces = truncated.count('{') - truncated.count('}')
                    open_brackets = truncated.count('[') - truncated.count(']')
                    truncated = re.sub(r',\s*$', '', truncated.strip())
                    truncated += ']' * max(0, open_brackets) + '}' * max(0, open_braces)
                    truncated = re.sub(r',\s*([\]}])', r'\1', truncated)
                    return json.loads(truncated)
                except Exception:
                    pass

        print(f"PrompterLayer: JSON parse failed on response (length={len(response_str)}). Constructing prompt-specific matrix.")
        return self.build_dynamic_fallback_matrix(prompt_hint)

    def build_dynamic_fallback_matrix(self, prompt: str) -> dict:
        import re
        clean_p = re.sub(r'\(Codename:[^)]+\)', '', prompt or "").strip()
        
        # Try to extract brand or main subject
        brand_match = re.search(r"(?:called|named|brand)\s+['\"]?([A-Z][a-zA-Z0-9\s&'-]+?)['\"]?(?:\.|\,|$|\s+for|\s+is|\s+with)", clean_p, re.IGNORECASE)
        if not brand_match:
            brand_match = re.search(r"for\s+['\"]?([A-Z][a-zA-Z0-9\s&'-]+?)['\"]?(?:\.|\,|$|\s+is|\s+with)", clean_p, re.IGNORECASE)

        if brand_match:
            brand_name = brand_match.group(1).strip()
        else:
            words = [w for w in clean_p.split() if len(w) > 2 and w.lower() not in ["build", "create", "design", "make", "want", "like", "with", "page", "website", "landing", "a", "an", "the", "for", "called", "named", "store", "app", "dashboard"]]
            brand_name = " ".join([w.capitalize() for w in words[:2]]) if words else "Studio"

        cat = infer_business_category(clean_p)
        
        if cat == "beauty":
            subheading = "Discover pure botanical formulations and organic skincare crafted for natural radiance."
            sec_heading = "Botanical Philosophy"
            sec_body = "Sustainably harvested floral extracts and cold-pressed serums designed for lasting wellness."
            cta_text = "Explore Serums"
        elif cat == "saas":
            subheading = "High-performance analytics, real-time metrics, and developer tools for modern teams."
            sec_heading = "Engineered for Speed"
            sec_body = "Built on ultra-low latency infrastructure with instant data visualization and API integrations."
            cta_text = "Start Free Trial"
        elif cat == "events":
            subheading = "An exclusive atmosphere, handcrafted cocktails, and world-class live entertainment."
            sec_heading = "The Experience"
            sec_body = "Join us for an unforgettable evening in an intimate space."
            cta_text = "Reserve Your Table"
        elif cat == "fitness":
            subheading = "Carbon-plated precision, high-performance gear, and elite athletic equipment."
            sec_heading = "Superior Engineering"
            sec_body = "Tested by world-class athletes and engineered to push every performance limit."
            cta_text = "Shop Collection"
        else:
            subheading = f"Thoughtful digital experiences, brand identity, and modern visual systems for {brand_name}."
            sec_heading = "Design & Vision"
            sec_body = f"Focused on rich textures, distinctive typography, and elevated brand positioning."
            cta_text = "Get In Touch"

        return {
            "title": brand_name,
            "recommended_style": "auto",
            "sections": [
                {"layout_type": "navbar", "copy": {"brand": brand_name.upper()[:12], "nav": ["Home", "About", "Services", "Work", "Contact"], "cta": "Get In Touch"}},
                {"layout_type": "full-bleed-hero", "copy": {"heading": brand_name, "subheading": subheading, "cta": cta_text}},
                {"layout_type": "bento-mosaic", "copy": {"heading": "Key Highlights"}, "items": [{"title": "Precision Quality", "desc": "Crafted to high standards", "tag": "Feature"}, {"title": "Modern Systems", "desc": "Built for scale and elegance", "tag": "Core"}]},
                {"layout_type": "split-editorial", "copy": {"heading": sec_heading, "body": sec_body, "cta": "Learn More"}},
                {"layout_type": "stats-ticker", "items": [{"number": "99%", "label": "Satisfaction"}, {"number": "10k+", "label": "Users"}, {"number": "24/7", "label": "Support"}]},
                {"layout_type": "cta-band", "copy": {"heading": f"Transform Your Experience with {brand_name}", "body": subheading, "cta": "Get Started"}},
                {"layout_type": "footer", "copy": {"brand": brand_name, "tagline": subheading, "nav": [["About", "Services"], ["Contact", "Privacy"]]}}
            ]
        }

    def expand_intent(self, prompt: str, builder_mode: str = "website") -> Dict[str, Any]:
        """Stage 1: Intent & Content Expansion."""
        if builder_mode == "tool":
            system_prompt = (
                "You are an expert Internal Tool Strategy Agent. Expand the user's prompt into a 'Semantic Content Matrix' "
                "for an internal tool, form, or CRUD utility.\n\n"
                
                "CRITICAL RULE FOR TOOLS: Generate ONLY functional tool interface sections. "
                "Do NOT generate marketing feature cards, promotional image grids, stat counter bands, or public footers.\n\n"
                
                "ALLOWED LAYOUT TYPES:\n"
                "  - form-section: A data entry form with inputs (text, email, select, etc.) and a submit button.\n"
                "  - data-table: A tabular data view with column headers and rows of data.\n"
                "  - bento-mosaic: A clean dashboard panel of tool metrics or status cards.\n\n"
                
                "COPY RULES:\n"
                "  - Form sections must include an array of `fields` (with `label` and `type` like text/number/select) and a `submit_label`.\n"
                "  - Data tables must include `headers` (array of strings) and `rows` (array of arrays of strings/numbers).\n"
                "  - No marketing filler, no image grids, no website footers.\n\n"
                
                "OUTPUT VALID JSON ONLY — no markdown, no explanation:\n"
                "{\n"
                "  \"title\": \"Internal Tool\",\n"
                "  \"sections\": [\n"
                "    {\"layout_type\": \"form-section\", \"copy\": {\"heading\": \"...\", \"submit_label\": \"...\"}, \"fields\": [{\"label\": \"...\", \"type\": \"text\"}]}\n"
                "  ]\n"
                "}"
            )
        else:
            system_prompt = (
                "You are an expert Content Strategy Agent. Expand the user's website prompt into a 'Semantic Content Matrix' — "
                "structure and real copy only. No visual styling.\n\n"
    
                "DESIGN SYSTEM SELECTION:\n"
                "You must recommend ONE of the available design styles based on the user's brief. "
                "Output the style slug exactly as provided in the list below.\n\n"
                "AVAILABLE STYLES:\n"
                "__THEME_LIST__\n\n"

                "LAYOUT DIVERSITY AND MANDATORY MINIMUM SECTIONS:\n"
                "Every website MUST contain AT LEAST 7 sections. You MUST include ALL of the following required layout types:\n"
                "  1. 'navbar' (REQUIRED — must be section 1) — Top navigation header with brand wordmark/logo, nav links, and CTA button\n"
                "  2. 'full-bleed-hero' (REQUIRED — must be section 2) — Giant headline fills screen, subheading + CTA at bottom\n"
                "  3. One of 'bento-mosaic' or 'three-col-feature' (REQUIRED — features/services section)\n"
                "  4. 'stats-ticker' (REQUIRED — horizontal band of 3-4 large number stats for social proof)\n"
                "  5. 'testimonial-cards' (REQUIRED — 2-3 client testimonial quote cards with name, role, and quote text)\n"
                "  6. 'cta-band' (REQUIRED — high-contrast full-width call-to-action banner)\n"
                "  7. 'footer' (REQUIRED — must be last section) — brand, tagline, nav columns, socials\n\n"
                "You MAY add additional sections between these for a richer website. Additional layout types:\n"
                "  - split-editorial: 50/50 or 60/40 split — text on one side, color block or image on other\n"
                "  - full-bleed-image-text: Full-bleed background image with overlaid text\n"
                "  - gallery-grid: 4-6 image tiles with captions\n"
                "  - marquee-statement: Single enormous quote/statement dominates the section\n"
                "  - faq-accordion: 4-6 frequently asked questions with answers\n"
                "  - logo-ticker: Horizontal row of partner/client brand names for trust\n\n"
    
                "COPY RULES — ZERO TOLERANCE FOR PLACEHOLDERS:\n"
                "  - Headings: 4-7 bold words. NEVER output the literal words 'link', 'text', 'placeholder', 'lorem', or 'your text here'.\n"
                "  - Subheadings: 8-20 words, benefit-focused.\n"
                "  - CTA buttons: 2-4 words (e.g. 'Get Started', 'Book Now', 'Learn More').\n"
                "  - Stats: specific, PLAUSIBLE numbers. 'Years In Business' MUST be under 100. No company is 1000 years old.\n"
                "  - Card descriptions: 1-2 sentences, benefit-focused.\n"
                "  - Footer nav: REAL page names like ['About', 'Menu', 'Contact'], NEVER 'link / link / link'.\n"
                "  - Footer social: REAL platform names like ['Instagram', 'Twitter', 'Facebook'], NEVER 'text / text'.\n"
                "  - Icon names for feature cards: each card MUST use a DIFFERENT icon name. Choose from: "
                + (', '.join(list(ICON_MAP.keys())[:30]) if QA_GATE_AVAILABLE else 'heart, leaf, users, bolt, shield, star') + "\n\n"
    
                "OUTPUT VALID JSON ONLY — no markdown, no explanation:\n"
                "{\n"
                "  \"title\": \"Page Title\",\n"
                "  \"recommended_style\": \"vertex\",\n"
                "  \"sections\": [\n"
                "    {\"layout_type\": \"navbar\", \"copy\": {\"brand\": \"...\", \"nav\": [\"Home\", \"About\", \"Services\", \"Work\", \"Contact\"], \"cta\": \"...\"}},\n"
                "    {\"layout_type\": \"full-bleed-hero\", \"copy\": {\"heading\": \"...\", \"subheading\": \"...\", \"cta\": \"...\"}},\n"
                "    {\"layout_type\": \"bento-mosaic\", \"copy\": {\"heading\": \"Our Services\"}, \"items\": [{\"size\": \"tall\", \"copy\": {\"title\": \"...\", \"desc\": \"...\", \"icon\": \"heart\"}}, ...]},\n"
                "    {\"layout_type\": \"stats-ticker\", \"items\": [{\"number\": \"14K+\", \"label\": \"Members\"}, ...]},\n"
                "    {\"layout_type\": \"testimonial-cards\", \"copy\": {\"heading\": \"What Our Clients Say\"}, \"items\": [{\"quote\": \"...\", \"name\": \"Jane D.\", \"role\": \"CEO, Acme Inc.\"}]},\n"
                "    {\"layout_type\": \"cta-band\", \"copy\": {\"heading\": \"...\", \"body\": \"...\", \"cta\": \"...\"}},\n"
                "    {\"layout_type\": \"footer\", \"copy\": {\"brand\": \"...\", \"tagline\": \"...\", \"nav\": [[\"About\", \"Team\"], [\"Instagram\", \"Twitter\"]]}}\n"
                "  ]\n"
                "}"
            )
        from site_theme_packs import ALL_THEMES
        theme_list_str = "\\n".join([f"  - '{slug}' ({theme.name}: {', '.join(theme.categories)})" for slug, theme in ALL_THEMES.items()])
        system_prompt = system_prompt.replace("__THEME_LIST__", theme_list_str)

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Prompt: {prompt}\n\nOutput ONLY valid JSON starting with {{. You MUST include 'recommended_style'. Every section must have a unique layout_type. Real copy only, ABSOLUTELY NO PLACEHOLDERS. Every icon must be unique. Stats must be plausible."}
        ]
        return self._extract_json(raw_chat_completion(messages, tier="tier1", clean_response=True, temperature=0.8), prompt_hint=prompt)

    def inject_design_system(self, content_matrix: Dict[str, Any], design_md_content: str, original_prompt: str) -> Dict[str, Any]:
        """Stage 2: Design System Injector — assigns bold, unique visual archetypes."""
        import re
        style_slug = None
        match = re.search(r'\(Codename:\s*([^)]+)\)', original_prompt)
        if match:
            style_slug = match.group(1).lower().strip()
        else:
            from site_theme_packs import ALL_THEMES
            for s in ALL_THEMES.keys():
                if s in original_prompt.lower():
                    style_slug = s
                    break

        if not style_slug or style_slug == 'auto':
            recommended = content_matrix.get("recommended_style", "")
            if isinstance(recommended, str):
                style_slug = recommended.lower().strip()

        from site_theme_packs import ALL_THEMES
        theme = None
        if style_slug:
            def clean_str(s: str) -> str:
                return re.sub(r'[^a-z0-9]', '', s.lower()) if s else ''

            clean_target = clean_str(style_slug)
            for slug, t in ALL_THEMES.items():
                clean_slug = clean_str(slug)
                clean_name = clean_str(t.name)
                clean_part = clean_str(t.name.split(" / ")[0])
                if clean_target and (clean_target in (clean_slug, clean_name, clean_part) or clean_slug == clean_target or clean_name == clean_target):
                    theme = t
                    style_slug = slug
                    break
        
        if not theme:
            category = infer_business_category(original_prompt)
            from site_theme_packs import get_theme_for_category
            theme = get_theme_for_category(category)
        
        print(f"PrompterLayer: Applying Multi-Style Theme System '{theme.name}' (slug: {theme.slug})")
        
        tokenized = content_matrix.copy()
        tokenized["archetype"] = theme.name
        tokenized["style_slug"] = theme.slug
        tokenized["google_fonts"] = [theme.font_display, theme.font_body]
        tokenized["global_theme"] = {
            "bg": theme.get_tailwind_bg(theme.bg_light),
            "text": theme.get_tailwind_text(theme.text_on_light),
            "accent": theme.get_tailwind_bg(theme.accent),
            "font_display": theme.font_display,
            "font_body": theme.font_body,
            "theme_pack": theme
        }
        
        sections = tokenized.get("sections", [])
        for i, section in enumerate(sections):
            bg_class, text_class = theme.get_section_colors(i)
            section["theme"] = {
                "bg": bg_class,
                "text": text_class,
                "accent": theme.get_tailwind_bg(theme.accent),
                "accent_text": theme.get_tailwind_text(theme.text_on_accent),
                "theme_pack": theme
            }
            if theme:
                fd = theme.font_display.lower()
                if "mono" in fd or "code" in fd or "fira" in fd:
                    base_font = "font-mono uppercase tracking-widest"
                elif "serif" in fd or "garamond" in fd or "playfair" in fd or "newsreader" in fd or "merriweather" in fd or "fraunces" in fd or "lora" in fd or "crimson" in fd or "spectral" in fd or "bodoni" in fd:
                    base_font = "font-serif"
                else:
                    base_font = "font-sans font-bold tracking-tight"
                heading_font_class = f"{base_font} font-black"
            else:
                heading_font_class = "font-sans font-bold tracking-tight"
            section["typography"] = {
                "font_display": theme.font_display,
                "heading_size": "text-6xl md:text-8xl",
                "heading_classes": heading_font_class,
            }
            
        return tokenized

    def _render_section(self, section: Dict[str, Any], global_theme: Dict[str, Any], prompt: str, workflow_id: str = None) -> Dict[str, Any]:
        """
        Renders a SINGLE section into a Component Tree Node.
        By processing one section at a time we avoid LLM truncation and format drift.
        """
        layout_type = section.get("layout_type", "split-editorial")
        theme = section.get("theme", {})
        typography = section.get("typography", {})
        content = section.get("content", {})
        items = section.get("items", [])

        bg = theme.get("bg", global_theme.get("bg", "bg-white"))
        text_color = theme.get("text", global_theme.get("text", "text-black"))
        accent_bg = theme.get("accent", "bg-black")
        accent_text = theme.get("accent_text", "text-white")
        heading_size = typography.get("heading_size", "text-6xl md:text-8xl")
        heading_classes = typography.get("heading_classes", "font-black tracking-tighter leading-none")

        # Safe copy extraction
        copy_obj = section.get("copy", {})
        if isinstance(copy_obj, list):
            copy_obj = copy_obj[0] if len(copy_obj) > 0 and isinstance(copy_obj[0], dict) else {}
        elif not isinstance(copy_obj, dict):
            copy_obj = {}

        def safe_str(val, default=""):
            if isinstance(val, str):
                return val
            elif isinstance(val, dict):
                return val.get("text", val.get("label", val.get("title", val.get("value", default))))
            elif isinstance(val, (int, float)):
                return str(val)
            return default

        # Heading/subheading/cta from content
        heading = safe_str(content.get("heading", copy_obj.get("heading", "")))
        subheading = safe_str(content.get("subheading", copy_obj.get("subheading", "")))
        cta = safe_str(content.get("cta", copy_obj.get("cta", "")))
        body = safe_str(content.get("body", copy_obj.get("body", subheading)))
        brand = safe_str(content.get("brand", copy_obj.get("brand", "")))
        tagline = safe_str(content.get("tagline", copy_obj.get("tagline", "")))
        nav = content.get("nav", copy_obj.get("nav", []))
        import time
        section_id = section.get("id") or f"{section.get('type', 'section').lower()}-{int(time.time()*1000)}"

        # Extract style pack tokens from ThemePack
        theme_pack = theme.get("theme_pack") if isinstance(theme, dict) else None
        if not theme_pack:
            theme_pack = global_theme.get("theme_pack") if isinstance(global_theme, dict) else None


        if theme_pack:
            btn_classes = theme_pack.button_classes
            card_radius = theme_pack.card_radius
            shadow_classes = theme_pack.shadow_classes
            border_classes = theme_pack.border_classes
            slug = theme_pack.slug
            bg_hex = theme_pack.bg_light
            dark_bg_hex = theme_pack.bg_dark
            accent_hex = theme_pack.accent
            text_light_hex = theme_pack.text_on_light
            text_dark_hex = theme_pack.text_on_dark
            font_display = theme_pack.font_display
            font_body = theme_pack.font_body
            fd = font_display.lower()
            if "mono" in fd or "code" in fd or "fira" in fd:
                heading_font_class = "font-mono uppercase tracking-widest font-black"
            elif "serif" in fd or "garamond" in fd or "playfair" in fd or "newsreader" in fd or "merriweather" in fd or "fraunces" in fd or "lora" in fd or "crimson" in fd or "spectral" in fd or "bodoni" in fd or "cooper" in fd:
                heading_font_class = "font-serif font-bold"
            else:
                heading_font_class = "font-sans font-bold tracking-tight"
        else:
            btn_classes = f"{accent_bg} {accent_text} rounded-full px-8 py-4 font-bold"
            card_radius = "rounded-2xl"
            shadow_classes = "shadow-none"
            border_classes = "border-0"
            slug = "linen"
            bg_hex = f"{bg_hex}"
            dark_bg_hex = f"{text_light_hex}"
            accent_hex = f"{text_light_hex}"
            text_light_hex = f"{text_light_hex}"
            text_dark_hex = f"{bg_hex}"
            font_display = "sans"
            font_body = "sans"
            heading_font_class = "font-sans font-bold tracking-tight"

        if layout_type == "navbar":
            nav_links = content.get("nav", copy_obj.get("nav", ["Home", "About", "Services", "Work", "Contact"]))
            if isinstance(nav_links, list) and len(nav_links) > 0 and isinstance(nav_links[0], list):
                nav_links = [item for sublist in nav_links for item in sublist]
            brand_name = brand or copy_obj.get("brand", "STUDIO")
            nav_style = theme_pack.nav_style if theme_pack else "sticky-bar"

            def _extract_nav_label(item):
                if isinstance(item, dict):
                    val = item.get("label") or item.get("name") or item.get("title") or item.get("text")
                    if not val and item:
                        for v in item.values():
                            if isinstance(v, str):
                                val = v
                                break
                    return str(val) if val else "Link"
                return str(item)

            # ── FORGE: flat-hairline ──
            if nav_style == "flat-hairline":
                nav_item_nodes = []
                for item in nav_links[:5]:
                    label = _extract_nav_label(item)
                    nav_item_nodes.append({
                        "type": "A",
                        "props": {"href": f"#{label.lower()}", "className": f"text-xs font-mono uppercase tracking-wider underline underline-offset-4 decoration-[{accent_hex}] text-[{text_light_hex}] hover:text-[{accent_hex}] transition-colors"},
                        "content": label
                    })
                # Circular stamp/seal brand badge
                stamp_brand = {
                    "type": "Div",
                    "props": {"className": f"w-12 h-12 rounded-full border-2 border-[{accent_hex}] flex items-center justify-center"},
                    "children": [
                        {"type": "Span", "props": {"className": f"text-[8px] font-mono font-black uppercase tracking-[0.2em] text-[{accent_hex}] text-center leading-tight"}, "content": brand_name[:4]}
                    ]
                }
                return {
                    "type": "Section",
                    "id": "navbar",
                    "props": {"className": f"bg-[{bg_hex}] w-full py-4 px-8 md:px-16 flex items-center justify-between sticky top-0 z-50 border-b border-[{accent_hex}]"},
                    "children": [
                        stamp_brand,
                        {"type": "Div", "props": {"className": "hidden md:flex items-center gap-10"}, "children": nav_item_nodes},
                        {"type": "A", "props": {"href": "#contact", "className": f"text-xs font-mono uppercase tracking-wider underline underline-offset-4 decoration-[{accent_hex}] text-[{text_light_hex}] hover:text-[{accent_hex}]"}, "content": cta or "Inquire"}
                    ]
                }

            # ── BLOOM: floating-pill ──
            elif nav_style == "floating-pill":
                nav_item_nodes = []
                for item in nav_links[:4]:
                    label = _extract_nav_label(item)
                    nav_item_nodes.append({
                        "type": "A",
                        "props": {"href": f"#{label.lower()}", "className": f"text-xs font-light tracking-wide text-[{bg_hex}]/90 hover:text-white transition-colors"},
                        "content": label
                    })
                return {
                    "type": "Section",
                    "id": "navbar",
                    "props": {"className": f"fixed top-6 left-1/2 -translate-x-1/2 z-50 bg-[{text_light_hex}]/70 backdrop-blur-xl rounded-full px-8 py-3 flex items-center gap-8 shadow-lg border border-white/10"},
                    "children": [
                        {"type": "Span", "props": {"className": f"font-serif text-lg italic text-[{bg_hex}] tracking-tight"}, "content": brand_name},
                        {"type": "Div", "props": {"className": "hidden md:flex items-center gap-6"}, "children": nav_item_nodes},
                        {"type": "Button", "props": {"className": f"{btn_classes}"}, "content": cta or "Explore"}
                    ]
                }

            # ── VERTEX: banded-bar ──
            elif nav_style == "banded-bar":
                nav_item_nodes = []
                for item in nav_links[:5]:
                    label = _extract_nav_label(item)
                    nav_item_nodes.append({
                        "type": "A",
                        "props": {"href": f"#{label.lower()}", "className": f"text-sm font-medium {text_color} opacity-70 hover:opacity-100 transition-opacity"},
                        "content": label
                    })
                return {
                    "type": "Section",
                    "id": "navbar",
                    "props": {"className": f"{bg} w-full py-4 px-8 md:px-16 flex items-center justify-between sticky top-0 z-50 border-b border-gray-200/20 backdrop-blur-md"},
                    "children": [
                        {"type": "Span", "props": {"className": f"text-xl font-extrabold tracking-tight {text_color}"}, "content": brand_name},
                        {"type": "Div", "props": {"className": "hidden md:flex items-center gap-8"}, "children": nav_item_nodes},
                        {"type": "Button", "props": {"className": f"{btn_classes}"}, "content": cta or "Get Started"}
                    ]
                }

            # ── CARNIVAL: collage-bar ──
            elif nav_style == "collage-bar":
                nav_item_nodes = []
                for item in nav_links[:5]:
                    label = _extract_nav_label(item)
                    nav_item_nodes.append({
                        "type": "A",
                        "props": {"href": f"#{label.lower()}", "className": f"text-sm font-medium text-[{text_light_hex}] hover:text-[{accent_hex}] transition-colors"},
                        "content": label
                    })
                # Tilted sticker brand badge
                sticker_brand = {
                    "type": "Div",
                    "props": {"className": "relative"},
                    "children": [
                        {"type": "Div", "props": {"className": f"w-14 h-14 rounded-full bg-[{accent_hex}] shadow-lg flex items-center justify-center rotate-[-6deg]"},
                         "children": [
                             {"type": "Span", "props": {"className": "text-white text-[10px] font-black uppercase tracking-wider text-center leading-none"}, "content": brand_name[:5]}
                         ]}
                    ]
                }
                return {
                    "type": "Section",
                    "id": "navbar",
                    "props": {"className": f"bg-[{bg_hex}] w-full py-3 px-8 md:px-16 flex items-center justify-between sticky top-0 z-50 border-b-2 border-[{accent_hex}]/30"},
                    "children": [
                        sticker_brand,
                        {"type": "Div", "props": {"className": "hidden md:flex items-center gap-7"}, "children": nav_item_nodes},
                        {"type": "Button", "props": {"className": f"{btn_classes}"}, "content": cta or "Join In"}
                    ]
                }

            # ── LINEN (default): sticky-bar ──
            else:
                nav_item_nodes = []
                for item in nav_links[:5]:
                    label = _extract_nav_label(item)
                    nav_item_nodes.append({
                        "type": "A",
                        "props": {"href": f"#{label.lower()}", "className": f"text-sm font-medium opacity-70 hover:opacity-100 transition-opacity {text_color}"},
                        "content": label
                    })
                nav_btn_children = [{"type": "Button", "props": {"className": f"{btn_classes}"}, "content": cta or "Get Started"}]
                if slug == "linen":
                    nav_btn_children.append({"type": "Div", "props": {"className": f"w-9 h-9 rounded-full bg-[{text_light_hex}] text-white flex items-center justify-center text-sm font-bold"}, "content": "→"})
                return {
                    "type": "Section",
                    "id": "navbar",
                    "props": {"className": f"bg-[{bg_hex}] {text_color} w-full py-4 px-8 md:px-16 flex items-center justify-between sticky top-0 z-50 border-b border-[{text_light_hex}]/10 backdrop-blur-md"},
                    "children": [
                        {"type": "Span", "props": {"className": f"text-lg {heading_font_class} {text_color}"}, "content": brand_name},
                        {"type": "Div", "props": {"className": "hidden md:flex items-center gap-8"}, "children": nav_item_nodes},
                        {"type": "Div", "props": {"className": "flex items-center gap-2"},
                         "children": nav_btn_children}
                    ]
                }

        elif layout_type == "full-bleed-hero":
            hero_style = theme_pack.hero_style if theme_pack else "typography-first"

            # ── FORGE: typo-collage-wall ──
            if hero_style == "typo-collage-wall":
                # Rotated overlapping typographic word wall — MANDATORY signature
                words = heading.upper().split() if heading else ["DESIGN", "CRAFT", "BUILD"]
                word_wall_text = " • ".join(words * 4)
                return {
                    "type": "Section",
                    "id": "hero-01",
                    "props": {"className": f"bg-[{bg_hex}] text-[{text_light_hex}] min-h-screen flex flex-col justify-end pb-16 px-8 md:px-16 relative overflow-hidden"},
                    "children": [
                        # Rotated typographic word wall background texture
                        {"type": "Div", "props": {"className": "absolute inset-0 flex flex-col items-center justify-center opacity-[0.07] pointer-events-none select-none overflow-hidden"},
                         "children": [
                             {"type": "Div", "props": {"className": "-rotate-12 whitespace-nowrap"}, "children": [
                                 {"type": "P", "props": {"className": f"font-serif text-[120px] md:text-[180px] font-black tracking-tight text-[{accent_hex}] leading-none"}, "content": word_wall_text},
                                 {"type": "P", "props": {"className": f"font-serif text-[100px] md:text-[150px] font-black tracking-tight text-[{text_light_hex}] leading-none mt-4"}, "content": word_wall_text},
                                 {"type": "P", "props": {"className": f"font-serif text-[120px] md:text-[180px] font-black tracking-tight text-[{accent_hex}] leading-none mt-4"}, "content": word_wall_text}
                             ]}
                         ]},
                        # Edge-to-edge condensed bold serif headline
                        {"type": "H1", "props": {"className": f"font-serif font-black text-6xl md:text-[110px] lg:text-[140px] leading-[0.85] tracking-tight text-[{text_light_hex}] uppercase relative z-10 max-w-none"}, "content": heading or "BOLD HEADLINE"},
                        # Monospace metadata row
                        {"type": "Div", "props": {"className": f"flex flex-col md:flex-row justify-between items-start md:items-end mt-10 gap-6 relative z-10 border-t border-[{accent_hex}] pt-6"},
                         "children": [
                             {"type": "P", "props": {"className": f"font-mono text-xs uppercase tracking-widest text-[{text_light_hex}] opacity-60 max-w-md"}, "content": subheading or ""},
                             {"type": "A", "props": {"href": "#work", "className": f"font-mono text-sm uppercase tracking-wider underline underline-offset-4 decoration-[{accent_hex}] text-[{text_light_hex}] hover:text-[{accent_hex}] transition-colors"}, "content": cta or "View Work →"}
                         ]}
                    ]
                }

            # ── BLOOM: photo-overlap-serif ──
            elif hero_style == "photo-overlap-serif":
                image_url = content.get("image_url", copy_obj.get("image_url", "https://images.unsplash.com/photo-1596462502278-27bfdc403348"))
                # Use brand name or first word of heading as the giant background texture word
                texture_word = brand.upper() if brand else (heading.split()[0].upper() if heading else "BLOOM")
                return {
                    "type": "Section",
                    "id": "hero-01",
                    "props": {"className": f"bg-[{bg_hex}] min-h-screen relative overflow-hidden"},
                    "children": [
                        # Full-bleed background photo
                        {"type": "Img", "props": {"src": image_url, "alt": heading or "Hero", "className": "absolute inset-0 w-full h-full object-cover"}},
                        # Warm overlay
                        {"type": "Div", "props": {"className": f"absolute inset-0 bg-gradient-to-t from-[{bg_hex}] via-[{bg_hex}]/30 to-transparent"}, "children": []},
                        # Giant background texture word
                        {"type": "Div", "props": {"className": "absolute bottom-[15%] right-[-5%] pointer-events-none select-none opacity-[0.06]"},
                         "children": [
                             {"type": "Span", "props": {"className": f"font-serif text-[200px] md:text-[300px] lg:text-[400px] font-light italic text-[{text_light_hex}] tracking-tight"}, "content": texture_word}
                         ]},
                        # Oversized serif headline overlapping the photo
                        {"type": "Div", "props": {"className": "absolute bottom-0 left-0 right-0 p-8 md:p-16 z-10"},
                         "children": [
                             {"type": "H1", "props": {"className": f"font-serif font-light italic text-7xl md:text-[120px] lg:text-[150px] text-[{text_light_hex}] tracking-tight leading-[0.9] relative z-10"}, "content": heading or "Elegant Beauty"},
                             {"type": "Div", "props": {"className": "flex flex-col md:flex-row justify-between items-start md:items-end mt-6 gap-6"},
                              "children": [
                                  {"type": "P", "props": {"className": f"text-base max-w-sm text-[{text_light_hex}]/80 font-sans font-light"}, "content": subheading or ""},
                                  {"type": "Button", "props": {"className": f"{btn_classes}"}, "content": cta or "Discover"}
                              ]}
                         ]}
                    ]
                }

            # ── VERTEX: holographic-split ──
            elif hero_style == "holographic-split":
                # Split heading to color-accent part of the line
                heading_words = (heading or "Unlock Powerful Analytics").split()
                mid = max(1, len(heading_words) // 2)
                first_half = " ".join(heading_words[:mid])
                second_half = " ".join(heading_words[mid:])
                return {
                    "type": "Section",
                    "id": "hero-01",
                    "props": {"className": f"bg-[{bg_hex}] text-[{text_light_hex}] min-h-screen flex flex-col md:flex-row items-center relative overflow-hidden"},
                    "children": [
                        # Left: Text content
                        {"type": "Div", "props": {"className": "flex-1 flex flex-col justify-center px-8 md:px-16 py-16 z-10"},
                         "children": [
                             # Numbered eyebrow badge
                             {"type": "Span", "props": {"className": f"text-xs font-semibold tracking-widest uppercase text-[{accent_hex}] mb-6 block"}, "content": "01 — Introduction"},
                             # Headline with accent-colored second half
                             {"type": "H1", "props": {"className": "text-5xl md:text-7xl lg:text-8xl font-extrabold tracking-tight leading-[0.95]"},
                              "children": [
                                  {"type": "Span", "props": {"className": f"text-[{text_light_hex}] block"}, "content": first_half},
                                  {"type": "Span", "props": {"className": f"text-[{accent_hex}] block"}, "content": second_half}
                              ]},
                             {"type": "P", "props": {"className": f"text-lg text-[{text_light_hex}]/60 max-w-lg mt-6 font-normal"}, "content": subheading or ""},
                             {"type": "Div", "props": {"className": "flex items-center gap-4 mt-8"},
                              "children": [
                                  {"type": "Button", "props": {"className": f"{btn_classes}"}, "content": cta or "Get Started"},
                                  {"type": "Button", "props": {"className": f"{btn_classes}"}, "content": "Learn More"}
                              ]}
                         ]},
                        # Right: Holographic gradient orb (ONE decorative 3D graphic)
                        {"type": "Div", "props": {"className": "flex-1 flex items-center justify-center py-16 md:py-0 relative"},
                         "children": [
                             {"type": "Div", "props": {"className": f"w-72 h-72 md:w-96 md:h-96 rounded-full bg-gradient-to-br from-[{accent_hex}] via-purple-500 to-cyan-400 opacity-80 blur-[1px] shadow-2xl shadow-blue-500/30 animate-pulse"}, "children": []},
                             {"type": "Div", "props": {"className": "absolute w-60 h-60 md:w-80 md:h-80 rounded-full bg-gradient-to-tl from-cyan-300 via-blue-400 to-indigo-600 opacity-50 blur-sm"}, "children": []}
                         ]}
                    ]
                }

            elif hero_style == "retro-supergraphic":
                return {
                    "type": "Section",
                    "id": "hero-01",
                    "props": {"className": f"bg-[{bg_hex}] text-[{text_light_hex}] min-h-screen flex flex-col md:flex-row items-center justify-between px-8 md:px-16 py-20 relative overflow-hidden"},
                    "children": [
                        {"type": "Div", "props": {"className": "flex-1 z-10 flex flex-col gap-6"},
                         "children": [
                             {"type": "Span", "props": {"className": f"text-xs font-mono font-bold uppercase tracking-[0.3em] text-[{accent_hex}]"}, "content": "EST. 1974 • RETRO DESIGN AGENCY"},
                             {"type": "H1", "props": {"className": f"font-serif font-black text-6xl md:text-[100px] leading-[0.85] uppercase text-[{text_light_hex}]"}, "content": heading or "GROOVE STUDIO"},
                             {"type": "P", "props": {"className": f"text-xl text-[{text_light_hex}]/80 max-w-lg font-sans font-medium"}, "content": subheading or "Massive typography & bold 70s visuals."},
                             {"type": "Div", "props": {"className": "mt-4 flex gap-4"}, "children": [
                                 {"type": "Button", "props": {"className": f"{btn_classes}"}, "content": cta or "Explore Branding"}
                             ]}
                         ]},
                        {"type": "Div", "props": {"className": "flex-1 flex justify-center relative mt-12 md:mt-0"},
                         "children": [
                             {"type": "Div", "props": {"className": f"w-72 h-96 md:w-96 md:h-[480px] rounded-t-full bg-[{accent_hex}] border-4 border-[{text_light_hex}] shadow-[12px_12px_0_0_#{text_light_hex}] flex items-center justify-center rotate-[-3deg]"},
                              "children": [
                                  {"type": "Div", "props": {"className": f"w-56 h-80 md:w-72 md:h-[400px] rounded-t-full bg-[{bg_hex}] border-4 border-[{text_light_hex}] flex items-center justify-center p-8"},
                                   "children": [
                                       {"type": "Span", "props": {"className": f"font-serif text-4xl md:text-5xl font-black text-[{text_light_hex}] uppercase text-center leading-none"}, "content": (brand or "GROOVE")[:8]}
                                   ]}
                              ]}
                         ]}
                    ]
                }

            elif hero_style == "glassmorphic-card":
                return {
                    "type": "Section",
                    "id": "hero-01",
                    "props": {"className": f"bg-[{dark_bg_hex}] text-white min-h-screen flex items-center justify-center px-8 md:px-16 py-24 relative overflow-hidden"},
                    "children": [
                        {"type": "Div", "props": {"className": f"absolute top-1/4 left-1/4 w-96 h-96 rounded-full bg-[{accent_hex}]/30 blur-[100px] pointer-events-none"}, "children": []},
                        {"type": "Div", "props": {"className": "absolute bottom-1/4 right-1/4 w-96 h-96 rounded-full bg-indigo-600/25 blur-[120px] pointer-events-none"}, "children": []},
                        {"type": "Div", "props": {"className": "max-w-4xl w-full bg-white/10 backdrop-blur-2xl rounded-3xl p-10 md:p-16 border border-white/20 shadow-2xl relative z-10 flex flex-col items-center text-center gap-6"},
                         "children": [
                             {"type": "Span", "props": {"className": f"px-4 py-1.5 rounded-full bg-white/10 text-xs font-mono uppercase tracking-widest text-[{accent_hex}] border border-white/10"}, "content": "NEXT-GEN HARDWARE & STEEL"},
                             {"type": "H1", "props": {"className": "text-5xl md:text-7xl font-extrabold tracking-tight text-white leading-tight"}, "content": heading or "Precision Engineered"},
                             {"type": "P", "props": {"className": "text-lg text-white/70 max-w-xl font-sans font-light"}, "content": subheading or "Ultra-durable, sleek, and precision machined."},
                             {"type": "Div", "props": {"className": "flex flex-wrap justify-center gap-4 mt-4"},
                              "children": [
                                  {"type": "Button", "props": {"className": f"{btn_classes}"}, "content": cta or "Explore Spec Sheet"},
                                  {"type": "Button", "props": {"className": "px-8 py-3.5 rounded-full bg-white/10 text-white font-medium hover:bg-white/20 transition-colors border border-white/20"}, "content": "Watch Reel"}
                              ]}
                         ]}
                    ]
                }

            elif hero_style == "bento-hero":
                image_url = content.get("image_url", copy_obj.get("image_url", "https://images.unsplash.com/photo-1522071820081-009f0129c71c"))
                return {
                    "type": "Section",
                    "id": "hero-01",
                    "props": {"className": f"bg-[{bg_hex}] text-[{text_light_hex}] min-h-screen py-20 px-8 md:px-16 flex flex-col justify-center gap-8"},
                    "children": [
                        {"type": "Div", "props": {"className": "grid grid-cols-1 md:grid-cols-3 gap-6 items-stretch"},
                         "children": [
                             {"type": "Div", "props": {"className": f"md:col-span-2 bg-white rounded-[3rem] p-10 md:p-14 shadow-sm border border-[{accent_hex}]/10 flex flex-col justify-between min-h-[360px]"},
                              "children": [
                                  {"type": "Span", "props": {"className": f"px-4 py-1.5 rounded-full bg-[{accent_hex}]/10 text-[{accent_hex}] text-xs font-bold uppercase tracking-wider self-start"}, "content": "CO-WORKING & CREATIVE HUB"},
                                  {"type": "Div", "props": {"className": "mt-8"},
                                   "children": [
                                       {"type": "H1", "props": {"className": f"text-5xl md:text-7xl font-bold tracking-tight text-[{text_light_hex}] leading-tight"}, "content": heading or "Playful Pastel Co-Working"},
                                       {"type": "P", "props": {"className": f"text-lg text-[{text_light_hex}]/70 mt-4 max-w-xl font-sans"}, "content": subheading or "Discover our cozy space"}
                                   ]},
                                  {"type": "Div", "props": {"className": "mt-8 self-start"},
                                   "children": [
                                       {"type": "Button", "props": {"className": f"{btn_classes}"}, "content": cta or "Book Now"}
                                   ]}
                              ]},
                             {"type": "Div", "props": {"className": f"md:col-span-1 rounded-[3rem] overflow-hidden min-h-[360px] relative group border border-[{accent_hex}]/10 shadow-sm"},
                              "children": [
                                  {"type": "Img", "props": {"src": image_url, "alt": heading, "className": "w-full h-full object-cover group-hover:scale-105 transition-transform duration-500"}},
                                  {"type": "Div", "props": {"className": "absolute inset-0 bg-gradient-to-t from-black/60 to-transparent flex items-end p-8"},
                                   "children": [
                                       {"type": "Span", "props": {"className": "text-white font-medium text-sm"}, "content": "★ Creative Workspaces"}
                                   ]}
                              ]}
                         ]}
                    ]
                }

            elif hero_style == "cinematic-noir":
                image_url = content.get("image_url", copy_obj.get("image_url", "https://images.unsplash.com/photo-1511192336575-5a79af67a629"))
                return {
                    "type": "Section",
                    "id": "hero-01",
                    "props": {"className": "bg-black text-white min-h-screen relative overflow-hidden flex items-center justify-center px-8 md:px-16 py-24"},
                    "children": [
                        {"type": "Img", "props": {"src": image_url, "alt": heading, "className": "absolute inset-0 w-full h-full object-cover opacity-40 filter contrast-125 brightness-75"}},
                        {"type": "Div", "props": {"className": "absolute inset-0 bg-gradient-to-t from-black via-black/60 to-black/30"}, "children": []},
                        {"type": "Div", "props": {"className": f"absolute top-1/3 left-1/2 -translate-x-1/2 w-[600px] h-[600px] rounded-full bg-[{accent_hex}]/20 blur-[150px] pointer-events-none"}, "children": []},
                        {"type": "Div", "props": {"className": "relative z-10 max-w-4xl text-center flex flex-col items-center gap-8 border border-white/10 p-12 md:p-20 bg-black/40 backdrop-blur-md rounded-xl shadow-2xl"},
                         "children": [
                             {"type": "Span", "props": {"className": f"text-xs font-mono uppercase tracking-[0.4em] text-[{accent_hex}] border-b border-[{accent_hex}]/50 pb-1"}, "content": "UNDERGROUND JAZZ & SPEAKEASY"},
                             {"type": "H1", "props": {"className": "font-serif italic text-6xl md:text-8xl font-light text-white tracking-tight leading-none"}, "content": heading or "The Midnight Note"},
                             {"type": "P", "props": {"className": "text-lg text-white/70 max-w-lg font-serif font-light italic"}, "content": subheading or "Experience the art of live jazz in the shadows."},
                             {"type": "Button", "props": {"className": f"{btn_classes} mt-4"}, "content": cta or "Reserve a Table"}
                         ]}
                    ]
                }

            elif hero_style == "y3k-cyber":
                return {
                    "type": "Section",
                    "id": "hero-01",
                    "props": {"className": f"bg-[{dark_bg_hex}] text-cyan-400 min-h-screen py-24 px-8 md:px-16 flex flex-col justify-center relative overflow-hidden font-mono"},
                    "children": [
                        {"type": "Div", "props": {"className": "absolute inset-0 bg-[radial-gradient(#00f0ff_1px,transparent_1px)] [background-size:24px_24px] opacity-10 pointer-events-none"}, "children": []},
                        {"type": "Div", "props": {"className": f"max-w-5xl z-10 border-2 border-[{accent_hex}] p-8 md:p-14 bg-black/80 rounded-xl shadow-[0_0_30px_rgba(0,240,255,0.2)] flex flex-col gap-6"},
                         "children": [
                             {"type": "Div", "props": {"className": "flex items-center gap-3 border-b border-cyan-500/30 pb-4"},
                              "children": [
                                  {"type": "Div", "props": {"className": "w-3 h-3 rounded-full bg-red-500"}, "children": []},
                                  {"type": "Div", "props": {"className": "w-3 h-3 rounded-full bg-yellow-500"}, "children": []},
                                  {"type": "Div", "props": {"className": "w-3 h-3 rounded-full bg-green-500"}, "children": []},
                                  {"type": "Span", "props": {"className": "text-xs text-cyan-400/60 ml-2"}, "content": "> SYSTEM_Y3K // CYBERNETIC_INTERFACE"}
                              ]},
                             {"type": "H1", "props": {"className": f"text-5xl md:text-7xl font-black uppercase text-[{accent_hex}] tracking-widest leading-tight"}, "content": heading or "CYBERNETIC MATRIX"},
                             {"type": "P", "props": {"className": "text-base text-cyan-200/80 max-w-xl leading-relaxed"}, "content": subheading or "Next-generation neural audio headset & cyber gear."},
                             {"type": "Div", "props": {"className": "mt-4 flex gap-4"},
                              "children": [
                                  {"type": "Button", "props": {"className": f"{btn_classes}"}, "content": cta or "INITIALIZE NODE"}
                              ]}
                         ]}
                    ]
                }

            elif hero_style == "scrapbook":
                image_url = content.get("image_url", copy_obj.get("image_url", "https://images.unsplash.com/photo-1542291026-7eec264c27ff"))
                eyebrow = f"OFFICIAL // {brand.upper() if brand else 'COLLECTION'}"
                return {
                    "type": "Section",
                    "id": "hero-01",
                    "props": {"className": f"bg-[{bg_hex}] text-[{text_light_hex}] min-h-screen flex flex-col justify-center px-8 md:px-16 py-24 relative overflow-hidden"},
                    "children": [
                        {"type": "Div", "props": {"className": "max-w-7xl mx-auto w-full grid grid-cols-1 lg:grid-cols-12 gap-12 items-center relative z-10"},
                         "children": [
                             {"type": "Div", "props": {"className": "lg:col-span-7 flex flex-col gap-6"},
                              "children": [
                                  {"type": "Span", "props": {"className": f"px-4 py-1.5 rounded-full bg-[{accent_hex}]/10 text-[{accent_hex}] text-xs font-mono font-bold uppercase tracking-widest self-start border border-[{accent_hex}]/20"}, "content": eyebrow},
                                  {"type": "H1", "props": {"className": f"{heading_font_class} text-5xl md:text-7xl lg:text-8xl tracking-tight leading-[0.95] text-[{text_light_hex}]"}, "content": heading or "Elevate Every Step"},
                                  {"type": "P", "props": {"className": f"text-lg md:text-xl text-[{text_light_hex}]/70 max-w-xl leading-relaxed font-sans"}, "content": subheading or "Next-generation engineering for peak performance and all-day comfort."},
                                  {"type": "Div", "props": {"className": "flex flex-wrap items-center gap-4 mt-2"},
                                   "children": [
                                       {"type": "Button", "props": {"className": f"{btn_classes}"}, "content": cta or "Explore Now"},
                                       {"type": "Button", "props": {"className": f"px-7 py-3 rounded-full border-2 border-[{text_light_hex}]/20 hover:border-[{text_light_hex}] font-semibold text-[{text_light_hex}] transition-all"}, "content": "Learn More"}
                                   ]},
                                  {"type": "Div", "props": {"className": "flex items-center gap-6 mt-4 pt-6 border-t border-[{text_light_hex}]/10"},
                                   "children": [
                                       {"type": "Div", "props": {"className": "flex -space-x-2"},
                                        "children": [
                                            {"type": "Div", "props": {"className": f"w-8 h-8 rounded-full bg-[{accent_hex}] text-white text-[10px] font-bold flex items-center justify-center border-2 border-white"}, "content": "★"},
                                            {"type": "Div", "props": {"className": f"w-8 h-8 rounded-full bg-[#1E1E1E] text-white text-[10px] font-bold flex items-center justify-center border-2 border-white"}, "content": "✓"},
                                            {"type": "Div", "props": {"className": f"w-8 h-8 rounded-full bg-[{accent_hex}]/60 text-white text-[10px] font-bold flex items-center justify-center border-2 border-white"}, "content": "⚡"}
                                        ]},
                                       {"type": "Span", "props": {"className": f"text-xs font-semibold text-[{text_light_hex}]/60"}, "content": "Rated 4.9/5 by 50,000+ athletes & creators"}
                                   ]}
                              ]},
                             {"type": "Div", "props": {"className": "lg:col-span-5 relative"},
                              "children": [
                                  {"type": "Div", "props": {"className": f"bg-white rounded-[32px] p-6 shadow-2xl border border-[{accent_hex}]/15 relative overflow-hidden group hover:scale-[1.02] transition-all duration-300"},
                                   "children": [
                                       {"type": "Div", "props": {"className": "aspect-square rounded-[24px] overflow-hidden relative bg-gray-100 mb-6"},
                                        "children": [
                                            {"type": "Img", "props": {"src": image_url, "alt": heading or "Product", "className": "w-full h-full object-cover group-hover:scale-105 transition-transform duration-500"}},
                                            {"type": "Span", "props": {"className": f"absolute top-4 right-4 px-3 py-1 rounded-full bg-black/70 backdrop-blur-md text-white text-xs font-bold uppercase"}, "content": "NEW RELEASE"}
                                        ]},
                                       {"type": "Div", "props": {"className": "flex items-center justify-between"},
                                        "children": [
                                            {"type": "Div", "props": {"className": "flex flex-col"},
                                             "children": [
                                                 {"type": "Span", "props": {"className": f"text-xs font-mono uppercase tracking-wider text-[{accent_hex}] font-bold"}, "content": "PREMIUM EDITION"},
                                                 {"type": "H3", "props": {"className": f"text-xl font-bold text-[{text_light_hex}] mt-0.5"}, "content": brand or "Signature Series"}
                                             ]},
                                            {"type": "Div", "props": {"className": f"w-10 h-10 rounded-full bg-[{accent_hex}] text-white flex items-center justify-center font-bold text-lg"}, "content": "→"}
                                        ]}
                                   ]}
                              ]}
                         ]}
                    ]
                }

            elif hero_style == "wabi-sabi-minimal":
                image_url = content.get("image_url", copy_obj.get("image_url", "https://images.unsplash.com/photo-1513519245088-0e12902e5a38"))
                return {
                    "type": "Section",
                    "id": "hero-01",
                    "props": {"className": f"bg-[{bg_hex}] text-[{text_light_hex}] min-h-screen flex flex-col justify-center px-8 md:px-20 py-24 relative"},
                    "children": [
                        {"type": "Div", "props": {"className": "max-w-4xl mx-auto flex flex-col gap-8"},
                         "children": [
                             {"type": "Span", "props": {"className": f"font-serif text-sm italic tracking-widest text-[{text_light_hex}]/60"}, "content": f"01 / {brand or 'Philosophy'}"},
                             {"type": "H1", "props": {"className": f"font-serif text-6xl md:text-8xl lg:text-9xl font-light text-[{text_light_hex}] tracking-tight leading-[0.9]"}, "content": heading or "Pure Craft"},
                             {"type": "P", "props": {"className": f"text-xl text-[{text_light_hex}]/70 font-serif font-light italic max-w-xl leading-relaxed mt-4"}, "content": subheading or "Handcrafted materials, natural form, and deliberate restraint."},
                             {"type": "Div", "props": {"className": "flex items-center gap-6 mt-6"},
                              "children": [
                                  {"type": "Button", "props": {"className": f"{btn_classes}"}, "content": cta or "Explore Works"},
                                  {"type": "A", "props": {"href": "#story", "className": f"font-serif text-sm italic text-[{text_light_hex}]/70 underline underline-offset-8 hover:text-[{text_light_hex}]"}, "content": "Read the Story"}
                              ]}
                         ]}
                    ]
                }

            # ── LINEN (default): typography-first ──
            else:
                image_url = content.get("image_url", copy_obj.get("image_url", "https://images.unsplash.com/photo-1542291026-7eec264c27ff"))
                return {
                    "type": "Section",
                    "id": "hero-01",
                    "props": {"className": f"bg-[{bg_hex}] text-[{text_light_hex}] min-h-screen flex flex-col justify-center px-8 md:px-16 py-24 relative overflow-hidden"},
                    "children": [
                        {"type": "Div", "props": {"className": "max-w-6xl mx-auto w-full flex flex-col gap-8 relative z-10"},
                         "children": [
                             {"type": "Span", "props": {"className": f"px-4 py-1.5 rounded-full bg-[{accent_hex}]/10 text-[{accent_hex}] text-xs font-semibold uppercase tracking-widest self-start"}, "content": f"01 — {brand.upper() if brand else 'INTRODUCTION'}"},
                             {"type": "H1", "props": {"className": f"{heading_font_class} text-6xl md:text-8xl lg:text-9xl tracking-tight leading-[0.9] text-[{text_light_hex}]"}, "content": heading or "Bold Headline Here"},
                             {"type": "Div", "props": {"className": "flex flex-col md:flex-row justify-between items-start md:items-end mt-4 gap-8"},
                              "children": [
                                  {"type": "P", "props": {"className": f"text-xl max-w-xl text-[{text_light_hex}]/70 font-sans leading-relaxed"}, "content": subheading or "Elevating the digital standard with precision craftsmanship and thoughtful interactions."},
                                  {"type": "Div", "props": {"className": "flex items-center gap-3 shrink-0"},
                                   "children": [
                                       {"type": "Button", "props": {"className": f"{btn_classes}"}, "content": cta or "Get Started"},
                                       {"type": "Div", "props": {"className": f"w-12 h-12 rounded-full bg-[{accent_hex}] text-white flex items-center justify-center font-bold text-lg"}, "content": "→"}
                                   ]}
                              ]}
                         ]}
                    ]
                }

        elif layout_type == "split-editorial":
            image_url = content.get("image_url", section.get("copy", {}).get("image_url", "https://images.unsplash.com/photo-1497935586351-b67a49e012bf"))

            # Style-specific heading, body, CTA, and image treatments
            if slug == "forge":
                h_class = "font-serif text-4xl md:text-6xl font-black uppercase"
                p_class = "font-mono text-sm opacity-60 leading-relaxed max-w-xl"
                cta_node = {"type": "A", "props": {"href": "#", "className": f"font-mono text-sm uppercase tracking-wider underline underline-offset-4 decoration-[{accent_hex}] text-[{text_light_hex}] hover:text-[{accent_hex}] transition-colors mt-8 inline-block"}, "content": cta or "Learn More →"} if cta else None
                img_radius = "rounded-none"
                img_extra = " grayscale contrast-125 mix-blend-multiply"
            elif slug == "bloom":
                h_class = f"font-serif text-4xl md:text-6xl font-light italic text-[{text_light_hex}]"
                p_class = f"text-base text-[{text_light_hex}]/70 leading-relaxed max-w-xl font-sans font-light"
                cta_node = {"type": "Button", "props": {"className": f"{btn_classes} mt-8"}, "content": cta or "Discover"} if cta else None
                img_radius = "rounded-xl"
                img_extra = ""
            elif slug == "vertex":
                h_class = f"text-4xl md:text-6xl font-extrabold tracking-tight {text_color}"
                p_class = f"text-lg {text_color} opacity-60 leading-relaxed max-w-xl"
                cta_node = {"type": "Button", "props": {"className": f"{btn_classes} mt-8"}, "content": cta or "Get Started"} if cta else None
                img_radius = "rounded-xl"
                img_extra = ""
            elif slug == "carnival":
                h_class = "font-sans text-4xl md:text-6xl font-black uppercase"
                p_class = "text-lg opacity-70 leading-relaxed max-w-xl font-serif italic"
                cta_node = {"type": "Button", "props": {"className": f"{btn_classes} mt-8"}, "content": cta or "Explore"} if cta else None
                img_radius = "rounded-lg"
                img_extra = ""
            else:
                h_class = f"{heading_font_class} text-4xl md:text-6xl {text_color}"
                p_class = f"text-lg {text_color} opacity-75 leading-relaxed max-w-xl"
                split_cta_children = [{"type": "Button", "props": {"className": f"{btn_classes}"}, "content": cta or "Learn More"}]
                if slug == "linen":
                    split_cta_children.append({"type": "Div", "props": {"className": f"w-10 h-10 rounded-full bg-[{text_light_hex}] text-white flex items-center justify-center font-bold"}, "content": "→"})
                cta_node = {"type": "Div", "props": {"className": "flex items-center gap-2 mt-8"}, "children": split_cta_children} if cta else None
                img_radius = card_radius
                img_extra = ""

            # Numbered eyebrow for Vertex
            eyebrow = []
            if slug == "vertex":
                eyebrow = [{"type": "Span", "props": {"className": f"text-xs font-semibold tracking-widest uppercase text-[{accent_hex}] mb-4 block"}, "content": "02 — About"}]

            return {
                "type": "Section",
                "id": section_id,
                "props": {"className": f"{bg} {text_color} min-h-[70vh] flex flex-col md:flex-row"},
                "children": [
                    {"type": "Div", "props": {"className": "flex-1 flex flex-col justify-center p-8 md:p-16"},
                     "children": [
                         *eyebrow,
                         {"type": "H2", "props": {"className": f"{h_class} mb-6"}, "content": heading or "A Bold Statement"},
                         {"type": "P", "props": {"className": p_class}, "content": body},
                         *([] if not cta_node else [cta_node])
                     ]},
                    {"type": "Div", "props": {"className": f"flex-1 min-h-[400px] md:min-h-full overflow-hidden {img_radius}"},
                     "children": [
                         {"type": "Img", "props": {"src": image_url, "alt": heading, "className": f"w-full h-full object-cover{img_extra}"}}
                     ]}
                ]
            }

        elif layout_type == "bento-mosaic":
            card_style_token = theme_pack.card_style if theme_pack else "flat-fill"

            # ── FORGE: hairline-rule (no cards — items separated by accent hairline rules) ──
            if card_style_token == "hairline-rule":
                rule_nodes = []
                for i, item in enumerate(items):
                    copy = item.get("copy", {})
                    rule_nodes.append({
                        "type": "Div",
                        "props": {"className": f"border-t border-[{accent_hex}] py-8 flex flex-col md:flex-row justify-between items-start md:items-center gap-4"},
                        "children": [
                            {"type": "Span", "props": {"className": f"font-mono text-xs uppercase tracking-widest text-[{accent_hex}] opacity-60"}, "content": f"{i+1:02d}"},
                            {"type": "H3", "props": {"className": f"font-serif text-2xl md:text-3xl font-bold text-[{text_light_hex}] flex-1"}, "content": copy.get("title", "")},
                            {"type": "P", "props": {"className": f"font-mono text-xs text-[{text_light_hex}] opacity-60 max-w-xs"}, "content": copy.get("desc", "")}
                        ]
                    })
                # Close the list with a final rule
                rule_nodes.append({"type": "Div", "props": {"className": f"border-t border-[{accent_hex}]"}, "children": []})
                return {
                    "type": "Section",
                    "id": section_id,
                    "props": {"className": f"{bg} {text_color} py-16 px-8 md:px-16"},
                    "children": [
                        {"type": "H2", "props": {"className": f"font-serif text-4xl md:text-5xl font-black text-[{text_light_hex}] uppercase mb-12"}, "content": heading or "Services"},
                        {"type": "Div", "props": {"className": "flex flex-col"}, "children": rule_nodes}
                    ]
                }

            # ── BLOOM: soft-shadow (clean grid with soft dropshadow) ──
            elif card_style_token == "soft-shadow":
                card_nodes = []
                for i, item in enumerate(items):
                    size = item.get("size", "small")
                    copy = item.get("copy", {})
                    span_class = "col-span-2 row-span-2" if size == "tall" else ("col-span-2" if size == "wide" else "col-span-1")
                    has_img = bool(copy.get("image_url"))
                    card_nodes.append({
                        "type": "Div",
                        "props": {"className": f"bg-white {span_class} rounded-xl shadow-md p-7 flex flex-col justify-between min-h-[180px] relative overflow-hidden group hover:-translate-y-1 hover:shadow-xl transition-all duration-300"},
                        "children": [
                            *([] if not has_img else [
                                {"type": "Img", "props": {"src": copy.get("image_url"), "className": "absolute inset-0 w-full h-full object-cover rounded-xl group-hover:scale-105 transition-transform duration-500"}},
                                {"type": "Div", "props": {"className": f"absolute inset-0 bg-[{bg_hex}]/60 rounded-xl"}, "children": []}
                            ]),
                            {"type": "Div", "props": {"className": "relative z-10 flex flex-col justify-between h-full min-h-[140px]"}, "children": [
                                {"type": "Span", "props": {"className": "text-2xl text-[#7C8B6F]"}, "content": self._resolve_icon(copy.get("icon", "star"))},
                                {"type": "Div", "props": {"className": ""},
                                 "children": [
                                     {"type": "H3", "props": {"className": f"font-serif text-xl font-semibold text-[{text_light_hex}]"}, "content": copy.get("title", "")},
                                     {"type": "P", "props": {"className": f"text-sm text-[{text_light_hex}]/70 mt-1 font-sans"}, "content": copy.get("desc", "")}
                                 ]}
                            ]}
                        ]
                    })
                return {
                    "type": "Section",
                    "id": section_id,
                    "props": {"className": f"{bg} {text_color} py-16 px-4 md:px-8"},
                    "children": [
                        {"type": "Div", "props": {"className": "grid grid-cols-2 md:grid-cols-4 gap-5"},
                         "children": card_nodes}
                    ]
                }

            # ── VERTEX: bordered (1px border on light, solid dark cards on dark, numbered eyebrow) ──
            elif card_style_token == "bordered":
                is_dark = "#0B1220" in bg or "0B1220" in bg
                card_nodes = []
                for i, item in enumerate(items):
                    size = item.get("size", "small")
                    copy = item.get("copy", {})
                    span_class = "col-span-2 row-span-2" if size == "tall" else ("col-span-2" if size == "wide" else "col-span-1")
                    c_bg = "bg-[#0F1729]" if is_dark else "bg-white"
                    c_border = "border-gray-800" if is_dark else "border-gray-200"
                    c_text = "text-[#F5F6FA]" if is_dark else f"text-[{text_light_hex}]"
                    card_nodes.append({
                        "type": "Div",
                        "props": {"className": f"{c_bg} {span_class} rounded-xl border {c_border} p-7 flex flex-col justify-between min-h-[180px] group hover:border-[{accent_hex}]/50 hover:shadow-lg hover:shadow-[{accent_hex}]/5 transition-all duration-300"},
                        "children": [
                            {"type": "Div", "props": {"className": "flex flex-col justify-between h-full"}, "children": [
                                {"type": "Div", "props": {"className": "flex items-center justify-between"},
                                 "children": [
                                     {"type": "Span", "props": {"className": f"text-xs font-semibold tracking-widest uppercase text-[{accent_hex}]"}, "content": f"{i+1:02d}"},
                                     {"type": "Span", "props": {"className": "text-2xl"}, "content": self._resolve_icon(copy.get("icon", "star"))}
                                 ]},
                                {"type": "Div", "props": {"className": "mt-4"},
                                 "children": [
                                     {"type": "H3", "props": {"className": f"text-lg font-bold {c_text}"}, "content": copy.get("title", "")},
                                     {"type": "P", "props": {"className": f"text-sm {c_text} opacity-60 mt-1"}, "content": copy.get("desc", "")}
                                 ]}
                            ]}
                        ]
                    })
                return {
                    "type": "Section",
                    "id": section_id,
                    "props": {"className": f"{bg} {text_color} py-12 px-4 md:px-8"},
                    "children": [
                        {"type": "Div", "props": {"className": "grid grid-cols-2 md:grid-cols-4 gap-4"},
                         "children": card_nodes}
                    ]
                }

            # ── CARNIVAL: deep-shadow-overlap (tilted stickers, deep shadows, overlapping) ──
            elif card_style_token == "deep-shadow-overlap":
                colors = [f"bg-[{accent_hex}]", "bg-[#C0392B]", "bg-[#2F5233]", "bg-[#E3B23C]", "bg-[#F8F1E1]", f"bg-[{text_light_hex}]"]
                rotations = ["rotate-[-2deg]", "rotate-[1deg]", "rotate-[-1deg]", "rotate-[2deg]", "rotate-[-3deg]", "rotate-[1deg]"]
                card_nodes = []
                for i, item in enumerate(items):
                    size = item.get("size", "small")
                    copy = item.get("copy", {})
                    span_class = "col-span-2 row-span-2" if size == "tall" else ("col-span-2" if size == "wide" else "col-span-1")
                    c_bg = colors[i % len(colors)]
                    c_rot = rotations[i % len(rotations)]
                    c_text = "text-white" if i < 4 else (f"text-[{text_light_hex}]" if i == 4 else f"text-[{bg_hex}]")
                    card_nodes.append({
                        "type": "Div",
                        "props": {"className": f"{c_bg} {span_class} rounded-lg shadow-2xl p-6 flex flex-col justify-between min-h-[180px] relative overflow-hidden group {c_rot} hover:rotate-0 hover:scale-105 hover:z-20 transition-all duration-300 z-10"},
                        "children": [
                            {"type": "Div", "props": {"className": "flex flex-col justify-between h-full min-h-[140px]"}, "children": [
                                {"type": "Span", "props": {"className": f"text-3xl {c_text}"}, "content": self._resolve_icon(copy.get("icon", "star"))},
                                {"type": "Div", "props": {"className": ""},
                                 "children": [
                                     {"type": "H3", "props": {"className": f"text-xl font-black {c_text} uppercase"}, "content": copy.get("title", "")},
                                     {"type": "P", "props": {"className": f"text-sm {c_text} opacity-80 mt-1"}, "content": copy.get("desc", "")}
                                 ]}
                            ]}
                        ]
                    })
                return {
                    "type": "Section",
                    "id": section_id,
                    "props": {"className": f"{bg} {text_color} py-16 px-4 md:px-8 overflow-hidden"},
                    "children": [
                        {"type": "Div", "props": {"className": "grid grid-cols-2 md:grid-cols-4 gap-5 md:-mx-4"},
                         "children": card_nodes}
                    ]
                }

            else:
                card_nodes = []
                c_style_cls = theme_pack.card_classes if theme_pack and theme_pack.card_classes else f"bg-[#F1F2F4] {card_radius} p-7"
                for i, item in enumerate(items):
                    size = item.get("size", "small")
                    copy = item.get("copy", {})
                    span_class = "col-span-2 row-span-2" if size == "tall" else ("col-span-2" if size == "wide" else "col-span-1")
                    has_img = bool(copy.get("image_url"))
                    card_nodes.append({
                        "type": "Div",
                        "props": {"className": f"{c_style_cls} {span_class} flex flex-col justify-between min-h-[180px] relative overflow-hidden group hover:scale-[1.01] transition-all duration-300"},
                        "children": [
                            *([] if not has_img else [
                                {"type": "Img", "props": {"src": copy.get("image_url"), "className": f"absolute inset-0 w-full h-full object-cover {card_radius} group-hover:scale-105 transition-transform duration-500"}},
                                {"type": "Div", "props": {"className": f"absolute inset-0 bg-black/40 {card_radius} group-hover:bg-black/50 transition-colors duration-300"}, "children": []}
                            ]),
                            {"type": "Div", "props": {"className": "relative z-10 flex flex-col justify-between h-full min-h-[140px]"}, "children": [
                                {"type": "Span", "props": {"className": f"text-3xl text-[{accent_hex}]"}, "content": self._resolve_icon(copy.get("icon", "star"))},
                                {"type": "Div", "props": {"className": ""},
                                 "children": [
                                     {"type": "H3", "props": {"className": f"text-xl font-bold tracking-tight text-[{text_light_hex}]"}, "content": copy.get("title", "")},
                                     {"type": "P", "props": {"className": f"text-sm text-[{text_light_hex}] opacity-70 mt-1"}, "content": copy.get("desc", "")}
                                 ]}
                            ]}
                        ]
                    })
                return {
                    "type": "Section",
                    "id": section_id,
                    "props": {"className": f"{bg} {text_color} py-16 px-4 md:px-8"},
                    "children": [
                        {"type": "Div", "props": {"className": "grid grid-cols-2 md:grid-cols-4 gap-4"},
                         "children": card_nodes}
                    ]
                }

        elif layout_type == "three-col-feature":
            card_style_token = theme_pack.card_style if theme_pack else "flat-fill"

            # ── FORGE: hairline-rule (horizontal ruled list, no cards) ──
            if card_style_token == "hairline-rule":
                rule_nodes = []
                for i, item in enumerate(items[:3]):
                    copy = item.get("copy", {})
                    rule_nodes.append({
                        "type": "Div",
                        "props": {"className": f"border-t border-[{accent_hex}] py-8 flex flex-col md:flex-row gap-6"},
                        "children": [
                            {"type": "Span", "props": {"className": f"font-mono text-xs uppercase tracking-widest text-[{accent_hex}] md:w-16 shrink-0"}, "content": f"{i+1:02d}"},
                            {"type": "Div", "props": {"className": "flex-1"},
                             "children": [
                                 {"type": "H3", "props": {"className": f"font-serif text-2xl font-bold text-[{text_light_hex}]"}, "content": copy.get("title", "")},
                                 {"type": "P", "props": {"className": f"font-mono text-xs text-[{text_light_hex}] opacity-60 mt-2 max-w-md"}, "content": copy.get("desc", "")}
                             ]}
                        ]
                    })
                rule_nodes.append({"type": "Div", "props": {"className": f"border-t border-[{accent_hex}]"}, "children": []})
                return {
                    "type": "Section",
                    "id": section_id,
                    "props": {"className": f"{bg} {text_color} py-24 px-8 md:px-16"},
                    "children": [
                        {"type": "H2", "props": {"className": "font-serif text-4xl md:text-5xl font-black uppercase mb-12"}, "content": heading or "Capabilities"},
                        {"type": "Div", "props": {"className": "flex flex-col"}, "children": rule_nodes}
                    ]
                }

            # ── VERTEX: bordered + numbered eyebrow (3-col grid, accent numbered) ──
            elif card_style_token == "bordered":
                is_dark = "#0B1220" in bg or "0B1220" in bg
                card_nodes = []
                for i, item in enumerate(items[:3]):
                    copy = item.get("copy", {})
                    c_bg = "bg-[#0F1729]" if is_dark else "bg-white"
                    c_border = "border-gray-800" if is_dark else "border-gray-200"
                    c_text = "text-[#F5F6FA]" if is_dark else f"text-[{text_light_hex}]"
                    card_nodes.append({
                        "type": "Div",
                        "props": {"className": f"{c_bg} rounded-xl border {c_border} p-8 flex flex-col gap-4 group hover:border-[{accent_hex}]/50 transition-colors"},
                        "children": [
                            {"type": "Span", "props": {"className": f"text-xs font-semibold tracking-widest uppercase text-[{accent_hex}]"}, "content": f"{i+1:02d}"},
                            {"type": "Span", "props": {"className": "text-3xl"}, "content": self._resolve_icon(copy.get("icon", "star"))},
                            {"type": "H3", "props": {"className": f"text-xl font-bold {c_text}"}, "content": copy.get("title", "")},
                            {"type": "P", "props": {"className": f"text-sm {c_text} opacity-60 leading-relaxed"}, "content": copy.get("desc", "")}
                        ]
                    })
                return {
                    "type": "Section",
                    "id": section_id,
                    "props": {"className": f"{bg} {text_color} py-24 px-8 md:px-16"},
                    "children": [
                        {"type": "H2", "props": {"className": f"text-4xl md:text-5xl font-extrabold mb-12 {text_color}"}, "content": heading or "Features"},
                        {"type": "Div", "props": {"className": "grid grid-cols-1 md:grid-cols-3 gap-6"}, "children": card_nodes}
                    ]
                }

            # ── BLOOM: soft serif cards ──
            elif card_style_token == "soft-shadow":
                card_nodes = []
                for item in items[:3]:
                    copy = item.get("copy", {})
                    card_nodes.append({
                        "type": "Div",
                        "props": {"className": "bg-white rounded-xl shadow-md p-8 flex flex-col gap-4 group hover:shadow-lg transition-shadow"},
                        "children": [
                            {"type": "Span", "props": {"className": "text-3xl text-[#7C8B6F]"}, "content": self._resolve_icon(copy.get("icon", "star"))},
                            {"type": "H3", "props": {"className": f"font-serif text-xl font-semibold text-[{text_light_hex}]"}, "content": copy.get("title", "")},
                            {"type": "P", "props": {"className": f"text-sm text-[{text_light_hex}]/70 leading-relaxed font-sans"}, "content": copy.get("desc", "")}
                        ]
                    })
                return {
                    "type": "Section",
                    "id": section_id,
                    "props": {"className": f"{bg} {text_color} py-24 px-8 md:px-16"},
                    "children": [
                        {"type": "H2", "props": {"className": f"font-serif text-4xl md:text-5xl font-light italic mb-12 text-[{text_light_hex}]"}, "content": heading or "What We Offer"},
                        {"type": "Div", "props": {"className": "grid grid-cols-1 md:grid-cols-3 gap-8"}, "children": card_nodes}
                    ]
                }

            # ── CARNIVAL: deep shadow, tilted ──
            elif card_style_token == "deep-shadow-overlap":
                colors = [f"bg-[{accent_hex}]", "bg-[#2F5233]", "bg-[#C0392B]"]
                rots = ["rotate-[-1deg]", "rotate-[2deg]", "rotate-[-2deg]"]
                card_nodes = []
                for i, item in enumerate(items[:3]):
                    copy = item.get("copy", {})
                    card_nodes.append({
                        "type": "Div",
                        "props": {"className": f"{colors[i % 3]} rounded-lg shadow-2xl p-8 flex flex-col gap-4 {rots[i % 3]} hover:rotate-0 transition-transform"},
                        "children": [
                            {"type": "Span", "props": {"className": "text-3xl text-white"}, "content": self._resolve_icon(copy.get("icon", "star"))},
                            {"type": "H3", "props": {"className": "text-xl font-black text-white uppercase"}, "content": copy.get("title", "")},
                            {"type": "P", "props": {"className": "text-sm text-white/80 leading-relaxed"}, "content": copy.get("desc", "")}
                        ]
                    })
                return {
                    "type": "Section",
                    "id": section_id,
                    "props": {"className": f"{bg} {text_color} py-24 px-8 md:px-16"},
                    "children": [
                        {"type": "H2", "props": {"className": "font-sans text-4xl md:text-5xl font-black uppercase mb-12"}, "content": heading or "The Highlights"},
                        {"type": "Div", "props": {"className": "grid grid-cols-1 md:grid-cols-3 gap-8"}, "children": card_nodes}
                    ]
                }

            else:
                card_nodes = []
                c_style_cls = theme_pack.card_classes if theme_pack and theme_pack.card_classes else f"bg-[#F1F2F4] {card_radius} p-8"
                for item in items[:3]:
                    copy = item.get("copy", {})
                    has_img = bool(copy.get("image_url"))
                    card_nodes.append({
                        "type": "Div",
                        "props": {"className": f"{c_style_cls} flex flex-col gap-4 group"},
                        "children": [
                            *([] if not has_img else [
                                {"type": "Div", "props": {"className": f"aspect-video overflow-hidden {card_radius} mb-4"}, "children": [
                                    {"type": "Img", "props": {"src": copy.get("image_url"), "className": "w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"}}
                                ]}
                            ]),
                            {"type": "Span", "props": {"className": f"text-4xl text-[{accent_hex}]"}, "content": self._resolve_icon(copy.get("icon", "star"))},
                            {"type": "H3", "props": {"className": f"text-xl font-bold text-[{text_light_hex}]"}, "content": copy.get("title", "")},
                            {"type": "P", "props": {"className": f"text-sm text-[{text_light_hex}] opacity-70 leading-relaxed"}, "content": copy.get("desc", "")}
                        ]
                    })
                return {
                    "type": "Section",
                    "id": section_id,
                    "props": {"className": f"{bg} {text_color} py-24 px-8 md:px-16"},
                    "children": [
                        {"type": "H2", "props": {"className": f"text-4xl md:text-5xl font-bold mb-12 {text_color}"}, "content": heading or "Features"},
                        {"type": "Div", "props": {"className": "grid grid-cols-1 md:grid-cols-3 gap-8"}, "children": card_nodes}
                    ]
                }

        elif layout_type == "full-bleed-image-text":
            image_url = content.get("image_url", section.get("copy", {}).get("image_url", "https://images.unsplash.com/photo-1497935586351-b67a49e012bf"))
            return {
                "type": "Section",
                "id": section_id,
                "props": {"className": "relative min-h-[80vh] overflow-hidden"},
                "children": [
                    {"type": "Img", "props": {"src": image_url, "alt": heading, "className": "absolute inset-0 w-full h-full object-cover"}},
                    {"type": "Div", "props": {"className": "absolute inset-0 bg-gradient-to-t from-black via-black/30 to-transparent"}, "children": []},
                    {"type": "Div", "props": {"className": "absolute bottom-0 left-0 right-0 p-8 md:p-16 z-10"},
                     "children": [
                          {"type": "H2", "props": {"className": f"text-6xl md:text-8xl font-black leading-none text-white"}, "content": heading or "Full Bleed Impact"},
                          {"type": "P", "props": {"className": "text-lg text-white opacity-80 mt-4 max-w-xl"}, "content": subheading or ""},
                     ]}
                ]
            }

        elif layout_type == "stats-ticker":
            stat_nodes = []

            # ── FORGE: accent-colored numbers, monospace labels, hairline separators ──
            if slug == "forge":
                for item in items:
                    stat_nodes.append({
                        "type": "Div",
                        "props": {"className": f"flex flex-col items-center px-8 border-r border-[{accent_hex}]/40 last:border-r-0"},
                        "children": [
                            {"type": "Span", "props": {"className": f"font-serif text-5xl md:text-7xl font-black text-[{accent_hex}]"}, "content": item.get("number", "0")},
                            {"type": "Span", "props": {"className": f"font-mono text-[10px] uppercase tracking-[0.2em] mt-3 text-[{text_light_hex}] opacity-50"}, "content": item.get("label", "")}
                        ]
                    })
            # ── VERTEX: accent number, uppercase label, thin separator ──
            elif slug == "vertex":
                for item in items:
                    stat_nodes.append({
                        "type": "Div",
                        "props": {"className": f"flex flex-col items-center px-8 border-r border-gray-300/30 last:border-r-0"},
                        "children": [
                            {"type": "Span", "props": {"className": f"text-5xl md:text-7xl font-extrabold text-[{accent_hex}]"}, "content": item.get("number", "0")},
                            {"type": "Span", "props": {"className": f"text-xs uppercase tracking-widest mt-2 {text_color} opacity-50 font-medium"}, "content": item.get("label", "")}
                        ]
                    })
            # ── BLOOM: serif numbers, understated labels ──
            elif slug == "bloom":
                for item in items:
                    stat_nodes.append({
                        "type": "Div",
                        "props": {"className": "flex flex-col items-center px-8"},
                        "children": [
                            {"type": "Span", "props": {"className": f"font-serif text-5xl md:text-7xl font-light italic text-[{text_light_hex}]"}, "content": item.get("number", "0")},
                            {"type": "Span", "props": {"className": f"text-xs uppercase tracking-widest mt-2 text-[{text_light_hex}] opacity-40 font-sans"}, "content": item.get("label", "")}
                        ]
                    })
            # ── CARNIVAL: each stat in a tilted card with deep shadow ──
            elif slug == "carnival":
                colors = [f"bg-[{accent_hex}]", "bg-[#C0392B]", "bg-[#2F5233]", "bg-[#E3B23C]"]
                rots = ["rotate-[-2deg]", "rotate-[1deg]", "rotate-[-1deg]", "rotate-[2deg]"]
                for i, item in enumerate(items):
                    stat_nodes.append({
                        "type": "Div",
                        "props": {"className": f"{colors[i % len(colors)]} rounded-lg shadow-2xl px-8 py-6 flex flex-col items-center {rots[i % len(rots)]} hover:rotate-0 transition-transform"},
                        "children": [
                            {"type": "Span", "props": {"className": "text-4xl md:text-6xl font-black text-white"}, "content": item.get("number", "0")},
                            {"type": "Span", "props": {"className": "text-xs uppercase tracking-widest mt-2 text-white/80"}, "content": item.get("label", "")}
                        ]
                    })
            else:
                num_font = "font-serif font-light italic" if (font_display and any(k in font_display.lower() for k in ["serif", "playfair", "bodoni", "lora", "fraunces", "comfortaa"])) else "font-sans font-bold"
                for item in items:
                    stat_nodes.append({
                        "type": "Div",
                        "props": {"className": f"flex flex-col items-center px-8 border-r border-[{accent_hex}]/20 last:border-r-0"},
                        "children": [
                            {"type": "Span", "props": {"className": f"{num_font} text-5xl md:text-7xl text-[{accent_hex}]"}, "content": item.get("number", "0")},
                            {"type": "Span", "props": {"className": f"text-xs uppercase tracking-widest mt-2 text-[{text_light_hex}] opacity-60"}, "content": item.get("label", "")}
                        ]
                    })
            return {
                "type": "Section",
                "id": section_id,
                "props": {"className": f"{bg} {text_color} py-16 px-8 md:px-16"},
                "children": [
                    {"type": "Div", "props": {"className": "flex flex-wrap justify-center md:justify-between items-center gap-8"},
                     "children": stat_nodes}
                ]
            }

        elif layout_type == "gallery-grid":
            tile_nodes = []
            for item in items:
                # Support both {copy: {title}} and flat {title} formats
                copy = item.get("copy", item)
                title = copy.get("title", copy.get("name", ""))
                tile_nodes.append({
                    "type": "Div",
                    "props": {"className": "relative aspect-[3/4] overflow-hidden group"},
                    "children": [
                        {"type": "Img", "props": {"src": copy.get("image_url", "https://images.unsplash.com/photo-1497935586351-b67a49e012bf"), "alt": title, "className": "absolute inset-0 w-full h-full object-cover group-hover:scale-105 transition-transform duration-500"}},
                        {"type": "Div", "props": {"className": "absolute bottom-0 left-0 right-0 p-4 bg-gradient-to-t from-black/70"},
                         "children": [
                             {"type": "P", "props": {"className": "text-white text-sm font-semibold"}, "content": title}
                         ]}
                    ]
                })
            return {
                "type": "Section",
                "id": section_id,
                "props": {"className": f"{bg} {text_color} py-4 px-4 md:px-8"},
                "children": [
                    {"type": "H2", "props": {"className": f"text-4xl font-bold mb-8 {text_color}"}, "content": heading or "Gallery"},
                    {"type": "Div", "props": {"className": "grid grid-cols-2 md:grid-cols-4 gap-2"}, "children": tile_nodes}
                ]
            }

        elif layout_type == "marquee-statement":
            return {
                "type": "Section",
                "id": section_id,
                "props": {"className": f"{bg} {text_color} py-24 px-8 md:px-16"},
                "children": [
                    {"type": "H2", "props": {"className": f"text-5xl md:text-7xl lg:text-8xl font-bold leading-tight max-w-6xl {text_color}"}, "content": heading or subheading or "A bold statement that defines everything."}
                ]
            }

        elif layout_type == "cta-band":
            # ── FORGE: hairline rules, monospace CTA link ──
            if slug == "forge":
                return {
                    "type": "Section",
                    "id": section_id,
                    "props": {"className": f"{bg} {text_color} py-20 px-8 md:px-16 border-t border-b border-[{accent_hex}]"},
                    "children": [
                        {"type": "Div", "props": {"className": "flex flex-col md:flex-row items-start md:items-end justify-between gap-8"},
                         "children": [
                             {"type": "H2", "props": {"className": f"font-serif text-4xl md:text-6xl font-black text-[{text_light_hex}] uppercase"}, "content": heading or "Let's Work"},
                             {"type": "A", "props": {"href": "#contact", "className": f"font-mono text-sm uppercase tracking-wider underline underline-offset-4 decoration-[{accent_hex}] text-[{text_light_hex}] hover:text-[{accent_hex}] transition-colors"}, "content": cta or "Start a Project →"}
                         ]}
                    ]
                }
            # ── BLOOM: understated serif CTA ──
            elif slug == "bloom":
                return {
                    "type": "Section",
                    "id": section_id,
                    "props": {"className": f"{bg} {text_color} py-24 px-8 md:px-16 text-center"},
                    "children": [
                        {"type": "H2", "props": {"className": f"font-serif text-4xl md:text-6xl font-light italic text-[{text_light_hex}] mx-auto max-w-3xl"}, "content": heading or "Begin Your Journey"},
                        *([] if not body else [{"type": "P", "props": {"className": f"text-base text-[{text_light_hex}]/60 mt-4 max-w-lg mx-auto font-sans"}, "content": body}]),
                        {"type": "Button", "props": {"className": f"{btn_classes} mt-8 mx-auto block"}, "content": cta or "Discover"}
                    ]
                }
            # ── CARNIVAL: deep shadow sticker decoration ──
            elif slug == "carnival":
                return {
                    "type": "Section",
                    "id": section_id,
                    "props": {"className": f"{bg} {text_color} py-24 px-8 md:px-16 relative overflow-hidden"},
                    "children": [
                        # Tilted sticker decoration
                        {"type": "Div", "props": {"className": "absolute top-4 right-8 w-20 h-20 rounded-full bg-[#C0392B] shadow-xl flex items-center justify-center rotate-[15deg] z-10"},
                         "children": [{"type": "Span", "props": {"className": "text-white text-[8px] font-black uppercase tracking-wider text-center"}, "content": "DON'T\nMISS"}]},
                        {"type": "H2", "props": {"className": f"font-sans text-4xl md:text-6xl font-black text-[{text_light_hex}] uppercase max-w-3xl"}, "content": heading or "Join the Party"},
                        *([] if not body else [{"type": "P", "props": {"className": f"text-lg text-[{text_light_hex}]/70 mt-4 font-serif italic"}, "content": body}]),
                        {"type": "Button", "props": {"className": f"{btn_classes} mt-8"}, "content": cta or "Get Tickets"}
                    ]
                }
            # ── VERTEX: accent CTA ──
            elif slug == "vertex":
                return {
                    "type": "Section",
                    "id": section_id,
                    "props": {"className": f"{bg} {text_color} py-24 px-8 md:px-16 flex flex-col md:flex-row items-center justify-between gap-8"},
                    "children": [
                        {"type": "Div", "props": {"className": "flex flex-col gap-4"},
                         "children": [
                             {"type": "Span", "props": {"className": f"text-xs font-semibold tracking-widest uppercase text-[{accent_hex}]"}, "content": "Ready?"},
                             {"type": "H2", "props": {"className": f"text-4xl md:text-6xl font-extrabold {text_color}"}, "content": heading or "Transform Your Business"},
                             *([] if not body else [{"type": "P", "props": {"className": f"text-lg {text_color} opacity-60"}, "content": body}])
                         ]},
                        {"type": "Button", "props": {"className": f"{btn_classes} whitespace-nowrap"}, "content": cta or "Get Started"}
                    ]
                }
            else:
                h_font = "font-serif italic font-light" if (font_display and any(k in font_display.lower() for k in ["serif", "playfair", "bodoni", "lora", "fraunces", "comfortaa"])) else "font-sans font-bold"
                return {
                    "type": "Section",
                    "id": section_id,
                    "props": {"className": f"{bg} {text_color} py-24 px-8 md:px-16 flex flex-col md:flex-row items-center justify-between gap-8"},
                    "children": [
                        {"type": "Div", "props": {"className": "flex flex-col gap-4"},
                         "children": [
                             {"type": "H2", "props": {"className": f"{h_font} text-4xl md:text-6xl text-[{text_light_hex}]"}, "content": heading or "Ready to Begin?"},
                             *([] if not body else [{"type": "P", "props": {"className": f"text-lg text-[{text_light_hex}] opacity-60"}, "content": body}])
                         ]},
                        {"type": "Div", "props": {"className": "flex items-center gap-2"},
                         "children": [
                             {"type": "Button", "props": {"className": f"{btn_classes}"}, "content": cta or "Get Started"},
                             {"type": "Div", "props": {"className": f"w-12 h-12 rounded-full bg-[{accent_hex}] text-white flex items-center justify-center font-bold text-lg"}, "content": "→"}
                         ]}
                    ]
                }

        elif layout_type == "footer":
            nav_columns = []
            raw_nav = nav if nav else [["About", "Team", "Blog"], ["Twitter", "Instagram"]]
            
            # Normalize raw_nav to be a list of lists (columns)
            # If it's a flat list of dicts or strings, wrap it as a single column list
            if raw_nav and not isinstance(raw_nav[0], (list, tuple, set)):
                raw_nav = [raw_nav]

            # Style-specific link class
            link_class = f"font-mono text-xs uppercase tracking-wider underline underline-offset-4 decoration-[{accent_hex}] text-[{text_light_hex}] opacity-80 hover:text-[{accent_hex}]" if slug == "forge" else (
                f"text-sm font-light text-[{text_light_hex}]/50 hover:text-[{text_light_hex}] transition-colors font-sans" if slug == "bloom" else (
                f"text-sm opacity-50 hover:opacity-100 transition-opacity {text_color}"
            ))

            for col in raw_nav:
                link_nodes = []
                if isinstance(col, dict):
                    links_to_process = [col]
                elif isinstance(col, (list, tuple, set)):
                    links_to_process = col
                else:
                    links_to_process = [col]

                for link in links_to_process:
                    if isinstance(link, dict):
                        label = link.get("label", link.get("text", link.get("title", link.get("name", str(link)))))
                        href = link.get("url", link.get("link", link.get("href", "#")))
                    else:
                        label = str(link)
                        href = "#"
                    link_nodes.append({
                        "type": "Li", "props": {"className": ""}, "children": [
                            {"type": "A", "props": {"className": link_class, "href": href}, "content": label}
                        ]
                    })
                nav_columns.append({
                    "type": "Ul",
                    "props": {"className": "flex flex-col gap-2"},
                    "children": link_nodes
                })

            # Style-specific brand node
            if slug == "forge":
                brand_node = {
                    "type": "Div", "props": {"className": "flex items-center gap-4"},
                    "children": [
                        {"type": "Div", "props": {"className": f"w-14 h-14 rounded-full border-2 border-[{accent_hex}] flex items-center justify-center"},
                         "children": [{"type": "Span", "props": {"className": f"text-[8px] font-mono font-black uppercase tracking-[0.2em] text-[{accent_hex}] text-center leading-tight"}, "content": (brand or "BRAND")[:4]}]},
                        {"type": "P", "props": {"className": f"font-mono text-xs text-[{text_light_hex}] opacity-50 uppercase tracking-widest"}, "content": tagline or ""}
                    ]
                }
                border_class = f"border-t border-[{accent_hex}]"
            elif slug == "bloom":
                brand_node = {
                    "type": "Div", "props": {"className": "flex flex-col gap-2"},
                    "children": [
                        {"type": "H2", "props": {"className": f"font-serif text-3xl italic text-[{text_light_hex}]"}, "content": brand or "Brand"},
                        {"type": "P", "props": {"className": f"text-sm text-[{text_light_hex}]/40 font-sans font-light"}, "content": tagline or ""}
                    ]
                }
                border_class = f"border-t border-[{text_light_hex}]/10"
            elif slug == "vertex":
                brand_node = {
                    "type": "Div", "props": {"className": "flex flex-col gap-2"},
                    "children": [
                        {"type": "H2", "props": {"className": f"text-3xl font-extrabold tracking-tight {text_color}"}, "content": brand or "Brand"},
                        {"type": "P", "props": {"className": f"text-sm {text_color} opacity-40"}, "content": tagline or ""}
                    ]
                }
                border_class = "border-t border-gray-200/20"
            elif slug == "carnival":
                brand_node = {
                    "type": "Div", "props": {"className": "flex items-center gap-4"},
                    "children": [
                        {"type": "Div", "props": {"className": f"w-16 h-16 rounded-full bg-[{accent_hex}] shadow-lg flex items-center justify-center rotate-[-6deg]"},
                         "children": [{"type": "Span", "props": {"className": "text-white text-[10px] font-black uppercase tracking-wider text-center leading-none"}, "content": (brand or "BRAND")[:5]}]},
                        {"type": "Div", "props": {"className": "flex flex-col"},
                         "children": [
                             {"type": "H2", "props": {"className": "text-2xl font-black uppercase"}, "content": brand or "Brand"},
                             {"type": "P", "props": {"className": f"text-sm font-serif italic text-[{accent_hex}]"}, "content": tagline or ""}
                         ]}
                    ]
                }
                border_class = f"border-t-2 border-[{accent_hex}]/30"
            else:
                brand_node = {
                    "type": "Div", "props": {"className": "flex flex-col gap-2"},
                    "children": [
                        {"type": "H2", "props": {"className": f"text-3xl {heading_font_class} {text_color}"}, "content": brand or "Brand"},
                        {"type": "P", "props": {"className": f"text-sm {text_color} opacity-50"}, "content": tagline or ""}
                    ]
                }
                border_class = f"border-t border-[{accent_hex}]/20"

            return {
                "type": "Section",
                "id": "footer",
                "props": {"className": f"{bg} {text_color} py-16 px-8 md:px-16"},
                "children": [
                    {"type": "Div", "props": {"className": "flex flex-col gap-12"},
                     "children": [
                         brand_node,
                         {"type": "Div", "props": {"className": "flex flex-wrap gap-12"}, "children": nav_columns},
                         {"type": "P", "props": {"className": f"text-xs opacity-30 pt-8 {border_class}"}, "content": f"© 2025 {brand or 'Brand'}. All rights reserved."}
                     ]}
                ]
            }

        elif layout_type == "form-section":
            fields = section.get("fields", [])
            if not fields:
                p_lower = (original_prompt or heading or "").lower()
                if "expense" in p_lower or "claim" in p_lower:
                    fields = [
                        {"label": "Employee Name", "type": "text"},
                        {"label": "Amount ($)", "type": "number"},
                        {"label": "Department", "type": "text"},
                        {"label": "Description", "type": "text"}
                    ]
                elif "lead" in p_lower or "contact" in p_lower or "intake" in p_lower:
                    fields = [
                        {"label": "First Name", "type": "text"},
                        {"label": "Last Name", "type": "text"},
                        {"label": "Email", "type": "email"}
                    ]
                elif "ticket" in p_lower or "support" in p_lower:
                    fields = [
                        {"label": "Subject", "type": "text"},
                        {"label": "Priority", "type": "text"},
                        {"label": "Description", "type": "text"}
                    ]
                else:
                    fields = [
                        {"label": "Title", "type": "text"},
                        {"label": "Description", "type": "text"}
                    ]
            submit_label = content.get("submit_label", section.get("copy", {}).get("submit_label", "Submit"))
            form_nodes = []
            for field in fields:
                field_label = field.get("label", "Field")
                field_type = field.get("type", "text")
                form_nodes.append({
                    "type": "Div", "props": {"className": "flex flex-col gap-2"},
                    "children": [
                        {"type": "Label", "props": {"className": "text-sm font-bold opacity-80"}, "content": field_label},
                        {"type": "Input", "props": {"type": field_type, "placeholder": f"Enter {field_label.lower()}", "className": "bg-transparent border border-current border-opacity-30 rounded-lg p-3 outline-none focus:border-opacity-100 transition-colors"}}
                    ]
                })
            form_nodes.append({
                "type": "Button", "props": {"className": f"{btn_classes} mt-4"}, "content": submit_label
            })
            return {
                "type": "Section",
                "id": section_id,
                "props": {"className": f"{bg} {text_color} py-16 px-8 md:px-16"},
                "children": [
                    {"type": "Div", "props": {"className": "max-w-2xl mx-auto flex flex-col gap-8"},
                     "children": [
                         {"type": "H2", "props": {"className": f"text-3xl md:text-4xl font-bold {text_color}"}, "content": heading or "Form"},
                         {"type": "P", "props": {"className": "opacity-70"}, "content": subheading or ""},
                         {"type": "Form", "props": {"className": "flex flex-col gap-6", "onSubmit": "e => e.preventDefault()", "data-workflow-id": workflow_id} if workflow_id else {"className": "flex flex-col gap-6", "onSubmit": "e => e.preventDefault()"},
                          "children": form_nodes}
                     ]}
                ]
            }

        elif layout_type == "data-table":
            headers = section.get("headers", ["ID", "Name", "Status"])
            rows = section.get("rows", [["1", "Item One", "Active"], ["2", "Item Two", "Pending"]])
            
            header_nodes = []
            for h in headers:
                header_nodes.append({"type": "Th", "props": {"className": "px-6 py-4 text-left font-bold border-b border-current border-opacity-10"}, "content": str(h)})
            
            row_nodes = []
            for row in rows:
                cell_nodes = []
                for cell in row:
                    cell_nodes.append({"type": "Td", "props": {"className": "px-6 py-4 border-b border-current border-opacity-10"}, "content": str(cell)})
                row_nodes.append({"type": "Tr", "props": {"className": "hover:bg-black/5"}, "children": cell_nodes})
                
            return {
                "type": "Section",
                "id": section_id,
                "props": {"className": f"{bg} {text_color} py-16 px-8 md:px-16"},
                "children": [
                    {"type": "Div", "props": {"className": "max-w-6xl mx-auto flex flex-col gap-8"},
                     "children": [
                         {"type": "H2", "props": {"className": f"text-3xl md:text-4xl font-bold {text_color}"}, "content": heading or "Data Table"},
                         {"type": "Div", "props": {"className": "overflow-x-auto border border-current border-opacity-10 rounded-xl"},
                          "children": [
                              {"type": "Table", "props": {"className": "w-full text-sm"},
                               "children": [
                                   {"type": "Thead", "props": {"className": "bg-black/5"}, "children": [{"type": "Tr", "props": {}, "children": header_nodes}]},
                                   {"type": "Tbody", "props": {}, "children": row_nodes}
                               ]}
                          ]}
                     ]}
                ]
            }

        elif layout_type == "testimonial-cards":
            testimonial_nodes = []
            for i, item in enumerate(items[:3]):
                quote = item.get("quote", item.get("copy", {}).get("quote", ""))
                name = item.get("name", item.get("copy", {}).get("name", "Client"))
                role = item.get("role", item.get("copy", {}).get("role", ""))

                if slug == "forge":
                    testimonial_nodes.append({
                        "type": "Div",
                        "props": {"className": f"border-t border-[{accent_hex}] pt-8 flex flex-col gap-4"},
                        "children": [
                            {"type": "Span", "props": {"className": f"font-mono text-xs uppercase tracking-widest text-[{accent_hex}] opacity-60"}, "content": f"{i+1:02d}"},
                            {"type": "P", "props": {"className": f"font-serif text-lg italic text-[{text_light_hex}] leading-relaxed"}, "content": f'"{quote}"'},
                            {"type": "Div", "props": {"className": "flex items-center gap-3"},
                             "children": [
                                 {"type": "Div", "props": {"className": f"w-10 h-10 rounded-full bg-[{accent_hex}]/20 flex items-center justify-center"}, "children": [
                                     {"type": "Span", "props": {"className": f"text-xs font-mono font-bold text-[{accent_hex}]"}, "content": name[:2].upper()}
                                 ]},
                                 {"type": "Div", "props": {"className": "flex flex-col"}, "children": [
                                     {"type": "Span", "props": {"className": f"font-mono text-sm font-bold text-[{text_light_hex}]"}, "content": name},
                                     {"type": "Span", "props": {"className": f"font-mono text-xs text-[{text_light_hex}] opacity-50"}, "content": role}
                                 ]}
                             ]}
                        ]
                    })
                elif slug == "bloom":
                    testimonial_nodes.append({
                        "type": "Div",
                        "props": {"className": "bg-white rounded-xl shadow-md p-8 flex flex-col gap-4 hover:shadow-lg transition-shadow"},
                        "children": [
                            {"type": "P", "props": {"className": f"font-serif text-base italic text-[{text_light_hex}]/80 leading-relaxed"}, "content": f'"{quote}"'},
                            {"type": "Div", "props": {"className": "flex items-center gap-3 mt-auto pt-4"},
                             "children": [
                                 {"type": "Div", "props": {"className": f"w-10 h-10 rounded-full bg-[{accent_hex}]/10 flex items-center justify-center"}, "children": [
                                     {"type": "Span", "props": {"className": f"text-sm font-semibold text-[{accent_hex}]"}, "content": name[:2].upper()}
                                 ]},
                                 {"type": "Div", "props": {"className": "flex flex-col"}, "children": [
                                     {"type": "Span", "props": {"className": f"text-sm font-semibold text-[{text_light_hex}]"}, "content": name},
                                     {"type": "Span", "props": {"className": f"text-xs text-[{text_light_hex}]/50 font-sans"}, "content": role}
                                 ]}
                             ]}
                        ]
                    })
                elif slug == "carnival":
                    colors = [f"bg-[{accent_hex}]", "bg-[#2F5233]", "bg-[#C0392B]"]
                    rots = ["rotate-[-1deg]", "rotate-[2deg]", "rotate-[-2deg]"]
                    testimonial_nodes.append({
                        "type": "Div",
                        "props": {"className": f"{colors[i % 3]} rounded-lg shadow-2xl p-8 flex flex-col gap-4 text-white {rots[i % 3]} hover:rotate-0 transition-transform"},
                        "children": [
                            {"type": "P", "props": {"className": "text-base italic font-serif leading-relaxed text-white/90"}, "content": f'"{quote}"'},
                            {"type": "Div", "props": {"className": "flex items-center gap-3 mt-auto"},
                             "children": [
                                 {"type": "Div", "props": {"className": "w-10 h-10 rounded-full bg-white/20 flex items-center justify-center"}, "children": [
                                     {"type": "Span", "props": {"className": "text-sm font-black text-white"}, "content": name[:2].upper()}
                                 ]},
                                 {"type": "Div", "props": {"className": "flex flex-col"}, "children": [
                                     {"type": "Span", "props": {"className": "text-sm font-bold text-white"}, "content": name},
                                     {"type": "Span", "props": {"className": "text-xs text-white/70"}, "content": role}
                                 ]}
                             ]}
                        ]
                    })
                else:
                    # Default / Vertex / Linen style
                    is_dark = "#0B1220" in bg or "0B1220" in bg
                    c_bg = "bg-[#0F1729]" if is_dark else "bg-white"
                    c_border = "border-gray-800" if is_dark else "border-gray-200"
                    c_text = "text-[#F5F6FA]" if is_dark else f"text-[{text_light_hex}]"
                    testimonial_nodes.append({
                        "type": "Div",
                        "props": {"className": f"{c_bg} rounded-xl border {c_border} p-8 flex flex-col gap-4 group hover:border-[{accent_hex}]/50 transition-colors"},
                        "children": [
                            {"type": "Div", "props": {"className": "flex gap-1"}, "children": [
                                {"type": "Span", "props": {"className": f"text-[{accent_hex}]"}, "content": "★"} for _ in range(5)
                            ]},
                            {"type": "P", "props": {"className": f"text-base {c_text} opacity-80 leading-relaxed"}, "content": f'"{quote}"'},
                            {"type": "Div", "props": {"className": "flex items-center gap-3 mt-auto pt-4"},
                             "children": [
                                 {"type": "Div", "props": {"className": f"w-10 h-10 rounded-full bg-[{accent_hex}]/10 flex items-center justify-center"}, "children": [
                                     {"type": "Span", "props": {"className": f"text-sm font-bold text-[{accent_hex}]"}, "content": name[:2].upper()}
                                 ]},
                                 {"type": "Div", "props": {"className": "flex flex-col"}, "children": [
                                     {"type": "Span", "props": {"className": f"text-sm font-bold {c_text}"}, "content": name},
                                     {"type": "Span", "props": {"className": f"text-xs {c_text} opacity-50"}, "content": role}
                                 ]}
                             ]}
                        ]
                    })

            # Close with a final rule for forge style
            if slug == "forge":
                testimonial_nodes.append({"type": "Div", "props": {"className": f"border-t border-[{accent_hex}]"}, "children": []})
                return {
                    "type": "Section",
                    "id": section_id,
                    "props": {"className": f"{bg} {text_color} py-24 px-8 md:px-16"},
                    "children": [
                        {"type": "H2", "props": {"className": f"font-serif text-4xl md:text-5xl font-black uppercase mb-12 text-[{text_light_hex}]"}, "content": heading or "Client Voices"},
                        {"type": "Div", "props": {"className": "flex flex-col gap-0"}, "children": testimonial_nodes}
                    ]
                }
            else:
                h_class = f"font-serif text-4xl md:text-5xl font-light italic text-[{text_light_hex}]" if slug == "bloom" else (
                    f"font-sans text-4xl md:text-5xl font-black uppercase text-[{text_light_hex}]" if slug == "carnival" else
                    f"text-4xl md:text-5xl font-bold {text_color}"
                )
                return {
                    "type": "Section",
                    "id": section_id,
                    "props": {"className": f"{bg} {text_color} py-24 px-8 md:px-16"},
                    "children": [
                        {"type": "H2", "props": {"className": f"{h_class} mb-12"}, "content": heading or "What Our Clients Say"},
                        {"type": "Div", "props": {"className": "grid grid-cols-1 md:grid-cols-3 gap-8"}, "children": testimonial_nodes}
                    ]
                }

        elif layout_type == "faq-accordion":
            faq_nodes = []
            faq_items = items[:6] if items else []
            # Also support items in copy.items format
            if not faq_items and isinstance(copy_obj.get("items"), list):
                faq_items = copy_obj["items"]

            for i, item in enumerate(faq_items):
                question = item.get("question", item.get("q", item.get("copy", {}).get("question", f"Question {i+1}")))
                answer = item.get("answer", item.get("a", item.get("copy", {}).get("answer", "")))

                if slug == "forge":
                    faq_nodes.append({
                        "type": "Details",
                        "props": {"className": f"border-t border-[{accent_hex}] group"},
                        "children": [
                            {"type": "Summary", "props": {"className": f"py-6 cursor-pointer font-mono text-sm uppercase tracking-wider text-[{text_light_hex}] hover:text-[{accent_hex}] transition-colors list-none flex justify-between items-center"},
                             "children": [
                                 {"type": "Span", "props": {}, "content": question},
                                 {"type": "Span", "props": {"className": f"text-[{accent_hex}] text-lg"}, "content": "+"}
                             ]},
                            {"type": "P", "props": {"className": f"pb-6 font-mono text-xs text-[{text_light_hex}] opacity-60 leading-relaxed max-w-2xl"}, "content": answer}
                        ]
                    })
                elif slug == "bloom":
                    faq_nodes.append({
                        "type": "Details",
                        "props": {"className": "bg-white rounded-xl shadow-sm mb-3 group"},
                        "children": [
                            {"type": "Summary", "props": {"className": f"py-5 px-6 cursor-pointer font-serif text-lg text-[{text_light_hex}] hover:text-[{accent_hex}] transition-colors list-none flex justify-between items-center"},
                             "children": [
                                 {"type": "Span", "props": {}, "content": question},
                                 {"type": "Span", "props": {"className": f"text-[{accent_hex}] text-lg"}, "content": "+"}
                             ]},
                            {"type": "P", "props": {"className": f"px-6 pb-5 text-sm text-[{text_light_hex}]/70 leading-relaxed font-sans"}, "content": answer}
                        ]
                    })
                else:
                    # Default / Vertex / Carnival / Linen
                    is_dark = "#0B1220" in bg or "0B1220" in bg
                    c_bg = "bg-[#0F1729]" if is_dark else "bg-white/5"
                    c_border = "border-gray-800" if is_dark else f"border-[{accent_hex}]/20"
                    c_text = "text-[#F5F6FA]" if is_dark else f"text-[{text_light_hex}]"
                    faq_nodes.append({
                        "type": "Details",
                        "props": {"className": f"border-b {c_border} group"},
                        "children": [
                            {"type": "Summary", "props": {"className": f"py-6 cursor-pointer text-lg font-semibold {c_text} hover:text-[{accent_hex}] transition-colors list-none flex justify-between items-center"},
                             "children": [
                                 {"type": "Span", "props": {}, "content": question},
                                 {"type": "Span", "props": {"className": f"text-[{accent_hex}]"}, "content": "+"}
                             ]},
                            {"type": "P", "props": {"className": f"pb-6 text-sm {c_text} opacity-70 leading-relaxed max-w-2xl"}, "content": answer}
                        ]
                    })

            h_class = f"font-serif text-4xl md:text-5xl font-black uppercase text-[{text_light_hex}]" if slug == "forge" else (
                f"font-serif text-4xl md:text-5xl font-light italic text-[{text_light_hex}]" if slug == "bloom" else
                f"text-4xl md:text-5xl font-bold {text_color}"
            )
            return {
                "type": "Section",
                "id": section_id,
                "props": {"className": f"{bg} {text_color} py-24 px-8 md:px-16"},
                "children": [
                    {"type": "Div", "props": {"className": "max-w-3xl mx-auto"},
                     "children": [
                         {"type": "H2", "props": {"className": f"{h_class} mb-12 text-center"}, "content": heading or "Frequently Asked Questions"},
                         {"type": "Div", "props": {"className": "flex flex-col"}, "children": faq_nodes}
                     ]}
                ]
            }

        elif layout_type == "logo-ticker":
            brand_names = []
            for item in items[:8]:
                if isinstance(item, str):
                    brand_names.append(item)
                elif isinstance(item, dict):
                    brand_names.append(item.get("name", item.get("brand", item.get("label", "Partner"))))

            if not brand_names:
                brand_names = ["Acme Co", "TechCorp", "Nexus Inc", "Vertex Labs", "Pinnacle", "Horizon"]

            logo_nodes = []
            for name in brand_names:
                if slug == "forge":
                    logo_nodes.append({
                        "type": "Span",
                        "props": {"className": f"font-mono text-xs uppercase tracking-[0.2em] text-[{text_light_hex}] opacity-40 hover:opacity-100 hover:text-[{accent_hex}] transition-all whitespace-nowrap"},
                        "content": name
                    })
                elif slug == "bloom":
                    logo_nodes.append({
                        "type": "Span",
                        "props": {"className": f"font-serif text-lg italic text-[{text_light_hex}]/30 hover:text-[{text_light_hex}]/70 transition-colors whitespace-nowrap"},
                        "content": name
                    })
                else:
                    logo_nodes.append({
                        "type": "Span",
                        "props": {"className": f"text-sm font-semibold {text_color} opacity-30 hover:opacity-70 transition-opacity whitespace-nowrap uppercase tracking-wider"},
                        "content": name
                    })

            eyebrow = heading or "Trusted By Industry Leaders"
            return {
                "type": "Section",
                "id": section_id,
                "props": {"className": f"{bg} {text_color} py-12 px-8 md:px-16"},
                "children": [
                    {"type": "P", "props": {"className": f"text-center text-xs uppercase tracking-widest {text_color} opacity-40 mb-8 font-semibold"}, "content": eyebrow},
                    {"type": "Div", "props": {"className": "flex flex-wrap items-center justify-center gap-10 md:gap-16"},
                     "children": logo_nodes}
                ]
            }

        else:
            # Fallback: simple text section
            return {
                "type": "Section",
                "id": section_id,
                "props": {"className": f"{bg} {text_color} py-24 px-8 md:px-16"},
                "children": [
                    {"type": "H2", "props": {"className": "text-4xl font-bold"}, "content": heading or "Section"},
                    {"type": "P", "props": {"className": "text-lg opacity-70 mt-4 max-w-2xl"}, "content": subheading or body or ""}
                ]
            }

    def orchestrate_spatial_grid(self, tokenized_layout: Dict[str, Any], original_prompt: str, workflow_id: str = None) -> Dict[str, Any]:
        """
        Stage 3: Spatial Orchestrator — deterministically renders each section by layout_type.
        Uses template-driven rendering per layout_type. Also enforces alternating section
        backgrounds as a Python-level safety net in case Stage 2 assigns the same bg everywhere.
        """
        global_theme = tokenized_layout.get("global_theme", {})
        sections_spec = tokenized_layout.get("sections", [])

        # Python-level safety: enforce alternating backgrounds
        # Collect all unique bg colors from the sections
        all_bgs = [s.get("theme", {}).get("bg", "") for s in sections_spec if s.get("theme", {}).get("bg")]
        unique_bgs = list(dict.fromkeys(all_bgs))  # preserve order, deduplicate
        
        # If all sections have the same background, construct an alternating pattern
        if len(set(all_bgs)) <= 1 and len(sections_spec) > 1:
            global_bg = global_theme.get("bg", f"bg-[{text_light_hex}]")
            global_accent = global_theme.get("accent", "bg-[#E8FF00]")
            global_text = global_theme.get("text", "text-white")
            # Build alternating pattern: dark / accent / light / dark ...
            light_bg = "bg-[#F5F5F5]"
            pattern = [global_bg, global_accent, light_bg]
            pattern_texts = [global_text, f"text-[{text_light_hex}]", f"text-[{text_light_hex}]"]
            for i, section in enumerate(sections_spec):
                if "theme" not in section:
                    section["theme"] = {}
                section["theme"]["bg"] = pattern[i % len(pattern)]
                if section.get("layout_type") != "footer":
                    section["theme"]["text"] = pattern_texts[i % len(pattern_texts)]

        rendered_children = []
        for section in sections_spec:
            rendered = self._render_section(section, global_theme, original_prompt, workflow_id)
            rendered_children.append(rendered)

        return {
            "type": "Div",
            "props": {"className": "w-full font-sans"},
            "children": rendered_children
        }

    def _resolve_icon(self, icon_value: str) -> str:
        """
        Resolve an icon concept name to a display-ready format.
        If the icon is a known concept from the icon registry, returns the
        Tabler icon CSS class prefix. Otherwise returns the raw value
        (for backwards compat with unicode glyphs).
        """
        if not QA_GATE_AVAILABLE:
            return icon_value

        # If it's already a unicode glyph (like ✦ or ◈), map it to a concept
        unicode_fallbacks = {'✦': 'star', '◈': 'diamond', '●': 'circle', '▲': 'triangle'}
        if icon_value in unicode_fallbacks:
            icon_value = unicode_fallbacks[icon_value]

        # Check if it's a known concept
        icon_name = get_icon_name(icon_value)
        # Return the concept name — the frontend renderer will map to Tabler SVG
        return icon_name if icon_name != 'star' or icon_value.lower() == 'star' else icon_value

    def _get_category_defaults(self, prompt: str, category: str, brand_name: str) -> Dict[str, Any]:
        """Provides rich, realistic, domain-specific content templates for any business category."""
        clean_brand = brand_name or "Studio"
        
        defaults = {
            "fitness": {
                "hero_heading": f"Engineered for Unmatched Performance",
                "hero_subheading": f"Experience next-generation responsiveness, ultra-lightweight materials, and precision cushioning designed for athletes and daily champions.",
                "hero_cta": "Shop Collection",
                "features_heading": "Peak Engineering & Design",
                "features": [
                    {"size": "tall", "copy": {"title": "Energy Return Core", "desc": "Propels your momentum forward with responsive rebound technology.", "icon": "bolt"}},
                    {"size": "wide", "copy": {"title": "Ultra-Breathable Matrix", "desc": "Precision woven structure maintains optimal airflow during high-intensity output.", "icon": "shield"}},
                    {"size": "small", "copy": {"title": "Adaptive Traction", "desc": "Multi-surface grip for wet and dry conditions.", "icon": "star"}},
                    {"size": "small", "copy": {"title": "Featherlight Build", "desc": "Minimal weight without sacrificing durability.", "icon": "feather"}}
                ],
                "editorial_heading": "Crafted for Every Milestone",
                "editorial_body": f"At {clean_brand}, we combine biomechanical testing with athlete feedback to engineer gear that eliminates fatigue and breaks personal records.",
                "stats": [
                    {"number": "38%", "label": "Greater Energy Return"},
                    {"number": "185g", "label": "Ultra Lightweight"},
                    {"number": "100K+", "label": "Miles Logged by Athletes"},
                    {"number": "4.9★", "label": "Average Rating (12k+ Reviews)"}
                ],
                "testimonials": [
                    {"quote": f"{clean_brand} completely transformed my daily training. The responsiveness and comfort are unmatched.", "name": "Marcus Vance", "role": "Marathon Runner"},
                    {"quote": "Unbelievable build quality and comfort right out of the box. Easily the best gear I own.", "name": "Elena Rostova", "role": "Triathlete"},
                    {"quote": "The engineering and attention to detail make every session feel effortless. Highly recommended!", "name": "David Kim", "role": "Fitness Coach"}
                ],
                "faqs": [
                    {"question": "How does sizing compare to standard athletic gear?", "answer": "Our gear fits true to standard athletic sizing with a snug, locked-in fit and ergonomic comfort."},
                    {"question": "What is the expected lifespan and durability?", "answer": "Engineered with high-density polymers tested to endure over 500+ miles of rigorous use."},
                    {"question": "What is your trial and return policy?", "answer": "We offer a 30-day money-back trial. If you're not completely satisfied, return them for a 100% refund."},
                    {"question": "Do you ship internationally?", "answer": "Yes, we ship to over 120 countries with tracked, carbon-neutral delivery within 3-5 business days."}
                ],
                "cta_heading": "Ready to Elevate Your Performance?",
                "cta_body": f"Join thousands of athletes pushing past their limits with {clean_brand}.",
                "cta_button": "Explore the Collection"
            },
            "saas": {
                "hero_heading": f"The Modern Platform for High-Velocity Teams",
                "hero_subheading": f"Streamline workflows, automate complex pipelines, and gain deep real-time insights with {clean_brand}'s unified infrastructure.",
                "hero_cta": "Start Free Trial",
                "features_heading": "Built for Modern Scale",
                "features": [
                    {"size": "tall", "copy": {"title": "Real-Time Telemetry", "desc": "Instant analytics and live pipeline telemetry with zero configuration.", "icon": "bolt"}},
                    {"size": "wide", "copy": {"title": "Enterprise Security", "desc": "End-to-end encryption, SOC2 Type II certified, and granular role permissions.", "icon": "shield"}},
                    {"size": "small", "copy": {"title": "Instant API Sync", "desc": "Sub-millisecond webhooks and REST integrations.", "icon": "code"}},
                    {"size": "small", "copy": {"title": "Automated Workflows", "desc": "Trigger intelligent agents with visual DAG builder.", "icon": "sparkles"}}
                ],
                "editorial_heading": "Engineered for Zero Downtime",
                "editorial_body": f"{clean_brand} eliminates infrastructure bottlenecks so your engineering and product teams can ship features 10x faster with confidence.",
                "stats": [
                    {"number": "99.99%", "label": "Uptime SLA Guarantee"},
                    {"number": "<12ms", "label": "Global API Latency"},
                    {"number": "10M+", "label": "Events Processed Daily"},
                    {"number": "500+", "label": "Enterprise Customers"}
                ],
                "testimonials": [
                    {"quote": f"Switching to {clean_brand} reduced our deployment times by 70%. It has become essential to our engineering stack.", "name": "Sarah Jenkins", "role": "VP of Engineering, Acme Tech"},
                    {"quote": "The reliability and speed are extraordinary. Our entire operations team relies on it daily.", "name": "Alex Chen", "role": "CTO, CloudScale"},
                    {"quote": "Outstanding developer experience and top-tier support. Integrations took less than an hour.", "name": "Maya Patel", "role": "Lead Architect, Nexus"}
                ],
                "faqs": [
                    {"question": "How easy is it to integrate with our existing stack?", "answer": "We provide one-click SDKs for Python, Node.js, Go, and React, plus pre-built connectors for over 50 tools."},
                    {"question": "What security compliance standards do you meet?", "answer": "We are fully SOC2 Type II, GDPR, and HIPAA compliant with 256-bit AES encryption at rest and in transit."},
                    {"question": "Can I upgrade or downgrade plans anytime?", "answer": "Yes, plans are flexible with transparent monthly or annual billing. You can scale resources instantly."},
                    {"question": "Is there dedicated enterprise support?", "answer": "Enterprise tiers include dedicated account managers, 24/7 phone support, and a guaranteed 15-minute SLA."}
                ],
                "cta_heading": "Ready to Accelerate Your Workflow?",
                "cta_body": "Start your 14-day free trial today. No credit card required.",
                "cta_button": "Get Started Free"
            },
            "coffee_shop": {
                "hero_heading": "Artisanal Roasts & Thoughtful Mornings",
                "hero_subheading": f"Single-origin beans ethically sourced from smallholder farms, small-batch roasted daily to bring out rich, complex flavor profiles.",
                "hero_cta": "Explore the Menu",
                "features_heading": "The Craft Behind Every Cup",
                "features": [
                    {"size": "tall", "copy": {"title": "Single-Origin Beans", "desc": "Ethically direct-traded from sustainable family farms across Ethiopia, Colombia, and Guatemala.", "icon": "leaf"}},
                    {"size": "wide", "copy": {"title": "Small-Batch Roasting", "desc": "Meticulously roasted in micro-batches to highlight nuanced tasting notes.", "icon": "flame"}},
                    {"size": "small", "copy": {"title": "Master Baristas", "desc": "Every beverage calibrated to precision extraction standards.", "icon": "cup"}},
                    {"size": "small", "copy": {"title": "Fresh Pastries", "desc": "Baked in-house every morning with local organic ingredients.", "icon": "sparkles"}}
                ],
                "editorial_heading": "A Sanctuary for Coffee Lovers",
                "editorial_body": f"We created {clean_brand} to be more than a cafe — a warm community hub where craft meets comfort, and every cup tells a story of origin.",
                "stats": [
                    {"number": "100%", "label": "Ethically Sourced Beans"},
                    {"number": "16+", "label": "Artisanal Roast Profiles"},
                    {"number": "40K+", "label": "Happy Morning Cups"},
                    {"number": "4.9★", "label": "Google Review Rating"}
                ],
                "testimonials": [
                    {"quote": f"Hands down the best pour-over in the city. The atmosphere is warm, inspiring, and welcoming.", "name": "Liam Scott", "role": "Local Regular"},
                    {"quote": "Their Ethiopian single-origin roast completely redefined how I taste coffee. Incredible quality.", "name": "Chloe Dupont", "role": "Food & Travel Writer"},
                    {"quote": "My go-to creative workspace. Outstanding coffee, great playlist, and lovely staff.", "name": "Julian Rivera", "role": "Photographer"}
                ],
                "faqs": [
                    {"question": "Do you offer non-dairy milk options?", "answer": "Yes, we proudly serve organic Oatly oat milk, almond milk, and coconut milk at no extra charge."},
                    {"question": "Can I buy whole-bean coffee for home brewing?", "answer": "Absolutely! We sell all our freshly roasted whole beans in-store and online, with custom grind options available."},
                    {"question": "Do you offer catering or event coffee bars?", "answer": "Yes, we offer mobile espresso bar catering for private events, weddings, and corporate gatherings."},
                    {"question": "Are your takeaway cups compostable?", "answer": "100% of our cups, lids, and straws are certified commercially compostable and plant-based."}
                ],
                "cta_heading": "Join Us for Your Next Cup",
                "cta_body": f"Visit our brew bar or order freshly roasted bags delivered straight to your door.",
                "cta_button": "Order Beans Online"
            },
            "beauty": {
                "hero_heading": "Pure Botanical Skincare for Natural Radiance",
                "hero_subheading": f"Clinically validated, cold-pressed botanical formulations that nourish, protect, and restore your skin's youthful glow.",
                "hero_cta": "Shop Botanical Serums",
                "features_heading": "Clean Formulations. Real Results.",
                "features": [
                    {"size": "tall", "copy": {"title": "Cold-Pressed Actives", "desc": "Bioactive botanical extracts concentrated for maximum cellular absorption.", "icon": "leaf"}},
                    {"size": "wide", "copy": {"title": "100% Clean & Vegan", "desc": "Free from parabens, synthetic fragrances, sulfates, and harsh fillers.", "icon": "shield"}},
                    {"size": "small", "copy": {"title": "Clinical Efficacy", "desc": "Dermatologist-tested with proven visible results in 14 days.", "icon": "star"}},
                    {"size": "small", "copy": {"title": "Sustainable Packaging", "desc": "Recycled amber glass and zero-waste biodegradable boxes.", "icon": "heart"}}
                ],
                "editorial_heading": "The Science of Radiant Skin",
                "editorial_body": f"{clean_brand} bridges ancient herbal wisdom with modern dermatological science to deliver transformative daily rituals that heal and illuminate.",
                "stats": [
                    {"number": "96%", "label": "Reported Visible Radiance"},
                    {"number": "100%", "label": "Cruelty-Free & Vegan"},
                    {"number": "28+", "label": "Active Botanicals"},
                    {"number": "50K+", "label": "Glowing Customers"}
                ],
                "testimonials": [
                    {"quote": f"My skin has never looked this clear and luminous. {clean_brand} has completely replaced my entire routine.", "name": "Hannah Wright", "role": "Verified Customer"},
                    {"quote": "Gentle on sensitive skin yet remarkably effective. The hydration serum is liquid gold.", "name": "Dr. Naomi Torres", "role": "Dermatologist & Skin Specialist"},
                    {"quote": "Luxurious texture, intoxicating natural scent, and visible brightening in just one week.", "name": "Aria Montgomery", "role": "Beauty Editor"}
                ],
                "faqs": [
                    {"question": "Are your products suitable for sensitive or acne-prone skin?", "answer": "Yes, our formulations are non-comedogenic, fragrance-free, and hypoallergenic, specifically designed for sensitive skin."},
                    {"question": "How long until I see visible results?", "answer": "Most customers notice enhanced hydration and glow within 48 hours, with significant textural improvements in 14-28 days."},
                    {"question": "Are your ingredients ethically and sustainably sourced?", "answer": "All botanical extracts are certified organic and fair-trade sourced from regenerative partner farms."},
                    {"question": "What is your return policy if it doesn't suit my skin?", "answer": "We offer a 45-day skin-happiness guarantee. If you're not in love with your results, return it for a full refund."}
                ],
                "cta_heading": "Discover Your Skin's Natural Radiance",
                "cta_body": "Take our 2-minute skin diagnostic quiz to get your personalized ritual.",
                "cta_button": "Take the Skin Quiz"
            },
            "general": {
                "hero_heading": f"Elevate Your Experience with {clean_brand}",
                "hero_subheading": f"Premium quality, thoughtful design, and exceptional craftsmanship tailored to exceed every expectation.",
                "hero_cta": "Get Started",
                "features_heading": "Why Choose Our Solution",
                "features": [
                    {"size": "tall", "copy": {"title": "Unrivaled Quality", "desc": "Engineered with precision and premium materials for long-lasting reliability.", "icon": "shield"}},
                    {"size": "wide", "copy": {"title": "Seamless Experience", "desc": "Intuitive interfaces and effortless workflows designed for immediate satisfaction.", "icon": "sparkles"}},
                    {"size": "small", "copy": {"title": "Expert Support", "desc": "Dedicated team ready to assist 24/7 whenever you need help.", "icon": "heart"}},
                    {"size": "small", "copy": {"title": "Proven Track Record", "desc": "Trusted by thousands of satisfied clients worldwide.", "icon": "star"}}
                ],
                "editorial_heading": "A Commitment to Excellence",
                "editorial_body": f"At {clean_brand}, we believe that true quality lies in the details. From concept to execution, our team is dedicated to delivering unforgettable value.",
                "stats": [
                    {"number": "99.4%", "label": "Client Satisfaction Rate"},
                    {"number": "10K+", "label": "Active Community Members"},
                    {"number": "24/7", "label": "Dedicated Customer Care"},
                    {"number": "50+", "label": "Industry Awards & Recognitions"}
                ],
                "testimonials": [
                    {"quote": f"Working with {clean_brand} exceeded all our expectations. The attention to detail and speed were incredible.", "name": "Jessica Taylor", "role": "Founder & CEO"},
                    {"quote": "Superb quality and seamless communication throughout. They are true masters of their craft.", "name": "Robert Sterling", "role": "Creative Director"},
                    {"quote": "An absolute pleasure to work with. The final result spoke for itself — our metrics have doubled.", "name": "Monica Bell", "role": "Product Manager"}
                ],
                "faqs": [
                    {"question": "What is the process to get started?", "answer": "Simply choose your preferred package or contact our team directly. We'll schedule an onboarding call within 24 hours."},
                    {"question": "What guarantees do you offer on your services?", "answer": "We offer a 100% satisfaction guarantee with dedicated milestone reviews and revision rounds."},
                    {"question": "How quickly can we expect delivery?", "answer": "Standard projects are delivered within 5-7 business days, with expedited 48-hour turnarounds available."},
                    {"question": "How can I reach customer support?", "answer": "Our support team is available 24/7 via live chat, email, and scheduled video consultations."}
                ],
                "cta_heading": "Ready to Bring Your Vision to Life?",
                "cta_body": f"Join thousands of satisfied clients who trust {clean_brand} every day.",
                "cta_button": "Get Started Today"
            }
        }

        # Match category or fallback
        if category in defaults:
            return defaults[category]
        elif any(k in category for k in ["running", "sport", "gym", "athlete", "shoe"]):
            return defaults["fitness"]
        elif any(k in category for k in ["tech", "ai", "software", "b2b", "dev"]):
            return defaults["saas"]
        elif any(k in category for k in ["cafe", "food", "restaurant", "bakery"]):
            return defaults["coffee_shop"]
        elif any(k in category for k in ["skincare", "wellness", "spa", "health"]):
            return defaults["beauty"]
        else:
            return defaults["general"]

    def validate_and_repair(self, content_matrix: Dict[str, Any], prompt: str, builder_mode: str = "website") -> Dict[str, Any]:
        """
        Stage 4: QA Gate — validates, auto-repairs, and GUARANTEES complete 9-section architecture.
        """
        sections = content_matrix.get("sections", [])
        if not isinstance(sections, list):
            sections = []

        if builder_mode != "tool":
            import re
            category = infer_business_category(prompt) if QA_GATE_AVAILABLE else "general"
            
            # Extract clean brand name
            clean_p = re.sub(r'\(Codename:[^)]+\)', '', prompt or "").strip()
            brand_match = re.search(r"(?:called|named|brand)\s+['\"]?([A-Z][a-zA-Z0-9\s&'-]+?)['\"]?(?:\.|\,|$|\s+for|\s+is|\s+with)", clean_p, re.IGNORECASE)
            if not brand_match:
                brand_match = re.search(r"for\s+['\"]?([A-Z][a-zA-Z0-9\s&'-]+?)['\"]?(?:\.|\,|$|\s+is|\s+with)", clean_p, re.IGNORECASE)
            
            if brand_match:
                brand_title = brand_match.group(1).strip()
            else:
                words = [w for w in clean_p.split() if len(w) > 2 and w.lower() not in ["build", "create", "design", "make", "want", "like", "with", "page", "website", "landing", "a", "an", "the", "for", "called", "named", "store", "app", "dashboard"]]
                brand_title = " ".join([w.capitalize() for w in words[:2]]) if words else content_matrix.get("title", "Studio")
            
            content_matrix["title"] = brand_title
            cat_data = self._get_category_defaults(prompt, category, brand_title)

            # Map existing sections by layout_type
            section_map = {}
            for s in sections:
                lt = s.get("layout_type")
                if lt and lt not in section_map:
                    section_map[lt] = s

            # 1. NAVBAR (Ensure rich nav links)
            navbar_sec = section_map.get("navbar")
            if not navbar_sec:
                navbar_sec = {
                    "layout_type": "navbar",
                    "copy": {
                        "brand": brand_title.upper()[:14],
                        "nav": ["Home", "Features", "About", "Reviews", "FAQ", "Contact"],
                        "cta": cat_data.get("hero_cta", "Get Started")
                    }
                }
            else:
                if not navbar_sec.get("copy", {}).get("brand"):
                    navbar_sec.setdefault("copy", {})["brand"] = brand_title.upper()[:14]
                if not navbar_sec.get("copy", {}).get("nav") or len(navbar_sec.get("copy", {}).get("nav", [])) < 3:
                    navbar_sec.setdefault("copy", {})["nav"] = ["Home", "Features", "About", "Reviews", "FAQ", "Contact"]

            # 2. HERO (Ensure full headline & subtext)
            hero_sec = section_map.get("full-bleed-hero")
            if not hero_sec:
                hero_sec = {
                    "layout_type": "full-bleed-hero",
                    "copy": {
                        "heading": cat_data.get("hero_heading", f"Engineered for {brand_title}"),
                        "subheading": cat_data.get("hero_subheading", "Experience unparalleled quality, precision craftsmanship, and modern performance."),
                        "cta": cat_data.get("hero_cta", "Explore Now")
                    }
                }
            else:
                h_copy = hero_sec.get("copy", {})
                if not h_copy.get("heading") or len(h_copy.get("heading", "")) < 4:
                    h_copy["heading"] = cat_data.get("hero_heading", f"Engineered for {brand_title}")
                if not h_copy.get("subheading") or len(h_copy.get("subheading", "")) < 10:
                    h_copy["subheading"] = cat_data.get("hero_subheading", "Experience unparalleled quality, precision craftsmanship, and modern performance.")
                if not h_copy.get("cta"):
                    h_copy["cta"] = cat_data.get("hero_cta", "Explore Now")
                hero_sec["copy"] = h_copy

            # 3. FEATURES (Bento Mosaic or Three-Col)
            bento_sec = section_map.get("bento-mosaic") or section_map.get("three-col-feature")
            if not bento_sec:
                bento_sec = {
                    "layout_type": "bento-mosaic",
                    "copy": {"heading": cat_data.get("features_heading", "Key Highlights")},
                    "items": cat_data.get("features", [])
                }
            else:
                b_items = bento_sec.get("items", [])
                if not b_items or len(b_items) < 3:
                    bento_sec["items"] = cat_data.get("features", [])
                if not bento_sec.get("copy", {}).get("heading"):
                    bento_sec.setdefault("copy", {})["heading"] = cat_data.get("features_heading", "Key Highlights")

            # 4. SPLIT EDITORIAL (Story / Brand depth)
            editorial_sec = section_map.get("split-editorial")
            if not editorial_sec:
                editorial_sec = {
                    "layout_type": "split-editorial",
                    "copy": {
                        "heading": cat_data.get("editorial_heading", "A Legacy of Innovation"),
                        "body": cat_data.get("editorial_body", f"At {brand_title}, our commitment to uncompromising standards drives every single project from conception to completion."),
                        "cta": "Learn Our Story →"
                    }
                }
            else:
                e_copy = editorial_sec.get("copy", {})
                if not e_copy.get("heading"):
                    e_copy["heading"] = cat_data.get("editorial_heading", "A Legacy of Innovation")
                if not e_copy.get("body") or len(e_copy.get("body", "")) < 20:
                    e_copy["body"] = cat_data.get("editorial_body", f"At {brand_title}, our commitment to uncompromising standards drives every single project from conception to completion.")
                editorial_sec["copy"] = e_copy

            # 5. STATS TICKER (Social Proof Numbers)
            stats_sec = section_map.get("stats-ticker")
            if not stats_sec:
                stats_sec = {
                    "layout_type": "stats-ticker",
                    "items": cat_data.get("stats", [])
                }
            else:
                s_items = stats_sec.get("items", [])
                if not s_items or len(s_items) < 3:
                    stats_sec["items"] = cat_data.get("stats", [])

            # 6. TESTIMONIALS (Customer Voices)
            test_sec = section_map.get("testimonial-cards")
            if not test_sec:
                test_sec = {
                    "layout_type": "testimonial-cards",
                    "copy": {"heading": "What Our Community Says"},
                    "items": cat_data.get("testimonials", [])
                }
            else:
                t_items = test_sec.get("items", [])
                if not t_items or len(t_items) < 2:
                    test_sec["items"] = cat_data.get("testimonials", [])
                if not test_sec.get("copy", {}).get("heading"):
                    test_sec.setdefault("copy", {})["heading"] = "What Our Community Says"

            # 7. FAQ ACCORDION
            faq_sec = section_map.get("faq-accordion")
            if not faq_sec:
                faq_sec = {
                    "layout_type": "faq-accordion",
                    "copy": {"heading": "Frequently Asked Questions"},
                    "items": cat_data.get("faqs", [])
                }
            else:
                f_items = faq_sec.get("items", [])
                if not f_items or len(f_items) < 3:
                    faq_sec["items"] = cat_data.get("faqs", [])
                if not faq_sec.get("copy", {}).get("heading"):
                    faq_sec.setdefault("copy", {})["heading"] = "Frequently Asked Questions"

            # 8. CTA BAND
            cta_sec = section_map.get("cta-band")
            if not cta_sec:
                cta_sec = {
                    "layout_type": "cta-band",
                    "copy": {
                        "heading": cat_data.get("cta_heading", "Ready to Experience the Difference?"),
                        "body": cat_data.get("cta_body", f"Join thousands who trust {brand_title} for their daily journey."),
                        "cta": cat_data.get("cta_button", "Get Started Today")
                    }
                }
            else:
                c_copy = cta_sec.get("copy", {})
                if not c_copy.get("heading"):
                    c_copy["heading"] = cat_data.get("cta_heading", "Ready to Experience the Difference?")
                if not c_copy.get("cta"):
                    c_copy["cta"] = cat_data.get("cta_button", "Get Started Today")
                cta_sec["copy"] = c_copy

            # 9. FOOTER
            footer_sec = section_map.get("footer")
            if not footer_sec:
                footer_sec = {
                    "layout_type": "footer",
                    "copy": {
                        "brand": brand_title,
                        "tagline": f"Premium excellence and thoughtful design for {brand_title}.",
                        "nav": [
                            ["Products", "Features", "Pricing", "Releases"],
                            ["Company", "About Us", "Careers", "Press"],
                            ["Resources", "Help Center", "Community", "Contact"],
                            ["Legal", "Privacy Policy", "Terms of Service", "Security"]
                        ]
                    }
                }
            else:
                f_copy = footer_sec.get("copy", {})
                if not f_copy.get("brand"):
                    f_copy["brand"] = brand_title
                if not f_copy.get("tagline"):
                    f_copy["tagline"] = f"Premium excellence and thoughtful design for {brand_title}."
                if not f_copy.get("nav") or len(f_copy.get("nav", [])) < 2:
                    f_copy["nav"] = [
                        ["Products", "Features", "Pricing", "Releases"],
                        ["Company", "About Us", "Careers", "Press"],
                        ["Resources", "Help Center", "Community", "Contact"]
                    ]
                footer_sec["copy"] = f_copy

            # Assemble full, guaranteed 9-section hierarchy in pristine visual order
            content_matrix["sections"] = [
                navbar_sec,
                hero_sec,
                bento_sec,
                editorial_sec,
                stats_sec,
                test_sec,
                faq_sec,
                cta_sec,
                footer_sec
            ]

        if not QA_GATE_AVAILABLE:
            print("PrompterLayer: QA Gate skipped (content_validator not available)")
            return content_matrix

        category = infer_business_category(prompt)
        print(f"PrompterLayer: QA Gate — inferred category: {category}")

        # Run content validation
        result = validate_content_matrix(content_matrix, business_category=category)

        # Apply auto-fixes (contrast, icons)
        if result.auto_fixable_issues:
            print(f"PrompterLayer: QA Gate — auto-fixing {len(result.auto_fixable_issues)} issues")
            content_matrix = apply_auto_fixes(content_matrix, result.auto_fixable_issues)

        # Report blocking issues (would trigger regeneration in a full implementation)
        if result.blocking_issues:
            print(f"PrompterLayer: QA Gate — {len(result.blocking_issues)} blocking issues found:")
            for issue in result.blocking_issues:
                print(f"  ⚠️ Defect {issue.defect}: {issue.message} (section {issue.section_index}, {issue.field_path})")

        return content_matrix

    def generate_canvas_structure(self, prompt: str, design_md_content: str, motion_enabled: bool = True, builder_mode: str = "website") -> Dict[str, Any]:
        """Executes the full multi-stage pipeline with QA gate, Images, Themes, and Motion."""
        print("PrompterLayer: Stage 1 - Expanding Intent...")
        content_matrix = self.expand_intent(prompt, builder_mode=builder_mode)
        if "error" in content_matrix:
            return content_matrix

        # Stage 1.5: QA Gate on content matrix (catches Defects A, B, E)
        print("PrompterLayer: Stage 1.5 - Content QA Gate...")
        content_matrix = self.validate_and_repair(content_matrix, prompt, builder_mode=builder_mode)
        
        # Stage 1.8: Source real images for the content (catches Defect C)
        if QA_GATE_AVAILABLE:
            print("PrompterLayer: Stage 1.8 - Image Sourcing...")
            category = infer_business_category(prompt)
            content_matrix = source_images_for_content(content_matrix, category)

        workflow_id = None
        if builder_mode == "tool":
            print("PrompterLayer: Stage 1.9 - Generating Native DAG Automator for Internal Tool...")
            try:
                from main import automator_app, sovereign_db
                if automator_app and sovereign_db:
                    dag_result = automator_app.create_automation(prompt)
                    if dag_result.get("status") == "success":
                        workflow_json = dag_result.get("workflow_json", {})
                        workflow_id = workflow_json.get("id")
                        if not workflow_id:
                            import uuid
                            workflow_id = f"wf_{uuid.uuid4().hex[:8]}"
                            workflow_json["id"] = workflow_id
                        workflow_name = dag_result.get("workflow_name", "Untitled")
                        sovereign_db.save_workflow(workflow_id, workflow_name, workflow_json)
                        print(f"PrompterLayer: Generated and saved DAG workflow {workflow_id}")
            except Exception as e:
                print(f"PrompterLayer: Failed to generate automator graph: {e}")

        print("PrompterLayer: Stage 2 - Injecting Design System...")
        tokenized_layout = self.inject_design_system(content_matrix, design_md_content, prompt)
        if "error" in tokenized_layout:
            return tokenized_layout

        # Stage 2.5: Design token QA Gate (catches Defect D — contrast issues)
        if QA_GATE_AVAILABLE:
            print("PrompterLayer: Stage 2.5 - Design Token QA Gate...")
            design_result = validate_design_tokens(tokenized_layout)
            if design_result.auto_fixable_issues:
                print(f"PrompterLayer: Auto-fixing {len(design_result.auto_fixable_issues)} contrast issues")
                tokenized_layout = apply_auto_fixes(tokenized_layout, design_result.auto_fixable_issues)

        print("PrompterLayer: Stage 3 - Orchestrating Spatial Grid...")
        canvas_structure = self.orchestrate_spatial_grid(tokenized_layout, prompt, workflow_id)
        
        # Stage 5: Apply motion presets (Polish layer)
        if QA_GATE_AVAILABLE and motion_enabled:
            print("PrompterLayer: Stage 5 - Applying Motion Presets...")
            canvas_structure = apply_motion_to_component_tree(canvas_structure)

        return canvas_structure

    def restyle_template(self, jsx_content: str, design_context: str) -> str:
        """Auto-styles an injected template JSX to match the site's design rules."""
        print("PrompterLayer: Restyling Injected Template...")
        system_prompt = (
            "You are an expert Tailwind CSS refactoring tool. "
            "Rewrite the Tailwind classes in the given JSX to match the Design Context. "
            "Rules:\n"
            "1. ONLY change className strings. Do NOT change tags or text content.\n"
            "2. Extract exact custom colors from the CURRENT ACTIVE PAGE CONTEXT and apply them to the new component.\n"
            "3. If the active page uses grid-cols-12, ensure the outermost wrapper has col-span-12.\n"
            "4. Match border styles, rounding, and shadows from the active page.\n"
            "5. Return ONLY raw JSX. No imports, no export statements, no function declaration. JUST the JSX starting with the root tag.\n"
            "6. No markdown fences, no explanations."
        )
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Design Context:\n{design_context}\n\nComponent JSX:\n{jsx_content}"}
        ]
        response = raw_chat_completion(messages, tier="tier2", clean_response=True, temperature=0.5)
        
        # Strip DeepSeek-R1 reasoning tokens
        response = re.sub(r'<think>.*?</think>', '', response, flags=re.DOTALL)
        
        # Strip markdown fences gracefully
        match = re.search(r'```(?:jsx|tsx|html)?\n(.*?)```', response, re.DOTALL | re.IGNORECASE)
        if match:
            response = match.group(1).strip()
        else:
            response = response.strip("` \n")
            
        # Robust fallback: isolate the JSX root element
        start_idx = response.find('<')
        end_idx = response.rfind('>')
        if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
            response = response[start_idx:end_idx+1]
            
        return response

prompter_layer_instance = PrompterLayer()
