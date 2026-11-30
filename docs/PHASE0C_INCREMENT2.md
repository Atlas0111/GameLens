# Phase 0C increment 2 — candidate measurement coverage

PR #1 merged at 703d6b1; main CI passed (run 46400592249). This increment extends the same contract registries, rather than creating competing copies.

## Delivery
- 19/19 physical mart candidates, 119/119 calculation candidates; 15 additional private-support requirements (not new public domains or canonical fact tables).
- 8 bounded SQLite checks: distinct payers, SKU share, ARPPU, mature funnel, cooperative mission dedupe, asset snapshot, ITT including zero outcomes, exposure denominator.
- Existing 10 slice checks retained; full coverage checked in CI.

## Decisions requiring review
Calendar-day retention vs elapsed-hour eligibility windows are explicit. One first eligible anchor per account per selected window where repeated anchors would bias denominators. Revenue on posting date; cohorts use registration or install age explicitly; cost is never summed over repeated age rows. Percentiles, distinct counts, survival and experiment inference require private detail, not exported sums. All denominator-zero results are null; unknown source data is not zero.

## Open limitations
These are calculation specifications, not executable SQL for all 119 metrics. Private-support schemas, sources and keys must be reconciled into physical models; the logical parent list is preserved as-is and additional required upstream sources are explicitly listed. Missing event semantics (checkout linkage, reward entitlement IDs, survey invitation, upgrade requests, party mission identity, feature eligibility) remain open. Exact as-of timestamp and elapsed-window maturity rules, all export query shapes, production SQL, and full pipeline validation remain open. E01, full experiment protocol and simulator calibration unchanged. No freeze or deployment. Existing metric implementation status registry not promoted.
