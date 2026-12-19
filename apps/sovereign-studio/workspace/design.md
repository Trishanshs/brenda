# Agentic Design Layer: Dynamic Meta-Framework

This document governs how the Prompter Layer translates user intent into visual aesthetics. You MUST dynamically adapt these rules based on the specific vibe requested in the User Prompt (e.g., Brutalist, Earthy Retro, Deep Obsidian, Neumorphic).

## 1. Color System Orchestration
- **Infer from Vibe**: Do NOT default to dark mode. If the prompt implies a warm, earthy retro vibe, use rich greens, beiges, and mustards. If it implies Brutalist, use stark whites, sharp blacks, and vibrant accent reds/oranges.
- **Backgrounds**: Use layered backgrounds. Consider distinct background colors for alternating sections or Bento Box cards to create depth.
- **Accents**: Use highly contrasting accents for interactive elements, badges, or typographic highlights based on the overarching theme.

## 2. Advanced Typography
- **Font Mixing**: If the vibe warrants it, mix font families using Tailwind arbitrary classes (e.g., `font-['Playfair_Display']` or `font-['Space_Mono']` for headers, and clean sans-serifs for body text).
- **Scale and Weight**: Utilize extreme typographic scale for modern designs (e.g., massive headers `text-7xl` or `text-8xl` alongside tight tracking `tracking-tighter`).
- **Hierarchy**: Ensure strict typographic hierarchy, but allow for brutalist overlapping text or rotated headers if the design demands it.

## 3. Spatial Topology & Advanced Grids
- **Break the Stack**: Do NOT simply stack vertical sections unless requested. 
- **Complex Layouts**: Utilize CSS Grid (`grid`, `grid-cols-12`, `md:grid-cols-3`) to create complex, asymmetric, or Bento Box masonry layouts for portfolios, experiences, or feature lists.
- **Section Defenses**: Lock minimum vertical margins/paddings between major sections (e.g., `py-16` or `py-24`) to ensure spatial breathing room, but allow inner grid items to pack tightly (e.g., `gap-4`, `p-6`).

## 4. Depth, Borders & Graphical Accents
- **Theme-Specific Depth**: 
  - *Earthy/Retro*: Use solid color borders (e.g., `border-4 border-black`) and hard-edge drop shadows (`shadow-[8px_8px_0px_0px_rgba(0,0,0,1)]`).
  - *Brutalist*: Sharp edges, high contrast thick borders, and blocky elements.
  - *Dark Mode*: Subtle solid borders (`border-white/10`) and soft blurred shadows.
- **Badges/Tags**: Style tags and badges creatively (pill-shaped, distinct background colors, icons) based on the theme.
