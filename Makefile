PYTHON ?= .venv/bin/python
.PHONY: validate pilot standard engine
validate:
	$(PYTHON) scripts/validate_design.py
	$(PYTHON) pilot/sql_checks.py
	$(PYTHON) scripts/validate_phase0b.py
pilot:
	$(PYTHON) pilot/recruitment.py --profile DEV
standard:
	$(PYTHON) pilot/recruitment.py --profile STANDARD
engine:
	$(PYTHON) -m pip install -r requirements-engine.txt
	$(PYTHON) pilot/sql_checks.py --engine duckdb
	mkdir -p build/phase0b
	GAMELENS_PILOT_DB="$(CURDIR)/build/phase0b/dbt.duckdb" .venv/bin/dbt build --project-dir pilot/dbt --profiles-dir pilot/dbt
