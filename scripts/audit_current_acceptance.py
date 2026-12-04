"""Current bounded evidence audit, not formal gate closure or owner approval."""
import json,sys
from pathlib import Path
from hashlib import sha256
R=Path(__file__).resolve().parents[1]
NAMES={"config":"configuration/evidence.json","integrated":"integrated_evidence.json","partitioned":"partitioned_evidence.json","marts":"analytical_marts_evidence.json","bi":"bi_export_evidence.json"}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def read(path):return json.loads(path.read_text(encoding="utf-8"))
def audit(a,e):
    need(all(a[k] is False for k in ("formal_freeze","phase1_formal_entry","production_release")),"formal state changed")
    need([g["id"] for g in a["gates"]]==[f"F{i:02}" for i in range(1,9)] and all(g["status"] in ("partial","open") for g in a["gates"]),"formal gate state changed")
    need(set(e)==set(NAMES) and all(r["status"]=="PASS" for r in e.values()),"missing or failed evidence")
    cfg,inte,part,m,bi=(e[k] for k in NAMES)
    need(len(cfg["dimension_rows"])==12 and all(type(v) is int and v>0 for v in cfg["dimension_rows"].values()),"dimension inventory drift")
    need(inte["players"]==part["players"]==300 and inte["events"]==part["events"] and inte["logical_sha256"]==part["logical_sha256"],"integrated/partitioned source mismatch")
    need(all(part[k] is True for k in ("full_reference_equivalence","batch_boundary_equivalence","overwrite_rejected","corruption_rejected","failed_build_cleaned")),"partitioned checks missing")
    cov=m["measurement_coverage"];rows=cov["metrics"]
    need(cov["status"]=="PASS" and cov["public_release_eligible"]==0 and len(rows)==len({r["metric_id"] for r in rows})==cov["defined_metrics"]==119,"coverage mismatch")
    observed=sum(r["non_null_in_any_evidence_context"] is True for r in rows)
    executed=sum(bool(r["candidate_execution_contexts"]) for r in rows)
    independent=sum(r["independent_comparison_in_current_evidence"] is True for r in rows)
    need((observed,executed,independent)==(cov["candidate_non_null_distinct"],cov["candidate_executed_distinct"],cov["independently_compared_distinct"]) and observed<=executed<=119 and independent<=executed,"coverage totals mismatch")
    need(cov["integrated_sql_metrics"]==len(m["full_window_metrics"]),"SQL metric count mismatch")
    cases=m["case_evidence_inventory"];delivery=m["case_delivery_generation"];adv=m["advanced_analytics_review"];exp=m["experiment_decision_matrix"]
    need(cases["candidate_case_evidence"]==8 and cases["full_delivery_accepted"]==cases["public_release_eligible"]==0 and delivery["status"]=="PASS" and delivery["generated_files"]==40 and delivery["public_release_eligible"]==0,"case release state mismatch")
    need(adv["formal_acceptance"] is False and adv["public_release_eligible"] is False and exp["registered_experiments"]==len(exp["rows"])==12 and exp["observed_inference_reports"]==2 and exp["ship_eligible"]==0 and all(r["ship_eligible"] is False for r in exp["rows"]),"experiment release state mismatch")
    need(bi["assets"]==5 and bi["rows"]==741 and bi["presentation_preview"]["status"]=="PASS" and bi["presentation_preview"]["public_release_eligible"] is False,"pilot presentation mismatch")
    return {"status":"PASS","scope":"current_bounded_evidence_only","formal_gates_closed":0,"deployment_authorized":False,
      "metrics":{"registered":119,"executed":executed,"non_null":observed,"independent":independent,"sql":cov["integrated_sql_metrics"],"not_executed":119-executed},
      "cases":{"candidate":8,"generated_files":40,"full_accepted":0},
      "experiments":{"registered":12,"observed_inference":2,"ship_eligible":0},
      "scale":{"accounts":300,"events":inte["events"],"parquet_files":part["parquet_files"],"dev_standard_certified":False},
      "bi":{"pilot_rows":bi["rows"],"native_runtime_verified":False},
      "gate_states":{g["id"]:g["status"] for g in a["gates"]}}
def self_test():
    a={"formal_freeze":False,"phase1_formal_entry":False,"production_release":False,"gates":[{"id":f"F{i:02}","status":"partial"} for i in range(1,9)]}
    rows=[{"metric_id":str(i),"candidate_execution_contexts":["fixture"] if i<109 else [],"non_null_in_any_evidence_context":i<107,"independent_comparison_in_current_evidence":i<77} for i in range(119)]
    cov={"status":"PASS","public_release_eligible":0,"defined_metrics":119,"candidate_non_null_distinct":107,"candidate_executed_distinct":109,"independently_compared_distinct":77,"integrated_sql_metrics":99,"metrics":rows}
    e={k:{"status":"PASS"} for k in NAMES}
    e["config"]["dimension_rows"]={str(i):1 for i in range(12)}
    for k in ("integrated","partitioned"):e[k].update(players=300,events=100,logical_sha256="fixture")
    e["partitioned"].update(parquet_files=4,**{k:True for k in ("full_reference_equivalence","batch_boundary_equivalence","overwrite_rejected","corruption_rejected","failed_build_cleaned")})
    e["marts"].update(measurement_coverage=cov,full_window_metrics={str(i):0 for i in range(99)},case_evidence_inventory={"candidate_case_evidence":8,"full_delivery_accepted":0,"public_release_eligible":0},case_delivery_generation={"status":"PASS","generated_files":40,"public_release_eligible":0},advanced_analytics_review={"formal_acceptance":False,"public_release_eligible":False},experiment_decision_matrix={"registered_experiments":12,"observed_inference_reports":2,"ship_eligible":0,"rows":[{"ship_eligible":False} for i in range(12)]})
    e["bi"].update(assets=5,rows=741,presentation_preview={"status":"PASS","public_release_eligible":False})
    assert audit(a,e)["metrics"]["not_executed"]==10
    def reject(a,e):
        try:audit(a,e)
        except ValueError:return
        raise AssertionError("unsafe evidence accepted")
    reject(dict(a,production_release=True),e)
    reject(a,dict(e,partitioned=dict(e["partitioned"],logical_sha256="changed")))
    reject(a,dict(e,bi=dict(e["bi"],rows=742)))
    cov["candidate_executed_distinct"]=119
    reject(a,e)
    print("PASS: acceptance audit negative fixtures; no gate closed")
def main():
    if sys.argv[1:]==["--self-test"]:self_test();return
    need(not sys.argv[1:],"unsupported arguments")
    result=audit(read(R/"contracts/phase0_acceptance.json"),{k:read(R/"build/phase0c"/p) for k,p in NAMES.items()})
    result["acceptance_baseline_sha256"]=sha256((R/"contracts/phase0_acceptance.json").read_bytes()).hexdigest()
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":main()
