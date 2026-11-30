"""Isolated agent-state tests and aggregate diagnostics; no canonical release."""
import hashlib,json,sys,math
from pathlib import Path
from datetime import date,timedelta
from statistics import mean,stdev,correlation
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/"simulator"))
from agent_engine import AgentEngine,uniform,Traits
START=date(2024,1,1)
def reject(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("expected rejection")
def run(seed,order):
    e=AgentEngine(seed);states=[]
    for i in order:
        s=e.create(f"fixture-{i:05d}",START)
        for d in range(45):
            day=START+timedelta(days=d)
            if not e.begin_day(s,day):continue
            e.start_session(s,day)
            # Fixture policy only: complete tutorial on first session, not a calibrated FTUE model.
            if not s.tutorial_skipped:
                for step in e.game.rules["tutorial"]["steps"][s.completed_steps:]:e.complete_step(s,step)
            for j in range(3):
                if s.session_remaining<e.cfg["combat"]["attempt_seconds"]:break
                cap=e.game.version_at(day)["available_level_cap"]
                e.attempt(s,day,min(s.cleared_level+1,cap))
            e.upgrade(s,day);e.end_session(s,day)
        assert s.gold==sum(x[3] for x in s.ledger if x[0]=="gold")>=0
        assert s.xp>=0 and s.level==e.game.level_for_xp(s.xp,s.last_day)
        assert s.active_days<=45 and 0<=s.frustration<=e.cfg["combat"]["max_frustration"]
        assert s.gems==0
        states.append((s,e.observed_snapshot(s)))
    return sorted(states,key=lambda x:x[0].player_id)
def main():
    e=AgentEngine();s=e.create("test",START)
    assert s.gold==100 and not e.feature(s,"store") and not e.activated(s)
    assert e.purchase_probability(s,499)==0
    reject(lambda:e.complete_step(s,"combat"))
    assert not e.post(s,"gold",100,"registration_grant",START,"registration")
    reject(lambda:e.post(s,"gold",101,"registration_grant",START,"registration"))
    reject(lambda:e.post(s,"gold",-101,"test",START,"negative"))
    reject(lambda:e.begin_day(s,START+timedelta(days=1)))
    e.begin_day(s,START);e.start_session(s,START)
    reject(lambda:e.attempt(s,START,2))
    for step in e.game.rules["tutorial"]["steps"]:e.complete_step(s,step)
    assert e.feature(s,"store") and not e.activated(s)
    assert e.purchase_probability(s,299)>e.purchase_probability(s,1999)>0
    s.first_win=True
    assert e.activated(s)
    s.last_active=START
    assert e.lifecycle(s,START+timedelta(days=6))=="recently_active"
    assert e.lifecycle(s,START+timedelta(days=7))=="dormant"
    assert e.lifecycle(s,START+timedelta(days=30))=="churn_proxy"
    e.end_session(s,START,crashed=True)
    assert s.crash_memory==1
    reject(lambda:e.begin_day(s,START))
    e.begin_day(s,START+timedelta(days=1));assert s.crash_memory==0.5
    assert 0<uniform(1,"u","p","x",START,0)<1
    assert uniform(1,"u","p","x",START,0)!=uniform(1,"u","p","y",START,0)
    assert uniform(1,"u","p","x",START,0)!=uniform(1,"v","p","x",START,0)
    a=run(202601,range(300));b=run(202601,reversed(range(300)));c=run(202602,range(300))
    assert [x[1] for x in a]==[x[1] for x in b]
    assert [x[1] for x in a]!=[x[1] for x in c]
    assert all(not set(x[1])&set(Traits.__dataclass_fields__) for x in a)
    report={"status":"PASS","fixture_universe":"aether-agent-fixture-v1","players":300,"days":45,"seeds":[202601,202602],"order_invariance":True,"diagnostics":[],"limitations":"State-transition fixture only. Tutorial completion forced by fixture policy; not FTUE, acquisition, event logging, calibrated retention or payment simulation. Aggregate diagnostics are not industry benchmarks."}
    for seed,rows in ((202601,a),(202602,c)):
        active=[s.active_days for s,_ in rows];levels=[s.level for s,_ in rows]
        assert stdev(active)>0 and stdev(levels)>0
        diag={"seed":seed,"mean_active_days":mean(active),"sd_active_days":stdev(active),"mean_level":mean(levels),"win_rate":sum(s.wins for s,_ in rows)/sum(s.wins+s.failures for s,_ in rows),"engagement_active_days_correlation":correlation([s.traits.engagement for s,_ in rows],active),"observed_snapshot_sha256":hashlib.sha256(json.dumps([x[1] for x in rows],sort_keys=True).encode()).hexdigest()}
        assert all(math.isfinite(v) for v in diag.values() if isinstance(v,float))
        report["diagnostics"].append(diag)
    out=ROOT/"build/phase0c/agent_evidence.json";out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
