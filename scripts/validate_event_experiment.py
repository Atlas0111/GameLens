"""E07 preassignment membership, availability and player-weighted ITT fixture."""
import sys,json,hashlib
from collections import defaultdict,Counter
from datetime import timedelta,datetime
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/"simulator"),str(R)]
from event_validation import EventValidator
from gameplay import generate
from event_experiment import EventPlan,ANCHOR,STOP,UNIVERSE,utc
from canonical_config import read
from observed_experiment_measurement import e07 as measure_observed

def focused():
    # Explicit positive and negative server availability paths, separate from population.
    rows=[]
    for i in range(30):
        p=f"test-{i}";server=f"test-server-{i}"
        for j,(n,v) in enumerate([("account_created",{"server_id":server}),("player_level_up",{"new_level":10}),("level_started",{})]):
            rows.append({"event_timestamp":(utc(ANCHOR-timedelta(days=1))+timedelta(seconds=j)).isoformat(),"event_id":p+str(j),"event_name":n,"properties":v,"player_id":p})
    plan=EventPlan(rows,202601);assert len(plan.rows)==30 and {r.variant for r in plan.rows.values()}=={"control","treatment"}
    for server,r in plan.rows.items():
        assert plan.available(server,ANCHOR)==(r.variant=="treatment")
        assert not plan.available(server,ANCHOR-timedelta(days=1)) and not plan.available(server,ANCHOR+timedelta(days=14))
        p=r.members[0];out=[]
        emit=lambda n,t,v,sid:out.append(v)
        assert not plan.expose("nonmember",ANCHOR,utc(ANCHOR),emit,"sid")
        assert plan.expose(p,ANCHOR,utc(ANCHOR),emit,"sid")
        assert not plan.expose(p,ANCHOR,utc(ANCHOR),emit,"sid")
        assert out[0]["unit_id"]==server and out[0]["variant"]==r.variant
        assert plan.stop_for(p,ANCHOR+timedelta(days=1))==STOP
    return {"servers":30,"both_arms":True,"nonmember_exposure_blocked":True}
def main():
    mechanics=focused();n=600;seed=202601
    pre,_=generate(n,seed,event_experiment=True)
    plan=EventPlan(pre,seed);events,states=generate(n,seed,event_experiment=True,event_plan=plan)
    # Social overlay may match a pre-anchor session only from pre-anchor sessions.
    before=lambda rows:[e for e in rows if datetime.fromisoformat(e["event_timestamp"])<utc(ANCHOR)]
    assert before(pre)==before(events)
    replay=EventPlan(events,seed)
    assert replay.rows==plan.rows
    schema=EventValidator(read("contracts/event.schema.json"))
    ids=set();servers={};assigned={};exposed=set();postings=defaultdict(int);active=defaultdict(set);joins=Counter()
    for e in events:
        schema.validate(e);assert e["universe_id"]==UNIVERSE and e["event_id"] not in ids;ids.add(e["event_id"])
        p=e["player_id"];name=e["event_name"];v=e["properties"];t=datetime.fromisoformat(e["event_timestamp"])
        if name=="account_created":servers[p]=v["server_id"]
        elif name=="experiment_assigned":
            unit=v["unit_id"];assert p is None and e["session_id"] is None and t==utc(ANCHOR) and unit not in assigned
            assert v["variant"]==plan.rows[unit].variant;assigned[unit]=v["variant"]
        elif name=="experiment_exposed":
            assert p not in exposed and p in plan.member_rows and v["unit_id"]==servers[p]
            assert v["variant"]==plan.member_rows[p].variant and ANCHOR<=t.date()<ANCHOR+timedelta(days=14);exposed.add(p)
        elif name in ("event_joined","event_mission_completed"):
            assert plan.available(servers[p],t.date())
            if name=="event_joined":joins[servers[p]]+=1
        if p not in plan.member_rows or not utc(ANCHOR)<=t<utc(STOP):continue
        if name=="purchase_completed":postings[p]+=v["gross_minor"]-v["tax_minor"]-v["fee_minor"]
        elif name=="purchase_refunded":postings[p]-=v["refund_minor"]-v["tax_reversal_minor"]-v["fee_reversal_minor"]
        elif name in {"level_started","level_completed","level_failed","level_abandoned","xp_earned","player_level_up","equipment_upgraded","mission_completed","coop_completed"}:active[p].add(t.date())
    assert set(assigned)==set(plan.rows)
    assert set(plan.member_rows)<=set(s["player_id"] for s in states)
    arms={}
    for arm in ("control","treatment"):
        clusters=[r for r in plan.rows.values() if r.variant==arm]
        members=[p for r in clusters for p in r.members]
        total=sum(postings[p] for p in members)
        arms[arm]={"servers":len(clusters),"frozen_players":len(members),"exposed":sum(p in exposed for p in members),"exposed_servers":len({servers[p] for p in members if p in exposed}),"qualified_active_days":sum(len(active[p]) for p in members),"net_receipts_minor":total,"player_weighted_mean_usd":total/100/len(members) if members else None,"mean_active_days":sum(len(active[p]) for p in members)/len(members) if members else None,"event_joins_all_server_members":sum(joins[r.unit] for r in clusters)}
    assert arms["control"]["event_joins_all_server_members"]==0
    report={"status":"PASS","experiment":"E07","universe":UNIVERSE,"players":n,"events":len(events),"arms":arms,"focused_mechanism":mechanics,"decision":"inconclusive_fixture_not_powered","event_sha256":hashlib.sha256(json.dumps(events,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"limitations":"Frozen roster reconstructed from pre-event history; tiny clusters, no recalibrated ICC/power or approved non-event receipts classification; candidate player-weighted ITT scaling only. No direct activity or purchase response; event rewards only. No raw roster uploaded."}
    report["unit_measurement"]=measure_observed(events,plan,seed)
    for arm in ("control","treatment"):
        actual=report["unit_measurement"]["arms"][arm]["mean"];expected=arms[arm]["player_weighted_mean_usd"]
        assert actual==expected or (actual is not None and expected is not None and abs(actual-expected)<1e-10)
    from validate_measurement_coverage import check_descriptives
    check_descriptives("E07",report)
    out=R/"build/phase0c/event_experiment_evidence.json";out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
