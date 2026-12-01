"""Render deterministic, private candidate case packages from validated evidence."""
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from validate_case_evidence import inventory, CASES, FILES, ROOT, require

FIGURES={
 "C01":(("Matched revenue windows","before"),("Revenue bridge","bridge"),("Matched comparison","after"),("RFM segmentation","rfm_segmentation")),
 "C02":(("First-churn survival","first_churn_survival.curve"),("Lifecycle snapshot","snapshot"),("Temporal inactivity prediction","temporal_inactivity_prediction")),
 "C03":(("Ordered FTUE funnel","ordered_funnel"),("D1 outcomes","mutually_exclusive_d1_outcomes"),("Level difficulty","level_version_difficulty")),
 "C04":(("Matched LiveOps windows","mature_nonempty_event_windows"),),
 "C05":(("Currency conservation","currency_ledgers"),("Tenure balances","mature_tenure_balances"),("Static currency stress","currency_flow_sensitivity")),
 "C06":(("Mature channel economics","channel_age_economics"),("Temporal LTV prediction","temporal_ltv_prediction"),("Conditional budget scenarios","budget_scenarios"),),
 "C07":(("Session reliability","reliability_segments"),("Hypothetical crash sensitivity","hypothetical_additional_crashes")),
 "C08":(("Historical daily diagnostics","daily_diagnostics"),("Rolling-origin forecast","forecast_summaries"),("Matched candidate comparison","forecast_candidate_comparison")),
}

def encode(obj):
    return json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+"\n"

def digest(data):
    return sha256(data.encode("utf-8")).hexdigest()

def lookup(obj,path):
    for key in path.split("."):
        obj=obj[key]
    return obj

def render(marts,specs,coverage):
    checked=inventory(marts,specs,coverage)
    require(checked==marts["case_evidence_inventory"],"stale or altered case inventory")
    require(coverage==marts["measurement_coverage"],"measurement coverage mismatch")
    require(coverage["public_release_eligible"]==0,"public release not allowed")
    require(set(FIGURES)==set(CASES),"figure mapping drift")
    indexed={r["case_id"]:r for r in checked["cases"]}
    output={}
    for spec in sorted(specs,key=lambda r:r["id"]):
        cid=spec["id"];e=marts["case_"+cid.lower()];meta=indexed[cid]
        source_hash=digest(encode(e))
        common={"case_id":cid,"status":"candidate_private_fixture_only",
                "public_release_eligible":False,"full_delivery_accepted":False,
                "case_evidence_sha256":source_hash}
        results=dict(common,evidence=e,source_sha256=meta["source_sha256"],
                     contract_metric_global_availability=meta["contract_metric_global_availability"])
        figures=dict(common,figures=[{"title":title,"source_path":path,
                    "data":lookup(e,path)} for title,path in FIGURES[cid]],
                    limitations=e["limitations"])
        heading=f"# {cid} — {spec['title']}\n\nPrivate synthetic candidate evidence; not a publication or rollout approval.\n\n"
        scalars=[(k,v) for k,v in sorted(e.items()) if type(v) in (int,float) or v is None]
        lines="\n".join(f"- {k}: {v if v is not None else 'undefined'}" for k,v in scalars)
        summary=heading+f"**Stakeholder:** {spec['stakeholder']}\n\n**Question:** {spec['question']}\n\n"
        summary+="## Observed candidate evidence\n\n"+(lines or "Structured results are available in results.json and figures.json.")+"\n\n"
        summary+=f"## Decision status\n\n{e['decision']}\n\n## Limitations\n\n{e['limitations']}\n"
        decision=heading+f"## Current decision\n\n{e['decision']}\n\n## Required decision standard\n\n{spec['decision']}\n\n## Outstanding validation\n\n{spec['validation']}\n\n{e['limitations']}\n\nNo ship, allocation, causal or publication approval is implied.\n"
        linked=e.get("linked_experiment_decisions",[])
        if linked:
            decision+="\n## Linked experiment decisions\n\n"+"\n".join(f"- {r['experiment']}: {r['decision']}" for r in linked)+"\n"
        reproduce=heading+"## Reproduction\n\nRun the existing Phase 0C data and design CI stages at the same source revision, then execute `python scripts/generate_case_delivery.py` from the repository root. No additional simulation is needed when matching evidence exists.\n\n"
        reproduce+=f"Case evidence SHA-256: `{source_hash}`\n\n"
        reproduce+="\n".join(f"- `case_studies/{cid}/{name}`: `{h}`" for name,h in sorted(meta["source_sha256"].items()))+"\n\n"
        reproduce+="Use the recorded metric window and locked dependencies. See docs/CASE_EVIDENCE_INVENTORY.md.\n"
        files={"results.json":encode(results),"figures.json":encode(figures),
               "executive_summary.md":summary,"decision_memo.md":decision,"reproduction.md":reproduce}
        require(set(files)==set(FILES),"delivery file set mismatch")
        output.update({f"{cid}/{name}":content for name,content in files.items()})
    return output

def write_or_verify(files,dest):
    require(not dest.is_symlink(),"invalid destination")
    if dest.exists():
        paths=list(dest.rglob("*"))
        require(not any(p.is_symlink() for p in paths),"symlink in delivery")
        require({p.relative_to(dest).as_posix() for p in paths if p.is_file()}==set(files),"existing delivery file set mismatch")
        require(all((dest/name).read_text(encoding="utf-8")==content for name,content in files.items()),"stale delivery: remove existing output before regeneration")
        return
    for name,content in sorted(files.items()):
        p=dest/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(content,encoding="utf-8")

def verify_candidate(marts,specs,coverage):
    files=render(marts,specs,coverage)
    require(len(files)==8*len(FILES),"incomplete generated delivery")
    require(files==render(marts,specs,coverage),"nondeterministic delivery")
    with TemporaryDirectory() as tmp:
        dest=Path(tmp)/"cases"
        write_or_verify(files,dest)
        write_or_verify(files,dest)
        (dest/"C01/results.json").write_text("{}")
        try:write_or_verify(files,dest)
        except ValueError:pass
        else:raise AssertionError("altered delivery accepted")
    return {"status":"PASS","candidate_packages":8,"generated_files":len(files),
            "full_delivery_accepted":0,"public_release_eligible":0,
            "manifest_sha256":digest(encode({k:digest(v) for k,v in files.items()}))}

def main():
    from canonical_config import read
    evidence=ROOT/"build/phase0c/analytical_marts_evidence.json"
    marts=json.loads(evidence.read_text())
    files=render(marts,read("contracts/cases.json"),marts["measurement_coverage"])
    write_or_verify(files,ROOT/"build/case_delivery")
    print("PASS: private candidate case delivery, 40 files under build/case_delivery")

if __name__=="__main__":
    import sys
    sys.path.insert(0,str(ROOT/"simulator"))
    main()
