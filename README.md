# GameLens — Game Product & Commercial Intelligence

**Phase 0C technical pilot | v0.3.0-review | Formal freeze blocked**

Independent English-language game analytics portfolio. Project Aether is a fictional cross-platform F2P live-service RPG. All game data is synthetic; no Virtuos or FUN1 private records are used. No game client or live service is built.

## Start here
- [Product blueprint](docs/SP01_master_blueprint.md)
- [Phase 0C acceptance review](docs/PHASE0C_ACCEPTANCE_REVIEW.md)
- [Formal gate requirements](docs/PHASE0_GATE.md)
- Machine-readable contracts and configuration: `contracts/`, `config/`.

## Scope
12 business domains, 8 flagship cases, 12 experiments, 6 analytical capabilities, 5 research directions, 40 core logical tables, 19 marts, 119 metric candidates, 60 events and 15 foundational specifications. No role-based navigation.

## Verified pilot
300-account event simulator, 9-model DuckDB/dbt warehouse slice, exact replay/rebuild checks, 5 private BI export query shapes, recruitment proxy at 100k accounts and a 70-package Linux Python version lock. These are isolated pilot artifacts, not the full canonical dataset or production results. See acceptance review for evidence and limitations.

## Reproduce the bounded pipeline
Linux CPython 3.12.16, clean virtual environment:
```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-phase0c.lock
python scripts/validate_dependency_lock.py
python scripts/validate_design.py
python scripts/validate_phase0_acceptance.py
python scripts/benchmark_phase0c.py
```
The benchmark generates private outputs under ignored `build/`. CI also runs all design and fixture checks. Codespaces portability of the new lock has not been independently verified.

## Current status
Formal freeze and formal Phase 1 entry remain blocked under F01–F08. Full simulator, canonical warehouse, full metric SQL, experiment inference, Power BI, frontend and deployment remain unfinished. GitHub Actions computes private outputs; Cloudflare Pages is the intended host for reviewed static public assets only. Production release remains fail-closed.
