"""Fail-closed case evidence inventory; does not authorize publication."""
from hashlib import sha256
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
CASES={
 "C01":("analysis.py",("before","after","bridge")),
 "C02":("lifecycle_analysis.py",("snapshot","first_churn_survival")),
 "C03":("ftue_analysis.py",("ordered_funnel","mutually_exclusive_d1_outcomes","level_version_difficulty")),
 "C04":("liveops_analysis.py",("mature_nonempty_event_windows","participation_rate")),
 "C05":("economy_analysis.py",("currency_ledgers","mature_tenure_balances")),
 "C06":("growth_analysis.py",("channel_age_economics","account_registration_ltv_d90")),
 "C07":("experience_analysis.py",("reliability_segments","hypothetical_additional_crashes")),
 "C08":("executive_analysis.py",("daily_diagnostics","forecast_summaries")),
}
FILES=("executive_summary.md","figures.json","results.json","decision_memo.md","reproduction.md")

def require(ok,msg):
    if not ok:raise ValueError(msg)

def inventory(marts,case_contract,coverage,root=ROOT):
    require(marts.get("status")=="PASS","mart evidence failed")
    ids=[r["id"] for r in case_contract]
    require(len(ids)==len(set(ids))==len(CASES) and set(ids)==set(CASES),"case registry mismatch")
    expected={"case_"+k.lower() for k in CASES}
    require({k for k in marts if k.startswith("case_c")}==expected,"case evidence set mismatch")
    metrics={r["metric_id"]:r for r in coverage["metrics"]}
    rows=[]
    for spec in sorted(case_contract,key=lambda x:x["id"]):
        cid=spec["id"];module,keys=CASES[cid]
        evidence=marts["case_"+cid.lower()]
        require(isinstance(evidence,dict) and evidence.get("case_id")==cid and evidence.get("status")=="candidate_private_fixture_only","case evidence identity/status mismatch")
        require(all(k in evidence and evidence[k] is not None for k in keys),"case evidence missing payload")
        require(all(isinstance(evidence.get(k),str) and evidence[k].strip() for k in ("decision","limitations")),"missing decision or limitations")
        require(len(spec["metrics"])==len(set(spec["metrics"])) and set(spec["metrics"])<=set(metrics),"case metric registry mismatch")
        folder=root/"case_studies"/cid
        sources={}
        for name in ("analysis.sql",module):
            p=folder/name
            require(p.is_file() and not p.is_symlink(),"missing analysis source")
            sources[name]=sha256(p.read_bytes()).hexdigest()
        files={name:(folder/name).is_file() for name in FILES}
        # Global execution context is not proof that the case uses a metric.
        availability={k:("not_executed" if not metrics[k]["candidate_execution_contexts"] else
                         "executed_nonnull" if metrics[k]["non_null_in_any_evidence_context"] else "executed_null")
                      for k in spec["metrics"]}
        rows.append({"case_id":cid,"status":"candidate_private_fixture_only",
                     "source_sha256":sources,"contract_metric_global_availability":availability,
                     "delivery_files_present":files,"decision":evidence["decision"],
                     "full_delivery_accepted":False,"public_release_eligible":False})
    return {"status":"PASS","defined_cases":len(CASES),"candidate_case_evidence":len(rows),
            "full_delivery_accepted":0,"public_release_eligible":0,"cases":rows,
            "limitations":"Inventory of candidate private case reports and source hashes only. File presence is not semantic acceptance. Global metric execution is not case-specific validation. Empty aggregates are not proof of sufficient sample. No formal freeze or publication approval."}

def validate(marts,case_contract,coverage):
    out=inventory(marts,case_contract,coverage)
    for invalid in (dict(marts,status="FAILED"),
                    {k:v for k,v in marts.items() if k!="case_c01"},
                    dict(marts,case_c01=dict(marts["case_c01"],status="approved"))):
        try:inventory(invalid,case_contract,coverage)
        except ValueError:pass
        else:raise AssertionError("invalid case evidence accepted")
    return out
