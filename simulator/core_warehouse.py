"""Candidate core warehouse from verified private integrated Parquet.

Contract-generated physical types and NOT NULL. Logical PK/FK checked after load.
No fabricated eligibility rows; unsupported data fails closed.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import date
import argparse,json,time
import duckdb
from canonical_config import GameConfig,read,stamp
from acquisition import Acquisition
from scenario_policy import ScenarioPolicy
from partitioned_pipeline import verify_parquet,quote

ROOT=Path(__file__).resolve().parents[1]
BLOCKED={}
EMPTY={"dim_experiment":"Integrated baseline has no assigned protocol versions; registry version binding pending.","fact_experiment_assignment":"No joint assignment in integrated baseline.","fact_experiment_exposure":"No joint exposure in integrated baseline.","fact_ad_impression":"Advertising disabled.","fact_player_feedback":"No feedback generation in current baseline."}
def ident(s):return '"'+s.replace('"','""')+'"'
def load_queries():
    out={}
    for block in (ROOT/"warehouse/core_candidate/projections.sql").read_text().split("\n-- "):
        name,query=block.removeprefix("-- ").split("\n",1)
        out[name.strip()]=query.strip().removesuffix(";")
    return out
def add_rows(con,contract,rows):
    if not rows:return
    names=[c["name"] for c in contract["columns"]]
    for row in rows:
        if set(row)!=set(names):raise ValueError((contract["name"],"dimension field mismatch"))
    con.executemany(f"INSERT INTO {ident(contract['name'])} VALUES ({','.join('?' for _ in names)})",[[r[k] for k in names] for r in rows])
def dimensions(g,manifest):
    u=manifest["universe"];p=ScenarioPolicy(manifest["scenario_enabled"])
    dims={k:[dict(r,universe_id=u) for r in rows] for k,rows in g.dimensions().items()}
    # Preserve half-open validity, actual calendar-specific price and pass launch.
    rows=[]
    for r in dims["dim_sku"]:
        start=date.fromisoformat(r["valid_from"][:10]);stop=date.fromisoformat(r["valid_to"][:10])
        if r["sku_type"]=="pass" and p.enabled:
            start=max(start,date.fromisoformat(p.params["S06"]["pass_rollout"]))
        if start>=stop:continue
        bounds=[start,stop]
        if r["sku_id"]=="cosmetic_basic" and p.enabled:
            a,b=p.windows["S05"]
            from datetime import timedelta
            bounds.extend(x for x in (a,b+timedelta(days=1)) if start<x<stop)
        bounds=sorted(set(bounds))
        for a,b in zip(bounds,bounds[1:]):
            rows.append(dict(r,valid_from=stamp(a),valid_to=stamp(b),price_minor=p.price(a,r["sku_id"],r["price_minor"])))
    dims["dim_sku"]=rows
    ac=Acquisition(manifest["seed"],u,scenario=p)
    dims.update(ac.dimensions());dims["fact_marketing_spend"]=ac.spend(manifest["players"])
    return dims
def zero(con,query,label):
    n=con.execute(query).fetchone()[0]
    if n:raise ValueError((label,n))
def validate_core(con,contracts):
    counts={};fk_checks=0
    for name,c in contracts.items():
        table=ident(name);counts[name]=con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        cols=con.execute(f"DESCRIBE {table}").fetchall()
        expected=[(x["name"],x["type"],"YES" if x["nullable"] else "NO") for x in c["columns"]]
        assert [(a,b.replace("TIMESTAMP WITH TIME ZONE","TIMESTAMPTZ"),d) for a,b,d,*_ in cols]==expected,(name,cols)
        key=", ".join(map(ident,c["primary_key"]))
        zero(con,f"SELECT count(*) FROM (SELECT {key} FROM {table} GROUP BY {key} HAVING count(*)>1)",name+":PK")
        for fk in c["foreign_keys"]:
            target=fk["references"]
            if target not in contracts:raise ValueError("FK points to blocked table")
            match=" AND ".join(f"s.{ident(a)}=t.{ident(b)}" for a,b in zip(fk["columns"],fk["reference_columns"]))
            nonnull=" AND ".join(f"s.{ident(a)} IS NOT NULL" for a in fk["columns"])
            zero(con,f"SELECT count(*) FROM {table} s WHERE {nonnull} AND NOT EXISTS(SELECT 1 FROM {ident(target)} t WHERE {match})",name+":FK:"+target);fk_checks+=1
    return counts,fk_checks
def semantic_checks(con):
    checks={
      "liveops_eligibility":"SELECT count(*) FROM fact_liveops_participation p JOIN dim_liveops_event e USING(universe_id,liveops_id) WHERE p.eligible_at<e.starts_at OR p.eligible_at>=e.ends_at OR p.joined_at<p.eligible_at OR p.joined_at>=e.ends_at OR (p.completed_at IS NOT NULL AND (p.joined_at IS NULL OR p.completed_at<p.joined_at OR p.completed_at>=e.ends_at)) OR p.claimed_reward_count>p.eligible_reward_count",
      "liveops_observed_participation":"""SELECT count(*) FROM fact_player_event r WHERE r.event_name IN ('event_joined','event_mission_completed') AND NOT EXISTS(SELECT 1 FROM fact_liveops_participation p WHERE p.universe_id=r.universe_id AND p.player_id=r.player_id AND p.liveops_id=json_extract_string(r.properties,'$.liveops_id') AND p.eligible_at<=r.event_timestamp)""",
      "session_bounds":"SELECT count(*) FROM fact_session WHERE ended_at IS NULL OR ended_at<started_at OR active_seconds<0 OR active_seconds>date_diff('second',started_at,ended_at)",
      "session_owner":"SELECT count(*) FROM fact_player_event e LEFT JOIN fact_session s USING(universe_id,session_id) WHERE e.session_id IS NOT NULL AND (s.session_id IS NULL OR e.player_id IS DISTINCT FROM s.player_id OR e.event_timestamp<s.started_at OR e.event_timestamp>s.ended_at)",
      "heartbeat_overlap":"""WITH h AS (SELECT universe_id,session_id,event_timestamp,CAST(json_extract_string(properties,'$.interval_start') AS TIMESTAMPTZ) AS start_at,CAST(json_extract_string(properties,'$.active_seconds') AS BIGINT) AS seconds,lag(event_timestamp) OVER(PARTITION BY universe_id,session_id ORDER BY event_timestamp,event_id) AS prev_end FROM fact_player_event WHERE event_name='heartbeat') SELECT count(*) FROM h WHERE start_at>=event_timestamp OR start_at<prev_end OR seconds<>date_diff('second',start_at,event_timestamp)""",
      "attempt_bounds":"SELECT count(*) FROM fact_level_attempt WHERE ended_at IS NULL OR ended_at<started_at OR duration_seconds<>date_diff('second',started_at,ended_at)",
      "tutorial_bounds":"SELECT count(*) FROM fact_tutorial_step WHERE ended_at<started_at",
      "level_version":"SELECT count(*) FROM fact_level_attempt a WHERE NOT EXISTS(SELECT 1 FROM dim_level l WHERE l.universe_id=a.universe_id AND l.level_id=a.level_id AND l.version_id=a.version_id AND l.available_from<=a.started_at)",
      "initial_attribution":"SELECT count(*) FROM (SELECT p.universe_id,p.player_id FROM dim_player p LEFT JOIN fact_install i ON p.universe_id=i.universe_id AND p.player_id=i.player_id AND i.is_initial_attribution GROUP BY p.universe_id,p.player_id HAVING count(i.install_id)<>1)",
      "identity_interval":"SELECT count(*) FROM dim_identity WHERE valid_to<=valid_from",
      "verified_links":"""WITH i AS (SELECT universe_id,json_extract_string(properties,'$.install_id') AS install_id,json_extract_string(properties,'$.identity_id') AS identity_id,platform,event_timestamp FROM fact_player_event WHERE event_name='install_attributed'), l AS (SELECT universe_id,player_id,json_extract_string(properties,'$.install_id') AS install_id,json_extract_string(properties,'$.identity_id') AS identity_id,platform,event_timestamp FROM fact_player_event WHERE event_name='account_linked') SELECT count(*) FROM l LEFT JOIN i USING(universe_id,install_id) WHERE i.install_id IS NULL OR i.identity_id<>l.identity_id OR i.platform<>l.platform OR i.event_timestamp>=l.event_timestamp""",
      "reinstall_link":"""SELECT count(*) FROM fact_install i WHERE i.attribution_type='reinstall' AND NOT EXISTS(SELECT 1 FROM dim_identity d WHERE d.universe_id=i.universe_id AND d.identity_id=i.identity_id AND d.player_id=i.player_id AND d.valid_from<=i.installed_at AND (d.valid_to IS NULL OR i.installed_at<d.valid_to))""",
      "identity_overlap":"""WITH t AS (SELECT *,lead(valid_from) OVER(PARTITION BY universe_id,identity_id ORDER BY valid_from) AS next_at FROM dim_identity) SELECT count(*) FROM t WHERE next_at IS NOT NULL AND (valid_to IS NULL OR valid_to>next_at)""",
      "guild_interval":"""WITH t AS (SELECT *,lead(valid_from) OVER(PARTITION BY universe_id,player_id ORDER BY valid_from) AS next_at FROM fact_guild_membership) SELECT count(*) FROM t WHERE valid_to<=valid_from OR (next_at IS NOT NULL AND (valid_to IS NULL OR valid_to>next_at))""",
      "guild_server":"SELECT count(*) FROM fact_guild_membership m JOIN dim_player p USING(universe_id,player_id) JOIN dim_guild g USING(universe_id,guild_id) WHERE p.server_id<>g.server_id",
      "currency_nonnegative":"""WITH t AS (SELECT sum(signed_amount) OVER(PARTITION BY universe_id,player_id,currency_id ORDER BY occurred_at,currency_txn_id ROWS UNBOUNDED PRECEDING) AS balance FROM fact_currency_transaction) SELECT count(*) FROM t WHERE balance<0""",
      "inventory_nonnegative":"""WITH t AS (SELECT sum(signed_quantity) OVER(PARTITION BY universe_id,player_id,item_id ORDER BY occurred_at,inventory_txn_id ROWS UNBOUNDED PRECEDING) AS balance FROM fact_inventory_transaction) SELECT count(*) FROM t WHERE balance<0""",
      "sku_temporal_price":"""SELECT count(*) FROM (SELECT p.universe_id,p.order_id FROM fact_purchase p LEFT JOIN dim_sku s ON p.universe_id=s.universe_id AND p.sku_id=s.sku_id AND p.region_id=s.region_id AND p.platform_id=s.platform_id AND p.settled_at>=s.valid_from AND p.settled_at<s.valid_to GROUP BY p.universe_id,p.order_id,p.gross_minor HAVING count(s.sku_id)<>1 OR max(s.price_minor)<>p.gross_minor)""",
      "refund_bounds":"""WITH r AS (SELECT universe_id,order_id,sum(refund_minor) AS refund,sum(tax_reversal_minor) AS tax,sum(fee_reversal_minor) AS fee,min(occurred_at) AS first_refund FROM fact_payment_event WHERE event_type='purchase_refunded' GROUP BY universe_id,order_id) SELECT count(*) FROM r LEFT JOIN fact_purchase p USING(universe_id,order_id) WHERE p.order_id IS NULL OR r.refund>p.gross_minor OR r.tax>p.tax_minor OR r.fee>p.fee_minor OR r.first_refund<p.settled_at""",
      "payment_settlement":"SELECT count(*) FROM fact_purchase p WHERE NOT EXISTS(SELECT 1 FROM fact_payment_event e WHERE e.universe_id=p.universe_id AND e.order_id=p.order_id AND e.payment_attempt_id=p.payment_attempt_id AND e.event_type='purchase_completed')",
    }
    for name,q in checks.items():zero(con,q,name)
    return len(checks)
def build_core(dataset,out):
    dataset=Path(dataset).resolve();out=Path(out).resolve()
    if out.exists():raise FileExistsError(out)
    m=verify_parquet(dataset);g=GameConfig()
    assert m["universe"]==read("config/integrated_rules.json")["universe"] and m["calendar_end_exclusive"]==g.stop.isoformat()
    start=time.perf_counter();out.parent.mkdir(parents=True,exist_ok=True)
    all_contracts={x["name"]:x for x in read("contracts/physical_core_candidate.json")}
    contracts={k:v for k,v in all_contracts.items() if k not in BLOCKED}
    queries=load_queries();dims=dimensions(g,m)
    assert set(contracts)==set(queries)|set(dims)|{"fact_player_event","dim_experiment"}
    with TemporaryDirectory(prefix=".core-",dir=out.parent) as tmp:
        path=Path(tmp)/"core.duckdb"
        with duckdb.connect(str(path)) as con:
            con.execute("SET TimeZone='UTC'");con.execute("SET threads=1");con.execute("SET memory_limit='512MB'");con.execute("SET preserve_insertion_order=false");con.execute("SET temp_directory="+quote(Path(tmp)/"spill"))
            for name,c in contracts.items():
                ddl=", ".join(ident(x["name"])+" "+x["type"]+("" if x["nullable"] else " NOT NULL") for x in c["columns"])
                con.execute(f"CREATE TABLE {ident(name)} ({ddl})")
            src="read_parquet("+quote(dataset/"events/**/*.parquet")+",hive_partitioning=true)"
            raw=contracts["fact_player_event"]["columns"];cols=", ".join(f"CAST({ident(x['name'])} AS {x['type']})" for x in raw)
            con.execute(f"INSERT INTO fact_player_event SELECT {cols} FROM {src} WHERE CAST(event_timestamp AS TIMESTAMPTZ)<CAST(? AS TIMESTAMPTZ) AND CAST(ingested_at AS TIMESTAMPTZ)<CAST(? AS TIMESTAMPTZ)",[m["calendar_end_exclusive"],m["calendar_end_exclusive"]])
            zero(con,"SELECT count(*) FROM fact_player_event WHERE universe_id<>"+quote(m["universe"]),"mixed universe")
            zero(con,"SELECT count(*) FROM fact_player_event WHERE event_name IN ('profile_changed','currency_adjusted','experiment_assigned','experiment_exposed','ad_impression','survey_submitted','support_ticket_created','fee_posted')","unsupported candidate source")
            for name,rows in dims.items():add_rows(con,contracts[name],rows)
            for name in ("dim_player","dim_player_history","dim_identity","fact_install","dim_guild"):
                con.execute(f"INSERT INTO {ident(name)} "+queries[name])
            for name,q in queries.items():
                if name not in ("dim_player","dim_player_history","dim_identity","fact_install","dim_guild"):con.execute(f"INSERT INTO {ident(name)} "+q)
            counts,fks=validate_core(con,contracts);checks=semantic_checks(con)
            assert all(counts[k]==0 for k in EMPTY)
            net=con.execute("SELECT coalesce(sum(gross_minor-tax_minor-fee_minor),0) FROM fact_purchase").fetchone()[0]-con.execute("SELECT coalesce(sum(refund_minor-tax_reversal_minor-fee_reversal_minor),0) FROM fact_payment_event WHERE event_type='purchase_refunded'").fetchone()[0]
            evidence={"status":"PASS","universe":m["universe"],"as_of_exclusive":m["calendar_end_exclusive"],"source_logical_sha256":m["logical_sha256"],"source_events":m["events"],"accepted_events":counts["fact_player_event"],"materialized_tables":len(counts),"populated_tables":sum(n>0 for n in counts.values()),"rows":counts,"blocked_tables":BLOCKED,"expected_empty":EMPTY,"foreign_key_checks":fks,"semantic_checks":checks,"net_receipts_minor":net,"foreground_seconds":con.execute("SELECT sum(active_seconds) FROM fact_session").fetchone()[0],"duckdb_memory_setting_mb":512,"elapsed_seconds":round(time.perf_counter()-start,3),"limitations":"Candidate full rebuild; no dbt model migration, incremental replay, profile changes, general fee adjustments or joint experiment protocol binding; liveops eligibility is a candidate level/calendar reconstruction."}
            assert evidence["accepted_events"]==m["events"],"cutoff changed source rows; explicit late-arrival policy required"
            con.execute("CHECKPOINT")
        if out.exists():raise FileExistsError(out)
        path.rename(out)
    return evidence
def main():
    p=argparse.ArgumentParser();p.add_argument("--dataset",required=True,type=Path);p.add_argument("--out",required=True,type=Path);a=p.parse_args()
    print(json.dumps(build_core(a.dataset,a.out),indent=2))
if __name__=="__main__":main()
