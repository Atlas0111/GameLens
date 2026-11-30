"""Compare unchanged baseline with fixed prospective candidate on predeclared seeds."""
import argparse, json
from pathlib import Path
from recruitment import run
ROOT=Path(__file__).resolve().parents[1]
SEEDS=(202601,202602)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--profile",choices=["SMOKE","STANDARD"],default="STANDARD")
    a=p.parse_args()
    results=[]
    for seed in SEEDS:
        baseline=run(a.profile,seed)
        candidate=run(a.profile,seed,candidate=True)
        b={r["id"]:r for r in baseline["experiments"]}
        c={r["id"]:r for r in candidate["experiments"]}
        assert all(b[k]["eligible_players"]==c[k]["eligible_players"] for k in b if k not in {"E01","E02","E05","E06"})
        assert c["E01"]["eligible_players"]>=b["E01"]["eligible_players"]
        assert all(c[k]["eligible_players"]<=b[k]["eligible_players"] for k in ("E02","E05","E06"))
        results.append({"seed":seed,"baseline":b,"candidate":c})
    out={"profile":a.profile,"seeds":list(SEEDS),"results":results,"limitations":"Recruitment proxy; balanced arm counts are planning approximations, not realized hash assignments. No treatment outcomes, guardrail power or finite-cluster inference. Candidate E02 age cap and exclusion, E05 never-payer and E04/E05/E06 follow-up exclusion; full eligibility not modeled. No approval from recruitment alone."}
    path=ROOT/"build/phase0c/experiment_calibration.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(out,indent=2)+"\n")
    print(json.dumps(out,indent=2))
if __name__=="__main__": main()
