"""Validate full-horizon candidate marts and private metrics against source facts."""
import json,math,statistics
from collections import defaultdict,Counter
from datetime import date,timedelta,datetime
from pathlib import Path
import duckdb
from analytical_marts import build_marts
from measure_metrics import evaluate,coverage
from canonical_config import read

QUALIFIED={"level_started","level_completed","level_failed","level_abandoned","xp_earned","player_level_up","equipment_upgraded","mission_completed","coop_completed"}
def close(a,b,label):
    if a is None or b is None:assert a is b,(label,a,b)
    else:assert math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10),(label,a,b)
def ratio(a,b):return a/b if b else None
def validate(db,reference,core):
    stop=date.fromisoformat(reference["calendar_end_exclusive"]);start=date.fromisoformat(reference["calendar_start"]);end=stop-timedelta(days=1)
    report=build_marts(db,stop.isoformat())
    assert report["materialized_marts"]==12
    with duckdb.connect(str(db),read_only=True) as c:
        c.execute("SET TimeZone='UTC'");c.execute("SET threads=1");c.execute("SET memory_limit='512MB'")
        scalar=lambda q:c.execute(q).fetchone()[0]
        counts=report["rows"]
        assert counts["mart_player_daily"]==counts["mart_progression_daily"]==counts["mart_social_daily"]==reference["observed_account_days"]
        assert counts["mart_executive_kpi"]==(stop-start).days and counts["mart_forecast_inputs"]==2*(stop-start).days
        assert scalar("SELECT count(*) FROM mart_player_daily WHERE NOT active")>0
        assert scalar("SELECT sum(session_starts) FROM mart_player_daily")==core["rows"]["fact_session"]
        assert scalar("SELECT sum(foreground_seconds) FROM mart_player_daily")==core["foreground_seconds"]
        assert scalar("SELECT sum(settled_orders) FROM mart_player_daily")==core["rows"]["fact_purchase"]
        for table in ("mart_player_daily","mart_revenue_daily","mart_executive_kpi"):
            assert scalar(f"SELECT sum(net_receipts_minor) FROM {table}")==core["net_receipts_minor"]
        assert scalar("SELECT sum(valid_starts) FROM mart_level_performance")==core["rows"]["fact_level_attempt"]
        assert scalar("SELECT sum(terminal_attempts)-sum(wins+fails+abandons) FROM mart_level_performance")==0
        assert scalar("SELECT sum(earned_xp) FROM mart_progression_daily")==scalar("SELECT sum(xp_delta) FROM fact_progression WHERE progression_type='xp_earned'")
        assert scalar("SELECT count(*) FROM mart_economy_daily WHERE closing_balance<0 OR credits-debits<>signed_net")==0
        assert scalar("SELECT count(*) FROM mart_economy_daily WHERE asset_type='currency'")==2*counts["mart_player_daily"]
        assert scalar("SELECT count(*) FROM mart_retention_cohort WHERE NOT mature AND (mature_players<>0 OR exact_active_players IS NOT NULL OR rolling_7_30_active_players IS NOT NULL)")==0
        assert scalar("SELECT count(*) FROM mart_retention_cohort WHERE mature AND (exact_active_players>mature_players OR rolling_7_30_active_players>mature_players OR (age_day<>30 AND rolling_7_30_active_players IS NOT NULL))")==0
        assert scalar("SELECT count(*) FROM mart_ftue_funnel WHERE completed_players>reached_players OR skipped_players>reached_players OR reached_players>mature_registrations")==0
        assert scalar("SELECT sum(valid_sessions) FROM mart_experience_daily")==core["rows"]["fact_session"]
        assert scalar("SELECT sum(crashed_sessions) FROM mart_experience_daily")==reference["event_counts"].get("game_crashed",0)
        assert scalar("SELECT sum(latency_samples) FROM mart_experience_daily")==reference["event_counts"].get("performance_sampled",0)
        assert scalar("SELECT sum(terminal_payments) FROM mart_experience_daily")==reference["event_counts"].get("purchase_completed",0)+reference["event_counts"].get("payment_failed",0)
        assert scalar("SELECT sum(settled_payments) FROM mart_experience_daily")==core["rows"]["fact_purchase"]
        assert scalar("SELECT count(*) FROM mart_forecast_inputs f JOIN mart_executive_kpi k USING(universe_id,date_key) WHERE (target_id='dau' AND actual_value<>dau) OR (target_id='net_receipts_minor' AND actual_value<>net_receipts_minor)")==0
        # Independent raw event activity and Python exact-distinct/retention reference.
        registered=dict(c.execute("SELECT player_id,CAST(registered_at AS DATE) FROM dim_player").fetchall())
        active=defaultdict(set);days=defaultdict(set)
        for p,d,n in c.execute("SELECT player_id,CAST(event_timestamp AS DATE),event_name FROM fact_player_event WHERE player_id IS NOT NULL").fetchall():
            if n in QUALIFIED:active[p].add(d);days[d].add(p)
        actual=set(c.execute("SELECT player_id,date_key FROM mart_player_daily WHERE active").fetchall())
        assert actual=={(p,d) for p,ds in active.items() for d in ds}
        daily=dict(c.execute("SELECT date_key,dau FROM mart_executive_kpi").fetchall())
        assert all(daily[d]==len(days[d]) for d in daily)
        expected={}
        for lag in (1,3,7,14,30):
            eligible=[p for p,d in registered.items() if d+timedelta(days=lag)<stop]
            hits=sum(registered[p]+timedelta(days=lag) in active[p] for p in eligible)
            expected[f"d{lag}_retention"]=ratio(hits,len(eligible))
            a,b=c.execute("SELECT sum(mature_players),sum(exact_active_players) FROM mart_retention_cohort WHERE mature AND age_day=?",[lag]).fetchone()
            assert (a,b)==(len(eligible),hits)
        eligible=[p for p,d in registered.items() if d+timedelta(days=30)<stop]
        expected["rolling_d7_to_d30"]=ratio(sum(any(7<=(x-registered[p]).days<=30 for x in active[p]) for p in eligible),len(eligible))
        vals=evaluate(c,start,end)
        known={x["metric_id"] for x in read("contracts/metric_calculations_phase0c.json")}
        assert len(vals)>=60 and set(vals)<=known and "network_error_rate" not in vals
        active_players=set(active);active_players={p for p in active_players if active[p]}
        orders=c.execute("SELECT player_id,gross_minor,sku_id FROM fact_purchase").fetchall()
        payer_gross=Counter()
        for p,gross,sku in orders:payer_gross[p]+=gross
        gross=sum(payer_gross.values())
        fg=core["foreground_seconds"]
        expected.update(dau=len(days[end]),wau=len({p for p,ds in active.items() if any(end-timedelta(days=6)<=d<=end for d in ds)}),mau=len({p for p,ds in active.items() if any(end-timedelta(days=29)<=d<=end for d in ds)}),new_players=len(registered),returning_players=0,sessions=core["rows"]["fact_session"],sessions_per_dau=ratio(scalar("SELECT count(*) FROM fact_session WHERE CAST(started_at AS DATE)=DATE '2025-12-31'"),len(days[end])),playtime_minutes=fg/60,minutes_per_active=ratio(fg/60,len(active_players)),active_days_per_player=ratio(sum(map(len,active.values())),len(registered)),payer_rate=ratio(len(active_players&set(payer_gross)),len(active_players)),gross_bookings=gross,net_receipts=core["net_receipts_minor"],refunds=scalar("SELECT coalesce(sum(refund_minor),0) FROM fact_payment_event"),paying_players=len(payer_gross),orders=len(orders),arppu=ratio(gross,len(payer_gross)),orders_per_payer=ratio(len(orders),len(payer_gross)),aov=ratio(gross,len(orders)),top_1pct_payer_share=ratio(sum(sorted(payer_gross.values(),reverse=True)[:math.ceil(.01*len(payer_gross))]),gross),sku_revenue_share=ratio(sum(g for _,g,s in orders if s=="cosmetic_basic"),gross),level_attempts=core["rows"]["fact_level_attempt"],level_win_rate=ratio(reference["event_counts"].get("level_completed",0),core["rows"]["fact_level_attempt"]),level_fail_rate=ratio(reference["event_counts"].get("level_failed",0),core["rows"]["fact_level_attempt"]),level_abandon_rate=0,crash_free_session_rate=1-reference["event_counts"].get("game_crashed",0)/core["rows"]["fact_session"],payment_success_rate=ratio(len(orders),len(orders)+reference["event_counts"].get("payment_failed",0)))
        expected["stickiness"]=ratio(expected["dau"],expected["mau"])
        expected["arpdau"]=ratio(scalar("SELECT net_receipts_minor FROM mart_executive_kpi WHERE date_key=DATE '2025-12-31'"),expected["dau"])
        gsrc,gsink=c.execute("SELECT sum(greatest(signed_amount,0)),sum(greatest(-signed_amount,0)) FROM fact_currency_transaction WHERE currency_id='gold'").fetchone()
        expected.update(currency_sources=gsrc,currency_sinks=gsink,currency_net_flow=gsrc-gsink,currency_balance_total=gsrc-gsink,source_sink_ratio=ratio(gsrc,gsink))
        for key,v in expected.items():close(vals[key],v,key)
        cov=coverage(c,start,end)
        assert cov["ftue_registrations"]==len(registered) and cov["latency_sampled_sessions"]<=cov["latency_eligible_sessions"]
        # End-date registration cohort is immature; distinguish zero from missing denominator.
        final=evaluate(c,end,end)
        assert all(final[k] is None for k in ("d1_retention","d3_retention","d7_retention","d14_retention","d30_retention","rolling_d7_to_d30","tutorial_start_rate","tutorial_completion_rate"))
        try:evaluate(c,start,stop)
        except ValueError:pass
        else:raise AssertionError("future window accepted")
        report.update(status="PASS",candidate_metrics=len(vals),independent_metric_comparisons=len(expected),metric_ids=sorted(vals),pending_metric_ids=sorted(known-set(vals)),full_window_metrics=vals,coverage=cov,metric_window={"start":start.isoformat(),"end_inclusive":end.isoformat(),"as_of_exclusive":stop.isoformat(),"sku_id":"cosmetic_basic","currency_id":"gold","item_id":"cosmetic_basic","step_id":"movement"},inactive_player_days=scalar("SELECT count(*) FROM mart_player_daily WHERE NOT active"),qualified_player_days=len(actual),mature_retention_null_edges=True,limitations="12 candidate marts; all-market fixed observation vintage, no public export, no arbitrary segmentation. Metric execution is not production validation. Source lacks network error telemetry, feedback and feature-use coverage. Seven marts and remaining metrics blocked; no prediction results, dbt migration or full-scale acceptance.")
    return report
