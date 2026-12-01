"""Candidate isolated experience observation metrics.

Input is a private, explicitly complete fixture; no canonical telemetry inference.
All timestamps UTC. Selected date range closed-open. No survey free text or identifiers
in returned metrics. Seven-day response window is a proposed fixture interpretation.
"""
from collections import defaultdict
from datetime import datetime,date,timedelta,timezone
from canonical_config import read

POLICY=read("contracts/experience_observation_candidate.json")
def utc(t):
    if not isinstance(t,datetime) or t.tzinfo is None or t.utcoffset()!=timedelta(0):raise ValueError("UTC aware timestamp required")
    return t

def ratio(n,d):return n/d if d else None

def evaluate(sessions,active_days,events,start,end,as_of,survey_id,coverage):
    if not isinstance(start,date) or not isinstance(end,date) or not isinstance(as_of,date) or not start<end<=as_of or not survey_id:raise ValueError("invalid observation window")
    if coverage!={"sessions":True,"qualified_activity":True,"network_error":True,"support_ticket_created":True,"survey_invited":True,"survey_submitted":True}:raise ValueError("explicit complete fixture coverage required")
    cutoff=datetime.combine(as_of,datetime.min.time(),tzinfo=timezone.utc)
    session_index={}
    for row in sessions:
        if set(row)!={"session_id","player_id","started_at","ended_at"}:raise ValueError("unexpected session fields")
        sid=row["session_id"];p=row["player_id"];a=utc(row["started_at"]);b=utc(row["ended_at"])
        if not sid or not p or sid in session_index or not a<b<=cutoff:raise ValueError("invalid or duplicate session")
        session_index[sid]=(p,a,b)
    selected={sid for sid,(p,a,b) in session_index.items() if start<=a.date()<end}
    active=set()
    for p,d in active_days:
        if not p or not isinstance(d,date) or d>=as_of:raise ValueError("invalid active day")
        if start<=d<end:active.add(p)
    seen=set();feedback_ids=set();network=set();tickets=set();invitations={};responses={};ordered=[]
    for e in events:
        if set(e)!={"event_id","event_name","player_id","session_id","event_timestamp","properties"}:raise ValueError("unexpected event fields")
        t=utc(e["event_timestamp"]);eid=e["event_id"];p=e["player_id"]
        if not eid or eid in seen or not p or t>=cutoff:raise ValueError("invalid or duplicate event")
        seen.add(eid);ordered.append((t,eid,e))
    for t,eid,e in sorted(ordered):
        p=e["player_id"];sid=e["session_id"];v=e["properties"];name=e["event_name"]
        if name=="network_error":
            if set(v)!={"error_code","latency_ms"} or not v["error_code"] or type(v["latency_ms"]) is not int or v["latency_ms"]<0:raise ValueError("invalid network payload")
            if sid not in session_index:raise ValueError("network error missing valid session")
            owner,a,b=session_index[sid]
            if p!=owner or not a<=t<b:raise ValueError("network event outside session")
            if sid in selected:network.add(sid)
        elif name=="support_ticket_created":
            if set(v)!={"feedback_id","category"} or not v["category"] or not v["feedback_id"] or v["feedback_id"] in feedback_ids:raise ValueError("invalid ticket")
            feedback_ids.add(v["feedback_id"])
            if start<=t.date()<end and p in active:tickets.add(p)
        elif name=="survey_invited":
            if set(v)!={"survey_id","invitation_id"} or not v["survey_id"] or not v["invitation_id"] or v["invitation_id"] in invitations:raise ValueError("invalid invitation")
            invitations[v["invitation_id"]]=(p,v["survey_id"],t)
        elif name=="survey_submitted":
            if set(v)!={"feedback_id","rating","invitation_id","survey_id"} or not v["feedback_id"] or v["feedback_id"] in feedback_ids or type(v["rating"]) is not int or not 1<=v["rating"]<=5:raise ValueError("invalid survey response")
            feedback_ids.add(v["feedback_id"])
            inv=v["invitation_id"]
            if inv not in invitations or inv in responses:raise ValueError("orphan or duplicate response")
            owner,survey,a=invitations[inv]
            if (owner,survey)!=(p,v["survey_id"]) or t<a:raise ValueError("invitation mismatch")
            # Late responses are valid records but not in the declared response window.
            responses[inv]=(t,v["rating"],eid)
        else:raise ValueError("unsupported event")
    days=timedelta(days=POLICY["survey_response_days"])
    mature={};latest={}
    for inv,(p,survey,a) in sorted(invitations.items(),key=lambda item:(item[1][2],item[0])):
        if survey!=survey_id:continue
        r=responses.get(inv)
        valid=r is not None and a<=r[0]<a+days
        if start<=a.date()<end and a+days<=cutoff and p not in mature:mature[p]=bool(valid)
        if valid and start<=r[0].date()<end:
            if p not in latest or (r[0],r[2])>(latest[p][0],latest[p][2]):latest[p]=r
    return {"status":"candidate_isolated_fixture_only","metrics":{"network_error_rate":ratio(len(network),len(selected)),"support_ticket_rate":ratio(len(tickets),len(active)),"survey_rating_mean":ratio(sum(v[1] for v in latest.values()),len(latest)),"survey_response_rate":ratio(sum(mature.values()),len(mature))},"denominators":{"valid_sessions":len(selected),"active_players":len(active),"responding_players":len(latest),"mature_invited_players":len(mature)},"publication_allowed":False}
