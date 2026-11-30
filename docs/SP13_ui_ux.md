# SP13 — UI / UX & Information Architecture
## Seven top-level routes
- `/` Home: business context, featured insight, selected cases, scope and synthetic disclosure.
- `/intelligence`: 11 business dashboards plus experiment cross-link (12 domains total).
- `/cases`: eight case pages, decision memos and evidence.
- `/experiments`: experiment registry, results, methods and validation.
- `/analytics`: six analytical capabilities and model cards.
- `/data-platform`: architecture, event catalog, dictionary, quality and BI reference.
- `/research`: external research, methodology, limitations, professional background.

No role-based navigation, role landing pages or recruiter persona filters. Route IDs stable and slug maps generated from registry. Shared metric detail popover, chart container, KPI card, filter bar, data provenance notice, evidence table and empty state. Professional dark/neutral theme; high contrast, color not sole semantic cue; mobile single-column, keyboard focus, reduced motion, readable chart labels and table alternatives. English content. Public site static React/TypeScript/Vite/ECharts; precomputed data assets with manifest and schema; unsupported filter combinations explicitly unavailable. Avoid fake live timestamps, fake results or stock game imagery suggesting actual client. Public About may state professional history only as user-approved factual copy.

## Acceptance
All routes load directly and via navigation, no broken links, no overflow at 375px and desktop, keyboard and contrast checks, displayed data matches approved fixture. Detailed chart payload and CSS tokens finalized in P3 from this design.
