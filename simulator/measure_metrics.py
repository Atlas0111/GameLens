"""Private all-market metric evaluator. Fixed observation vintage; no public query API."""
from pathlib import Path
from datetime import date
import argparse,json,math
import duckdb
from analytical_marts import queries
from canonical_config import read
from core_warehouse import zero
from partitioned_pipeline import quote

def evaluate(con,start,end,sku_id="cosmetic_basic",currency_id="gold",item_id="cosmetic_basic",step_id="movement",feature_id="store"):
    start=date.fromisoformat(str(start));end=date.fromisoformat(str(end))
    first,=con.execute("SELECT min(date_key) FROM dim_date").fetchone()
    stop,=con.execute("SELECT as_of_exclusive FROM mart_context").fetchone()
    if not first<=start<=end<stop:raise ValueError("window outside observed UTC calendar")
    for table,col,val in (("dim_sku","sku_id",sku_id),("dim_currency","currency_id",currency_id),("dim_item","item_id",item_id),("tutorial_steps","step_id",step_id),("dim_feature","feature_id",feature_id)):
        if not con.execute(f"SELECT count(*) FROM {table} WHERE {col}=?",[val]).fetchone()[0]:raise ValueError((col,val))
    con.execute("CREATE OR REPLACE TEMP TABLE measure_window(start_day DATE,end_day DATE,sku_id VARCHAR,currency_id VARCHAR,item_id VARCHAR,step_id VARCHAR,feature_id VARCHAR)")
    con.execute("INSERT INTO measure_window VALUES (?,?,?,?,?,?,?)",[start,end,sku_id,currency_id,item_id,step_id,feature_id])
    values={}
    registry={r["metric_id"] for r in read("contracts/metric_calculations_phase0c.json")}
    for family,q in queries("warehouse/marts_candidate/metrics.sql").items():
        try:cursor=con.execute(q);names=[c[0] for c in cursor.description];rows=cursor.fetchall()
        except duckdb.Error as exc:raise RuntimeError(f"Metric family {family}: {exc}") from exc
        assert len(rows)==1 and set(names)<=registry and not set(names)&set(values),(family,names)
        for name,val in zip(names,rows[0]):
            assert val is None or isinstance(val,(int,float)) and math.isfinite(val),(name,val)
            values[name]=val
    return values

def coverage(con,start,end):
    a,b=str(start),str(end)
    counts=con.execute("""SELECT count(*),count(*) FILTER(WHERE first_win_at IS NOT NULL),count(*) FILTER(WHERE mature_24h) FROM ftue_player_detail WHERE registration_date BETWEEN CAST(? AS DATE) AND CAST(? AS DATE)""",[a,b]).fetchone()
    latency=con.execute("""SELECT count(*),count(*) FILTER(WHERE EXISTS(SELECT 1 FROM fact_technical_event t WHERE t.universe_id=s.universe_id AND t.session_id=s.session_id AND t.event_type='performance_sampled' AND t.latency_ms IS NOT NULL)) FROM fact_session s WHERE CAST(started_at AS DATE) BETWEEN CAST(? AS DATE) AND CAST(? AS DATE)""",[a,b]).fetchone()
    return {"ftue_registrations":counts[0],"ftue_observed_achievers":counts[1],"ftue_nonachievers_as_of":counts[0]-counts[1],"ftue_24h_mature":counts[2],"latency_eligible_sessions":latency[0],"latency_sampled_sessions":latency[1]}

def main():
    p=argparse.ArgumentParser();p.add_argument("--db",required=True,type=Path);p.add_argument("--start",required=True);p.add_argument("--end",required=True);p.add_argument("--sku",default="cosmetic_basic");p.add_argument("--currency",default="gold");p.add_argument("--item",default="cosmetic_basic");p.add_argument("--step",default="movement");p.add_argument("--feature",default="store");a=p.parse_args()
    if not a.db.is_file():p.error("existing mart database required")
    with duckdb.connect(str(a.db),read_only=True) as c:
        c.execute("SET TimeZone='UTC'");c.execute("SET threads=1");c.execute("SET memory_limit='512MB'")
        out={"status":"private_candidate","window":{"start":a.start,"end_inclusive":a.end,"sku":a.sku,"currency":a.currency,"item":a.item,"step":a.step,"feature":a.feature},"metrics":evaluate(c,a.start,a.end,a.sku,a.currency,a.item,a.step,a.feature),"coverage":coverage(c,a.start,a.end)}
    print(json.dumps(out,indent=2,allow_nan=False))
if __name__=="__main__":main()
