"""Contract-typed candidate analytical marts, local core database only."""
from pathlib import Path
import argparse,json,time
from datetime import date
import duckdb
from canonical_config import read
from core_warehouse import ident,zero
from partitioned_pipeline import quote
ROOT=Path(__file__).resolve().parents[1]
BLOCKED={
 "mart_player_lifetime":"Activation/churn anchor and censor detail pending.",
 "mart_purchase_funnel":"Anchor-family detail and follow-up maturity pending.",
 "mart_feature_adoption":"Feature use telemetry not generated; eligibility cannot be inferred from use.",
 "mart_liveops_event":"Upstream eligibility fact blocked.",
 "mart_season_performance":"Season eligibility/entitlement anchors and complete zero-outcome population pending.",
 "mart_acquisition_cohort":"Separate install and registration age anchors, cost matching and payback detail pending.",
 "mart_experiment_outcomes":"Joint assignment, frozen unit membership and registered estimators pending."
}
def queries(path):
    out={}
    for block in (ROOT/path).read_text().split("\n-- "):
        name,q=block.removeprefix("-- ").split("\n",1);out[name.strip()]=q.strip().removesuffix(";")
    return out
def build_marts(db,as_of_exclusive):
    stop=date.fromisoformat(as_of_exclusive)
    start=time.perf_counter()
    models=queries("warehouse/marts_candidate/projections.sql")
    support=queries("warehouse/marts_candidate/support.sql")
    contracts={x["name"]:x for x in read("contracts/physical_marts_phase0c.json")}
    assert set(models)|set(BLOCKED)==set(contracts) and not set(models)&set(BLOCKED)
    with duckdb.connect(str(db)) as con:
        con.execute("SET TimeZone='UTC'");con.execute("SET threads=1");con.execute("SET memory_limit='512MB'");con.execute("SET preserve_insertion_order=false")
        u,=con.execute("SELECT DISTINCT universe_id FROM dim_date").fetchone()
        assert con.execute("SELECT count(DISTINCT universe_id) FROM dim_date").fetchone()[0]==1
        assert con.execute("SELECT max(date_key)+1 FROM dim_date").fetchone()[0]==stop,"full calendar candidate only"
        zero(con,"SELECT count(*) FROM fact_player_event WHERE event_timestamp>=CAST("+quote(as_of_exclusive)+" AS TIMESTAMPTZ) OR ingested_at>=CAST("+quote(as_of_exclusive)+" AS TIMESTAMPTZ)","as_of cutoff")
        con.execute("BEGIN TRANSACTION")
        try:
            con.execute("CREATE TABLE mart_context(universe_id VARCHAR NOT NULL,as_of_exclusive DATE NOT NULL)");con.execute("INSERT INTO mart_context VALUES (?,?)",[u,stop])
            con.execute("CREATE TABLE tutorial_steps(step_id VARCHAR NOT NULL)")
            con.executemany("INSERT INTO tutorial_steps VALUES (?)",[(x,) for x in read("config/canonical_rules.json")["tutorial"]["steps"]])
            # Current observed tutorial is the ordered baseline; variants must not be silently mixed.
            zero(con,"SELECT count(*) FROM fact_tutorial_step WHERE tutorial_version<>"+quote(read("config/canonical_rules.json")["tutorial"]["version"])+" OR step_id NOT IN (SELECT step_id FROM tutorial_steps)","tutorial protocol mismatch")
            zero(con,"SELECT count(*) FROM (SELECT universe_id,payment_attempt_id FROM fact_payment_event WHERE event_type IN ('payment_failed','purchase_completed') GROUP BY 1,2 HAVING count(*)>1)","duplicate terminal payment attempt")
            for name,q in support.items():con.execute(f"CREATE VIEW {ident(name)} AS {q}")
            counts={}
            for name,q in models.items():
                c=contracts[name]
                ddl=", ".join(ident(x["name"])+" "+x["type"]+("" if x["nullable"] else " NOT NULL") for x in c["columns"])
                con.execute(f"CREATE TABLE {ident(name)} ({ddl})")
                con.execute(f"INSERT INTO {ident(name)} {q}")
                key=", ".join(ident(x) for x in c["primary_key"])
                zero(con,f"SELECT count(*) FROM (SELECT {key} FROM {ident(name)} GROUP BY {key} HAVING count(*)>1)",name+":PK")
                cols=con.execute(f"DESCRIBE {ident(name)}").fetchall()
                assert [(a,b.replace("TIMESTAMP WITH TIME ZONE","TIMESTAMPTZ"),d) for a,b,d,*_ in cols]==[(x["name"],x["type"],"YES" if x["nullable"] else "NO") for x in c["columns"]]
                counts[name]=con.execute(f"SELECT count(*) FROM {ident(name)}").fetchone()[0]
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK");raise
    return {"status":"candidate_built","universe":u,"as_of_exclusive":as_of_exclusive,"materialized_marts":len(counts),"rows":counts,"blocked_marts":BLOCKED,"elapsed_seconds":round(time.perf_counter()-start,3)}
def main():
    p=argparse.ArgumentParser();p.add_argument("--db",required=True,type=Path);p.add_argument("--as-of-exclusive",default="2026-01-01");a=p.parse_args()
    if not a.db.is_file():p.error("existing core database required")
    print(json.dumps(build_marts(a.db,a.as_of_exclusive),indent=2))
if __name__=="__main__":main()
