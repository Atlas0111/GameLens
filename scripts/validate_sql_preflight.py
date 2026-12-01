"""Bind all candidate core, support, mart and measurement SQL before simulation.

Empty typed tables exercise column resolution and insert shape without generating events.
This is a fail-fast structural check, not a substitute for populated regression tests.
"""
import sys
from pathlib import Path
import duckdb
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"simulator"))
from canonical_config import read
from core_warehouse import ident,load_queries,BLOCKED as CORE_BLOCKED
from analytical_marts import queries,BLOCKED as MART_BLOCKED

def create(con,contract):
    ddl=", ".join(ident(x["name"])+" "+x["type"]+("" if x["nullable"] else " NOT NULL") for x in contract["columns"])
    con.execute(f"CREATE TABLE {ident(contract['name'])} ({ddl})")

def checked(con,name,sql):
    try:return con.execute(sql)
    except duckdb.Error as exc:raise RuntimeError(f"SQL preflight failed: {name}: {exc}") from exc

def main():
    with duckdb.connect(":memory:") as con:
        con.execute("SET TimeZone='UTC'");con.execute("SET threads=1");con.execute("SET memory_limit='256MB'")
        for c in read("contracts/physical_core_candidate.json"):
            if c["name"] not in CORE_BLOCKED:create(con,c)
        core=load_queries()
        for name,q in core.items():checked(con,name,"EXPLAIN INSERT INTO "+ident(name)+" "+q)
        con.execute("CREATE TABLE mart_context(universe_id VARCHAR NOT NULL,as_of_exclusive DATE NOT NULL)")
        con.execute("CREATE TABLE tutorial_steps(step_id VARCHAR NOT NULL)")
        support=queries("warehouse/marts_candidate/support.sql")
        for name,q in support.items():checked(con,name,f"CREATE VIEW {ident(name)} AS {q}")
        models=queries("warehouse/marts_candidate/projections.sql")
        contracts={x["name"]:x for x in read("contracts/physical_marts_phase0c.json")}
        assert set(models)|set(MART_BLOCKED)==set(contracts)
        for name,q in models.items():
            create(con,contracts[name])
            checked(con,name,"EXPLAIN INSERT INTO "+ident(name)+" "+q)
        con.execute("CREATE TEMP TABLE measure_window(start_day DATE,end_day DATE,sku_id VARCHAR,currency_id VARCHAR,item_id VARCHAR,step_id VARCHAR,feature_id VARCHAR)")
        registry={r["metric_id"] for r in read("contracts/metric_calculations_phase0c.json")}
        families=queries("warehouse/marts_candidate/metrics.sql");seen=set()
        for name,q in families.items():
            cur=checked(con,name,"SELECT * FROM ("+q+") AS measurement LIMIT 0")
            names=[x[0] for x in cur.description]
            assert len(names)==len(set(names)) and set(names)<=registry and not set(names)&seen,(name,names)
            seen.update(names)
        print(f"PASS: SQL preflight {len(core)} core projections, {len(support)} support views, {len(models)} marts, {len(seen)} metric columns")
if __name__=="__main__":main()
