"""Local-only case chart export, after existing case delivery verification."""
import json,sys,subprocess
from pathlib import Path
from generate_case_delivery import render,encode,digest,ROOT,require
sys.path.insert(0,str(ROOT/"simulator"))
from canonical_config import read

def build(m):
    files=render(m,read("contracts/cases.json"),m["measurement_coverage"])
    manifest=digest(encode({k:digest(v) for k,v in files.items()}))
    require(m["case_delivery_generation"]["manifest_sha256"]==manifest,"stale case delivery")
    require(m["advanced_analytics_review"]["formal_acceptance"] is False,"release scope changed")
    matrix=m["experiment_decision_matrix"]
    require(matrix["ship_eligible"]==0 and len(matrix["rows"])==12,"unsafe experiment matrix")
    # Explicit chart allowlist; no full case payload, raw records or identifiers.
    c1=m["case_c01"];c2=m["case_c02"];c3=m["case_c03"]
    data={"schema":"private_case_charts_v1","publication":"private_only","synthetic":True,
          "manifest_sha256":manifest,
          "revenue":{"before_minor":c1["before"]["gross_minor"],"after_minor":c1["after"]["gross_minor"],"bridge":c1["bridge"]},
          "survival":c2["first_churn_survival"],"funnel":c3["ordered_funnel"],
          "experiments":[{k:r[k] for k in ("experiment","primary_metric","randomized_unit","observed_fixture_available","effect","ci","ship_eligible")} for r in matrix["rows"]]}
    data["schema"]="private_case_charts_v3"
    data["product"]={"mature_population":c3["mature_population"],"outcomes":c3["mutually_exclusive_d1_outcomes"],"difficulty":c3["level_version_difficulty"],"metrics":{k:c3[k] for k in ("time_to_value_24h","d7_retention","progression_milestone_d14")}}
    data["extended"]={
        "liveops":m["case_c04"]["mature_nonempty_event_windows"],
        "economy":m["case_c05"]["currency_flow_sensitivity"]["scenarios"],
        "acquisition":m["case_c06"]["channel_age_economics"],
        "budget":m["case_c06"]["budget_scenarios"]["universe_scenarios"],
        "reliability":m["case_c07"]["reliability_segments"],
        "forecast":m["case_c08"]["forecast_candidate_comparison"]}
    return data

def main():
    base=ROOT/"build/phase0c"
    m=json.loads((base/"analytical_marts_evidence.json").read_text())
    data=build(m)
    if sys.argv[1:]==["--verify"]:
        result=subprocess.run(["node",str(ROOT/"frontend/scripts/verify-case-evidence.mjs")],input=encode(data),text=True,check=True,capture_output=True)
        print(result.stdout.strip())
        return
    require(not sys.argv[1:],"unsupported arguments")
    path=base/"private_case_charts.json"
    with path.open("x",encoding="utf-8") as f:f.write(encode(data))
    print("Private chart payload written under ignored build/; never publish or upload.")
if __name__=="__main__":main()
