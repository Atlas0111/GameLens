"""Constructed experience observation fixtures; no new canonical events."""
from datetime import datetime,date,timezone,timedelta
from pathlib import Path
import sys
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/"simulator"))
from experience_observation import evaluate
def t(d,h=0):return datetime(2025,1,d,h,tzinfo=timezone.utc)
def d(day):return date(2025,1,day)
def e(i,n,p,at,v,s=None):return {"event_id":i,"event_name":n,"player_id":p,"session_id":s,"event_timestamp":at,"properties":v}
C={k:True for k in ("sessions","qualified_activity","network_error","support_ticket_created","survey_invited","survey_submitted")}
def rejected(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("invalid observation accepted")
def main():
    sessions=[{"session_id":"s1","player_id":"p1","started_at":t(1),"ended_at":t(1,2)},{"session_id":"s2","player_id":"p2","started_at":t(1),"ended_at":t(1,2)}]
    active=[("p1",d(1)),("p2",d(1)),("p1",d(2))]
    events=[
        e("n1","network_error","p1",t(1,1),{"error_code":"fixture","latency_ms":80},"s1"),
        e("n2","network_error","p1",t(1,1),{"error_code":"fixture","latency_ms":80},"s1"),
        e("s1","support_ticket_created","p1",t(2),{"feedback_id":"f1","category":"fixture"}),
        e("s2","support_ticket_created","inactive",t(2),{"feedback_id":"f2","category":"fixture"}),
        e("i1","survey_invited","p1",t(1),{"survey_id":"q","invitation_id":"i1"}),
        e("i2","survey_invited","p2",t(1),{"survey_id":"q","invitation_id":"i2"}),
        e("r1","survey_submitted","p1",t(2),{"feedback_id":"f3","rating":2,"survey_id":"q","invitation_id":"i1"}),
        e("i3","survey_invited","p1",t(3),{"survey_id":"q","invitation_id":"i3"}),
        e("r2","survey_submitted","p1",t(4),{"feedback_id":"f4","rating":5,"survey_id":"q","invitation_id":"i3"}),
        e("i4","survey_invited","p3",t(9),{"survey_id":"q","invitation_id":"i4"}),
        e("late","survey_submitted","p2",t(8),{"feedback_id":"f5","rating":1,"survey_id":"q","invitation_id":"i2"})
    ]
    def run(ev=events,c=C):return evaluate(sessions,active,ev,d(1),d(10),d(10),"q",c)
    x=run()
    assert x["metrics"]=={"network_error_rate":.5,"support_ticket_rate":.5,"survey_rating_mean":5.,"survey_response_rate":.5}
    assert x["denominators"]=={"valid_sessions":2,"active_players":2,"responding_players":1,"mature_invited_players":2}
    assert not x["publication_allowed"] and x==run(list(reversed(events)))
    rejected(lambda:run(events,dict(C,network_error=False)))
    rejected(lambda:run(events+[events[0]]))
    rejected(lambda:run([r for r in events if r["event_id"]!="i1"]))
    rejected(lambda:run([dict(events[0],session_id="missing")]+events[1:]))
    empty=evaluate([],[],[],d(1),d(2),d(2),"q",C)
    assert all(v is None for v in empty["metrics"].values())
    # Future active-day input must still fail at the exclusive as-of cutoff.
    rejected(lambda:evaluate(sessions,active,[],d(1),d(2),d(2),"q",C))
    # The fixture also contains Jan 2 activity; retain it with a valid later vintage.
    no_events=evaluate(sessions,active,[],d(1),d(2),d(3),"q",C)
    assert no_events["metrics"]=={"network_error_rate":0.,"support_ticket_rate":0.,"survey_rating_mean":None,"survey_response_rate":None}
    print("PASS: constructed experience observation fixtures; complete coverage, distinct session/ticket counts, invitation maturity, late response, latest rating, null/zero separation")
if __name__=="__main__":main()
