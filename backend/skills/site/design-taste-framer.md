# Design Taste + Framer DESIGN.md + Awesome Design Skills

Combined art-direction, token-fidelity, and anti-slop skill distilled from:
- `leonxlnx/taste-skill` (anti-slop craft, plain voice, equal edges, one section per screen)
- `ItamarZand88/design-skills` (`design-md/framer/DESIGN.md` — high-contrast surfaces, tight display tracking, crisp borders, intentional accent discipline)
- `bergside/awesome-design-skills` (structured `DESIGN.md` token systems, WCAG 2.2 AA contrast)

## 1. Strict User Token & Constraint Fidelity (Highest Priority)
- If the user specifies exact colors (e.g. `#EFE7DC`, `#C22E1F`), fonts (e.g. `Space Mono`), border-radius (`0px` / sharp corners), or borders (`1px` hairline rules), **obey them literally everywhere** — never fall back to generic rounded cards, default orange/indigo pills, or drop shadows.
- Zero border-radius means `rounded-none` (`0px`) on buttons, cards, badges, inputs, and images.

## 2. Taste-Skill Anti-Slop Bans
- **Banned copy clichés**: Never output `"OFFICIAL // COLLECTION"`, `"PREMIUM EDITION"`, `"Signature Series"`, `"Unrivaled Quality"`, `"Seamless Experience"`, `"Expert Support"`, `"Thoughtful digital experiences"`, or `"Get in Touch"` / `"Learn More"` filler pairs when domain-specific copy fits better.
- **Plain, specific voice**: Write real, domain-grounded headlines and concise 1-sentence descriptions.
- **One section per screen / equal edges**: Maintain consistent horizontal container alignment (`max-w-7xl mx-auto px-6` or full-bleed grid with aligned outer edges) and one clear focal point per section.
- **No unrequested 3D/glassmorphism/glow blobs**: Avoid floating neon pills, fake glass cards, or decorative gradient blurs unless explicitly asked.

## 3. Framer DESIGN.md Structural Craft
- **Typography**: Tight display tracking (`tracking-tight` / `-0.03em`), strong size contrast between `h1` and body, crisp monospace/grotesque metadata where appropriate.
- **Surfaces & Borders**: Prefer crisp `1px` structural borders/hairlines over heavy box-shadows.
- **Micro-interactions**: Quiet, purposeful hover states (opacity, underline, 1px border shift, or subtle `translateY(-1px)`).

## 4. Accessibility & Contrast (WCAG 2.2 AA)
- Body text contrast >= `4.5:1`; large headings and UI borders/controls >= `3:1`.
- Semantic landmarks (`header`, `nav`, `main`, `section`, `footer`) and visible focus outlines.
