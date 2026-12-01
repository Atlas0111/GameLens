"""Validate review bookkeeping; no automatic owner signoff or freeze."""
import json
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def read(p):return json.loads((R/p).read_text())
def main():
    a=read("contracts/phase0_acceptance.json");e=a["evidence"];w=read("contracts/warehouse.json")
    assert a["disposition"]=="technical_pilot_accepted_formal_freeze_blocked"
    assert a["formal_freeze"] is False and a["phase1_formal_entry"] is False and a["production_release"] is False
    assert [g["id"] for g in a["gates"]]==[f"F{i:02}" for i in range(1,9)]
    assert all(g["status"] in ("partial","open") and g["blockers"] and g["closure"] for g in a["gates"])
    assert e["core_candidates"]==len(w["core"]) and e["mart_candidates"]==len(w["marts"])
    for field,path in (("domains","domains"),("cases","cases"),("experiments","experiments"),("analytics","analytics"),("metric_candidates","metrics"),("event_schemas","events")):
        assert e[field]==len(read("contracts/"+path+".json"))
    core=read("contracts/physical_core_candidate.json")
    assert e["direct_fk_candidates"]==sum(len(x["foreign_keys"]) for x in core)
    statuses=read("contracts/metric_implementation_status.json")
    assert e["sqlite_metric_fixture_status"]==sum(x["status"]=="bounded_fixture_verified_sqlite" for x in statuses)
    assert e["metric_registry_pending_sql"]==sum(x["status"]=="definition_only_pending_sql" for x in statuses)
    queries=read("contracts/static_query_phase0c.json")["queries"]
    assert e["export_query_shapes"]==len(queries)
    assert e["export_metric_ids"]==len({m for q in queries for m in q["metrics"]})
    lock=[l for l in (R/"requirements-phase0c.lock").read_text().splitlines() if l and not l.startswith("#")]
    assert len(lock)==e["locked_runtime_packages"]
    assert "exit 1" in (R/".github/workflows/release.yml").read_text()
    from validate_native_bi_scope import validate_scope
    validate_scope(read("contracts/native_bi_scope.json"),read("contracts/static_query_phase0c.json"),a,read("contracts/metrics.json"))
    print("PASS: acceptance review references and blocked disposition; formal freeze remains blocked")
if __name__=="__main__":main()
