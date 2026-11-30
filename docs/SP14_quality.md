# SP14 — Verification & Validation
## Mandatory gates (planned unless stated)
| ID | Gate | Evidence / pass criterion |
|---|---|---|
| T-DESIGN | Registry structure | Counts, unique IDs, references, experiment time bounds, case linkage; executable now |
| T-SCHEMA | Event schemas | Valid/invalid fixture per event; quarantine conflict |
| T-TIME | Chronology | No invalid event order, mature windows, valid intervals |
| T-KEY | Warehouse integrity | No duplicate keys or orphan FKs |
| T-LEDGER | Currency/item and payment reconciliation | Exact integer reconciliation, no negative balances |
| T-REPLAY | Incremental vs full refresh | Identical sorted logical hashes on replay and late-event fixture |
| T-MET | Metrics | Independent hand-calculated and SQLite checks, denominator zero/null, slice tests |
| T-CASE | Case reproduction | Same release ID, chart/result payload consistent with queries, no stale evidence |
| T-EXP | Experiment validity | A/A, SRM, exposure and maturity, Monte Carlo bias/coverage/power with documented tolerance |
| T-ML | Modeling | Temporal split, no leakage, baseline, calibration/error and uncertainty |
| T-PUBLIC | Export | Allowlist only, no raw rows/IDs/secrets/latent traits, suppress small cells (<20) and complementary suppression where needed |
| T-UI | Browser | Direct routes, filters, null state, chart-to-data equality, keyboard/mobile |
| T-PERF | Performance | Pilot benchmark CPU/RAM/storage/Actions quota; target budgets before freeze |
| T-DEPLOY | Deployment | Artifact checksum, preview smoke, production smoke, rollback rehearsal |

A failed mandatory pre-deploy gate blocks release. Post-deploy smoke failure triggers incident and restore previous verified artifact; does not retroactively prevent upload. Validate artifacts not just source. Test fixture ID in traceability is planned, not implemented merely by listing it. No production release until every mandatory test has evidence and explicit approval.
