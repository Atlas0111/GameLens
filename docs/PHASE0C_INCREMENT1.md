# Phase 0C — Increment 1: measurement contract candidates

Scope: 4 of 19 physical mart candidates and 24 of 119 calculation candidates, no scope expansion. Existing logical registries remain authoritative for IDs and business definitions. Review proposed explicit window/grain decisions before freeze.

- Player-day spine includes registered inactive accounts; sessions attributed by start day, foreground seconds split by UTC day; distinct players recomputed over requested window.
- Retention maturity uses inclusive complete UTC as_of, excludes immature registrations; rolling D7–D30 distinct across full window.
- Finance postings attributed to original order market/platform, dated by settlement or adjustment; no cross-currency sum. Refund-only days preserved.
- Executive is all-only and daily; zero-denominator ARPDAU is null. All four marts private until explicit export.

## Acceptance and limitations
New bounded fixture uses existing synthetic source fixture and a 10-day calendar; validates 10 cases in SQLite and DuckDB. Does not yet implement full physical marts, foreground interval splitting, refund attribution, all retention ages, incremental replay, or 24 executable production metric queries. No status promotions in original metric implementation registry. Full activity qualification event allowlist, currency normalization, complete day watermark, identity history and physical source semantics remain open. Remaining 15 marts and 95 calculation candidates are pending. No architecture freeze or production deployment.

## CI
SQLite fixture in push/PR CI. DuckDB fixture in manual feasibility. Review actual results before merging. No production release changes.
