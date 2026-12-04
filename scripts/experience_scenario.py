"""Synthetic telemetry scenario on existing verified base activity; not canonical telemetry."""
from datetime import datetime,timedelta,timezone
from hashlib import sha256
import json
from math import isclose
from experience_observation import evaluate,POLICY

IDS={"network_error_rate","support_ticket_rate","survey_rating_mean","survey_response_rate"}
COVERAGE={k:True for k in ("sessions","qualified_activity","network_error","support_ticket_created","survey_invited","survey_submitted")}
DEN={"network_error_rate":"valid_sessions","support_ticket_rate":"active_players","survey_rating_mean":"responding_players","survey_response_rate":"mature_invited_players"}

def need(ok,msg):
    if not ok:raise ValueError(msg)

def validate_report(r):
    need(r["status"]=="PASS" and r["context"]=="experience_observation_fixture" and r["synthetic"] is True and r["canonical_telemetry"] is False and r["publication_allowed"] is False,"unsafe experience context")
    need(r["coverage"]==COVERAGE and set(r["metrics"])==set(r["numerators"])==IDS and set(r["denominators"])==set(DEN.values()),"experience support mismatch")
    need(r["independent_metric_ids"]==sorted(IDS),"experience reference incomplete")
    for k in IDS:
        n,d,v=r["numerators"][k],r["denominators"][DEN[k]],r["metrics"][k]
        need(type(n) is int and type(d) is int and d>=0 and 0<=n<=d*(5 if k=="survey_rating_mean" else 1),"invalid experience count")
        need(k!="survey_rating_mean" or n>=d,"invalid rating sum")
        need(v is None if not d else type(v) in (float,int) and isclose(v,n/d,rel_tol=1e-12,abs_tol=1e-12),"experience metric mismatch")
    return r["metrics"]

