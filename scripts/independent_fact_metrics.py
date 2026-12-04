"""Independent full-calendar fact-level references for existing candidate metrics.

No mart or metric SQL is used to construct the values. The date/version calendar
and qualified activity set are already independently checked by the caller.
Only the fixed integrated full-calendar population is in scope.
"""
from collections import defaultdict
from datetime import datetime,timedelta,timezone
from math import floor,ceil
from statistics import median

IDS=frozenset(("tax_net","platform_fees_net","currency_balance_p50","currency_balance_p90",
 "item_sources","item_sinks","level_duration_p50","xp_per_active_day","content_exhaustion_rate",
 "guild_participation_rate","coop_participation_rate","friend_engagement_rate","coop_completions",
 "crash_free_player_rate","latency_p95"))

def ratio(n,d):return n/d if d else None

def quantile(values,q):
    """Continuous quantile: linear interpolation at (n-1)*q."""
    if not 0<=q<=1:raise ValueError("invalid quantile")
    a=sorted(values)
    if not a:return None
    i=(len(a)-1)*q
    lo,hi=floor(i),ceil(i)
    return a[lo]+(a[hi]-a[lo])*(i-lo)

def payment_net(purchases,events):
    tax=sum(t for t,f in purchases);fee=sum(f for t,f in purchases)
    for kind,tr,fr,adj in events:
        if kind=="purchase_refunded":tax-=tr;fee-=fr
        elif kind=="fee_posted":fee+=adj
    return tax,fee

def social_reference(active,interactions,memberships):
    eligible={p for p,ds in active.items() if ds}
    coop=set();friends=set();missions=set();guild=set()
    for p,other,kind,party,mission in interactions:
        if kind=="coop_completed":
            coop.add(p);friends.add(p);missions.add((party,mission))
        elif kind=="friend_added":
            friends.add(p)
            if other is not None:friends.add(other)
    for p,start,stop in memberships:
        for day in active.get(p,()):
            close=datetime.combine(day+timedelta(days=1),datetime.min.time(),tzinfo=timezone.utc)
            if start<close and (stop is None or stop>=close):
                guild.add(p);break
    return dict(guild_participation_rate=ratio(len(guild),len(eligible)),
                coop_participation_rate=ratio(len(coop&eligible),len(eligible)),
                friend_engagement_rate=ratio(len(friends&eligible),len(eligible)),
                coop_completions=len(missions))

def reference(c,registered,active,start,end):
    # Existing fixture has one universe and all fact rows within its full calendar.
    first,last=c.execute("SELECT min(date_key),max(date_key) FROM dim_date").fetchone()
    stop,=c.execute("SELECT as_of_exclusive FROM mart_context").fetchone()
    assert first==start and end+timedelta(days=1)==stop
    assert c.execute("SELECT count(DISTINCT universe_id) FROM dim_player").fetchone()[0]==1
    assert all(start<=d<=end for d in registered.values())
    assert all(start<=d<=end for ds in active.values() for d in ds)
    fetch=lambda q:c.execute(q).fetchall()
    tax,fee=payment_net(fetch("SELECT tax_minor,fee_minor FROM fact_purchase"),
                        fetch("SELECT event_type,tax_reversal_minor,fee_reversal_minor,fee_adjustment_minor FROM fact_payment_event"))
    balances={p:0 for p in registered}
    for p,amount in fetch("SELECT player_id,signed_amount FROM fact_currency_transaction WHERE currency_id='gold'"):
        balances[p]+=amount
    quantities=[n for n, in fetch("SELECT signed_quantity FROM fact_inventory_transaction WHERE item_id='cosmetic_basic'")]
    attempts=fetch("SELECT player_id,level_id,outcome,duration_seconds FROM fact_level_attempt")
    durations=[duration for p,level,outcome,duration in attempts if outcome is not None and duration is not None]
    highest=defaultdict(int)
    for p,level,outcome,duration in attempts:
        if outcome=="completed":highest[p]=max(highest[p],int(level[1:]))
    cap,=c.execute("SELECT level_cap FROM calendar_version WHERE date_key=?",[end]).fetchone()
    final_active={p for p,ds in active.items() if end in ds}
    xp=sum(max(x,0) for x, in fetch("SELECT xp_delta FROM fact_progression WHERE progression_type='xp_earned'") if x is not None)
    crashed={p for p, in fetch("SELECT player_id FROM fact_technical_event WHERE event_type='game_crashed'")}
    eligible={p for p,ds in active.items() if ds}
    valid_sessions={sid for sid, in fetch("SELECT session_id FROM fact_session")}
    latency=[ms for sid,ms in fetch("SELECT session_id,latency_ms FROM fact_technical_event WHERE event_type='performance_sampled'") if sid in valid_sessions and ms is not None]
    result=dict(tax_net=tax,platform_fees_net=fee,
        currency_balance_p50=median(balances.values()) if balances else None,
        currency_balance_p90=quantile(balances.values(),.9),
        item_sources=sum(max(n,0) for n in quantities),item_sinks=sum(max(-n,0) for n in quantities),
        level_duration_p50=median(durations) if durations else None,
        xp_per_active_day=ratio(xp,sum(map(len,active.values()))),
        content_exhaustion_rate=ratio(sum(highest[p]>=cap for p in final_active),len(final_active)),
        crash_free_player_rate=ratio(len(eligible-crashed),len(eligible)),
        latency_p95=quantile(latency,.95))
    result.update(social_reference(active,
        fetch("SELECT player_id,other_player_id,interaction_type,party_id,mission_id FROM fact_social_interaction"),
        fetch("SELECT player_id,valid_from,valid_to FROM fact_guild_membership")))
    assert set(result)==IDS
    return result

def self_test():
    assert quantile([], .9) is None and quantile([7],.95)==7
    assert abs(quantile([0,10],.95)-9.5)<1e-12
    assert abs(quantile([20,0,10],.9)-18)<1e-12
    assert payment_net([(20,30),(4,6)],[("purchase_refunded",5,6,None),("fee_posted",None,None,-2),("payment_failed",None,None,None)])==(19,28)
    day=datetime(2025,1,1,tzinfo=timezone.utc).date()
    close=datetime(2025,1,2,tzinfo=timezone.utc)
    active={"a":{day},"b":{day},"c":set()}
    interactions=[("a","b","friend_added",None,None),("a",None,"coop_completed","party","m"),("b",None,"coop_completed","party","m"),("c",None,"coop_completed","other","m")]
    r=social_reference(active,interactions,[("a",close-timedelta(hours=1),close),("b",close,None)])
    assert r=={"guild_participation_rate":.5,"coop_participation_rate":1.,"friend_engagement_rate":1.,"coop_completions":2}
    assert ratio(0,0) is None and ratio(0,1)==0
    print("PASS: independent fact-reference quantile, signed payment reversal, social distinctness and boundary fixtures")
if __name__=="__main__":self_test()
