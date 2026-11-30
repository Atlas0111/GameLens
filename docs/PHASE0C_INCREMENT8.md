# Phase 0C increment 8 — runtime reproducibility and bounded resource benchmark

PR #7 merged at 38946a3; main CI 46410082098 passed. Verified export: 5 assets, 741 rows, 106,839 bytes excluding manifest; 300 distinct active players vs 1,815 active player-days. Do not sum DAU to obtain period users.

## Observed lock candidate
Extracted final versions from the two "Successfully installed" records in job 141818408857, preserving the second install's python-dateutil 2.9.0.post0 rather than the initial 4.0.0. 70 observed package versions, Python 3.12.16. CI now installs them together in an isolated virtual environment and validates exact runtime package versions (excluding build tools) and pip check. This is a version lock, not a hash lock; source/wheel provenance, installer, runner/container digest, Windows/Codespaces portability and future frontend dependencies remain open. If the observed log omitted a needed package, the clean environment validation must fail rather than silently claiming reproducibility. Existing direct requirement files retained as input inventory, not authoritative CI resolution.

## Resource measurement
GNU time wall and peak RSS per stage, file sizes and runner metadata. Candidate limits: recruitment 120s, E02 sensitivity 180s, event 120s, warehouse replay 240s, export 60s, 2 GiB peak RSS per stage. CI timeout 15 min includes installation and overhead. Limits are engineering proposals, not account quota or SLA. No full STANDARD event generation or warehouse benchmark; no linear runtime extrapolation. 100k recruitment remains vectorized proxy. Data and evidence private; no deploy.

## Scope and next gate
Dependency and budget verification runs in CI; do not mark passed until log evidence. Actual account billing/quota, full canonical pipeline, all metric SQL, full experiment inference, E02 overlap, Power BI and Cloudflare remain unresolved. Freeze review must distinguish verified design baseline from unresolved formal F01–F08 gates.