def scenario(sessions,active,start,end,as_of,universe):
    need(POLICY["survey_response_days"]==7,"scenario policy drift")
    sessions=sorted(sessions,key=lambda r:r["session_id"])
    active=sorted(set(active))
    events=[]
    def emit(name,p,t,props,sid=None):
        events.append({"event_id":"scenario-"+str(len(events)),"event_name":name,"player_id":p,"event_timestamp":t,"properties":props,"session_id":sid})
    for i,s in enumerate(sessions):
        if i%4==0:
            t=s["started_at"]+(s["ended_at"]-s["started_at"])/2
            emit("network_error",s["player_id"],t,{"error_code":"scenario","latency_ms":100},s["session_id"])
            if i==0:emit("network_error",s["player_id"],t,{"error_code":"scenario","latency_ms":100},s["session_id"])
    first={}
    for p,d in active:first.setdefault(p,d)
    for i,(p,d) in enumerate(sorted(first.items())):
        t=datetime.combine(d,datetime.min.time(),tzinfo=timezone.utc)+timedelta(hours=22)
        if i%3==0:emit("support_ticket_created",p,t,{"feedback_id":f"ticket-{i}","category":"scenario"})
        inv=f"invite-{i}"
        emit("survey_invited",p,t,{"survey_id":"scenario-q","invitation_id":inv})
        if i%2==0:emit("survey_submitted",p,t+timedelta(minutes=30),{"feedback_id":f"rating-{i}","rating":1+i%5,"survey_id":"scenario-q","invitation_id":inv})
    measured=evaluate(sessions,active,events,start,end,as_of,"scenario-q",COVERAGE)
    # Independent SQL over scenario input records, not evaluator internals.
    import duckdb
    with duckdb.connect(":memory:") as db:
        db.execute("SET TimeZone='UTC'");db.execute("SET threads=1")
        db.execute("CREATE TABLE s(sid VARCHAR,p VARCHAR,a TIMESTAMPTZ,b TIMESTAMPTZ)")
        db.execute("CREATE TABLE a(p VARCHAR,d DATE)")
        db.execute("CREATE TABLE e(id VARCHAR,kind VARCHAR,p VARCHAR,sid VARCHAR,t TIMESTAMPTZ,inv VARCHAR,rating INTEGER)")
        if sessions:db.executemany("INSERT INTO s VALUES (?,?,?,?)",[(r["session_id"],r["player_id"],r["started_at"],r["ended_at"]) for r in sessions])
        if active:db.executemany("INSERT INTO a VALUES (?,?)",active)
        if events:db.executemany("INSERT INTO e VALUES (?,?,?,?,?,?,?)",[(r["event_id"],r["event_name"],r["player_id"],r["session_id"],r["event_timestamp"],r["properties"].get("invitation_id"),r["properties"].get("rating")) for r in events])
        db.execute("CREATE VIEW valid AS SELECT r.*,i.t AS invited_at FROM e r JOIN e i ON r.inv=i.inv AND r.p=i.p WHERE r.kind='survey_submitted' AND i.kind='survey_invited' AND r.t>=i.t AND r.t<i.t+INTERVAL 7 DAY")
        db.execute("CREATE VIEW latest AS SELECT rating FROM valid QUALIFY row_number() OVER(PARTITION BY p ORDER BY t DESC,id DESC)=1")
        db.execute("CREATE TEMP TABLE mature AS SELECT i.p,i.inv FROM e i WHERE i.kind='survey_invited' AND i.t+INTERVAL 7 DAY<=CAST(? AS TIMESTAMPTZ)",[datetime.combine(as_of,datetime.min.time(),tzinfo=timezone.utc)])
        scalar=lambda q:db.execute(q).fetchone()[0]
        den={"valid_sessions":scalar("SELECT count(*) FROM s"),"active_players":scalar("SELECT count(DISTINCT p) FROM a"),"responding_players":scalar("SELECT count(*) FROM latest"),"mature_invited_players":scalar("SELECT count(DISTINCT p) FROM mature")}
        num={"network_error_rate":scalar("SELECT count(DISTINCT s.sid) FROM s JOIN e ON s.sid=e.sid AND s.p=e.p AND e.t>=s.a AND e.t<s.b WHERE e.kind='network_error'"),"support_ticket_rate":scalar("SELECT count(DISTINCT e.p) FROM e JOIN a USING(p) WHERE e.kind='support_ticket_created'"),"survey_rating_mean":scalar("SELECT coalesce(sum(rating),0) FROM latest"),"survey_response_rate":scalar("SELECT count(DISTINCT mature.p) FROM mature JOIN valid USING(p,inv)")}
    need(measured["denominators"]==den and measured["publication_allowed"] is False,"scenario denominator mismatch")
    report={"status":"PASS","context":"experience_observation_fixture","synthetic":True,"canonical_telemetry":False,"publication_allowed":False,"coverage":COVERAGE,"source_universe":universe,"window":{"start":start.isoformat(),"end_exclusive":end.isoformat(),"as_of_exclusive":as_of.isoformat()},"input_sha256":sha256(json.dumps([sessions,active,events],sort_keys=True,default=str,separators=(",",":")).encode()).hexdigest(),"metrics":measured["metrics"],"numerators":num,"denominators":den,"independent_metric_ids":sorted(IDS)}
    validate_report(report)
    return report

def from_db(c,active,end,universe):
    start=end-timedelta(days=27);stop=end+timedelta(days=1)
    rows=c.execute("SELECT session_id,player_id,started_at,ended_at FROM fact_session WHERE CAST(started_at AS DATE)>=? AND CAST(started_at AS DATE)<? ORDER BY session_id",[start,stop]).fetchall()
    sessions=[dict(zip(("session_id","player_id","started_at","ended_at"),r)) for r in rows]
    days=sorted((p,d) for p,ds in active.items() for d in ds if start<=d<stop)
    need(sessions and days,"empty base scenario")
    report=scenario(sessions,days,start,stop,stop,universe)
    need(all(d>0 for d in report["denominators"].values()),"insufficient scenario denominators")
    return report
