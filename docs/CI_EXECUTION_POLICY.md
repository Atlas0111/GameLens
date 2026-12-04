# CI execution policy

Effective on merge of PR #16, subject to successful CI on its final head.

- PR to main: one design job with locked dependency install (pip download cache), all existing bounded configuration, agent, acquisition, gameplay, commerce, LiveOps, experiment treatment, SQL and contract fixtures, SMOKE recruitment, event pilot, warehouse replay and BI export. No routine STANDARD recruitment sensitivity or resource timing. No arbitrary path-based skipping: cross-module regression is retained. Exact PR job name retained.
- Push to main: static design and acceptance checks plus Python source compilation, without dependency install or simulation. Main smoke is not full acceptance and cannot authorize release.
- Manual dispatch of the same design workflow: all bounded PR checks and the existing five-stage benchmark, including STANDARD recruitment and E02 sensitivity. Phase 0B feasibility remains separately manual. Full STANDARD event pipeline is not yet implemented, so manual acceptance is not full-scale production validation. Production release remains fail-closed.

Branch pushes outside main no longer trigger this workflow after the updated workflow is present on that branch. PR synchronize cancels superseded PR runs. Artifacts: private aggregate validation evidence and pilot BI export only for PR/manual; calibration/timing evidence manual only. Ground truth never uploaded. Dependency cache caches downloads, not a prevalidated environment.

Repository inspection at change time: auto-merge disabled, main branch reported unprotected; detailed branch protection endpoint inaccessible (403). Maintainer should enable required PR design check and up-to-date branch protection where supported before unattended auto-merge. Do not merge on failed/pending checks; verify current PR head and main base, no conflicts and intended diff. Keep architecture/protocol changes and release approval separate. No repository settings changed by this commit.

Stacked PRs: retarget to main and mark ready after the predecessor merges. PR edit/ready events are enabled for main-targeted validation (metadata edits can also trigger a run); concurrency cancels superseded runs. Confirm a successful run for the actual head and base before merge.

## PR #20 timeout remediation

Run 46572564704 canceled at 15 minutes during E06; E07–E12 and downstream warehouse checks were not executed. Log-derived intervals: acquisition 28.3s, gameplay 58.2s, commerce 131.6s, LiveOps 131.1s, E01 133.5s, E04 118.5s, E05 136.8s. These are observed step intervals, not isolated CPU profiles. Candidate hotspot: generic JSON Schema walks all 60 mutually exclusive event branches for every event. EventValidator dispatches by event name while retaining complete envelope, exact selected conditional and FormatChecker; unsupported schema shape/invalid discriminator falls back to reference. Core contract test runs first, checks equivalence on all event types and mutated envelopes/payloads, and prints paired validation timings. All original sample sizes, replay checks, SQL, warehouse and export steps retained. Job ceiling raised to 30 minutes as safety margin, not expected runtime; no actual savings claimed until CI evidence. No additional runners or duplicate jobs added.

## Full-horizon candidate resource policy

Regular PRs retain aggregate evidence 14 days; manual calibration 30 days, benchmark 90 days. Private BI export only on manual dispatch; generate and verify in PR but do not persist. Pre-upload allowlist and uncompressed budget: aggregate evidence 1 MB, manual calibration/benchmark 1 MB, manual BI export 2 MB. No raw event, Parquet, database, truth or latent data uploads. 500 MB user storage limit; internal 50 MB target, not account-wide measured usage. No paid runner or additional paid storage authorized. Full 300-account horizon fixture on PR, DEV and STANDARD event runs deferred until bounded-memory pipeline.

Partitioned pipeline PR: compare full 300-account logical hash with disk-backed Parquet and test smaller alternate shards. Raw files local temporary only; add partitioned_evidence.json to 1 MB aggregate allowlist. DEV/STANDARD CLI explicit local opt-in, blocked in Actions. No new dependencies or runners.

Core candidate validation reuses the 300-account temporary Parquet output in validate_partitioned_pipeline.py; no additional full simulation. Core evidence JSON only, same 1 MB and 14-day budget. Warehouse temporary DuckDB setting 512 MB, original pipeline unchanged. No new runner, dependency or raw data upload.

Analytical mart validation reuses the same temporary core warehouse in partition validation. Aggregate analytical_marts_evidence.json added to existing 1 MB/14-day allowlist. No additional full simulation, runner, package, or raw artifact.

Stacked draft: one ready main-target PR and at most three dependent drafts targeting its feature branch. Full CI is main-target only; retarget after parent merges and require exact-head successful pull_request CI. Do not treat draft status or skipped CI as validation. Batch B shares existing analytical_marts_evidence.json and storage limits.

Local scale diagnostics are explicitly local only (including SMOKE through this wrapper); hosted PR runs only focused guard tests. No changes to artifact retention or storage budget. Operator supplies wall/RSS/free-disk candidate budgets.

Inherited PR #26 SQL preflight and explicit season eligibility join. Early binding checks do not replace populated regression.

Experiment measurement draft: small constructed unit fixtures in early CI, no new simulation or artifact. Actual observed event adapters and exact elapsed-time maturity still pending. No protocol approval.

Measurement coverage draft: aggregate per-metric evidence contexts and independent comparison IDs within existing analytical_marts_evidence.json, no new artifact or simulation. Manual and PR budget gate retained. Public release stays false. Keep manual stacked branches; native GitHub stack linking changes CI semantics and needs a separate workflow/API review.

T-PUBLIC candidate suppression tests are constructed isolated retention partitions only; no public assets or new artifacts. Publication remains disabled; cross-query and temporal differencing analysis pending.

Experience observation constructed fixture tests only; no new simulator run, artifact or claim of canonical telemetry. Integrated measurement coverage unchanged until actual source integration.

## Parallel PR CI (V2 candidate)

Public repo permits standard hosted runner parallelism. Required check remains design: preflight runs all cheap contracts, SQL and fixture gates; data, experiments, legacy jobs start after preflight and retain every prior full PR command. Final always-run gate checks exact expected needs results, rejects failure/cancellation/unexpected skip, downloads exactly three same-run aggregate-only shards, validates exact 19-file union and reruns measurement coverage and final artifact budget. Shard transfer limits 600k/250k/150k bytes, total 1 MB retained one day; consolidated report remains 1 MB/14 days (at most 2 MB combined uncompressed per successful run). No raw events, databases, Parquet, latent truth or secret transfers. Manual benchmark remains complete serial path; manual unsuppressed BI export validated locally but upload disabled while repository is public. Push main remains static preflight plus final gate. No selective test skipping for PRs. Pinned download-artifact v4.3.0 SHA verified. Actual timing and artifact transport pending full CI. No formal release approval.

Routine PR combined aggregate evidence retention: 3 days (internal shards 1 day). Manual historical calibration/benchmark retention unchanged. Current acceptance audit consumes existing evidence in memory, emits a short summary, never authorizes release. See docs/CURRENT_ACCEPTANCE_AUDIT.md.
