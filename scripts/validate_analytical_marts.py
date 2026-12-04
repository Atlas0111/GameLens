"""Validate full-horizon candidate marts and private metrics against source facts."""
import json,math,statistics
from collections import defaultdict,Counter
from datetime import date,timedelta,datetime
from pathlib import Path
import duckdb
from analytical_marts import build_marts
from measure_metrics import evaluate,coverage
from canonical_config import read
from validate_payback import focused as payback_focused,from_db as payback_reference
from validate_forecast_baseline import validate as validate_forecast
from independent_fact_metrics import reference as independent_fact_reference

QUALIFIED={"level_started","level_completed","level_failed","level_abandoned","xp_earned","player_level_up","equipment_upgraded","mission_completed","coop_completed"}
def close(a,b,label):
    if a is None or b is None:assert a is b,(label,a,b)
    else:assert math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10),(label,a,b)
def ratio(a,b):return a/b if b else None
def validate(db,reference,core):
    stop=date.fromisoformat(reference["calendar_end_exclusive"]);start=date.fromisoformat(reference["calendar_start"]);end=stop-timedelta(days=1)
    report=build_marts(db,stop.isoformat())
    assert report["materialized_marts"]==18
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
        assert len(vals)==99 and set(vals)<=known and "network_error_rate" not in vals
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
        # Independent lifecycle, first/second purchase, acquisition and LTV references.
        activated={}
        completed=defaultdict(dict)
        for p,step,t in c.execute("SELECT player_id,step_id,min(ended_at) FROM fact_tutorial_step WHERE outcome='completed' GROUP BY 1,2").fetchall():completed[p][step]=t
        wins_at=dict(c.execute("SELECT player_id,min(ended_at) FROM fact_level_attempt WHERE outcome='completed' GROUP BY 1").fetchall())
        all_steps=set(read("config/canonical_rules.json")["tutorial"]["steps"])
        for p in registered:
            if all_steps==set(completed[p]) and p in wins_at:activated[p]=max(max(completed[p].values()),wins_at[p]).date()
        first_churn={};first_dormant={};inactive={}
        for p,a in activated.items():
            observed=sorted(d for d in active[p] if d>=a)
            inactive[p]=(end-max(active[p])).days
            for j,d in enumerate(observed):
                next_day=observed[j+1] if j+1<len(observed) else stop
                if (next_day-d).days>30 and d+timedelta(days=30)<stop:first_churn.setdefault(p,d+timedelta(days=30))
                anchor=d+timedelta(days=7)
                if (next_day-d).days>7 and anchor+timedelta(days=14)<=stop:first_dormant.setdefault(p,(next_day-anchor).days<14)
        snapshots={p:(a,d,m,ch) for p,a,d,m,ch in c.execute("SELECT player_id,activated,activated_d1,inactive_days,first_churn_confirmed_date FROM mart_player_lifetime").fetchall()}
        assert len(snapshots)==len(registered)
        for p,r in registered.items():
            assert snapshots[p]==(p in activated,p in activated and r+timedelta(days=1)<stop and activated[p]<=r+timedelta(days=1),inactive.get(p),first_churn.get(p)),(p,snapshots[p])
        expected.update(activation_rate=ratio(sum(s[1] for s in snapshots.values()),sum(d+timedelta(days=1)<stop for d in registered.values())),dormancy_rate=ratio(sum(7<=d<=29 for d in inactive.values()),len(activated)),churn_proxy_rate=ratio(sum(d>=30 for d in inactive.values()),len(activated)),reactivation_rate=ratio(sum(first_dormant.values()),len(first_dormant)))
        survival=[((first_churn.get(p,end)-a).days,p in first_churn) for p,a in activated.items()]
        km=1.0;km_median=None
        for t in sorted({d for d,f in survival}):
            risk=sum(d>=t for d,f in survival);fail=sum(d==t and f for d,f in survival)
            km*=1-fail/risk
            if km<=.5:km_median=t;break
        expected["median_time_to_churn"]=km_median
        by_player=defaultdict(list)
        for p,t in c.execute("SELECT player_id,settled_at FROM fact_purchase ORDER BY settled_at,order_id").fetchall():by_player[p].append(t)
        mature14=[p for p,d in registered.items() if d+timedelta(days=14)<stop]
        mature_repeat=[p for p,ts in by_player.items() if ts[0]+timedelta(days=30)<=datetime.combine(stop,datetime.min.time(),tzinfo=ts[0].tzinfo)]
        visitors={p for p, in c.execute("SELECT DISTINCT player_id FROM fact_player_event WHERE event_name='store_viewed'").fetchall()}
        expected.update(first_purchase_d14=ratio(sum(bool(by_player[p]) and by_player[p][0].date()<=registered[p]+timedelta(days=14) for p in mature14),len(mature14)),repeat_purchase_d30=ratio(sum(len(by_player[p])>1 and by_player[p][1]<by_player[p][0]+timedelta(days=30) for p in mature_repeat),len(mature_repeat)),store_visit_rate=ratio(len(visitors&active_players),len(active_players)),checkout_success_rate=expected["payment_success_rate"])
        installs=scalar("SELECT count(*) FROM fact_install")
        paid_installs=scalar("SELECT count(*) FROM fact_install JOIN dim_channel USING(universe_id,channel_id) WHERE paid")
        paid_regs=scalar("SELECT count(*) FROM fact_install JOIN dim_channel USING(universe_id,channel_id) WHERE paid AND is_initial_attribution")
        spend=scalar("SELECT sum(spend_minor) FROM fact_marketing_spend")
        assert scalar("SELECT sum(installs) FROM mart_acquisition_cohort WHERE age_day=0")==installs
        assert scalar("SELECT sum(registrations) FROM mart_acquisition_cohort WHERE age_day=0")==len(registered)
        assert scalar("SELECT sum(spend_minor) FROM mart_acquisition_cohort WHERE age_day=0")==spend
        assert scalar("SELECT count(*) FROM mart_acquisition_cohort WHERE cohort_date+age_day>=DATE '2026-01-01' AND (cumulative_net_minor IS NOT NULL OR paid_install_net_minor IS NOT NULL OR mature_registrations<>0)")==0
        expected.update(installs=installs,paid_installs=paid_installs,marketing_spend=spend,cpi=ratio(spend,paid_installs),cac=ratio(spend,paid_regs))
        receipts=defaultdict(list)
        for p,d,a in c.execute("SELECT player_id,date_key,net_minor FROM payment_postings").fetchall():receipts[p].append((d,a))
        paid_initial={p:d for p,d in c.execute("SELECT i.player_id,CAST(i.installed_at AS DATE) FROM fact_install i JOIN dim_channel ch USING(universe_id,channel_id) WHERE i.is_initial_attribution AND ch.paid").fetchall()}
        for age in (30,90):
            mature=[p for p,d in registered.items() if d+timedelta(days=age)<stop]
            expected[f"ltv_d{age}"]=ratio(sum(a for p in mature for d,a in receipts[p] if registered[p]<=d<=registered[p]+timedelta(days=age)),len(mature))
            mature_cost=scalar(f"SELECT coalesce(sum(spend_minor),0) FROM fact_marketing_spend WHERE date_key+{age}<DATE '2026-01-01'")
            mature_paid=[p for p,d in paid_initial.items() if d+timedelta(days=age)<stop]
            expected[f"roas_d{age}"]=ratio(sum(a for p in mature_paid for d,a in receipts[p] if paid_initial[p]<=d<=paid_initial[p]+timedelta(days=age)),mature_cost)
        assert scalar("SELECT count(*) FROM mart_purchase_funnel WHERE converted_count>mature_count OR mature_count>eligible_count OR (mature_count=0 AND converted_count IS NOT NULL)")==0
        # Independent eligibility reconstruction from monotonic level-up observations.
        level10=dict(c.execute("SELECT player_id,min(occurred_at) FROM fact_progression WHERE progression_type='player_level_up' AND new_level>=10 GROUP BY 1").fetchall())
        event_defs=c.execute("SELECT liveops_id,starts_at,ends_at FROM dim_liveops_event").fetchall()
        expected_event={(p,event):max(t,a) for event,a,b in event_defs for p,t in level10.items() if t<b}
        observed_event={(p,event):t for p,event,t in c.execute("SELECT player_id,liveops_id,eligible_at FROM fact_liveops_participation").fetchall()}
        assert observed_event==expected_event
        assert counts["mart_liveops_event"]==len(expected_event)
        erows=c.execute("SELECT player_id,liveops_id,joined_at,completed_at,earned_entitlements,claimed_entitlements,active_days,post7_mature,post7_active FROM mart_liveops_event").fetchall()
        event_times={i:(a,b) for i,a,b in event_defs}
        for p,event,join,done,earned,claimed,ndays,mature,post in erows:
            a,b=event_times[event]
            assert ndays==sum(a.date()<=d<b.date() for d in active[p])
            assert mature==(b.date()+timedelta(days=7)<=stop)
            assert post==(any(b.date()<=d<b.date()+timedelta(days=7) for d in active[p]) if mature else None)
            assert claimed<=earned
        expected.update(event_participation_rate=ratio(sum(r[2] is not None for r in erows),len(erows)),event_completion_rate=ratio(sum(r[3] is not None for r in erows),sum(r[2] is not None for r in erows)),reward_claim_rate=ratio(sum(r[5] for r in erows),sum(r[4] for r in erows)),event_active_days=sum(r[6] for r in erows),post_event_active_rate=ratio(sum(r[2] is not None and r[7] and bool(r[8]) for r in erows),sum(r[2] is not None and r[7] for r in erows)))
        launches=c.execute("SELECT s.season_id,min(k.valid_from),s.ends_at FROM dim_season s JOIN dim_sku k USING(universe_id,season_id) WHERE k.sku_type='pass' GROUP BY 1,3").fetchall()
        season_expected={(p,season) for season,a,b in launches for p,t in level10.items() if max(t,a)<b}
        srows=c.execute("SELECT player_id,season_id,eligible,participated,pass_purchased,highest_tier,final_tier,pass_gross_minor FROM mart_season_performance").fetchall()
        assert {(r[0],r[1]) for r in srows}==season_expected and all(r[2] and 0<=r[5]<=r[6] for r in srows)
        assert scalar("SELECT count(*) FROM fact_battle_pass_progress p WHERE NOT EXISTS(SELECT 1 FROM season_entitlement_detail s WHERE p.universe_id=s.universe_id AND p.player_id=s.player_id AND p.season_id=s.season_id AND p.occurred_at>=s.eligible_at AND p.occurred_at<s.ends_at)")==0
        assert sum(r[7] for r in srows)==scalar("SELECT coalesce(sum(gross_minor),0) FROM fact_purchase WHERE sku_id='battle_pass'")
        expected.update(pass_purchase_rate=ratio(sum(r[4] for r in srows),len(srows)),pass_completion_rate=ratio(sum(r[3] and r[5]>=r[6] for r in srows),sum(r[3] for r in srows)),pass_gross_bookings=sum(r[7] for r in srows))
        # Feature-specific observed unlocks and first-use mapping, not latent state.
        feature_rows=c.execute("SELECT player_id,eligible_at,first_use_at,as_of_exclusive FROM feature_anchor_detail WHERE feature_id='store'").fetchall()
        assert len(feature_rows)==scalar("SELECT count(DISTINCT player_id) FROM fact_player_event WHERE event_name='feature_unlocked' AND json_extract_string(properties,'$.feature_id')='store'")
        use_dates=defaultdict(list)
        for p,t in c.execute("SELECT player_id,event_timestamp FROM fact_player_event WHERE event_name='store_viewed' ORDER BY event_timestamp").fetchall():use_dates[p].append(t)
        mature=[];repeat=[]
        for p,a,f,cutoff in feature_rows:
            stop_at=datetime.combine(cutoff,datetime.min.time(),tzinfo=a.tzinfo)
            uses=[t for t in use_dates[p] if t>=a]
            assert f==(uses[0] if uses else None)
            if a+timedelta(days=7)<=stop_at:mature.append(f is not None and f<a+timedelta(days=7))
            if f is not None and f+timedelta(days=14)<=stop_at:repeat.append(len({t.date() for t in uses if f<=t<f+timedelta(days=14)})>=2)
        expected.update(feature_eligibles=len(feature_rows),feature_adoption_d7=ratio(sum(mature),len(mature)),feature_repeat_rate=ratio(sum(repeat),len(repeat)))
        assert scalar("SELECT count(*) FROM mart_feature_adoption WHERE mature_players>eligible_players OR adopted_players>mature_players OR (mature_players=0 AND adopted_players IS NOT NULL)")==0
        milestones=c.execute("SELECT p.registered_at,l.reached_at FROM dim_player p JOIN progression_anchor_detail l USING(universe_id,player_id)").fetchall()
        mature=[(a,b) for a,b in milestones if a+timedelta(days=14)<=datetime.combine(stop,datetime.min.time(),tzinfo=a.tzinfo)]
        expected["progression_milestone_d14"]=ratio(sum(b is not None and a<=b<a+timedelta(days=14) for a,b in mature),len(mature))
        assert vals["guild_leave_rate"] is None  # no memberships before calendar start
        assert scalar("SELECT count(*) FROM feature_anchor_detail WHERE first_use_at<eligible_at")==0
        assert payback_focused()
        expected["payback_day"]=payback_reference(c,start,end,stop)
        for window_start,window_end in ((start,start+timedelta(days=30)),(date(2025,7,1),date(2025,9,30)),(end,end)):
            close(evaluate(c,window_start,window_end)["payback_day"],payback_reference(c,window_start,window_end,stop),"payback independent window")
        extra=independent_fact_reference(c,registered,active,start,end)
        assert not set(extra)&set(expected) and set(extra)<=set(vals)
        expected.update(extra)
        for key,v in expected.items():close(vals[key],v,key)
        cov=coverage(c,start,end)
        assert cov["ftue_registrations"]==len(registered) and cov["latency_sampled_sessions"]<=cov["latency_eligible_sessions"]
        # End-date registration cohort is immature; distinguish zero from missing denominator.
        final=evaluate(c,end,end)
        assert all(final[k] is None for k in ("d1_retention","d3_retention","d7_retention","d14_retention","d30_retention","rolling_d7_to_d30","tutorial_start_rate","tutorial_completion_rate"))
        try:evaluate(c,start,stop)
        except ValueError:pass
        else:raise AssertionError("future window accepted")
        import sys
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"case_studies/C01"))
        from analysis import validate as validate_c01
        report["case_c01"]=validate_c01(c)
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"case_studies/C02"))
        from lifecycle_analysis import validate as validate_c02
        report["case_c02"]=validate_c02(c,vals)
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"case_studies/C03"))
        from ftue_analysis import validate as validate_c03
        report["case_c03"]=validate_c03(c,vals)
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"case_studies/C04"))
        from liveops_analysis import validate as validate_c04
        report["case_c04"]=validate_c04(c,vals,start,stop)
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"case_studies/C05"))
        from economy_analysis import validate as validate_c05
        report["case_c05"]=validate_c05(c,vals,end)
        from validate_rfm_economy import validate as validate_rfm_economy
        rfm,economy_stress=validate_rfm_economy(c,end)
        report["case_c01"]["rfm_segmentation"]=rfm
        report["case_c05"]["currency_flow_sensitivity"]=economy_stress
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"case_studies/C06"))
        from growth_analysis import validate as validate_c06
        report["case_c06"]=validate_c06(c,vals,stop)
        from validate_player_prediction import validate as validate_player_prediction
        prediction=validate_player_prediction(c)
        report["case_c02"]["temporal_inactivity_prediction"]=dict(prediction["inactivity"],split_date=prediction["split_date"],purged_players=prediction["purged_players"],limitations=prediction["limitations"])
        report["case_c06"]["temporal_ltv_prediction"]=dict(prediction["ltv"],split_date=prediction["split_date"],purged_players=prediction["purged_players"],limitations=prediction["limitations"])
        report["player_prediction"]=prediction
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"case_studies/C07"))
        from experience_analysis import validate as validate_c07
        report["case_c07"]=validate_c07(c,vals)
        from experience_scenario import from_db as validate_experience_scenario
        report["experience_observation_fixture"]=validate_experience_scenario(c,active,end,report["universe"])
        report["forecast_baseline"]=validate_forecast(c)
        from forecast_candidate import validate as validate_candidate_forecast
        report["forecast_candidate"]=validate_candidate_forecast(c,report["forecast_baseline"])
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"case_studies/C08"))
        from executive_analysis import validate as validate_c08
        report["case_c08"]=validate_c08(c,vals,report["forecast_baseline"],report["forecast_candidate"])
        report.update(status="PASS",candidate_metrics=len(vals),independent_metric_comparisons=len(expected),independent_metric_ids=sorted(expected),metric_ids=sorted(vals),pending_metric_ids=sorted(known-set(vals)),full_window_metrics=vals,coverage=cov,metric_window={"start":start.isoformat(),"end_inclusive":end.isoformat(),"as_of_exclusive":stop.isoformat(),"sku_id":"cosmetic_basic","currency_id":"gold","item_id":"cosmetic_basic","step_id":"movement","feature_id":"store"},inactive_player_days=scalar("SELECT count(*) FROM mart_player_daily WHERE NOT active"),qualified_player_days=len(actual),mature_retention_null_edges=True,limitations="18 candidate marts; all-market fixed observation vintage, no public export, no arbitrary segmentation. Metric execution is not production validation. Source lacks network error telemetry and feedback; feature use is an explicitly mapped candidate. One mart and remaining metrics blocked; no prediction results, dbt migration or full-scale acceptance.")
    return report
