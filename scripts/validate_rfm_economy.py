"""Private observed RFM segmentation and static currency sensitivity."""
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

SQL=Path(__file__).with_name("rfm_segmentation.sql").read_text()

def segment(recency,orders,net):
    if orders<0 or (recency is not None and recency<0):
        raise ValueError("invalid RFM counts")
    if orders:
        if recency is None or recency>27:raise ValueError("inconsistent order recency")
        if net<=0:return "recent_buyer_nonpositive_net"
        if orders>=2:return "recent_repeat_positive_net"
        return "recent_single_positive_net"
    if recency is not None:
        if recency<=27:raise ValueError("missing recent order")
        return "historical_buyer_no_recent_order"
    return "no_observed_order"

def rfm(c,end):
    start=end-timedelta(days=27)
    players={(u,p):(last,orders,net) for u,p,last,orders,net in c.execute(SQL,[end,end,end,end]).fetchall()}
    reference={(u,p):[None,0,0] for u,p in c.execute(
        "SELECT universe_id,player_id FROM dim_player WHERE CAST(registered_at AS DATE)<=?",[start]).fetchall()}
    for u,p,d in c.execute("SELECT universe_id,player_id,CAST(settled_at AS DATE) FROM fact_purchase WHERE CAST(settled_at AS DATE)<=?",[end]).fetchall():
        if (u,p) not in reference:continue
        row=reference[(u,p)]
        row[0]=max(row[0],d) if row[0] else d
        row[1]+=d>=start
    for u,p,net in c.execute("SELECT universe_id,player_id,sum(net_minor) FROM payment_postings WHERE date_key BETWEEN ? AND ? GROUP BY 1,2",[start,end]).fetchall():
        if (u,p) in reference:reference[(u,p)][2]=net
    assert players=={k:tuple(v) for k,v in reference.items()}
    groups=defaultdict(lambda:{"players":0,"settled_orders":0,"signed_net_minor":0})
    for (u,p),(last,orders,net) in players.items():
        key=(u,segment((end-last).days if last else None,orders,net))
        row=groups[key];row["players"]+=1;row["settled_orders"]+=orders;row["signed_net_minor"]+=net
    result=[dict(v,universe=u,segment=s) for (u,s),v in sorted(groups.items())]
    assert sum(r["players"] for r in result)==len(players)
    assert sum(r["signed_net_minor"] for r in result)==sum(r[2] for r in players.values())
    return {"status":"candidate_private_fixture_only","window_start":start.isoformat(),
            "window_end":end.isoformat(),"population":len(players),"segments":result,
            "limitations":"Fixed rule-based segments, not clustering or causal targeting. Recency is last observed settled order, frequency is 28-day settled orders, monetary is signed net postings. Registrations with incomplete 28-day exposure excluded."}

def sensitivity(c):
    # Scale all observed currency credits/debits by integer percentages.
    # Balances are exact hundredths of currency units, not executable transactions.
    q="""WITH scenarios AS (SELECT * FROM (VALUES (90,100),(100,100),(110,100),(100,90),(100,110)) v(credit_pct,debit_pct)),
    paths AS (
     SELECT e.universe_id,e.asset_id,e.player_id,e.date_key,s.credit_pct,s.debit_pct,
     sum(e.credits*s.credit_pct-e.debits*s.debit_pct) OVER(
       PARTITION BY e.universe_id,e.asset_id,e.player_id,s.credit_pct,s.debit_pct ORDER BY e.date_key ROWS UNBOUNDED PRECEDING) AS scaled_balance,
     e.closing_balance
     FROM mart_economy_daily e CROSS JOIN scenarios s WHERE e.asset_type='currency'
    ), players AS (
     SELECT universe_id,asset_id,player_id,credit_pct,debit_pct,min(scaled_balance) AS min_balance,
     arg_max(scaled_balance,date_key) AS end_balance,
     count(*) FILTER(WHERE credit_pct=100 AND debit_pct=100 AND scaled_balance<>100*closing_balance) AS mismatches
     FROM paths GROUP BY 1,2,3,4,5
    )
    SELECT universe_id,asset_id,credit_pct,debit_pct,count(*),count(*) FILTER(WHERE min_balance<0),
    sum(end_balance),quantile_cont(end_balance,.9),sum(mismatches)
    FROM players GROUP BY 1,2,3,4 ORDER BY 1,2,3,4"""
    out=[]
    for u,asset,cp,dp,n,negative,total,p90,mismatches in c.execute(q).fetchall():
        assert n>0 and 0<=negative<=n and mismatches==0
        if cp==dp==100:assert negative==0
        out.append({"universe":u,"currency":asset,"credit_pct":cp,"debit_pct":dp,
                    "players":n,"players_with_negative_daily_path":negative,
                    "closing_balance_hundredths":total,"closing_p90_hundredths":p90})
    by=defaultdict(dict)
    for r in out:by[(r["universe"],r["currency"])][(r["credit_pct"],r["debit_pct"])]=r
    for groups in by.values():
        assert set(groups)=={(90,100),(100,100),(110,100),(100,90),(100,110)}
        base=groups[(100,100)]
        assert groups[(90,100)]["closing_balance_hundredths"]<=base["closing_balance_hundredths"]<=groups[(110,100)]["closing_balance_hundredths"]
        assert groups[(100,110)]["closing_balance_hundredths"]<=base["closing_balance_hundredths"]<=groups[(100,90)]["closing_balance_hundredths"]
        assert all(r["players"]==base["players"] for r in groups.values())
    return {"status":"candidate_private_fixture_only","scenarios":out,
            "limitations":"Static proportional replay of observed daily flows, not behavioral simulation or feasible intervention. Negative paths indicate accounting stress, not actual inventory. No modeled demand, progression or E08 causal effects."}

def validate(c,end):
    assert segment(0,1,0)=="recent_buyer_nonpositive_net"
    assert segment(27,2,1)=="recent_repeat_positive_net"
    assert segment(28,0,-10)=="historical_buyer_no_recent_order"
    assert segment(None,0,0)=="no_observed_order"
    try:segment(28,1,5)
    except ValueError:pass
    else:raise AssertionError("invalid RFM accepted")
    return rfm(c,end),sensitivity(c)
