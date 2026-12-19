# Design System Skill (Always-On)

Follow this 9-section design contract and anti-slop discipline for every generated site.

## 1. Visual Theme & Anti-Slop Bans
- NEVER use generic "AI slop" tells:
  - No single-word italic/accented headline gimmicks (e.g. "Build *Faster* Today").
  - No tracked-out ALL-CAPS eyebrow labels above every heading.
  - No middle-dot metadata spam (`A · B · C · D`) in cards or footers.
  - No generic purple/indigo gradient blobs or unrequested 3D/glassmorphism clutter.
- Microcopy: active voice, sentence case, concise (<=12 words per bullet), actionable empty/error states.

## 2. Color Palette & Token Enforcement (Strict)
- NEVER hardcode hex colors or arbitrary pixel font-sizes/radii inside component CSS.
- Define all colors and radii in `:root` using the active ThemePack tokens:
  `--bg`, `--surface`, `--text`, `--muted`, `--accent`, `--accent-text`, `--radius`, `--font-display`, `--font-body`.
- Always reference `var(--bg)`, `var(--surface)`, `var(--text)`, `var(--muted)`, `var(--accent)`, `var(--accent-text)`, `var(--radius)` in component rules.
- Enforce WCAG 2.2 AA contrast (>=4.5:1 body text, >=3:1 large text/UI controls).

## 3. Typography Hierarchy Scale
- `h1`: `clamp(2rem, 4.5vw, 3.25rem)`, `line-height: 1.08`, `letter-spacing: -0.02em`, `font-family: var(--font-display)`
- `h2`: `clamp(1.5rem, 3vw, 2.25rem)`, `line-height: 1.15`
- `h3`: `1.125rem`, `font-weight: 600`
- `body` / `p`: `1rem`, `line-height: 1.6`, `font-family: var(--font-body)`
- `small` / meta: `0.875rem`, `color: var(--muted)`

## 4. Spacing Scale & Layout Rhythm
- Use `4px` base rhythm (`0.5rem`, `0.75rem`, `1rem`, `1.5rem`, `2.5rem`, `4rem`).
- Container: `max-width: 1120px; margin: 0 auto; padding: 0 24px;`
- One clear focal point per section; generous whitespace between sections (`padding: 56px 0`).

## 5. Component States
- Buttons (`.cta`, `button`): distinct `:hover` (brightness/translateY(-1px)), `:focus-visible` (`outline: 2px solid var(--accent); outline-offset: 2px;`), and `:disabled` (`opacity: 0.5`).
- Inputs: `min-height: 42px`, clear `:focus-visible` ring, visible `<label>` or `aria-label`.
- Cards (`.card`): `background: var(--surface); border: 1px solid color-mix(in srgb, var(--text) 12%, transparent); border-radius: var(--radius);`.

## 6. Shadows & Elevation
- Subtle, single-layer border or soft shadow (`0 1px 3px rgba(0,0,0,0.06)`); avoid heavy neon glows.

## 7. Responsive Breakpoints
- Mobile-first fluid grids: `grid-template-columns: repeat(auto-fit, minmax(260px, 1fr))`.
- Stack multi-column nav/hero layouts cleanly below `768px`.

## 8. 3-Pillar Quality Checklist
1. **Frictionless Insight-to-Action**: Primary CTA reachable in <=3 clicks with clear visual hierarchy.
2. **WCAG AA Craft**: Semantic landmarks (`<header>`, `<main>`, `<section>`, `<footer>`), keyboard focusable controls, `<meta name="viewport">`.
3. **Trustworthy Building**: Real, domain-appropriate copy—no "Lorem ipsum" or "Company Name" placeholders.

## 9. Inspector Compatibility
- Tag major sections with `data-sec-idx="0"`, `data-sec-idx="1"`, etc., and editable headings/copy with `data-field="title"` or `data-field="body"` so Brenda's visual Design Inspector works seamlessly.
