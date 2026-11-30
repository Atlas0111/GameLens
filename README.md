# GameLens — Game Product & Commercial Intelligence

**Phase 0B feasibility candidate | v0.2.0 | 2026-11-30**

Independent, English-language game analytics portfolio. Project Aether is a fictional cross-platform F2P live-service RPG. All canonical player data and experimental results will be synthetic. No Virtuos or FUN1 private records are used. No game client or live service is built.

## Start here
1. Read `docs/SP01_master_blueprint.md` and `docs/PHASE0_GATE.md`.
2. Review SP02–SP15 and machine-readable `contracts/` and `config/`.
3. Run `python scripts/validate_design.py` (standard library only).
4. Initialize a new private GitHub repository. Push the files on a review branch; enable Actions. See `docs/SP15_build_release.md`.
5. Resolve open architecture decisions before marking Phase 0 frozen. No production deployment is enabled in this package.

## Status
Design registries, static checks, recruitment proxy and bounded SQLite fixtures are implemented. Full simulator, production dbt SQL, metric computation, Power BI reports, web application, experiment results and deployment are not implemented. The production release workflow is deliberately fail-closed. No claimed real commercial impact.

## Scope
12 domains, 8 flagship cases, 12 experiment protocols, 6 analytical capabilities, 5 external research topics, 40 core logical tables, 19 marts, 100+ metric definitions, 15 foundational specifications. No role-based navigation. GitHub Actions computes private outputs; Cloudflare Pages hosts reviewed static public assets only.

## Phase 0B
Read [technical feasibility and open gates](docs/PHASE0B_FEASIBILITY.md). Codespaces bootstraps the pilot environment; run `make validate`, `make pilot`, `make standard` and optionally `make engine`. See `evidence/` for local results. Production remains blocked.
