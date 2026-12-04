"""E01 randomized fixture and private paired counterfactual replay."""
import sys,json,hashlib,math
from collections import Counter,defaultdict
from datetime import datetime,timedelta,date
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/"simulator"),str(R)]
from event_validation import EventValidator
from gameplay import generate
from experiment_runtime import UNIVERSE
from canonical_config import read,GameConfig
from observed_experiment_measurement import e01 as measure_observed
def analyze(events,states,validate=False):
    schema=EventValidator(read("contracts/event.schema.json"))
    assignment={};exposure={};tutorial={};steps=defaultdict(list);active=defaultdict(set);registered={};sessions={};ids=set()
    for e in events:
        if validate:schema.validate(e)
        assert e["universe_id"]==UNIVERSE and e["event_id"] not in ids;ids.add(e["event_id"])
        p=e["player_id"];name=e["event_name"];v=e["properties"];t=datetime.fromisoformat(e["event_timestamp"]);sid=e["session_id"]
        if name=="account_created":registered[p]=t
        if name=="session_start":sessions[sid]=(p,t)
        if name=="experiment_assigned":
            assert p not in assignment and p in registered and registered[p]<t and date(2024,2,1)<=t.date()<=date(2024,3,15)
            assert v["unit_id"]==p and v["unit_type"]=="player" and v["experiment_id"]=="E01"
            assignment[p]=(t,v["variant"])
        if name=="experiment_exposed":
            a,arm=assignment[p];assert p not in exposure and a<t and t.date()<=a.date()+timedelta(days=7) and v["variant"]==arm and sessions[sid][0]==p
            exposure[p]=t
        if name=="tutorial_started":
            tutorial[p]=(t,v["tutorial_version"])
            if p in exposure:assert exposure[p]<t
        if name=="tutorial_step_started":
            steps[p].append(v["step_id"])
        if name=="level_started":active[p].add(t.date())
    for p,(t,arm) in assignment.items():
        if p in exposure:
            assert tutorial[p][1]==("tutorial-v1-e01-simplified" if arm=="treatment" else "tutorial-v1")
            if arm=="treatment":assert "inventory" not in steps[p]
        elif p in tutorial:assert tutorial[p][1]=="tutorial-v1"
    # All E01 registration windows fully observed under 45-day fixture.
    stop=GameConfig().stop
    assert all(t.date()+timedelta(days=7)<stop for t,arm in assignment.values())
    outcomes={p:int(t.date()+timedelta(days=7) in active[p]) for p,(t,arm) in assignment.items()}
    return assignment,exposure,outcomes,steps
def main():
    n=600
    events,states=generate(n,experiment=True)
    a,ex,y,steps=analyze(events,states,True)
    assert generate(20,experiment=True)==generate(20,reverse=True,experiment=True)
    assert len(a)>0 and {v[1] for v in a.values()}=={"control","treatment"}
    # Paired potential outcomes computed only in-memory, no raw forced-arm events or IDs written.
    control=generate(n,experiment=True,private_forced_arm="control")
    treatment=generate(n,experiment=True,private_forced_arm="treatment")
    ac,ec,yc,sc=analyze(*control);at,et,yt,st=analyze(*treatment)
    assert set(a)==set(ac)==set(at)==set(yc)==set(yt)
    assert all(y[p]==(yc[p] if a[p][1]=="control" else yt[p]) for p in a)
    assert any("inventory" in sc[p] and "inventory" not in st[p] for p in a)
    arms={}
    for arm in ("control","treatment"):
        ids=[p for p,v in a.items() if v[1]==arm]
        arms[arm]={"assigned":len(ids),"exposed":sum(p in ex for p in ids),"d7_active":sum(y[p] for p in ids),"d7_itt":sum(y[p] for p in ids)/len(ids)}
    n_assigned=len(a);k=min(v["assigned"] for v in arms.values())
    srm=min(1.0,2*sum(math.comb(n_assigned,i) for i in range(k+1))/2**n_assigned)
    evidence={"status":"PASS","universe":UNIVERSE,"players":n,"events":len(events),"experiment":"E01","arms":arms,"srm_exact_p":srm,"itt_risk_difference":arms["treatment"]["d7_itt"]-arms["control"]["d7_itt"],"observed_sha256":hashlib.sha256(json.dumps(events,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"decision":"inconclusive_fixture_not_powered","limitations":"Original enrollment dates; E01 only; no guardrail inference, E02/E03 approval or production effect claim."}
    out=R/"build/phase0c";out.mkdir(parents=True,exist_ok=True)
    evidence["unit_measurement"]=measure_observed(events)
    assert abs(evidence["unit_measurement"]["experiment_itt_effect"]-evidence["itt_risk_difference"])<1e-12
    from validate_measurement_coverage import check_descriptives
    check_descriptives("E01",evidence)
    (out/"experiment_treatment_evidence.json").write_text(json.dumps(evidence,indent=2)+"\n")
    truth=out/"private_truth";truth.mkdir(exist_ok=True)
    (truth/"e01_paired_aggregate.json").write_text(json.dumps({"status":"PRIVATE_SIMULATION_ONLY","assigned_population":n_assigned,"paired_risk_difference":sum(yt[p]-yc[p] for p in a)/n_assigned,"mechanism":"omit inventory tutorial step","not_for_analytic_features":True},indent=2)+"\n")
    print(json.dumps(evidence,indent=2))
if __name__=="__main__":main()
