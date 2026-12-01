"""C04 private descriptive equal-duration LiveOps windows; not incrementality."""
from collections import defaultdict
from pathlib import Path

SQL=Path(__file__).with_name("analysis.sql").read_text()

def require(ok,msg):
    if not ok:
        raise ValueError(msg)

def ratio(a,b):
    return a/b if b else None

def summarize(rows):
    events=defaultdict(dict)
    for universe,event,period,n,players,daily,posted,pass_net,active in rows:
        require(period in {"pre","event","post"} and n>0 and players>0,"invalid window")
        require(daily==posted,"daily/posting receipt mismatch")
        require(0<=active<=players*n,"invalid active days")
        group=events[(universe,event)]
        require(period not in group,"duplicate window")
        group[period]={"days":n,"players":players,"net_receipts_minor":posted,
                       "pass_net_minor":pass_net,"other_sku_net_minor":posted-pass_net,
                       "active_days":active,"net_per_player_day_minor":ratio(posted,players*n)}
    out=[]
    for (universe,event),w in sorted(events.items()):
        require(set(w)=={"pre","event","post"},"missing mature window")
        require(len({(x["days"],x["players"]) for x in w.values()})==1,"unmatched exposure")
        pre=w["pre"]
        deltas={period:{key:w[period][key]-pre[key] for key in
                       ("net_receipts_minor","pass_net_minor","other_sku_net_minor","active_days")}
                for period in ("event","post")}
        out.append({"universe":universe,"event":event,"windows":w,"difference_vs_pre":deltas})
    return out

def validate(c,metrics,start,stop):
    fixture=[("u","e","pre",2,3,10,10,4,5),("u","e","event",2,3,12,12,8,6),
             ("u","e","post",2,3,-1,-1,-2,0)]
    assert summarize(fixture)[0]["difference_vs_pre"]["event"]["other_sku_net_minor"]==-2
    assert summarize([])==[]
    try:
        summarize(fixture[:2])
    except ValueError:
        pass
    else:
        raise AssertionError("incomplete window accepted")
    events=summarize(c.execute(SQL,[start,stop]).fetchall())
    return {"case_id":"C04","status":"candidate_private_fixture_only",
            "mature_nonempty_event_windows":events,
            "participation_rate":metrics["event_participation_rate"],
            "pass_purchase_rate":metrics["pass_purchase_rate"],
            "pass_gross_bookings":metrics["pass_gross_bookings"],
            "post_event_active_rate":metrics["post_event_active_rate"],
            "decision":"hold_pending_randomized_E06_E07_E12",
            "limitations":"Fixed start-eligible cohort registered before pre-window; includes nonparticipants. UTC date windows of equal event duration; excludes immature or empty cohorts. Other SKU is not non-event spend. Seasonal overlap, selection, pretrends and spillovers uncontrolled; no causal incremental receipts or cannibalization estimate. Private only."}
