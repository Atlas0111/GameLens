"""Constructed disclosure fixtures. No published dataset."""
from pathlib import Path
import sys,copy
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/"publishing"))
from public_candidate_review import prepare,load,review_history
P=load(R/"contracts/public_candidate_policy.json");C=load(R/"contracts/static_query_phase0c.json")
def row(day,n,d,mature=True,region="ALL",age=7):
    return {"registration_date":day,"registration_region":region,"age_day":age,"metric_id":f"d{age}_retention","mature":mature,"numerator":n,"denominator":d,"value":n/d if mature and d else None}
def reject(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("unsafe candidate accepted")
def main():
    day=C["start"]
    for n,d in ((19,100),(81,100),(0,0),(0,100)):
        out=prepare(P,C,[row(day,n,d)],[],False)
        assert out["rows"][0]["status"]=="suppressed" and out["rows"][0]["value"] is None
    rows=[row(day,21,61),row(day,40,80,region="NA"),row(day,40,80,age=3)]
    out=prepare(P,C,rows,[],False)
    assert out["rows"][0]=={"registration_date":day,"value":.35,"status":"candidate_visible"}
    assert out["rows"][1]["status"]=="suppressed" and out["rows"][-1]["status"]=="immature"
    assert out==prepare(P,C,list(reversed(rows)),[],False)
    assert len(out["rows"])==21 and not out["publication_allowed"]
    assert out["history_review"]=="history_unverified"
    assert review_history(C["universe"],[{"release_id":"previous","universe":C["universe"]}],True)=="prior_overlapping_universe"
    assert review_history(C["universe"],[],True)=="no_overlap_in_supplied_history"
    reject(lambda:prepare(P,C,[rows[0],rows[0]],[],False))
    reject(lambda:prepare(P,C,[dict(rows[0],player_id="private")],[],False))
    reject(lambda:prepare(P,C,[dict(rows[0],numerator=True)],[],False))
    reject(lambda:prepare(P,C,[dict(rows[0],value=.9)],[],False))
    reject(lambda:prepare(P,C,[row(C["as_of"],20,40)],[],False))
    reject(lambda:prepare(P,C,[],[{"release_id":"x","universe":"x"},{"release_id":"x","universe":"y"}],True))
    bad=copy.deepcopy(P);bad["allowed_queries"].append(bad["allowed_queries"][0])
    reject(lambda:prepare(bad,C,[],[],False))
    print("PASS: fixed candidate scope, small-cell/complement suppression, rounded rates, missing/mature states, duplicate rejection, history gate; no public release")
if __name__=="__main__":main()
