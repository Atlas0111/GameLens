# SP15 — Build, Release & Infrastructure
## GitHub / Cloudflare decisions
Private GameLens monorepo, main protected where account supports it, short-lived feature branches, PR review; no long-lived develop. GitHub Actions on Linux CPython 3.12 and Node candidate LTS; resolve exact versions with lockfiles and dependency review. Cloudflare Pages Direct Upload using locked Wrangler CLI. Create separate Direct Upload project in Cloudflare dashboard, configure main as production branch. GitHub official security guidance: pin third-party actions to full commit SHAs, least privilege, separate credentials, never run untrusted PR code with secrets. Current Phase 0 CI uses only design validation; release is deliberately blocked.

## Eight workflow responsibilities
ci = fast contracts and unit tests; data-pipeline = simulation/dbt; data-quality = reconciliation; analytics = cases/experiments/models; preview = trusted same-repo branch manual deployment; release = complete verified artifact; regression = scheduled/manual full suite; rollback = redeploy retained known-good artifact. Use reusable workflows later. Path filtering must never bypass mandatory release validation. Preview is public unless configured access control; never upload private data. No `pull_request_target` execution of untrusted code.

## Release sequence
Validate -> simulate -> transform -> reconcile -> analyze -> export allowlisted data -> frontend build -> browser/privacy tests -> package immutable static artifact + SHA256 manifest -> review -> deploy exact checked artifact -> smoke on deployment URL and production domain. Record commit SHA, lock/config/schema/metric versions, seed/profile, as_of, row counts, artifact checksum, evidence and deployment ID. Preserve previous artifact outside expiring CI retention or maintain verified recovery path. Rollback redeploy exact known-good artifact with checksum; smoke both targets.

## Configuration
GitHub environment `production` with `CLOUDFLARE_API_TOKEN` secret and `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_PROJECT_NAME` variables; separate preview environment credentials as appropriate. Minimum Pages deployment scope, rotate token, no credentials in logs. Required review gates depend on GitHub plan. Manual release on main only, concurrency group production, cancel-in-progress false. Never pass secrets to PR jobs. Cloudflare project name availability and account access are not verified. Future deploy command (from locked install): `npx --no-install wrangler pages deploy frontend/dist --project-name="$CLOUDFLARE_PROJECT_NAME" --branch=main` with Cloudflare account/token env.

## Build budgets and reuse
SMOKE/DEV on PR, STANDARD on release, STRESS manual. Content fingerprint includes source, config, upstream artifact hashes, dependency locks and schema version; reuse only matching verified artifact. Frontend-only changes reuse data if manifest matches; no stale published values. Phase 0 pilot measures actual event volume and runtime; target release within available account quota, not an SLA. Raw/generated databases stay git-ignored, private CI artifacts restricted; never include in Pages directory.

## Setup commands
Create empty private repo via GitHub UI; from extracted folder `git init -b main`, `git add .`, `git commit -m "Phase 0 design baseline candidate"`, `git remote add origin <your-repository-url>`, `git push -u origin main`. Verify CI status. Do not configure production credentials until release implementation has passed gates. Do not create Pages project in Git Integration mode if using Direct Upload.

## Verified references
- https://developers.cloudflare.com/pages/get-started/direct-upload/
- https://developers.cloudflare.com/pages/how-to/use-direct-upload-with-continuous-integration/
- https://docs.github.com/en/actions/reference/security/secure-use

## Phase 0B infrastructure additions
Codespaces is the primary development environment. `.devcontainer/devcontainer.json`, `scripts/bootstrap.sh`, `Makefile` and pinned-action CI now share a minimal validation path. `feasibility.yml` is manually triggered and exercises candidate DuckDB/dbt versions and STANDARD recruitment. No production deployment is enabled. Full version locks, actual cloud execution and quotas remain unverified. See PHASE0B_FEASIBILITY.md for exact commands.
