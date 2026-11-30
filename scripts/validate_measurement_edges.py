"""Independent bounded edge cases for non-additive and eligibility-sensitive metrics."""
import sqlite3

def main():
    db=sqlite3.connect(":memory:")
    db.executescript("""
    CREATE TABLE sales(player TEXT, sku TEXT, day TEXT, gross INTEGER);
    INSERT INTO sales VALUES ('a','x','01',100),('a','y','02',200),('b','x','02',100);
    CREATE TABLE eligibility(player TEXT PRIMARY KEY,mature INTEGER,converted INTEGER);
    INSERT INTO eligibility VALUES ('a',1,1),('b',1,0),('c',0,1);
    CREATE TABLE coop(player TEXT,party TEXT,mission TEXT);
    INSERT INTO coop VALUES ('a','p','m'),('b','p','m'),('c','q','m');
    CREATE TABLE balance(player TEXT,asset TEXT,day TEXT,amount INTEGER);
    INSERT INTO balance VALUES ('a','gold','01',100),('a','gold','02',120),('b','gold','02',80),('a','gem','02',3);
    CREATE TABLE assignment(unit TEXT PRIMARY KEY,arm TEXT,exposed INTEGER,net INTEGER);
    INSERT INTO assignment VALUES ('a','T',1,200),('b','T',0,0),('c','C',1,50),('d','C',0,0);
    """)
    tests=[
      ("distinct_payers","SELECT COUNT(DISTINCT player),SUM(gross) FROM sales",(2,400)),
      ("sku_share","SELECT SUM(CASE WHEN sku='x' THEN gross ELSE 0 END)*1.0/SUM(gross) FROM sales",(0.5,)),
      ("arppu","SELECT SUM(gross)*1.0/COUNT(DISTINCT player) FROM sales",(200.0,)),
      ("mature_funnel","SELECT SUM(converted)*1.0/COUNT(*) FROM eligibility WHERE mature=1",(0.5,)),
      ("coop_dedup","SELECT COUNT(*) FROM (SELECT DISTINCT party,mission FROM coop)",(2,)),
      ("balance_snapshot","SELECT SUM(amount) FROM balance WHERE asset='gold' AND day='02'",(200,)),
      ("itt_zero_outcomes","SELECT AVG(CASE WHEN arm='T' THEN net END)-AVG(CASE WHEN arm='C' THEN net END) FROM assignment",(75.0,)),
      ("exposure_not_denominator","SELECT SUM(exposed)*1.0/COUNT(*) FROM assignment",(0.5,))
    ]
    for name,q,expected in tests:
        got=tuple(db.execute(q).fetchone())
        assert got==expected,(name,got,expected)
    db.close()
    print("PASS: 8 bounded measurement edge cases; not production metric SQL")

if __name__=="__main__":
    main()
