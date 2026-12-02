# ADR-0005 — Compact native BI and web-first presentation

Status: accepted scope decision, 2026-12-01. Owner confirmed the proposed one-report approach in project conversation. Implementation and formal acceptance remain open.

## Decision
One local Power BI report with four English pages: Executive Overview, Monetization, Retention and Product Analytics. Demonstrate Power Query, star-schema relationships, guarded DAX and SQL reconciliation. Do not duplicate all 12 web domains or require Power BI Service deployment. The independent web portfolio is the primary public surface.

F07 remains open until native execution and reconciliation are recorded. The initial pilot source is isolated and private; Product Analytics uses activity proxies until verified FTUE/progression data is available. No changes to the 12 web domains, eight flagship cases, experiments, public suppression, release gates or other F01–F08 requirements.

## Consequences
Reuse current exact-grain aggregate exports. No new CI artifacts, dependencies or simulator workload. The local native report must be built/tested in Power BI Desktop; static DAX and M are not a PBIX or proof of runtime execution. Public data still requires release review.

## Presentation addendum (2026-12-02)
Owner approved a dedicated Web Power BI Showcase: reviewed public iframe if permissions and release requirements are satisfied, otherwise approved screenshots/model/DAX notes and optional reviewed report download. Default fallback-only with no published assets. Service remains optional; F07 and release gates unchanged.
