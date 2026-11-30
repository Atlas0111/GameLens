"""Bounded Phase 0C fixture: verify spine, mature cohorts, posting dates and distinct counts.
Single universe fixture; not production transformations.
"""
import argparse
import json
import sqlite3
from pathlib import Path
from datetime import date, timedelta

ROOT = Path(__file__).resolve().parents[1]

def load(path):
    return json.loads((ROOT / path).read_text())

def contracts():
    w = load("contracts/warehouse.json")
    m = load("contracts/metrics.json")
    specs = load("contracts/physical_marts_phase0c.json")
    rules = load("contracts/metric_calculations_phase0c.json")
    assert len(specs) == 19
    assert len({x["name"] for x in specs}) == 19
    expected = {x["name"]: x for x in w["marts"]}
    assert {x["name"] for x in specs} == set(expected)
    support = load("contracts/private_support_phase0c.json")
    assert len(support) == 15
    assert len({x["relation"] for x in support}) == 15
    assert {x["serves"] for x in support} == {x["name"] for x in specs if "private_support" in x}
    for s in specs:
        fields = {c["name"]: c for c in s["columns"]}
        assert len(fields) == len(s["columns"])
        assert set(s["primary_key"]) <= fields.keys()
        assert all(not fields[k]["nullable"] for k in s["primary_key"])
        assert s["parents"] == expected[s["name"]]["parents"]
        assert set(s["metrics"]) == {x["id"] for x in m if x["mart"] == s["name"]}
    assert len(rules) == 119
    assert {r["metric_id"] for r in rules} == {i for s in specs for i in s["metrics"]}
    assert all(r["calculation"] and r["status"].startswith("candidate") for r in rules)
    assert all(r["mart"] == next(x["mart"] for x in m if x["id"] == r["metric_id"]) for r in rules)
    for s in specs:
        if "private_support" in s:
            assert any(x["relation"] == s["private_support"] and x["serves"] == s["name"] for x in support)
            assert all(r.get("private_support") == s["private_support"] for r in rules if r["mart"] == s["name"])

def run(engine):
    contracts()
    sql = (ROOT / "pilot/sql/fixture.sql").read_text()
    if engine == "sqlite":
        con = sqlite3.connect(":memory:")
        con.executescript(sql)
    else:
        import duckdb
        con = duckdb.connect(":memory:")
        con.execute(sql)
    con.execute("CREATE TABLE calendar(day DATE PRIMARY KEY)")
    start = date(2024, 1, 1)
    con.executemany("INSERT INTO calendar VALUES (?)", [((start + timedelta(days=i)).isoformat(),) for i in range(10)])
    con.execute("""CREATE VIEW player_day AS
        WITH orders AS (SELECT player_id, day, COUNT(*) AS n FROM purchases GROUP BY player_id, day)
        SELECT p.player_id, p.registered_on, p.region, c.day,
        COALESCE(a.active,0) AS active, COALESCE(a.sessions,0) AS sessions,
        COALESCE(a.seconds,0) AS seconds, COALESCE(o.n,0) AS orders
        FROM players p CROSS JOIN calendar c
        LEFT JOIN activity a ON a.player_id=p.player_id AND a.day=c.day
        LEFT JOIN orders o ON o.player_id=p.player_id AND o.day=c.day
        WHERE c.day>=p.registered_on""")
    con.execute("CREATE VIEW revenue AS " + (ROOT / "pilot/sql/revenue_daily.sql").read_text())
    con.execute("""CREATE VIEW executive AS
        WITH act AS (SELECT day,SUM(active) AS dau FROM player_day GROUP BY day)
        SELECT c.day,COALESCE(a.dau,0) AS dau,
        COALESCE(r.net_receipts_minor,0) AS receipts,
        COALESCE(r.net_receipts_minor,0)*1.0/NULLIF(COALESCE(a.dau,0),0) AS arpdau
        FROM calendar c LEFT JOIN act a ON a.day=c.day
        LEFT JOIN revenue r ON r.day=c.day""")
    tests = [
        ("registered_spine", "SELECT COUNT(*) FROM player_day", (32,)),
        ("inactive_row", "SELECT active,orders FROM player_day WHERE player_id='a' AND day='2024-01-09'", (0,0)),
        ("order_fanout", "SELECT SUM(orders),SUM(sessions) FROM player_day WHERE day='2024-01-08'", (3,2)),
        ("period_distinct", "SELECT COUNT(DISTINCT player_id),SUM(active) FROM player_day WHERE active=1", (4,6)),
        ("mature_d7", "SELECT SUM(CASE WHEN active=1 THEN 1 ELSE 0 END),COUNT(*) FROM player_day WHERE registered_on='2024-01-01' AND day='2024-01-08'", (1,2)),
        ("immature_d7", "SELECT COUNT(*) FROM player_day WHERE registered_on='2024-01-08' AND day='2024-01-15'", (0,)),
        ("refund_only", "SELECT dau,receipts,arpdau FROM executive WHERE day='2024-01-09'", (0,-310,None)),
        ("zero_day", "SELECT dau,receipts,arpdau FROM executive WHERE day='2024-01-10'", (0,0,None)),
        ("daily_arpdau", "SELECT dau,receipts,arpdau FROM executive WHERE day='2024-01-08'", (2,1275,637.5)),
        ("net_receipts_reconcile", "SELECT SUM(receipts) FROM executive", (965,)),
    ]
    for name, query, expected in tests:
        result = tuple(con.execute(query).fetchone())
        assert result == expected, (name, result, expected)
    con.close()
    print(f"PASS {engine}: {len(tests)} Phase 0C bounded checks; 19 mart and 119 metric candidates")
if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--engine", choices=["sqlite","duckdb"], default="sqlite")
    run(p.parse_args().engine)
