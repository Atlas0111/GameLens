# CI execution policy

Effective on merge of PR #16, subject to successful CI on its final head.

- PR to main: one design job with locked dependency install (pip download cache), all existing bounded configuration, agent, acquisition, gameplay, commerce, LiveOps, experiment treatment, SQL and contract fixtures, SMOKE recruitment, event pilot, warehouse replay and BI export. No routine STANDARD recruitment sensitivity or resource timing. No arbitrary path-based skipping: cross-module regression is retained. Exact PR job name retained.
- Push to main: static design and acceptance checks plus Python source compilation, without dependency install or simulation. Main smoke is not full acceptance and cannot authorize release.
- Manual dispatch of the same design workflow: all bounded PR checks and the existing five-stage benchmark, including STANDARD recruitment and E02 sensitivity. Phase 0B feasibility remains separately manual. Full STANDARD event pipeline is not yet implemented, so manual acceptance is not full-scale production validation. Production release remains fail-closed.

Branch pushes outside main no longer trigger this workflow after the updated workflow is present on that branch. PR synchronize cancels superseded PR runs. Artifacts: private aggregate validation evidence and pilot BI export only for PR/manual; calibration/timing evidence manual only. Ground truth never uploaded. Dependency cache caches downloads, not a prevalidated environment.

Repository inspection at change time: auto-merge disabled, main branch reported unprotected; detailed branch protection endpoint inaccessible (403). Maintainer should enable required PR design check and up-to-date branch protection where supported before unattended auto-merge. Do not merge on failed/pending checks; verify current PR head and main base, no conflicts and intended diff. Keep architecture/protocol changes and release approval separate. No repository settings changed by this commit.

Stacked PRs: retarget to main and mark ready after the predecessor merges. PR edit/ready events are enabled for main-targeted validation (metadata edits can also trigger a run); concurrency cancels superseded runs. Confirm a successful run for the actual head and base before merge.
