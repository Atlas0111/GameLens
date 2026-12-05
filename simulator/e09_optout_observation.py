"""Isolated E09 opt-out observation scenario, never actual CRM telemetry."""
from datetime import datetime,timedelta,timezone,date
from hashlib import sha256
import json,sqlite3
from math import isclose
from canonical_config import read

CONTEXT="E09_optout_observation_fixture"
UNIVERSE="aether-e09-optout-scenario-v1"
ARMS=("control","treatment")
def need(ok,msg):
    if not ok:raise ValueError(msg)
def timestamp(v):
    need(isinstance(v,datetime) and v.tzinfo is not None and v.utcoffset()==timedelta(0),"UTC timestamp required")
    return v
def protocol():
    p=next(p for p in read("contracts/experiments.json") if p["id"]=="E09")
    need(p["unit"]=="player" and p["status"]=="preregistered_draft" and p["followup_days"]==14 and any(g["metric_id"]=="experiment_optout_rate" for g in p["guardrails"]),"E09 protocol drift")
    return p
def evaluate(assignments,observations,events,as_of):
    p=protocol();timestamp(as_of);index={};mature={}
    for r in assignments:
        need(set(r)=={"player_id","variant","assigned_at","eligible","consented"},"assignment fields")
        a=timestamp(r["assigned_at"]);player=r["player_id"]
        need(isinstance(player,str) and player and player not in index and r["variant"] in ARMS and r["eligible"] is True and r["consented"] is True,"invalid frozen assignment")
        need(date.fromisoformat(p["enrollment_start"])<=a.date()<=date.fromisoformat(p["enrollment_end"]) and a<as_of,"assignment outside observed enrollment")
        stop=a+timedelta(days=p["followup_days"])
        index[player]=(r["variant"],a,stop)
        if stop<=as_of:mature[player]=r["variant"]
    coverage={}
    for r in observations:
        need(set(r)=={"player_id","observed_from","observed_through_exclusive","complete"},"coverage fields")
        player=r["player_id"]
        need(player in index and player not in coverage and type(r["complete"]) is bool,"invalid observation identity")
        start,end=timestamp(r["observed_from"]),timestamp(r["observed_through_exclusive"])
        need(start<end<=as_of,"invalid observation interval")
        coverage[player]=(start,end,r["complete"])
    for player in mature:
        arm,a,b=index[player]
        need(player in coverage and coverage[player][2] and coverage[player][0]<=a and coverage[player][1]>=b,"missing mature optout observation")
    seen=set();opted=set()
    for e in events:
        need(set(e)=={"event_id","player_id","occurred_at","event_name","experiment","universe"},"event fields")
        eid,player,t=e["event_id"],e["player_id"],timestamp(e["occurred_at"])
        need(isinstance(eid,str) and eid and eid not in seen and player in index and e["event_name"]=="experiment_opted_out" and e["experiment"]=="E09" and e["universe"]==UNIVERSE,"invalid optout identity or scope")
        seen.add(eid)
        _,a,b=index[player]
        need(a<=t<as_of,"event outside observed assignment")
        need(player in coverage and coverage[player][0]<=t<coverage[player][1],"event outside observed interval")
        if player in mature and t<b:opted.add(player)
    arms={}
    for arm in ARMS:
        n=sum(v==arm for v in mature.values());x=sum(mature[player]==arm for player in opted)
        arms[arm]={"mature_assigned":n,"opted_out":x,"rate":x/n if n else None}
    n=len(mature);x=len(opted)
    return {"arms":arms,"assigned":len(index),"immature":len(index)-n,"mature_assigned":n,"opted_out":x,"experiment_optout_rate":x/n if n else None}

def reference(assignments,events,as_of):
    # Independent SQL left join preserves non-exposed/non-opting-out assigned accounts.
    iso=lambda t:t.isoformat(timespec="microseconds")
    with sqlite3.connect(":memory:") as c:
        c.execute("CREATE TABLE a(player TEXT PRIMARY KEY,arm TEXT,start TEXT,stop TEXT)")
        c.execute("CREATE TABLE e(player TEXT,t TEXT)")
        c.executemany("INSERT INTO a VALUES(?,?,?,?)",[(r["player_id"],r["variant"],iso(r["assigned_at"]),iso(r["assigned_at"]+timedelta(days=14))) for r in assignments])
        c.executemany("INSERT INTO e VALUES(?,?)",[(r["player_id"],iso(r["occurred_at"])) for r in events])
        rows=c.execute("SELECT a.arm,COUNT(DISTINCT a.player),COUNT(DISTINCT e.player) FROM a LEFT JOIN e ON a.player=e.player AND e.t>=a.start AND e.t<a.stop WHERE a.stop<=? GROUP BY a.arm",[iso(as_of)]).fetchall()
    return {arm:(n,x) for arm,n,x in rows}

