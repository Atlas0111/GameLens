"""Independent age-aligned payback reference and focused SQL boundary fixtures."""
from datetime import date,timedelta
from collections import defaultdict
import duckdb
from analytical_marts import queries

def reference(cohorts,receipts,as_of_exclusive):
    # Each cohort key is (date, channel, campaign, region). Preserve zero-conversion cost.
    if not cohorts:return None
    cost=sum(cohorts.values())
    if cost<=0:return None
    max_age=(as_of_exclusive-max(k[0] for k in cohorts)).days-1
    cumulative=0
    days=defaultdict(int)
    for key,age,net in receipts:
        if key in cohorts and 0<=age<=max_age:days[age]+=net
    for age in range(max_age+1):
        cumulative+=days[age]
        if cumulative>=cost:return age
    return None

def from_db(c,start,end,stop):
    cohorts={}
    for d,ch,campaign,r,cost in c.execute("""SELECT a.cohort_date,a.channel_id,a.campaign_id,a.region_id,a.spend_minor FROM acquisition_cohort_base a JOIN dim_channel ch USING(universe_id,channel_id) WHERE ch.paid AND cohort_date BETWEEN ? AND ?""",[start,end]).fetchall():
        cohorts[(d,ch,campaign,r)]=cost
    # Reconstruct receipts directly from initial install attribution and signed postings.
    attribution={p:(d,ch,campaign,r) for p,d,ch,campaign,r in c.execute("SELECT i.player_id,CAST(i.installed_at AS DATE),i.channel_id,i.campaign_id,i.region_id FROM fact_install i JOIN dim_channel ch USING(universe_id,channel_id) WHERE i.is_initial_attribution AND ch.paid").fetchall()}
    receipts=[]
    for p,d,net in c.execute("SELECT player_id,date_key,net_minor FROM payment_postings").fetchall():
        if p in attribution:
            key=attribution[p];receipts.append((key,(d-key[0]).days,net))
    return reference(cohorts,receipts,stop)

def focused():
    q=queries("warehouse/marts_candidate/metrics.sql")["payback"]
    with duckdb.connect(":memory:") as c:
        c.execute("CREATE TABLE acquisition_cohort_base(universe_id VARCHAR,cohort_date DATE,channel_id VARCHAR,campaign_id VARCHAR,region_id VARCHAR,spend_minor BIGINT)")
        c.execute("CREATE TABLE dim_channel(universe_id VARCHAR,channel_id VARCHAR,paid BOOLEAN)")
        c.execute("CREATE TABLE paid_install_receipt_age_detail(universe_id VARCHAR,cohort_date DATE,channel_id VARCHAR,campaign_id VARCHAR,region_id VARCHAR,age_day INTEGER,net_minor BIGINT)")
        c.execute("CREATE TABLE mart_context(universe_id VARCHAR,as_of_exclusive DATE)")
        c.execute("CREATE TABLE measure_window(start_day DATE,end_day DATE)")
        c.execute("INSERT INTO dim_channel VALUES ('u','paid',true),('u','organic',false)")
        c.execute("INSERT INTO measure_window VALUES ('2025-01-01','2025-01-03')")
        c.execute("INSERT INTO mart_context VALUES ('u','2025-01-07')")
        c.execute("INSERT INTO acquisition_cohort_base VALUES ('u','2025-01-01','paid','a','NA',100),('u','2025-01-03','paid','b','NA',50),('u','2025-01-01','organic','c','NA',0)")
        c.execute("INSERT INTO paid_install_receipt_age_detail VALUES ('u','2025-01-01','paid','a','NA',0,80),('u','2025-01-01','paid','a','NA',1,-20),('u','2025-01-01','paid','a','NA',3,90),('u','2025-01-01','paid','a','NA',4,-100),('u','2025-01-01','organic','c','NA',0,10000)")
        assert c.execute(q).fetchone()[0]==3 # first crossing, including cost-only cohort
        c.execute("UPDATE mart_context SET as_of_exclusive='2025-01-06'")
        assert c.execute(q).fetchone()[0] is None # later cohort age 3 not complete
        c.execute("UPDATE mart_context SET as_of_exclusive='2025-01-10'")
        assert c.execute(q).fetchone()[0]==3 # subsequent refund doesn't erase first crossing
        c.execute("UPDATE acquisition_cohort_base SET spend_minor=0")
        assert c.execute(q).fetchone()[0] is None
    return True
