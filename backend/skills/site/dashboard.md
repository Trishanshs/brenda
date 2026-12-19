# Dashboard & Data Visualization Skill (Intent-Routed)

Use clean, dependency-free SVG and HTML/CSS layouts for dashboards, metrics, and charts without external JS libraries.

## Reference Patterns
- **KPI Strip**: Put `display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px;` on the KPI `<section>`. Left-align each `.card` (`align-items: flex-start`):
  - `h3`: `font-size: 0.875rem; color: var(--muted);`
  - `p`: `font-size: 1.75rem; font-weight: 700; font-variant-numeric: tabular-nums;`
  - `.delta`: `font-size: 0.875rem; font-weight: 500; color: var(--accent);`
- **Inline SVG Bar Chart (`viewBox="0 0 410 160"`)**:
  - Wrap `<svg>` in `.chart { position: relative; }` with a `.tooltip` overlay.
  - Bars grow **upward** from the bottom (`H = 160`): whenever JS updates a bar's height `h`, it MUST set **both** `bar.setAttribute('height', h)` AND `bar.setAttribute('y', 160 - h)`.
  - Add `mouseenter` listeners on `.bar` elements to update `.tooltip` with bucket values.
- **Searchable Table**:
  - Place `<input type="search" id="search" ...>` **above** `<table>` (styled with `max-width: 320px; border-radius: 10px; background: var(--surface); color: var(--text);`).
  - Filter `tbody tr` on `input` event and show a concise empty-state row if 0 rows match.
