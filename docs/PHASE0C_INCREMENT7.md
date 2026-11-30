# Phase 0C increment 7 — static BI export pilot

Baseline PR #6 merged at 6c1cd9f; main CI 46408257652 passed. Two dbt builds each PASS=20, no warnings/errors. 13,145 unique raw events, 300 players, 5,403 player-days, 21 executive dates, 29,638 cents net receipts and 312,660 foreground seconds through Feb 21. Full vs two-batch rebuild including 50 exact repeats matched all nine relations.

## Query decisions
Five fixed query shapes, explicit region semantics (registration region for activity/retention versus settlement market for commerce), daily executive all-only, exact approved period activity, daily revenue market/platform, and mature cohort retention. No browser recomposition of distinct counts or ratios. Arbitrary date ranges, cross-domain filters, and other metrics unavailable until their query shape is approved. D30 rows are null in this pilot. Monetary values retain minor units and ratios retain raw fractions. This is an intentionally narrow subset of the 119 metrics.

## Evidence and privacy
Private CI export from read-only isolated DuckDB, exact allowlist of fields/files, no player/session/order identifiers or raw rows, manifest with SHA256, byte size, row counts, source commit, contract and source evidence hashes. Repeat export must be byte reproducible for the same inputs and commit. Validate business identities and reject unsupported lookup. This is not a statistical disclosure control design for real data; the data is entirely synthetic. No production deployment or UI code. Assets kept under ignored build path, only private CI artifact. Release gate remains blocked. E02 and remaining experiment gates still open.
