"""C08 historical daily reconciliation, lagged alerts and descriptive net bridge."""
from pathlib import Path
from collections import defaultdict
from datetime import timedelta
from fractions import Fraction
from statistics import median
SQL=Path(__file__).with_name("analysis.sql").read_text()

def require(ok,msg):
    if not ok:raise ValueError(msg)

def alerts(days):
    """Use only 28 preceding days; alert below half a positive historical median."""
    out=[]
    for i,(day,dau,net) in enumerate(days):
        if i<28:continue
        base=median(x[2] for x in days[i-28:i])
        if base>0 and net<base/2:
            out.append({"date":day.isoformat(),"actual_minor":net,"prior28_median_minor":base})
    return out

def bridge(before,after):
    a,n=before;b,m=after
    if not a or not b:return {"net_delta_minor":m-n,"drivers":None}
    activity=Fraction(b-a)*Fraction(n,a)
    yield_change=Fraction(b)*(Fraction(m,b)-Fraction(n,a))
    require(activity+yield_change==m-n,"nonzero bridge residual")
    return {"net_delta_minor":m-n,"drivers":{"activity_minor":float(activity),"yield_minor":float(yield_change)},"residual_minor":0}

def validate(c,metrics,forecast,candidate):
    from datetime import date
    x=date(2024,1,1)
    fixture=[(x+timedelta(days=i),10,100) for i in range(28)]+[(x+timedelta(days=28),5,10)]
    assert len(alerts(fixture))==1 and alerts(fixture[:28])==[]
    assert bridge((10,100),(20,150))["drivers"]=={"activity_minor":100.0,"yield_minor":-50.0}
    assert bridge((0,0),(1,2))["drivers"] is None
    series=defaultdict(list)
    for u,d,a,n,posted,g,r,t,f in c.execute(SQL).fetchall():
        require(n==posted==g-r-t-f and a>=0,"daily receipts mismatch")
        series[u].append((d,a,n))
    reports=[]
    for u,days in sorted(series.items()):
        require(all(b[0]-a[0]==timedelta(days=1) for a,b in zip(days,days[1:])),"noncontiguous calendar")
        before=days[-56:-28];after=days[-28:]
        require(len(before)==len(after)==28,"incomplete windows")
        totals=lambda rows:(sum(r[1] for r in rows),sum(r[2] for r in rows))
        flags=alerts(days)
        reports.append({"universe":u,"observed_days":len(days),"alert_count":len(flags),
                        "latest_alerts":flags[-5:],"last28_vs_prior28":bridge(totals(before),totals(after))})
    require(sum(n for days in series.values() for _,_,n in days)==metrics["net_receipts"],"total receipts mismatch")
    return {"case_id":"C08","status":"candidate_private_fixture_only","daily_diagnostics":reports,
            "payment_success_rate":metrics["payment_success_rate"],"forecast_baseline_status":forecast["status"],
            "forecast_summaries":forecast["summaries"],"forecast_candidate_comparison":candidate["summaries"],"decision":"hold_incident_attribution_pending_investigation",
            "limitations":"Lagged heuristic alerts, not calibrated anomaly detection; signed net receipts, adjacent 28-day player-day bridge. No causal root cause or outage onset inference. Matched rolling-origin baseline and fixed weekday mean candidate; external validation and scenarios pending."}
