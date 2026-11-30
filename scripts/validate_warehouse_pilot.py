"""Build two isolated DuckDB/dbt pipelines from the verified event pilot."""
import json,os,subprocess,sys
from collections import defaultdict
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
import duckdb

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"build/phase0c"
PROJECT=ROOT/"warehouse/pilot_dbt"
AS_OF=date(2024,2,21)
START=date(2024,2,1)
NAMES=("stg_events","dim_player","fact_session","fact_purchase","fact_payment_posting","mart_player_daily","mart_revenue_daily","mart_retention_cohort","mart_executive_kpi")
QUALIFIED={"level_started","level_completed","level_failed","level_abandoned","xp_earned","player_level_up","equipment_upgraded","mission_completed","coop_completed"}

def ingest(path,batches):
    if path.exists():path.unlink()
    con=duckdb.connect(str(path))
    con.execute("set TimeZone='UTC'")
    con.execute("""create table raw_events(universe_id varchar,event_id varchar,event_name varchar,player_id varchar,session_id varchar,event_timestamp timestamptz,ingested_at timestamptz,platform varchar,region varchar,game_version varchar,properties json)""")
    seen={}
    for batch in batches:
        rows=[]
        for e in batch:
            key=(e["universe_id"],e["event_id"])
            payload=json.dumps(e,sort_keys=True,separators=(",",":"))
            if key in seen and seen[key]!=payload:raise ValueError("conflicting event ID")
            seen[key]=payload
            rows.append(tuple(e[k] for k in ("universe_id","event_id","event_name","player_id","session_id","event_timestamp","ingested_at","platform","region","game_version"))+(json.dumps(e["properties"],sort_keys=True),))
        con.executemany("insert into raw_events values (?,?,?,?,?,?,?,?,?,?,?)",rows)
    con.close()

def build(path):
    env=dict(os.environ,GAMELENS_VERTICAL_DB=str(path))
    subprocess.run(["dbt","build","--project-dir",str(PROJECT),"--profiles-dir",str(PROJECT)],env=env,check=True)

def snapshot(path):
    with duckdb.connect(str(path),read_only=True) as con:
        con.execute("set TimeZone='UTC'")
        return {name:con.execute(f"select * from {name} order by all").fetchall() for name in NAMES}

def expected(events):
    reg={};active=defaultdict(set);sessions=defaultdict(int);seconds=defaultdict(int);finance=defaultdict(int);gross=defaultdict(int);refunds=defaultdict(int)
    for e in events:
        t=datetime.fromisoformat(e["event_timestamp"]);day=t.date();p=e["player_id"];name=e["event_name"];v=e["properties"]
        if name=="account_created":reg[p]=(day,e["region"])
        if day<=AS_OF and name in QUALIFIED:active[day].add(p)
        if day<=AS_OF and name=="session_start":sessions[day]+=1
        if name=="heartbeat":
            st=datetime.fromisoformat(v["interval_start"])
            while st<t:
                stop=min(t,datetime.combine(st.date()+timedelta(days=1),datetime.min.time(),tzinfo=timezone.utc))
                if st.date()<=AS_OF:seconds[st.date()]+=int((stop-st).total_seconds())
                st=stop
        if day<=AS_OF and name=="purchase_completed":
            gross[day]+=v["gross_minor"];finance[day]+=v["gross_minor"]-v["tax_minor"]-v["fee_minor"]
        if day<=AS_OF and name=="purchase_refunded":
            refunds[day]+=v["refund_minor"];finance[day]-=v["refund_minor"]-v["tax_reversal_minor"]-v["fee_reversal_minor"]
        if day<=AS_OF and name=="fee_posted":finance[day]-=v["fee_minor"]
    days=[START+timedelta(days=i) for i in range((AS_OF-START).days+1)]
    executive=[(d,len(active[d]),gross[d],refunds[d],finance[d]) for d in days]
    retention=defaultdict(lambda:[0,0])
    for p,(d,r) in reg.items():
        for age in (1,3,7,14,30):
            target=d+timedelta(days=age);m=target<=AS_OF;key=(d,r,age,m)
            if m:
                retention[key][0]+=1;retention[key][1]+=int(p in active[target])
            else:retention[key]
    return executive,retention,sum((AS_OF-d).days+1 for d,r in reg.values()),sum(sessions.values()),sum(seconds.values())

def main():
    events=[json.loads(line) for line in (OUT/"events.jsonl").read_text().splitlines()]
    full=OUT/"vertical_full.duckdb"; replay=OUT/"vertical_replay.duckdb"
    ingest(full,[events]);build(full)
    mid=len(events)//2
    ingest(replay,[events[:mid],events[mid:],events[:50]]);build(replay)
    a=snapshot(full);b=snapshot(replay)
    assert a==b,"full vs replay outputs differ"
    exp,ret,spine,session_count,seconds=expected(events)
    with duckdb.connect(str(full),read_only=True) as con:
        con.execute("set TimeZone='UTC'")
        assert con.execute("select date_key,dau,gross_bookings_minor,refunds_minor,net_receipts_minor from mart_executive_kpi order by date_key").fetchall()==exp
        got=con.execute("select registration_date,registration_region_id,age_day,mature,mature_players,exact_active_players from mart_retention_cohort").fetchall()
        assert {tuple(r[:4]):[r[4],r[5] if r[3] else 0] for r in got}==dict(ret)
        assert con.execute("select count(*),sum(session_starts),sum(foreground_seconds) from mart_player_daily").fetchone()==(spine,session_count,seconds)
        assert len(a["stg_events"])==len(events)
        assert con.execute("select count(*) from mart_player_daily where not active").fetchone()[0]>0
    report={"status":"PASS","universe":"aether-phase0c-pilot-v1","as_of":AS_OF.isoformat(),"ingestion_cutoff_exclusive":"2024-02-23T00:00:00Z","raw_events":len(events),"replayed_duplicates":50,"models":{k:len(v) for k,v in a.items()},"net_receipts_minor":sum(x[4] for x in exp),"foreground_seconds":seconds,"reconciliation":"daily executive, cohort exact retention, spine, sessions, duration; full vs two-batch rebuild","limitations":"Not incremental dbt; no late correction mutation or conflicting-ID quarantine beyond fail-closed ingestion; rolling D7-D30 unavailable because no mature D30; no canonical deployment."}
    (OUT/"warehouse_pilot_evidence.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
