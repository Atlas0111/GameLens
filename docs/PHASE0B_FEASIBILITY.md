# Phase 0B — Technical Feasibility and Contract Review (v0.2.0)

This package extends v0.1.0 without changing the agreed business scope. It is not a frozen specification or a production release. Preserve the 15 SP documents; where this document conflicts with older draft text, apply the explicit revisions below. No real user records are included.

## Decisions and evidence
- Codespaces is the primary developer environment; CPython 3.12 and Node 22 are candidates. `.devcontainer/devcontainer.json` bootstraps a virtual environment. Direct dependency versions and action references are specified; full transitive locks and container digests remain open.
- GitHub Actions performs SMOKE validation for PRs/pushes; manual feasibility runs STANDARD plus actual DuckDB and a minimal dbt adapter connectivity test. Production release remains fail-closed. No Cloudflare credentials are required now. Pages Direct Upload remains the selected release mechanism.
- Added 40 physical core candidate field sets and 19 mart slice policies. These are draft field inventories, not executable warehouse definitions. Nullability, FKs, source mapping, mart physical fields and full SQL still require approval. Key namespace is universe_id; experiment assignment is one row per universe/experiment/unit. Protocol changes after enrollment require a new experiment ID.
- Event assignment must distinguish player versus server; server assignment has no player or session ID. Exposure is still player-level and links to the assigned unit. This is a draft v1 schema revision before any canonical events exist; no migrated dataset is claimed. Non-assignment events require player ID. Platform/region/version can be null pending event-level source rules.
- Query policy: export explicit slices; do not combine distinct counts, quantiles, ratios or interval estimates. No raw player-level or latent state in public assets. All-period versus filtered values need separate computations or safe sufficient statistics. Native query and export contracts remain incomplete.
- 119 metric definitions retained. 13 have bounded SQLite fixture mappings; none have production SQL validated. Remaining 106 need exact physical inputs, window and SQL. `metric_implementation_status.json` is the authoritative completion inventory, not an implementation registry.

## Recruitment pilot
`pilot/recruitment.py` uses an intentionally simplified, vectorized player-day proxy over the original 731-day calendar. Daily latent trait activity, last activity, progression, purchase/store and guild states drive eligibility. Eligibility is frozen before the day's state update; counts are deduplicated across recruitment windows. The random stream is deterministic for a fixed numpy/runtime/config/seed but is not the final keyed simulator. No real experiment interventions, ledger transactions, telemetry, outcomes, effect recovery or guardrail power are generated. This is not a benchmark for event generation or warehouse costs. All inputs are hypotheses, not industry rates.

The original protocol SD/baseline, MDE, alpha and ICC are retained for planning. Approximate power uses a normal two-sided test with baseline variance, or continuous SD. Cluster effective n per arm = (sum m)^2 / [(1-ICC)sum m + ICC sum(m^2)], accounting for unequal realized sizes but not finite-cluster t critical values, stratified assignment or inference. Player plans must meet both power and registered iid target per arm. E01 is insufficient for both tested seeds. Do not tune the seed or choose a convenient MDE. First candidate remedy: extend E01 enrollment by two weeks within S02, after checking E02 layer interaction, maturity and design integrity; alternatively prospectively revise registration assumptions or MDE for business reasons. No protocol changed in this package. E04/E05 and E06 also require cross-layer collision review. All experiments require a full pilot of outcome and guardrail variance, actual cluster ICC and exposure/contamination. Proxy power is not protocol approval.

## Known upstream contract gaps to close
- Commerce: add stable payment_attempt_id across checkout/settlement/failure; distinct order vs attempt and fee correction semantics; currency and per-market pricing history. Finance fixtures use posted adjustments and signed net reversals; refund-only days may be negative.
- Social: resolve party/mission deduplication; membership intervals and server consistency; distinguish accepted friend interactions and invitations.
- Economy: opening balances, signed adjustments, item identity and version, reward entitlement linkage. No cross-currency sum.
- Feedback: survey invitation/submission join key, sampling window and consent; install to account attribution and notification opt-out history.
- Activity: define session qualification, foreground duration, cross-midnight split, all UTC dates and maturity cutoffs. E01/02 assignment-anchored retention differs from registration retention; separate outcome contract required. Freeze exact eligible denominator before randomization.
- Calendar: define pre-treatment scenario rollout and cohort enrollment timing; operational experiment effects cannot be inferred from proxy counts.

## How to run in Codespaces
Open private repo -> Code -> Codespaces -> Create codespace on review branch. After creation:
```
source .venv/bin/activate
make validate
make pilot
make standard
make engine
```
`make engine` installs candidate engine pins and runs DuckDB fixtures plus a minimal dbt adapter test (not business transformations). If dependency resolution fails, record the failure and choose compatible versions via ADR. Do not change release status. The manual Actions feasibility workflow uses the same pilot; compare result counts to evidence for seed 202601, excluding runtime differences. Stop unused codespaces. Check Actions usage before larger jobs.

## Gate status
F01 scope accepted; specific pilot assumptions not calibrated. F02 partial (physical core candidate and limited query/SQL evidence). F03 partial (recruitment proxy only). F04 partial (planning sensitivity only; E01 insufficient). F05 partial (direct pins and SHA refs, no full lock/CI benchmark). F06 open (remote repo and Pages not configured here). F07 open (Power BI Desktop environment/export not verified). F08 open. Do not tag architecture v1.0.0 or deploy. The next increment must close physical mart contracts and metric SQL, validate full simulator feasibility, then resolve experimental and infrastructure gates.

## References
- https://docs.github.com/en/codespaces/setting-up-your-project-for-codespaces/adding-a-dev-container-configuration/setting-up-your-python-project-for-codespaces
- https://developers.cloudflare.com/pages/how-to/use-direct-upload-with-continuous-integration/
