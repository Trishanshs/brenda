import { STYLE_SYSTEMS } from '../data/styles.js';

/**
 * Infer style system based on raw prompt text if styleId is 'auto'
 */
export function inferStyleFromPrompt(text) {
  if (!text) return STYLE_SYSTEMS.linen;
  const lower = text.toLowerCase();

  // 1. Explicit style system names, codenames, and IDs from STYLE_SYSTEMS
  for (const sys of Object.values(STYLE_SYSTEMS)) {
    if (!sys || sys.id === 'auto') continue;
    const idLower = sys.id.toLowerCase();
    const codenameLower = (sys.codename || '').toLowerCase();
    const nameLower = (sys.name || '').toLowerCase();

    if (
      (idLower.length > 2 && lower.includes(idLower)) ||
      (codenameLower.length > 2 && lower.includes(codenameLower)) ||
      (nameLower.length > 2 && lower.includes(nameLower))
    ) {
      return sys;
    }
  }

  // 2. High-precision Domain & Industry keywords fallback
  if (lower.match(/\b(travel|tour|tours|desert|retreat|expedition|expeditions|booking|vacation|resort|hotel|lodge)\b/)) {
    return STYLE_SYSTEMS.linen;
  }
  if (lower.match(/\b(skincare|botanical|botanicals|beauty|wellness|spa|organic|serum|floral|perfume)\b/)) {
    return STYLE_SYSTEMS.bloom;
  }
  if (lower.match(/\b(saas|b2b|consulting|enterprise|fintech|dashboard|software|cloud|api|platform|analytics)\b/)) {
    return STYLE_SYSTEMS.vertex;
  }
  if (lower.match(/\b(studio|agency|fashion|portfolio|architect|architecture|creative|designer|editorial|swiss)\b/)) {
    return STYLE_SYSTEMS.forge;
  }
  if (lower.match(/\b(event|festival|margarita|fiesta|party|f&b|restaurant|bar|beer|cocktail|promo|poster|concert)\b/)) {
    return STYLE_SYSTEMS.carnival;
  }

  // Default to Linen as the versatile neutral base
  return STYLE_SYSTEMS.linen;
}

/**
 * Main Frontend Prompt Generator
 * Generates an enriched system & design context payload from user prompt + selected style
 */
export function generateEnrichedPrompt(userPrompt, selectedStyleId = 'auto', builderMode = 'website') {
  if (builderMode === 'tool') {
    return {
      rawPrompt: userPrompt,
      enrichedPrompt: userPrompt.trim(),
      styleConfig: { name: 'Internal Tool', icon: '⚡', codename: 'tool' }
    };
  }

  let styleConfig = STYLE_SYSTEMS[selectedStyleId] || STYLE_SYSTEMS.auto;
  
  if (selectedStyleId === 'auto') {
    // Rely on backend LLM to infer the style dynamically.
    styleConfig = {
      ...styleConfig,
      name: `Auto / Smart Adaptive (LLM inferred)`
    };
  }

  const promptModifier = styleConfig.prompt_modifier || STYLE_SYSTEMS.linen.prompt_modifier;

  const enrichedPrompt = `
[USER REQUEST]:
${userPrompt.trim()}

[ACTIVE DESIGN SYSTEM SYSTEM]: ${styleConfig.name} (Codename: ${styleConfig.codename})

[STRICT AESTHETIC & STYLE RULES]:
${promptModifier}

[MANDATORY FULL PAGE SECTION ARCHITECTURE]:
You MUST build a complete, high-converting, production-ready website containing ALL of the following 7 core sections (DO NOT omit any section or generate minimal/truncated code):
1. **NAVIGATION BAR (Navbar)**:
   - Sticky or floating header containing a prominent Brand Logo/Wordmark.
   - 4 to 5 main navigation links (e.g. "Work", "Services", "About", "Testimonials", "Contact").
   - Action CTA button (e.g., "Get Started", "Book Call", "Explore") matching the active style button tokens.
2. **HERO SECTION**:
   - High-impact main display headline with subtext/tagline.
   - Primary and secondary action buttons (e.g., "View Projects" + "Contact Us").
   - Eyebrow badge / status pill tag (e.g. "✦ NOW AVAILABLE FOR Q3 2026").
   - High-resolution imagery, hero card stack, or interactive bento hero graphic.
3. **FEATURE GRID / BENTO BOX SECTION**:
   - 3 to 6 structured feature/service cards in a clean bento-grid layout.
   - Each card MUST feature an icon (Lucide React or SVG icon), clear title, description, and hover micro-animations.
   - Inspired by **Untitled UI** and **Astryx UI** modular component design.
4. **METRICS / SHOWCASE / PORTFOLIO / TIMELINE SECTION**:
   - Quantitative stats grid (e.g., "100% Client Satisfaction", "50+ Projects Shipped", "10+ Years Exp") or a tabbed work showcase grid.
5. **TESTIMONIALS / SOCIAL PROOF SECTION**:
   - Quote cards with avatar placeholders, client names, roles, star ratings, or a brand logo carousel.
6. **INTERACTIVE FAQ / ACCORDION OR DETAILS SECTION**:
   - Expandable Q&A accordions or structured detail rows addressing key client questions.
7. **CALL TO ACTION (CTA) BANNER & FOOTER**:
   - High-impact bottom banner driving final action.
   - Comprehensive footer with brand summary, multi-column navigation links, social icons, newsletter input, and copyright statement.

[COMPONENT ARCHITECTURE & LIBRARIES INSPIRATION (Untitled UI + Astryx UI)]:
- **Untitled UI Patterns**: Clean component boundaries, subtle 1px border highlights, status badges, avatar stacks, pill tags, metric cards, crisp icon containers.
- **Astryx UI Patterns**: Dynamic bento grids, full-width section contrast, glassmorphism highlights, smooth hover transitions.

[IMPORTANT CONTENT MANDATE]:
Generate full, realistic, rich copy for all sections matching the requested topic. Do NOT use placeholder text or truncated lists.
`.trim();

  return {
    rawPrompt: userPrompt,
    enrichedPrompt: enrichedPrompt,
    styleConfig: styleConfig
  };
}
