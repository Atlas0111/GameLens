# Phase 0C increment 6 — bounded warehouse vertical slice

Baseline PR #5 merged at 6919e3f; main CI 46406859323 passed. Event evidence: 300 accounts, 13,145 events, 1,741 sessions, 87 settlements, 13 full refunds, 30,044 cents net receipts over the whole stream.

E02 sensitivity: May 15 64.52%/62.56%, May 24 73.34%/71.61%, May 31 78.86%/77.59%, June 15 87.48%/86.45%. Last option has 2,023/2,000 E02–E03 overlapping players. Retain candidate hold; do not modify original protocol, MDE or select a window before cross-layer design review.

## Pipeline
Isolated pilot JSONL -> DuckDB raw -> dbt staging -> player/session/purchase/posting -> four marts. Business as-of Feb 21 inclusive; ingestion cutoff Feb 23 exclusive allows late heartbeat intervals to be clipped retrospectively at UTC midnight. This differs from entire-stream event evidence. UTC time zone explicitly set. No complete D30 cohort, rolling D7–D30 null. Same logical candidate mart keys; bounded columns, not canonical physical models. Payment posting is a private pilot relation, not a new core-table claim.

CI builds the same input once and again in two batches plus 50 exact duplicates; compare all nine model outputs, then reconcile daily KPIs, exact retention, player spine and duration against independent Python reference. dbt tests cover identities, player-day grain, maturity and financial reconciliation. Raw and DB remain ignored and private; only aggregate evidence artifact. No incremental update algorithm, full canonical model suite, production export or freeze. 
