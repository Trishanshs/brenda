# Launch Video Plan — Brenda v1.0.0

## Creative Angle
- **One sentence:** Brenda v1.0.0 is a local-first AI desktop workspace that runs Hybrid RAG, rich docs, SQL tables, DAG workflows, and a React site builder on `127.0.0.1` behind an Agent Security Kernel.
- **Target audience:** Developers, researchers, and privacy-conscious builders who want local AI productivity without cloud data scatter or unguarded agentic writes.
- **What sets it apart:** Every state-mutating tool call passes through write-origin taint tracking (`403 TAINT_VIOLATION`), SHA-256 TOCTOU two-phase confirmation (`409 CONFIRM_CONFLICT`), and read-only `v_*` SQL guards.
- **Most impressive claims (verified):** `50/50` attack cases blocked (`evals/bench_security.py`), `95.0%` Recall@5 & `94.0%` correctness on held-out Hybrid RAG (`100%` refusal accuracy), `465 ms` median tool routing, and `1,116` RAG ops over a 30-minute soak with `0` errors (`+120 MB` physical footprint delta on Apple M4 16GB).
- **Tone:** `cinematic` — dark trailer-scale contrast, sharp typography, decisive cuts, orchestral/synth pulse with sub-bass impacts and crisp UI SFX.
- **Format & Duration:** `1920x1080` (landscape), `30 fps`, `22.0s` (`660` frames).
- **Share caption:** Brenda v1.0.0: a local-first AI desktop workspace with an Agent Security Kernel (`50/50` attacks blocked, `95.0%` RAG Recall@5, `0` errors over 1,116 soak ops). MIT licensed.

## Visual Identity (Exact Repo Tokens)
- **Canvas & Surfaces (`desktop/src/styles.css`):**
  - Hero Canvas: `#13141a`
  - Sidebar: `#181a22`
  - Card Surface: `#1e202a`
  - Crisp Ink: `#f3f4f8`
  - Secondary Ink: `#a4a8b8`
  - Hairline Border: `rgba(255, 255, 255, 0.08)`
- **Accents:**
  - Primary Periwinkle: `#7b90e2`
  - Cobalt CTA: `#3b82f6`
  - Mint (Verified / Allowed): `#94dec6`
  - Coral / Rose (Blocked / Taint): `#f09695`
- **Typography:**
  - Headlines & Body: `Plus Jakarta Sans`, `Inter`
  - Code / HTTP / Metrics: `JetBrains Mono`
- **Brand Assets:**
  - `desktop/src/assets/brenda-logo.png`
  - `desktop/src/assets/brenda-mark.png`
  - `desktop/src-tauri/icons/icon.png`
- **UI Reference:** `desktop/src/index.html` + `desktop/src/styles.css` + `desktop/src/reui-shell.css` (collapsible left rail + split workspace / Action Chat). Experimental prototypes (`brenda-app-shell.html`, `reui-app-shell.html`) are excluded.

## Music & Sound Design
- **Tempo & Key:** `120 BPM` in D minor (harmonic minor cinematic synth pad, driving sub-bass pulse, crisp electronic percussion, and subtle riser/impact transitions locked to the scene cuts).
- **Mix:** Effects sit softly under the music; sharp cut impacts at `2.8s`, `6.0s`, `10.5s`, `14.5s`, and `18.5s`, with soft UI ticks on badge/metric pop-ins.

## Scene-by-Scene Storyboard (22.0s / 660 frames @ 30fps)

| # | Time | Frames | Scene | Visual & Copy |
|---|---|---|---|---|
| 1 | `0.0s – 2.8s` | `0 – 83` | **Hook — The Problem** | Chaotic cloud AI prompt-injection card: untrusted retrieved text triggering an unverified write action with coral `#f09695` warning pulse. Copy: *"Cloud AI scatters your data. Unchecked agents mutate it."* Hard cut at `2.8s` to `#13141a`. |
| 2 | `2.8s – 6.0s` | `84 – 179` | **Reveal — Brenda v1.0.0** | Snap in `brenda-mark.png` + `brenda-logo.png` and `127.0.0.1:18765`. Headline: **Brenda v1.0.0**. Subline: *Local-first AI workspace. Agent Security Kernel.* Badges: `MIT License` · `Tauri v2` · `Apple Silicon / Desktop`. |
| 3 | `6.0s – 10.5s` | `180 – 314` | **Beat 1 — Agent Security Kernel** | Untrusted `rag_retrieved` / `web_fetched` write attempt hits kernel → snaps coral `#f09695`: `403 TAINT_VIOLATION` → SHA-256 2-phase confirmation → drift triggers `409 CONFIRM_CONFLICT` → approved write turns mint `#94dec6`. Big mono receipt: **`50/50`** attack cases blocked (`evals/bench_security.py`). |
| 4 | `10.5s – 14.5s` | `315 – 434` | **Beat 2 — Brain (Hybrid RAG + SQL)** | `.pdf / .docx / .csv / .md` → SQLite FTS5 + ChromaDB → cross-encoder reranking → grounded `[Source: ...]` citation answer. Proof strip: **`95.0%`** Recall@5 · **`94.0%`** correctness · **`100%`** refusal accuracy · **`465 ms`** median tool routing. |
| 5 | `14.5s – 18.5s` | `435 – 554` | **Beat 3 — One Local Workspace** | Rhythmic montage of `desktop/src/index.html` collapsible left rail + `@brain`, `@draft`, `@ledger`, `@dag`, `@image`: `Draft` (rich docs) · `Ledger` (NL-to-SQL tables) · `DAG Engine` (human-gated workflows) · `Site Architect` (React 19 + Tailwind v4). Bottom receipt: `1,116 RAG ops · 30m soak · 0 errors · +120 MB delta (M4 16GB)`. |
| 6 | `18.5s – 22.0s` | `555 – 659` | **Outro / CTA** | Clean `#13141a` canvas with `brenda-logo.png`. Headline: *Your files. Your models. Your rules.* CTA: `<YOUR_REPO_URL>`. Mono footer: `MIT · Local-first · Tested on Apple M4 16GB`. |

## Safety & Hygiene
- No `backend/data/*.db`, `*.log`, `.env`, `.env.example`, or `FINCH_SESSION_TOKEN` references are read or rendered.
- No `README.md` screenshot placeholder text is included.
- No unverified claims (Site Architect `10/10` omitted as requested).
- Frame `0` (`brag.jpg` poster) will be replaced with the strongest settled frame from Scene 2 (Reveal) so the video thumbnail is sharp and high-contrast before playback.
