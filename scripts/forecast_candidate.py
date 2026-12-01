"""Fixed four-week weekday mean candidate; matched rolling-origin comparison."""
from datetime import date,timedelta
from statistics import mean
from math import isclose
from forecast_baseline import TARGETS,HORIZONS,MIN_TRAIN,HOLDOUT_DAYS,COVERAGE,check_series,quantile,score

MODEL="weekday_mean_4"

def point(history,lead,target):
    # Last four observed occurrences of the target weekday, never recursive actuals.
    if len(history)<28 or lead<1:
        raise ValueError("insufficient history or invalid lead")
    # lead 1 corresponds to index -7, lead 7 to index -1.
    idx=(lead-1)%7-7
    prediction=mean(history[idx-7*k] for k in range(4))
    return max(0.,prediction) if target=="dau" else prediction

def predict(history,target,horizon):
    check_series(history)
    if target not in TARGETS or horizon not in HORIZONS or len(history)<MIN_TRAIN:
        raise ValueError("invalid training context")
    y=[float(v) for _,v in history];origin=history[-1][0]
    # Historical pseudo-origins with complete outcomes before the current origin.
    # Lead-specific errors are out of sample relative to each pseudo-origin.
    starts=list(range(len(y)-horizon,27,-7))[:24]
    if not starts:raise ValueError("no historical calibration origins")
    rows=[]
    for lead in range(1,horizon+1):
        p=point(y,lead,target)
        errors=[y[i+lead-1]-point(y[:i],lead,target) for i in starts]
        low=p+quantile(errors,(1-COVERAGE)/2);high=p+quantile(errors,(1+COVERAGE)/2)
        if target=="dau":low,high=max(0.,low),max(0.,high)
        rows.append({"forecast_origin":origin.isoformat(),"training_cutoff":origin.isoformat(),
                     "target_date":(origin+timedelta(days=lead)).isoformat(),"lead_days":lead,
                     "prediction":p,"lower":low,"upper":high})
    return rows

def backtest(series,target,horizon):
    check_series(series)
    if target not in TARGETS or horizon not in HORIZONS or len(series)<MIN_TRAIN+HOLDOUT_DAYS:
        raise ValueError("invalid holdout context")
    start=len(series)-HOLDOUT_DAYS;rows=[]
    for i in range(start,len(series),horizon):
        block=series[i:i+horizon]
        assert len(block)==horizon
        for r,(d,actual) in zip(predict(series[:i],target,horizon),block):
            assert r["target_date"]==d.isoformat() and r["training_cutoff"]<r["target_date"]
            rows.append(dict(r,target_id=target,horizon=horizon,model_id=MODEL,actual=float(actual)))
    return rows

def focused():
    start=date(2024,1,1)
    series=[(start+timedelta(days=i),float(i%7-3)) for i in range(MIN_TRAIN+HOLDOUT_DAYS)]
    for h in HORIZONS:
        rows=backtest(series,"net_receipts_minor",h)
        assert score(rows)["forecast_mae"]==0 and score(rows)["forecast_interval_coverage"]==1
        altered=series[:MIN_TRAIN]+[(d,v+1000) for d,v in series[MIN_TRAIN:]]
        changed=backtest(altered,"net_receipts_minor",h)
        assert [{k:v for k,v in r.items() if k!="actual"} for r in rows[:h]]==[{k:v for k,v in r.items() if k!="actual"} for r in changed[:h]]
    zero=[(d,0.) for d,_ in series]
    assert score(backtest(zero,"dau",7))["forecast_wape"] is None
    # Explicit indexing fixture: next Monday mean of the previous four Mondays.
    assert point(list(range(28)),1,"dau")==10.5
    assert point(list(range(28)),7,"dau")==16.5

def validate(con,baseline):
    focused()
    summaries={}
    for target in TARGETS:
        series=con.execute("SELECT date_key,actual_value FROM mart_forecast_inputs WHERE target_id=? ORDER BY date_key",[target]).fetchall()
        for h in HORIZONS:
            key=f"{target}_{h}d";base=baseline["summaries"][key]
            rows=backtest(series,target,h);s=score(rows)
            assert len(rows)==base["observations"]==HOLDOUT_DAYS
            assert rows[0]["target_date"]==base["holdout_start"] and rows[-1]["target_date"]==base["holdout_end"]
            # Independently recompute point predictions by date/weekday and cutoff.
            for r in rows:
                origin=date.fromisoformat(r["forecast_origin"]);d=date.fromisoformat(r["target_date"])
                available=[v for day,v in series if day<=origin and day.weekday()==d.weekday()][-4:]
                assert len(available)==4 and isclose(r["prediction"],mean(available),rel_tol=1e-12,abs_tol=1e-12)
                assert r["lower"]<=r["upper"]
                if target=="dau":assert r["lower"]>=0 and r["prediction"]>=0
            delta=s["forecast_mae"]-base["forecast_mae"]
            summaries[key]={"candidate":s,"baseline_mae":base["forecast_mae"],
                            "mae_delta_candidate_minus_baseline":delta,
                            "holdout_start":base["holdout_start"],"holdout_end":base["holdout_end"]}
    return {"status":"PASS","model_id":MODEL,"comparison_groups":len(summaries),
            "summaries":summaries,"leakage_perturbation_checked":True,
            "decision":"no_model_promotion_from_single_synthetic_holdout",
            "limitations":"Fixed weekday mean candidate, same 168-day rolling holdout. Historical residual intervals are empirical, not coverage guarantees. No tuning on holdout, external validation, or production forecast."}
