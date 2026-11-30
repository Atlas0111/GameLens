#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-pilot.txt
.venv/bin/python scripts/validate_design.py
.venv/bin/python pilot/sql_checks.py
