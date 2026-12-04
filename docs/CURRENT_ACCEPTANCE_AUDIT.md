# Current technical evidence and remaining gate work

Baseline checked: PR #62 head `436453e99e40c8bdc3941bbaee53db24d3c50fa4`, [CI 47310700654](https://github.com/Atlas0111/GameLens/actions/runs/47310700654), 2026-12-04. All five required PR jobs succeeded; manual regression was skipped. This is an evidence update, not replacement of the signed-off baseline or formal approval. `contracts/phase0_acceptance.json` remains unchanged; no gate is formally closed.

| Gate | Current candidate progress | Next closure requirement |
| --- | --- | --- |
| F01 | Compiled mechanics and 12 dimensions validated by configuration checks. | Owner review of versioned mechanics, SKU/reward/unlock catalogs and calendar. |
| F02 | 109/119 executed in one or more evidence contexts, 107 non-null, 77 independently compared; 99 SQL IDs, 10 separate-context IDs, 10 not executed. D7 disclosure candidate only. | Finish missing metrics, independent comparisons and field/temporal mapping; approve public query scopes and cross-release disclosure review. |
| F03 | Integrated 300-account full calendar and partitioned Parquet equivalence; bounded SMOKE, not a 5k/100k benchmark. | Run opt-in DEV and STANDARD representative workloads with resource/calibration budgets, replay/late arrivals. |
| F04 | 12 registered protocols, 2 observed inference reports, no eligible ship decisions. | Resolve E02 overlap, E01 extension, E11 estimand, prospective guardrail power and interaction review. |
| F05 | Python lock, npm lock and static build gate; PR evidence bounded at 1 MB. | Portable/hash-locked environments, actual quotas and representative workload measurements. |
| F06 | Design-only static module/file allowlist and disclosure audit passed. Manifest in subsequent PR, no deploy. | Actual Direct Upload project/environment, protected authorization, browser/deployment smoke and rollback rehearsal. |
| F07 | 741 pilot rows, 2,775 Python reference measure cells, 5 ordered FTUE steps and 90 level/version rows validated. | One four-page local report opens/refreshes in Desktop; reconcile actual M, model, DAX and visuals. |
| F08 | Eight candidate cases / 40 generated files, no full delivery accepted; current approval baseline kept separate. | Review remaining ADRs, record owner decisions and close/revise gates explicitly. |

CI `scripts/audit_current_acceptance.py` independently cross-checks current collected aggregate evidence, reuses all prior validators, and emits only a bounded summary. No extra simulation, dependency, uploaded file or gate waiver. It distinguishes execution coverage, formal acceptance and release readiness. The next technical work should prioritize source/metric coverage and experiment protocol blockers over adding more dashboard shells. The next environment-dependent work is the local scale benchmark and native Desktop validation; do not trigger large workloads by default.

Routine PR combined aggregate evidence retention is reduced from 14 to 3 days. Internal transfer shards remain one day; intentional manually requested historical calibration and benchmark retention is unchanged. Repository is public at present: aggregate CI logs/artifacts should not be treated as access-controlled private storage. Do not upload private row-level data or native report files.

Next candidate increment: fifteen independent fact-level references; see `docs/INDEPENDENT_FACT_RECONCILIATION.md`. Expected coverage gains are conditional on CI, not a replacement for the verified baseline above.
