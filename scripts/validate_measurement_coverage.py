"""Evidence-driven candidate metric coverage; never a public release authorization."""
from pathlib import Path
from collections import Counter,defaultdict
from hashlib import sha256
import json,sys,os
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/"simulator"))
from canonical_config import read
FORECAST={"forecast_mae","forecast_rmse","forecast_wape","forecast_bias","forecast_interval_coverage"}
EXPERIMENT={"experiment_itt_effect","experiment_ci_lower","experiment_ci_upper","experiment_srm_p","experiment_exposure_rate"}

def require(condition,message):
    if not condition:raise ValueError(message)

def coverage(marts,experiments,registry,calculations,legacy,acceptance):
    definitions={r["id"]:r for r in registry}
    cal={r["metric_id"]:r for r in calculations}
    old={r["metric_id"]:r for r in legacy}
    known=set(definitions)
    require(len(known)==len(registry)==119 and len(cal)==len(calculations)==len(old)==len(legacy)==119 and known==set(cal)==set(old),"registry mismatch")
    require(all(definitions[k]["mart"]==cal[k]["mart"]==old[k]["mart"] for k in known),"mart mapping drift")
    require(marts["status"]=="PASS","mart evidence not passed")
    sql=set(marts["metric_ids"]);independent=set(marts["independent_metric_ids"])
    require(sql==set(marts["full_window_metrics"]) and len(sql)==marts["candidate_metrics"] and independent<=sql and len(independent)==marts["independent_metric_comparisons"] and sql<=known,"metric evidence inconsistent")
    require(set(marts["pending_metric_ids"])==known-sql,"pending metric evidence mismatch")
    require(not sql&FORECAST and not sql&EXPERIMENT,"metric context overlap")
    sources=defaultdict(list);nonnull=defaultdict(bool);verified=defaultdict(bool)
    for k in sql:
        sources[k].append("integrated_private_sql");nonnull[k]=marts["full_window_metrics"][k] is not None;verified[k]=k in independent
    f=marts["forecast_baseline"];require(f["status"]=="PASS" and f["candidate_forecast_metrics"]==len(FORECAST),"forecast report incomplete")
    groups=f["summaries"];require(set(groups)=={f"{target}_{h}d" for target in ("dau","net_receipts_minor") for h in (7,28)},"forecast group mismatch")
    require(f["independent_comparisons"]==len(groups)*len(FORECAST),"forecast comparisons mismatch")
    for k in FORECAST:
        require(all(k in r for r in groups.values()),"forecast metric missing")
        sources[k].append("forecast_holdout_fixture");nonnull[k]=any(r[k] is not None for r in groups.values());verified[k]=True
    require(set(experiments)=={"E01","E07"},"expected observed fixture reports")
    for eid,report in experiments.items():
        require(report["status"]=="PASS" and report["experiment"]==eid,"experiment fixture failed")
        u=report["unit_measurement"]
        require(u["experiment"]==eid and u["status"]=="candidate_fixture_only" and u["decision"]=="inconclusive_candidate_not_approved","experiment scope mismatch")
        require(u["observed_event_sha256"]==report.get("observed_sha256",report.get("event_sha256")),"experiment provenance mismatch")
        for k in EXPERIMENT:
            value=u["srm"][k] if k=="experiment_srm_p" else u[k]
            sources[k].append(eid+"_observed_fixture")
            nonnull[k]|=value is not None
        # Existing E01 independent ITT comparison and E07 arm mean comparisons
        # do not establish independent CI/SRM/exposure procedure validation.
        if eid=="E01":verified["experiment_itt_effect"]=True
    require(set(sources)<=known,"unregistered executed metric")
    rows=[]
    for k in sorted(known):
        evidence=sources[k]
        rows.append({"metric_id":k,"domain":definitions[k]["domain"],"mart":definitions[k]["mart"],"definition_version":definitions[k]["version"],"legacy_fixture_status":old[k]["status"],"candidate_execution_contexts":evidence,"non_null_in_any_evidence_context":nonnull[k] if evidence else None,"independent_comparison_in_current_evidence":verified[k] if evidence else False,"release_eligible":False,"status":"candidate_executed" if evidence else "not_executed_in_current_evidence"})
    by_domain=defaultdict(Counter)
    for r in rows:
        d=by_domain[r["domain"]];d["defined"]+=1;d["candidate_executed"]+=bool(r["candidate_execution_contexts"]);d["independently_compared"]+=r["independent_comparison_in_current_evidence"]
    return {"status":"PASS","defined_metrics":len(rows),"candidate_executed_distinct":len(sources),"integrated_sql_metrics":len(sql),"forecast_fixture_metrics":len(FORECAST),"experiment_fixture_metrics":len(EXPERIMENT),"independently_compared_distinct":sum(r["independent_comparison_in_current_evidence"] for r in rows),"candidate_non_null_distinct":sum(r["non_null_in_any_evidence_context"] is True for r in rows),"public_release_eligible":0,"acceptance_flags":{k:acceptance[k] for k in ("formal_freeze","phase1_formal_entry","production_release")},"by_domain":dict(sorted(by_domain.items())),"metrics":rows,"limitations":"Execution coverage is not production validation. Nulls may reflect missing denominator or insufficient sample. Contexts are not interchangeable. Legacy 13 fixture statuses remain unchanged. No public query, suppression validation, power or phase freeze."}

def main():
    base=R/"build/phase0c";path=base/"analytical_marts_evidence.json"
    m=json.loads(path.read_text())
    e={eid:json.loads((base/name).read_text()) for eid,name in (("E01","experiment_treatment_evidence.json"),("E07","event_experiment_evidence.json"))}
    registry=read("contracts/metrics.json");calc=read("contracts/metric_calculations_phase0c.json");legacy=read("contracts/metric_implementation_status.json");accept=read("contracts/phase0_acceptance.json")
    out=coverage(m,e,registry,calc,legacy,accept)
    # Focused negative path: reject a forged execution status or inconsistent ID.
    bad=dict(m,status="FAILED")
    try:coverage(bad,e,registry,calc,legacy,accept)
    except ValueError:pass
    else:raise AssertionError("failed evidence accepted")
    bad=dict(m,metric_ids=m["metric_ids"]+["unregistered_metric"])
    try:coverage(bad,e,registry,calc,legacy,accept)
    except ValueError:pass
    else:raise AssertionError("unregistered metric accepted")
    require(out["public_release_eligible"]==0 and len(out["metrics"])==119,"unsafe release coverage")
    require(out["candidate_executed_distinct"]==len(set(m["metric_ids"])|FORECAST|EXPERIMENT),"coverage union mismatch")
    out["registry_sha256"]=sha256((R/"contracts/metrics.json").read_bytes()).hexdigest()
    m["measurement_coverage"]=out
    tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(m,indent=2,allow_nan=False)+"\n");tmp.replace(path)
    print(json.dumps({k:v for k,v in out.items() if k!="metrics"},indent=2))
if __name__=="__main__":main()
