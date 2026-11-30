"""Executable cross-engine fixtures; SQLite is independently executable locally."""
import argparse, json, sqlite3
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def run(engine):
    if engine=='sqlite': con=sqlite3.connect(':memory:'); con.executescript((ROOT/'sql/fixture.sql').read_text())
    else:
        import duckdb
        con=duckdb.connect(':memory:');con.execute((ROOT/'sql/fixture.sql').read_text())
    for name in ('activity_daily','revenue_daily'):
        con.execute('CREATE VIEW '+name+' AS '+(ROOT/f'sql/{name}.sql').read_text())
    def row(q):return tuple(con.execute(q).fetchone())
    # Unit-level independent expected values, including a refund-only day and signed fee corrections.
    tests=[('day_activity',"SELECT dau,sessions,playtime_minutes FROM activity_daily WHERE day='2024-01-08'",(2,2,4.0)),('day_revenue',"SELECT gross_bookings_minor,refunds_minor,tax_net_minor,platform_fees_net_minor,net_receipts_minor FROM revenue_daily WHERE day='2024-01-08'",(1700,0,170,255,1275)),('refund_only_day',"SELECT gross_bookings_minor,refunds_minor,tax_net_minor,platform_fees_net_minor,net_receipts_minor FROM revenue_daily WHERE day='2024-01-09'",(0,400,-40,-50,-310)),('revenue_reconciliation',"SELECT SUM(net_receipts_minor) FROM revenue_daily",(965,)),('period_distinct',"SELECT COUNT(DISTINCT player_id) FROM activity WHERE active=1 AND day BETWEEN '2024-01-01' AND '2024-01-08'",(4,)),('payer_metrics',"SELECT COUNT(DISTINCT player_id),COUNT(*),SUM(gross_minor)*1.0/COUNT(*),SUM(gross_minor)*1.0/COUNT(DISTINCT player_id) FROM purchases",(2,3,1700/3,850.0)),('d7_maturity',"SELECT SUM(CASE WHEN EXISTS(SELECT 1 FROM activity a WHERE a.player_id=p.player_id AND a.day='2024-01-08' AND active=1) THEN 1 ELSE 0 END),COUNT(*) FROM players p WHERE registered_on='2024-01-01'",(1,2)),('zero_denominator',"SELECT 1.0/NULLIF(0,0)",(None,))]
    for name,q,expected in tests:
        result=row(q); assert len(result)==len(expected) and all(abs(float(a)-float(b))<1e-8 if isinstance(b,(float,int)) else a==b for a,b in zip(result,expected)),(name,result,expected)
    print(f'PASS {engine}: {len(tests)} SQL fixtures');return {'engine':engine,'tests':[t[0] for t in tests],'status':'PASS'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--engine',choices=['sqlite','duckdb'],default='sqlite');a=p.parse_args();print(json.dumps(run(a.engine)))
