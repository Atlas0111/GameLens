"""Bounded mechanism and independent observation replay for E08–E12."""
import sys,json,hashlib
from collections import defaultdict,Counter
from datetime import date,datetime,timedelta
from pathlib import Path
from types import SimpleNamespace
from jsonschema import Draft202012Validator,FormatChecker
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/"simulator"),str(R)]
from gameplay import generate
from experiment_batch import PlayerTrial,ClusterPlan,campaign_cap,universe_for,utc,odds
from canonical_config import read,GameConfig
from agent_engine import AgentEngine
from social import schedule_social
PROTOCOL={x["id"]:x for x in read("contracts/experiments.json")}
def focused():
    out={}
    for exp,day in (("E08",date(2025,2,1)),("E09",date(2025,9,1)),("E11",date(2025,5,1))):
        found={}
        for i in range(100):
            p=f"unit-{i}";eng=AgentEngine();s=eng.create(p,day-timedelta(days=10))
            s.last_active=day-timedelta(days=7 if exp=="E09" else 1);s.recent_days=[s.last_active]
            if exp=="E09":s.first_win=True;s.completed_steps=5
            eng.draw=lambda *args: .1
            trial=PlayerTrial(exp,p,"NA",True,"low");rows=[]
            emit=lambda n,t,v,sid=None:rows.append((n,t,v))
            trial.assign(day,s,eng,emit);assert trial.row
            arm=trial.row.variant
            if arm in found:continue
            if exp!="E09":trial.expose(day,utc(day)+timedelta(seconds=1),emit,"sid")
            if exp=="E08":
                amount=trial.quest_gold(day);assert amount==(55 if arm=="treatment" else 50)
                eng.post(s,"gold",amount,"quest_reward",day,"q");assert s.gold==100+amount
                assert trial.quest_gold(day+timedelta(days=14))==50
                found[arm]=amount
            elif exp=="E09":
                names=[n for n,t,v in rows];assert ("notification_sent" in names)==(arm=="treatment")
                assert ("reactivation_opened" in names)==(arm=="treatment")
                m=trial.activity_multiplier(day);assert m==(2 if arm=="treatment" else 1)
                assert trial.activity_multiplier(day+timedelta(days=1))==1
                found[arm]=odds(.1,m)
            else:
                prob=trial.crash_probability(day,.04);assert abs(prob-(.026 if arm=="treatment" else .04))<1e-12
                assert trial.latency(day)==(100 if arm=="treatment" else 120)
                assert trial.crash_probability(day+timedelta(days=7),.04)==.04
                found[arm]={"crash_probability":prob,"latency_ms":trial.latency(day)}
            if len(found)==2:break
        assert len(found)==2;out[exp]=found
        if exp=="E09":
            no=PlayerTrial(exp,"no-consent","NA",False,"low")
            no.assign(day,s,eng,lambda *args:None);assert no.row is None
        if exp=="E11":
            no=PlayerTrial(exp,"standard-device","NA",True,"standard")
            no.assign(day,s,eng,lambda *args:None);assert no.row is None
    for exp,day in (("E10",date(2025,10,1)),("E12",date(2025,11,1))):
        rows=[]
        for i in range(30):
            p=f"p{i}";server=f"server{i}"
            for j,(n,v) in enumerate([("account_created",{"server_id":server}),("player_level_up",{"new_level":10}),("level_started",{})]):
                rows.append({"player_id":p,"event_id":p+str(j),"event_name":n,"properties":v,"event_timestamp":(utc(day-timedelta(days=1))+timedelta(seconds=j)).isoformat()})
        plan=ClusterPlan(exp,rows,202601);assert len(plan.rows)==30 and {r.variant for r in plan.rows.values()}=={"control","treatment"}
        for server,r in plan.rows.items():
            assert plan.treated(server,day)==(r.variant=="treatment")
            assert not plan.treated(server,day-timedelta(days=1)) and not plan.treated(server,plan.stop)
            assert plan.stop_for(r.members[0],day)==plan.stop
            if exp=="E12":
                assert campaign_cap(exp,plan,server,day-timedelta(days=1),50)==40
                assert campaign_cap(exp,plan,server,day,50)==(45 if r.variant=="treatment" else 50)
                assert campaign_cap(exp,plan,server,day+timedelta(days=14),50)==50
        out[exp]={"servers":len(plan.rows),"both_arms":True,"boundary_checks":True}
    return out
