"""Fixed-vintage private domain KPI snapshot; no recomputation or public release."""
import json,math,sys,subprocess
from hashlib import sha256
from pathlib import Path
from validate_measurement_coverage import coverage,read,require,R

def build(m,experiments):
    registry=read("contracts/metrics.json")
    actual=coverage(m,experiments,registry,read("contracts/metric_calculations_phase0c.json"),
                    read("contracts/metric_implementation_status.json"),read("contracts/phase0_acceptance.json"))
    actual["registry_sha256"]=sha256((R/"contracts/metrics.json").read_bytes()).hexdigest()
    require(actual==m["measurement_coverage"] and actual["public_release_eligible"]==0,"stale or unsafe metric evidence")
    defs={r["id"]:r for r in registry}
    vals=m["full_window_metrics"]
    rows=[]
    for c in actual["metrics"]:
        k=c["metric_id"];d=defs[k]
        executed=k in vals;v=vals[k] if executed else None
        require(v is None or type(v) in (int,float) and math.isfinite(v),"invalid metric value")
        state="observed" if v is not None else "undefined" if executed else "separate_context" if c["candidate_execution_contexts"] else "not_executed"
        rows.append({"id":k,"domain":d["domain"],"value":v,"state":state,
                     "contexts":c["candidate_execution_contexts"],
                     "independent":c["independent_comparison_in_current_evidence"]})
    w=m["metric_window"]
    return {"schema":"private_domain_snapshot_v1","synthetic":True,"publication":"private_only",
            "registry_sha256":actual["registry_sha256"],"window":{k:w[k] for k in ("start","end_inclusive","as_of_exclusive","sku_id","currency_id","item_id","step_id","feature_id")},
            "rows":rows}

def main():
    base=R/"build/phase0c"
    m=json.loads((base/"analytical_marts_evidence.json").read_text())
    e={eid:json.loads((base/name).read_text()) for eid,name in (("E01","experiment_treatment_evidence.json"),("E07","event_experiment_evidence.json"))}
    data=build(m,e)
    if sys.argv[1:]==["--verify"]:
        p=subprocess.run(["node",str(R/"frontend/scripts/verify-domain-snapshot.mjs")],input=json.dumps(data,allow_nan=False),text=True,check=True,capture_output=True)
        print(p.stdout.strip());return
    require(not sys.argv[1:],"unsupported arguments")
    with (base/"private_domain_snapshot.json").open("x",encoding="utf-8") as f:
        json.dump(data,f,allow_nan=False,indent=2);f.write("\n")
    print("Private snapshot written to ignored build directory. Never publish.")
if __name__=="__main__":main()
