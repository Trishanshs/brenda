# Interactive Tool & Utility Skill (Intent-Routed)

Build self-contained, single-page interactive web tools (calculators, converters, formatters, generators, timers, planners) with immediate live feedback.

## Structure & Craft
- **Workspace Shell**: Use a 2-column responsive grid (`grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 24px;`) with an **Inputs / Controls** `.card` on the left and a **Live Output / Result** `.card` on the right.
- **Reactive Vanilla JS**:
  - Update results immediately on `input` / `change` events (no page reload).
  - Guard all `querySelector` / `getElementById` calls and wrap parsing/math in `try / catch`, displaying clear inline validation errors (`role="alert"`).
  - Include practical actions where relevant: **Copy Output** (`navigator.clipboard.writeText` with `"Copied"` feedback), **Reset**, or **Download** (`Blob` + `URL.createObjectURL`).
- **Tabular Numbers**: Apply `font-variant-numeric: tabular-nums;` to numeric readouts and outputs.
