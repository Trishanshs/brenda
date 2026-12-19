# Single-File Layout & Bundling Skill (Always-On)

Produce a single, self-contained HTML5 document (`<!doctype html>`) with inline `<style>` and `<script>` inside `<head>`/`<body>`—zero external build pipelines.
- **Named Fonts**: If the user requests a specific Google Font (e.g., `Space Mono`, `IBM Plex Mono`, `Playfair Display`), include its `<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=...&display=swap" />` in `<head>`.

## Required Base Shell CSS
Include this universal structural baseline inside `<style>` (adapt borders/colors if the user specifies custom rules like `1px` red hairlines):
```css
* { box-sizing: border-box; }
body { background: var(--bg); color: var(--text); font-family: var(--font-body); margin: 0; }
header { background: var(--surface); border-bottom: 1px solid color-mix(in srgb, var(--text) 12%, transparent); padding: 16px 32px; display: flex; justify-content: space-between; align-items: center; gap: 20px; }
nav { display: flex; gap: 20px; align-items: center; flex-wrap: wrap; }
nav a { text-decoration: none; color: var(--text); }
nav a:hover { color: var(--accent); }
main { max-width: 1120px; margin: 0 auto; padding: 32px 24px 64px; display: flex; flex-direction: column; gap: 36px; }
form { display: flex; flex-direction: column; gap: 12px; max-width: 520px; }
input, textarea, select { width: 100%; padding: 10px 12px; border: 1px solid color-mix(in srgb, var(--text) 20%, transparent); border-radius: var(--radius); background: var(--surface); color: var(--text); font-family: inherit; font-size: 1rem; }
footer { background: var(--surface); border-top: 1px solid color-mix(in srgb, var(--text) 12%, transparent); padding: 24px 32px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 16px; font-size: 0.875rem; color: var(--muted); }
```
- **Multi-Column Grids**: Put `display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px;` on any card `<section>` (with `grid-column: 1 / -1;` on its `<h2>`).
- **User-Requested Borders & Motifs**: If the user specifies `1px` accent/red hairline rules, replace the `color-mix(...)` borders on `header`, `section`, `.card`, and `footer` with `1px solid var(--accent)`.
- **No Unrequested Widgets**: Only add dark-mode toggles, charts, search bars, or metric deltas if the user asks for them.