def evaluate(exp,n=180):
    seed=202601;plan=None
    if exp in ("E10","E12"):
        pre,_=generate(n,seed,batch_experiment=exp)
        plan=ClusterPlan(exp,pre,seed)
    events,states=generate(n,seed,batch_experiment=exp,cluster_plan=plan)
    if plan is not None:
        before=lambda es:[e for e in es if datetime.fromisoformat(e["event_timestamp"])<utc(plan.anchor)]
        assert before(pre)==before(events)
        assert ClusterPlan(exp,events,seed).rows==plan.rows
    schema=Draft202012Validator(read("contracts/event.schema.json"),format_checker=FormatChecker())
    registered={};consent={};servers={};levels=defaultdict(lambda:1);active=defaultdict(set);lastwin=set();completed=Counter();sessions=defaultdict(set);session_device={};crashes=defaultdict(set);assign={};exposed={};notifications=set();opened=set();opted=set();quests=set();gold=Counter();milestones=defaultdict(list);counts=Counter();seen=set()
    g=GameConfig();protocol=PROTOCOL[exp];duration=protocol["followup_days"]
    for e in events:
        schema.validate(e);assert e["universe_id"]==universe_for(exp) and e["event_id"] not in seen;seen.add(e["event_id"])
        p=e["player_id"];name=e["event_name"];v=e["properties"];sid=e["session_id"];t=datetime.fromisoformat(e["event_timestamp"]);d=t.date();counts[name]+=1
        if name=="account_created":registered[p]=d;consent[p]=v["consent"];servers[p]=v["server_id"]
        elif name=="tutorial_step_completed":completed[p]+=1
        elif name=="level_completed":lastwin.add(p)
        elif name=="level_started":
            active[p].add(d)
            if exp=="E12":assert int(v["level_id"][1:])<=campaign_cap(exp,plan,servers[p],d,g.version_at(d)["available_level_cap"])
        elif name=="player_level_up":levels[p]=v["new_level"];milestones[p].append((d,levels[p]))
        elif name=="experiment_assigned":
            unit=v["unit_id"];assert v["experiment_id"]==exp and unit not in assign and protocol["enrollment_start"]<=d.isoformat()<=protocol["enrollment_end"]
            if plan is not None:assert p is None and plan.rows[unit].variant==v["variant"]
            else:
                assert p==unit and p in registered and registered[p]<d
                if exp=="E08":assert levels[p]<10 and any(1<=(d-x).days<=7 for x in active[p])
                if exp=="E09":assert consent[p] and completed[p]==5 and p in lastwin and 7<=(d-max(active[p])).days<=29
                if exp=="E11":assert any(1<=(d-x).days<=7 for x in active[p])
            assign[unit]=(d,v["variant"])
        elif name=="experiment_exposed":
            unit=v["unit_id"];a,arm=assign[unit];assert p not in exposed and a<=d<a+timedelta(days=duration) and arm==v["variant"]
            if plan is not None:assert p in plan.rows[unit].members and servers[p]==unit
            else:assert p==unit
            exposed[p]=(d,arm)
        elif name=="notification_sent":
            assert exp=="E09" and p not in notifications and consent[p] and assign[p][1]=="treatment" and p in exposed;notifications.add(p)
        elif name=="reactivation_opened":assert p in notifications and p not in opted and p not in opened;opened.add(p)
        elif name=="notification_opted_out":assert p in notifications and p not in opened and p not in opted;opted.add(p)
        elif name=="session_start":
            sessions[p].add(d);session_device[sid]=v["device_tier"]
        elif name=="game_crashed":crashes[p].add(d)
        elif name=="performance_sampled":
            assert exp=="E11" and session_device[sid]=="low" and p in exposed
            assert v["latency_ms"]==(100 if exposed[p][1]=="treatment" else 120)
        if name in ("currency_earned","currency_spent") and v["currency_id"]=="gold":
            gold[p]+=v["amount"]*(1 if name=="currency_earned" else -1);assert gold[p]>=0
            if v["reason"]=="quest_reward":
                assert exp=="E08" and (p,d) not in quests;quests.add((p,d))
                treated=p in exposed and exposed[p][1]=="treatment" and assign[p][0]<=d<assign[p][0]+timedelta(days=duration)
                assert v["amount"]==(55 if treated else 50)
    assert all(s["gold"]==gold[s["player_id"]] for s in states)
    if plan is not None:assert set(assign)==set(plan.rows)
    arms={}
    for arm in ("control","treatment"):
        units=[u for u,(d,a) in assign.items() if a==arm]
        pairs=[(p,assign[u][0]) for u in units for p in (plan.rows[u].members if plan is not None else (u,))]
        mature=[(p,d) for p,d in pairs if plan is not None or d+timedelta(days=duration)<=min(g.stop,registered[p]+timedelta(days=45))]
        y=[];observed=0;crashed=0
        for p,d in mature:
            end=d+timedelta(days=duration)
            days=sum(d<=x<end for x in active[p])
            if exp=="E08":y.append(int(any(d<=x<end and l>=10 for x,l in milestones[p])))
            elif exp=="E09":y.append(int(days>0))
            elif exp=="E11":
                if any(d<=x<end for x in sessions[p]):
                    observed+=1;crashed+=int(any(d<=x<end for x in crashes[p]))
            else:y.append(days)
        arms[arm]={"units":len(units),"assigned_players":len(pairs),"mature_players":len(mature),"exposed":sum(p in exposed for p,d in pairs),"censored":len(pairs)-len(mature),"mean_outcome":sum(y)/len(y) if y else None}
        if exp=="E11":arms[arm].update(observed_players=observed,crashed_observed_players=crashed,conditional_crash_free_rate=1-crashed/observed if observed else None)
    return {"experiment":exp,"events":len(events),"event_counts":dict(sorted(counts.items())),"arms":arms,"decision":"estimand_unresolved" if exp=="E11" else "inconclusive_fixture_not_powered","sha256":hashlib.sha256(json.dumps(events,sort_keys=True,separators=(",",":")).encode()).hexdigest()}
def main():
    evidence={"status":"PASS","focused_mechanisms":focused(),"players_per_fixture":180,"population":[evaluate(exp) for exp in ("E08","E09","E10","E11","E12")],"limitations":"Isolated bounded mechanism fixtures. E10 join overlay does not affect activity; E12 candidate campaign cap differs from catalog. E11 reports observed-session conditional rate only. No power, joint collision, guardrail inference or release claim."}
    out=R/"build/phase0c/experiment_batch_evidence.json";out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(evidence,indent=2)+"\n");print(json.dumps(evidence,indent=2))
if __name__=="__main__":main()
