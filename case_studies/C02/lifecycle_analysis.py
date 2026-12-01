"""C02 candidate Kaplan-Meier and lifecycle evidence. Private aggregate only."""
from collections import Counter,defaultdict
from datetime import timedelta
from fractions import Fraction
from pathlib import Path
SQL=Path(__file__).with_name("analysis.sql").read_text()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def ratio(a,b):return a/b if b else None
def km(observations):
    bins=defaultdict(Counter)
    for duration,failed in observations:
        require(type(duration) is int and duration>=0 and type(failed) is bool,"invalid survival observation")
        bins[duration]["events" if failed else "censored"]+=1
    risk=len(observations);survival=Fraction(1);median=None;curve=[]
    for day,b in sorted(bins.items()):
        events,censored=b["events"],b["censored"]
        require(events+censored<=risk,"invalid risk set")
        survival*=Fraction(risk-events,risk)
        if median is None and survival<=Fraction(1,2):median=day
        curve.append({"day":day,"at_risk":risk,"events":events,"censored":censored,"survival":float(survival)})
        risk-=events+censored
    require(risk==0,"unreconciled survival population")
    return {"population":len(observations),"events":sum(r["events"] for r in curve),"censored":sum(r["censored"] for r in curve),"median_days":median,"curve":curve}
def validate(c,metrics):
    toy=km([(1,True),(1,False),(3,True),(4,False)])
    assert toy["median_days"]==3 and toy["curve"][0]["survival"]==.75 and toy["curve"][1]["survival"]==.375
    assert km([(0,False)])["median_days"] is None and km([])["curve"]==[]
    assert km([(1,True)])["curve"][0]["survival"]==0.
    rows=c.execute(SQL).fetchall()
    require(len({(u,p) for u,p,*_ in rows})==len(rows),"duplicate survival unit")
    reference=[];active=defaultdict(set)
    for u,p,d in c.execute("SELECT universe_id,player_id,date_key FROM mart_player_daily WHERE active").fetchall():active[(u,p)].add(d)
    for u,p,activation,churn,snapshot,duration,failed in rows:
        require(activation<=snapshot,"activation beyond snapshot")
        days=sorted(d for d in active[(u,p)] if activation<=d<=snapshot)
        require(bool(days) and days[0]==activation,"activation not supported by active day")
        first=None
        for i,d in enumerate(days):
            next_day=days[i+1] if i+1<len(days) else snapshot+timedelta(days=1)
            candidate=d+timedelta(days=30)
            if candidate<next_day and candidate<=snapshot:first=candidate;break
        require(first==churn,"independent first churn mismatch")
        expected=((first or snapshot)-activation).days,first is not None
        require(expected==(duration,failed),"duration mismatch")
        reference.append(expected)
    result=km(reference)
    require(result["median_days"]==metrics["median_time_to_churn"],"SQL/Python KM median mismatch")
    states=c.execute("SELECT count(*),count(*) FILTER(WHERE activated),count(*) FILTER(WHERE d1_mature),count(*) FILTER(WHERE activated_d1),count(*) FILTER(WHERE activated AND inactive_days BETWEEN 7 AND 29),count(*) FILTER(WHERE activated AND inactive_days>=30) FROM mart_player_lifetime").fetchone()
    n,activated,mature,d1,dormant,churned=states
    require(activated==result["population"],"activated population mismatch")
    # Do not equate current churn status with first confirmed churn history.
    current={"registered":n,"activated":activated,"never_activated":n-activated,"d1_mature":mature,"d1_activated":d1,"dormant":dormant,"currently_churned":churned,"currently_active_or_recent":activated-dormant-churned}
    for key,value in (("activation_rate",ratio(d1,mature)),("dormancy_rate",ratio(dormant,activated)),("churn_proxy_rate",ratio(churned,activated))):
        actual=metrics[key];require(actual==value or (actual is not None and value is not None and abs(actual-value)<1e-10),"lifecycle rate mismatch")
    return {"case_id":"C02","status":"candidate_private_fixture_only","snapshot":current,"first_churn_survival":result,"decision":"inconclusive_pending_recall_and_temporal_model","limitations":"Activation-conditioned first 30-day inactivity confirmation, right-censoring and tied exits. Current churn can reverse; first confirmation does not. Observational candidate, not causal recall or churn prediction. No public release."}
