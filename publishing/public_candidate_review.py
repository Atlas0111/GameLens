"""Narrow candidate disclosure review. Never writes a public file or authorizes release."""
from datetime import date,timedelta
from pathlib import Path
from hashlib import sha256
import json,sys,math
ROOT=Path(__file__).resolve().parents[1]
def load(p):return json.loads(p.read_text())
def digest(x):return sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def validate_policy(p,c):
    need(p["schema"]=="public_candidate_policy_v1" and p["status"]=="candidate_not_approved" and p["publication_allowed"] is False,"unsafe candidate policy")
    need((p["universe"],p["start"],p["as_of"])==(c["universe"],c["start"],c["as_of"]),"source vintage mismatch")
    expected={"id":"retention_d7_all","source":"retention_cohort","metric_id":"d7_retention","registration_region":"ALL","age_day":7,"grain":["registration_date"],"minimum_cell_size":20,"rounding_percentage_points":5,"fields":["registration_date","value","status"]}
    need(p["allowed_queries"]==[expected],"query allowlist changed")
    need(p["cross_query_policy"]=="deny_all_other_queries_totals_subgroups_ages" and p["history_policy"]=="deny_candidate_if_prior_release_same_universe_or_history_unverified","unsafe disclosure scope")
    return expected
def review_history(universe,history,history_verified):
    # Caller-supplied history is only an input to a review, never proof of approval.
    need(type(history_verified) is bool and isinstance(history,list),"invalid history")
    need(all(isinstance(r,dict) and set(r)=={"release_id","universe"} and all(isinstance(x,str) and x for x in r.values()) for r in history),"invalid history entry")
    need(len({r["release_id"] for r in history})==len(history),"duplicate release ID")
    if not history_verified:return "history_unverified"
    if any(r["universe"]==universe for r in history):return "prior_overlapping_universe"
    return "no_overlap_in_supplied_history"
def prepare(p,c,rows,history,history_verified):
    q=validate_policy(p,c)
    start,end=map(date.fromisoformat,(c["start"],c["as_of"]))
    need(start<=end and (end-start).days<=366,"invalid bounded vintage")
    by_day={}
    source_fields={"registration_date","registration_region","age_day","metric_id","mature","numerator","denominator","value"}
    for r in rows:
        need(isinstance(r,dict) and set(r)==source_fields,"unexpected retention source field")
        if r["registration_region"]!="ALL" or r["age_day"]!=7:continue
        day=date.fromisoformat(r["registration_date"])
        need(day.isoformat()==r["registration_date"] and start<=day<=end and day not in by_day and r["metric_id"]=="d7_retention","invalid or duplicate fixed cohort")
        n,d,v=r["numerator"],r["denominator"],r["value"]
        need(type(r["mature"]) is bool and r["mature"]==(day+timedelta(days=7)<=end),"maturity mismatch")
        if r["mature"]:
            need(type(n) is int and type(d) is int and 0<=n<=d,"invalid mature counts")
            need((v is None if d==0 else type(v) in (int,float) and math.isclose(v,n/d,rel_tol=1e-12,abs_tol=1e-12)),"retention reconciliation failed")
        else:need(n is None and type(d) is int and d==0 and v is None,"immature values")
        by_day[day]=r
    output=[]
    for i in range((end-start).days+1):
        day=start+timedelta(days=i);r=by_day.get(day);value=None
        if day+timedelta(days=7)>end:status="immature"
        elif r is None or min(r["numerator"],r["denominator"]-r["numerator"],r["denominator"])<q["minimum_cell_size"]:status="suppressed"
        else:
            # Integer arithmetic rounds to nearest 5 percentage points, ties upward.
            n,d=r["numerator"],r["denominator"]
            value=((40*n+d)//(2*d))*5/100
            status="candidate_visible"
        output.append({"registration_date":day.isoformat(),"value":value,"status":status})
    need(all(set(r)==set(q["fields"]) for r in output),"candidate fields changed")
    return {"schema":"public_review_candidate_v1","publication_allowed":False,"synthetic":True,"query_id":q["id"],"as_of":c["as_of"],"history_review":review_history(c["universe"],history,history_verified),"rows":output}
def main():
    p=load(ROOT/"contracts/public_candidate_policy.json");c=load(ROOT/"contracts/static_query_phase0c.json")
    from export_pilot import validate,OUT
    dest=OUT/"bi_export_pilot";verified=validate(dest)
    rows=load(dest/"retention_cohort.json")["rows"]
    # No actual historical release ledger or authorization exists.
    candidate=prepare(p,c,rows,[],False)
    need(candidate["publication_allowed"] is False and candidate["history_review"]=="history_unverified","release gate changed")
    print(json.dumps({"status":"PASS","candidate_scope":"fixed_d7_all_only","policy_sha256":digest(p),"source_manifest_sha256":verified["manifest_sha256"],"candidate_sha256":digest(candidate),"publication_allowed":False,"history_review":candidate["history_review"]}))
if __name__=="__main__":main()
