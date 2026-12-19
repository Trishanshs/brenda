# Landing Page & Portfolio Skill (Intent-Routed)

Build clean editorial landing pages, studio portfolios, and product showcases without dashboard widgets or fake metric deltas.

## Structure & Craft
- **Hero (`<section data-sec-idx="0">`)**: Strong `h1` headline, concise 1–2 sentence positioning statement, and primary `.cta` button.
- **Work / Features Grid (`<section data-sec-idx="1">`)**: Apply `display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 20px;` directly on the `<section>` with `grid-column: 1 / -1;` on `<h2>`.
  - Write realistic, domain-authentic project titles and descriptions (never "Project 1" or "+50%" deltas).
- **Rotated Background Text Collage** *(when requested)*: Use a `position: fixed; inset: 0; overflow: hidden; pointer-events: none; z-index: 0;` container with 3–4 oversized `<span>` lines rotated at `-18deg` (`opacity: 0.06; white-space: nowrap;`), and keep `<header>`, `<main>`, `<footer>` at `position: relative; z-index: 1;`.
- **Contact / CTA Section**: Use the stacked `<form>` layout with accessible `<label>` elements and an inline confirmation message (`role="status"`) on submit.
