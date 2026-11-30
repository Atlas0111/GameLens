"""Predeclared E02 duration sensitivity, not a protocol selection or treatment run."""
import json
from pathlib import Path
from recruitment import run

ROOT=Path(__file__).resolve().parents[1]
SEEDS=(202601,202602)
ENDS=("2024-05-15","2024-05-24","2024-05-31","2024-06-15")
def main():
    rows=[]
    for seed in SEEDS:
        previous=0
        for end in ENDS:
            result=run("STANDARD",seed,candidate=True,e02_end=end)
            e=next(x for x in result["experiments"] if x["id"]=="E02")
            assert e["eligible_players"]>=previous
            previous=e["eligible_players"]
            rows.append({"seed":seed,"end":end,**e,"e02_e03_followup_overlap":result["e02_e03_followup_overlap"]})
    output={"seeds":list(SEEDS),"rows":rows,"limitations":"E02 uses level=3/recent activity and age<=30 proxy, not observed first entry. E01 permanent exclusion retained; E03 overlap is a count, not an interaction estimate. Extensions beyond May 24 need cross-layer review; do not approve any window from proxy alone."}
    path=ROOT/"build/phase0c/e02_sensitivity.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(output,indent=2)+"\n")
    print(json.dumps(output,indent=2))
if __name__=="__main__":main()
