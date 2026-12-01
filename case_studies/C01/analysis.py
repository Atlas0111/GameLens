"""C01 private candidate descriptive evidence, not a rollout recommendation."""
from datetime import date,timedelta
from fractions import Fraction
from pathlib import Path
from math import ceil
from collections import Counter
SQL=Path(__file__).with_name("analysis.sql").read_text()
KEYS=("active_player_days","active_payer_days","active_orders","active_gross_minor","exception_orders","exception_gross_minor","total_orders","gross_minor")
DRIVERS=("activity","conversion","frequency","basket")
def ratio(a,b):return a/b if b else None
def require(ok,msg):
    if not ok:raise ValueError(msg)
def check(r):
    require(all(type(r[k]) is int and r[k]>=0 for k in KEYS),"invalid counts")
    require(r["active_payer_days"]<=min(r["active_player_days"],r["active_orders"]),"invalid active population")
    require(r["total_orders"]==r["active_orders"]+r["exception_orders"] and r["gross_minor"]==r["active_gross_minor"]+r["exception_gross_minor"],"reconciliation")
    require(bool(r["active_orders"])==bool(r["active_payer_days"]) and (r["active_orders"]>0 or not r["active_gross_minor"]) and (r["exception_orders"]>0 or not r["exception_gross_minor"]),"gross without orders")
def factors(r):
    a,p,o,g=(r[k] for k in KEYS[:4])
    return (Fraction(a),Fraction(p,a),Fraction(o,p),Fraction(g,o)) if a and p and o else None
def product(xs):
    z=Fraction(1)
    for x in xs:z*=x
    return z
def bridge(a,b):
    check(a);check(b)
    delta=b["gross_minor"]-a["gross_minor"]
    exception=b["exception_gross_minor"]-a["exception_gross_minor"]
    x,y=factors(a),factors(b)
    result={"gross_change_minor":delta,"exception_change_minor":exception}
    if x is None or y is None:return dict(result,status="undefined_factor_denominator",drivers=None,residual_minor=None)
    parts={};previous=product(x)
    for i,k in enumerate(DRIVERS):
        current=product(y[:i+1]+x[i+1:]);parts[k]=current-previous;previous=current
    require(Fraction(delta)-sum(parts.values())-exception==0,"nonzero residual")
    return dict(result,status="candidate_descriptive",drivers={k:{"numerator":v.numerator,"denominator":v.denominator,"minor_units":float(v)} for k,v in parts.items()},residual_minor=0)
def window(c,a,b):
    r=dict(zip(KEYS,c.execute(SQL,[a,b,a,b]).fetchone()));check(r)
    # Independent direct player-day and order reference.
    active=set(c.execute("SELECT player_id,date_key FROM mart_player_daily WHERE active AND date_key>=? AND date_key<?",[a,b]).fetchall())
    orders=c.execute("SELECT player_id,CAST(settled_at AS DATE),gross_minor,sku_id FROM fact_purchase WHERE CAST(settled_at AS DATE)>=? AND CAST(settled_at AS DATE)<?",[a,b]).fetchall()
    ao=[x for x in orders if x[:2] in active];ex=[x for x in orders if x[:2] not in active]
    expected=(len(active),len({x[:2] for x in ao}),len(ao),sum(x[2] for x in ao),len(ex),sum(x[2] for x in ex),len(orders),sum(x[2] for x in orders))
    require(tuple(r[k] for k in KEYS)==expected,"independent source mismatch")
    gross,net=c.execute("SELECT coalesce(sum(gross_bookings_minor),0),coalesce(sum(net_receipts_minor),0) FROM mart_revenue_daily WHERE date_key>=? AND date_key<?",[a,b]).fetchone()
    require(gross==r["gross_minor"],"gross mart mismatch")
    payers=Counter();sku=Counter()
    for p,d,g,s in orders:payers[p]+=g;sku[s]+=g
    top=sum(sorted(payers.values(),reverse=True)[:ceil(.01*len(payers))])
    return dict(r,start=a.isoformat(),end_exclusive=b.isoformat(),net_receipts_minor=net,payer_day_conversion=ratio(r["active_payer_days"],r["active_player_days"]),orders_per_active_payer_day=ratio(r["active_orders"],r["active_payer_days"]),active_aov_minor=ratio(r["active_gross_minor"],r["active_orders"]),gross_excluding_top_minor=gross-top,sku_gross_minor=dict(sorted(sku.items())))
def validate(c):
    def sample(a,p,o,g,e,x):return dict(zip(KEYS,(a,p,o,g,e,x,o+e,g+x)))
    x=bridge(sample(100,10,20,1000,1,50),sample(200,20,40,2000,2,100))
    assert x["residual_minor"]==0 and x["gross_change_minor"]==1050 and x["drivers"]["activity"]["minor_units"]==1000
    assert bridge(sample(100,0,0,0,0,0),sample(100,10,10,500,0,0))["drivers"] is None
    u,stop=c.execute("SELECT universe_id,as_of_exclusive FROM mart_context").fetchone()
    anchor=date(2024,9,1);a=anchor-timedelta(days=28);b=anchor+timedelta(days=28)
    require(b<=stop,"incomplete windows")
    before=window(c,a,anchor);after=window(c,anchor,b)
    return {"status":"candidate_private_fixture_only","case_id":"C01","universe":u,"as_of_exclusive":stop.isoformat(),"before":before,"after":after,"bridge":bridge(before,after),"gross_change_excluding_top_minor":after["gross_excluding_top_minor"]-before["gross_excluding_top_minor"],"decision":"inconclusive_pending_causal_evidence","limitations":"Adjacent matched-weekday 28-day windows around S05 pricing start. Fixed-order bridge is order dependent, player-day conversion differs from period payer rate. Sparse fixture may yield undefined factors. No causal attribution, no public release, no full case completion."}
