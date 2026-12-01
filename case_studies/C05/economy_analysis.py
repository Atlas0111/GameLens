"""C05 descriptive currency conservation and mature tenure diagnostics."""
from pathlib import Path

SQL=Path(__file__).with_name("analysis.sql").read_text()
TENURE_SQL="""SELECT e.universe_id,e.asset_id,date_diff('day',CAST(p.registered_at AS DATE),e.date_key) AS age,
 count(*),sum(e.closing_balance),quantile_cont(e.closing_balance,.5),quantile_cont(e.closing_balance,.9),
 max(e.closing_balance)
 FROM mart_economy_daily e JOIN dim_player p USING(universe_id,player_id)
 WHERE e.asset_type='currency' AND date_diff('day',CAST(p.registered_at AS DATE),e.date_key) IN (7,30,90)
 GROUP BY 1,2,3 ORDER BY 1,2,3"""

def ratio(a,b):
    return a/b if b else None

def ledger(row):
    universe,asset,credits,debits,net,balance,negative,raw_credits,raw_debits,raw_net=row
    if (credits,debits,net)!=(raw_credits,raw_debits,raw_net) or credits-debits!=net or balance!=net or negative:
        raise ValueError("currency conservation failure")
    return {"universe":universe,"currency":asset,"credits":credits,"debits":debits,
            "net":net,"closing_balance":balance,"source_sink_ratio":ratio(credits,debits)}

def validate(c,metrics,end):
    assert ledger(("u","gold",10,0,10,10,0,10,0,10))["source_sink_ratio"] is None
    try:
        ledger(("u","gold",10,2,8,9,0,10,2,8))
    except ValueError:
        pass
    else:
        raise AssertionError("broken ledger accepted")
    flows=[ledger(r) for r in c.execute(SQL,[end]).fetchall()]
    assert sum(r["credits"] for r in flows if r["currency"]=="gold")==metrics["currency_sources"]
    assert sum(r["debits"] for r in flows if r["currency"]=="gold")==metrics["currency_sinks"]
    tenure=[]
    for universe,currency,age,n,total,p50,p90,maximum in c.execute(TENURE_SQL).fetchall():
        assert n>0 and 0<=p50<=p90<=maximum and total>=maximum
        tenure.append({"universe":universe,"currency":currency,"age_day":age,"players":n,
                       "total_balance":total,"p50":p50,"p90":p90,"max":maximum})
    assert c.execute("SELECT count(*) FROM mart_economy_daily WHERE closing_balance<0").fetchone()[0]==0
    return {"case_id":"C05","status":"candidate_private_fixture_only","currency_ledgers":flows,
            "mature_tenure_balances":tenure,"gold_end_p90":metrics["currency_balance_p90"],
            "resource_shortage_rate":metrics["resource_shortage_rate"],
            "progression_milestone_d14":metrics["progression_milestone_d14"],
            "decision":"hold_pending_E08_and_parameter_sweep",
            "limitations":"Separate currency units, mature exact-age snapshots including inactive players. Daily balances do not prove intraday inventory validity. No simulated counterfactual or causal pacing recommendation."}
