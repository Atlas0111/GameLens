# Phase 0 Gate — Review Candidate
## Completed in this package
15 foundational specifications, 12 domain definitions, 8 case designs, 12 experiment draft protocols, 6 analytical designs, 16 business scenarios, 40 core logical tables, 19 logical marts, machine-readable events/metrics and traceability. Static validation script and a fail-closed release workflow. These are design artifacts, not operational analytical results.

## Open before formal freeze
| Gate | Requirement | Status |
|---|---|---|
| F01 | User review of scope and candidate game mechanics | Pending review |
| F02 | Resolve event field semantics, exact per-mart physical columns, filter cube/query contract and full metric numerator/denominator SQL mapping | Open |
| F03 | Pilot simulator calibration: event throughput, baseline engagement/spend/retention distributions, server and experiment eligibility counts | Open |
| F04 | Confirm experiment windows, actual cluster size/ICC, power, guardrail inference, and predeclare unit-level estimands | Open |
| F05 | Lock dependency versions, action SHAs and benchmark CI budget | Open |
| F06 | Establish private repo access, Pages project and appropriate secrets/environment protection | Open |
| F07 | Power BI environment and extract feasibility | Open |
| F08 | Sign off ADRs, requirement coverage and acceptance fixtures | Open |

Do not equate document count or passing static references with semantic completeness. Pilot implementation is a bounded Phase 0 technical spike, not full business development. No architecture freeze tag or production deployment before open gates resolved or explicit scope changes approved. All remaining assumptions are versioned rather than silently patched.

## v0.2.0 update
See `PHASE0B_FEASIBILITY.md` for partial gate progress and two STANDARD recruitment proxy runs. No open gate is represented as passed merely from a proxy or fixture. F01 agreed scope; detailed candidate assumptions still open. F02–F05 partially addressed. F06–F08 remain open. Release remains blocked.

## Phase 0C review update
See `PHASE0C_ACCEPTANCE_REVIEW.md` and `contracts/phase0_acceptance.json` for verified pilot evidence and current per-gate blockers. Original gate requirements remain in force; no formal freeze, Phase 1 entry or release approval.

## Native BI scope update (2026-12-01)
ADR-0005 narrows F07 to one four-page local report and SQL reconciliation; F07 remains open. Web remains the primary public surface. All other gates remain unchanged.