def inputs():
    # Constructed eligibility, arms and telemetry: not an E09 recruitment or treatment run.
    a=datetime(2025,9,1,12,tzinfo=timezone.utc)
    as_of=a+timedelta(days=16)
    assignments=[{"player_id":f"scenario-{i}","variant":ARMS[i%2],"assigned_at":a,"eligible":True,"consented":True} for i in range(24)]
    assignments.append({"player_id":"immature","variant":"control","assigned_at":a+timedelta(days=10),"eligible":True,"consented":True})
    observations=[{"player_id":r["player_id"],"observed_from":r["assigned_at"],"observed_through_exclusive":as_of,"complete":True} for r in assignments]
    def event(i,player,t):return {"event_id":f"optout-{i}","player_id":player,"occurred_at":t,"event_name":"experiment_opted_out","experiment":"E09","universe":UNIVERSE}
    events=[event(1,"scenario-0",a),event(2,"scenario-0",a+timedelta(days=1)),event(3,"scenario-3",a+timedelta(days=2)),event(4,"scenario-5",a+timedelta(days=13)),event(5,"scenario-7",a+timedelta(days=14)),event(6,"immature",a+timedelta(days=11))]
    return assignments,observations,events,as_of

def build():
    a,o,e,t=inputs();r=evaluate(a,o,e,t)
    ref=reference(a,e,t)
    need(all((r["arms"][arm]["mature_assigned"],r["arms"][arm]["opted_out"])==ref.get(arm,(0,0)) for arm in ARMS),"independent optout mismatch")
    need(r["mature_assigned"]==sum(n for n,x in ref.values()) and r["opted_out"]==sum(x for n,x in ref.values()),"pooled optout mismatch")
    return {"status":"PASS","context":CONTEXT,"experiment":"E09","universe":UNIVERSE,"synthetic":True,"canonical_telemetry":False,"protocol_approved":False,"publication_allowed":False,"ship_eligible":False,"as_of_exclusive":t.isoformat(),"followup_days":14,"input_sha256":sha256(json.dumps([a,o,e],sort_keys=True,default=str,separators=(",",":")).encode()).hexdigest(),"independent_comparisons":3,**r}

def validate_report(r):
    need(r==build(),"optout evidence mismatch")
    return r["experiment_optout_rate"]

def focused():
    a,o,e,t=inputs()
    r=build()
    assert r["assigned"]==25 and r["immature"]==1 and r["mature_assigned"]==24 and r["opted_out"]==3
    assert r["arms"]["control"]["rate"]==1/12 and r["arms"]["treatment"]["rate"]==2/12 and r["experiment_optout_rate"]==.125
    assert evaluate(a,o,[],t)["experiment_optout_rate"]==0.
    assert evaluate([],[],[],t)["experiment_optout_rate"] is None
    assert evaluate(a,o,list(reversed(e)),t)==evaluate(a,o,e,t)
    def reject(fn):
        try:fn()
        except ValueError:return
        raise AssertionError("unsafe optout evidence accepted")
    reject(lambda:evaluate(a,o[1:],e,t))
    reject(lambda:evaluate(a,[dict(o[0],complete=False)]+o[1:],e,t))
    reject(lambda:evaluate(a,o,e+[e[0]],t))
    reject(lambda:evaluate(a,o,[dict(e[0],occurred_at=a[0]["assigned_at"]-timedelta(seconds=1))],t))
    reject(lambda:evaluate(a,o,[dict(e[0],player_id="unassigned")],t))
    reject(lambda:validate_report(dict(r,publication_allowed=True)))
    print("PASS: E09 constructed optout, distinct players, maturity, half-open boundary, missing coverage, zero/null, SQL reconciliation")
if __name__=="__main__":focused()
