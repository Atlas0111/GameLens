"""A04 candidate rolling-origin seasonal-naive forecast; observed inputs only.

Separate horizons and targets. No use of latent simulator state or future observations.
"""
from datetime import date,timedelta
from pathlib import Path
from statistics import mean
import argparse,json,math
import duckdb

TARGETS=("dau","net_receipts_minor")
HORIZONS=(7,28)
MIN_TRAIN=180
HOLDOUT_DAYS=168
COVERAGE=.90

def quantile(values,p):
    if not values:return None
    x=sorted(values);i=(len(x)-1)*p;j=int(i)
    return x[j]+(x[min(j+1,len(x)-1)]-x[j])*(i-j)

def check_series(series):
    if not series or any(not isinstance(d,date) or not math.isfinite(v) for d,v in series):raise ValueError("finite daily observations required")
    if any(b[0]-a[0]!=timedelta(days=1) for a,b in zip(series,series[1:])):raise ValueError("daily series must be unique and contiguous")

def predict(history,horizon):
    """History ends on origin, so seasonal recursion never reads target observations."""
    check_series(history)
    if horizon not in HORIZONS or len(history)<MIN_TRAIN:raise ValueError("invalid horizon or training size")
    origin=history[-1][0];y=[float(v) for _,v in history];pred=[]
    for h in range(1,horizon+1):
        lag=7*math.ceil(h/7)
        point=y[-1+h-lag]
        # Empirical, horizon-specific historical residuals using only training observations.
        errors=[y[i]-y[i-lag] for i in range(lag,len(y))]
        lower=point+quantile(errors,(1-COVERAGE)/2);upper=point+quantile(errors,(1+COVERAGE)/2)
        pred.append({"forecast_origin":origin.isoformat(),"training_cutoff":origin.isoformat(),"target_date":(origin+timedelta(days=h)).isoformat(),"lead_days":h,"prediction":point,"lower":lower,"upper":upper})
    return pred

def score(rows):
    if not rows:raise ValueError("nonempty holdout required")
    if len({r["target_date"] for r in rows})!=len(rows):raise ValueError("duplicate target date in horizon")
    errors=[r["prediction"]-r["actual"] for r in rows]
    abs_actual=sum(abs(r["actual"]) for r in rows)
    valid=[r for r in rows if r["lower"] is not None and r["upper"] is not None and r["lower"]<=r["upper"]]
    return {"forecast_mae":mean(abs(e) for e in errors),"forecast_rmse":math.sqrt(mean(e*e for e in errors)),"forecast_wape":sum(abs(e) for e in errors)/abs_actual if abs_actual else None,"forecast_bias":mean(errors),"forecast_interval_coverage":sum(r["lower"]<=r["actual"]<=r["upper"] for r in valid)/len(valid) if valid else None,"observations":len(rows),"valid_intervals":len(valid),"missing_intervals":len(rows)-len(valid)}

def backtest(series,target,horizon):
    check_series(series)
    if target not in TARGETS or horizon not in HORIZONS:raise ValueError("unsupported target or horizon")
    if len(series)<MIN_TRAIN+HOLDOUT_DAYS:raise ValueError("insufficient complete history")
    start=len(series)-HOLDOUT_DAYS;rows=[]
    for i in range(start,len(series),horizon):
        block=series[i:i+horizon]
        if len(block)!=horizon:raise AssertionError("incomplete holdout block")
        forecasts=predict(series[:i],horizon)
        for j,(r,(d,actual)) in enumerate(zip(forecasts,block)):
            assert r["target_date"]==d.isoformat() and date.fromisoformat(r["training_cutoff"])<d
            rows.append(dict(r,target_id=target,horizon=horizon,model_id="seasonal_naive_7",fold_id=f"{horizon}d-{i-start:03d}",actual=float(actual)))
    return rows

def from_db(con):
    summary={};all_rows=[]
    cutoff,=con.execute("SELECT as_of_exclusive FROM mart_context").fetchone()
    for target in TARGETS:
        series=con.execute("SELECT date_key,actual_value FROM mart_forecast_inputs WHERE target_id=? ORDER BY date_key",[target]).fetchall()
        if series[-1][0]!=cutoff-timedelta(days=1):raise ValueError("incomplete observation vintage")
        for h in HORIZONS:
            rows=backtest(series,target,h);all_rows.extend(rows)
            summary[f"{target}_{h}d"]={"target_id":target,"horizon":h,"folds":HOLDOUT_DAYS//h,"holdout_start":rows[0]["target_date"],"holdout_end":rows[-1]["target_date"],**score(rows)}
    return {"model_id":"seasonal_naive_7","as_of_exclusive":cutoff.isoformat(),"interval_nominal_coverage":COVERAGE,"summaries":summary,"limitations":"Synthetic observed baseline only; empirical marginal residual intervals are not calibrated guarantees; no ETS/ARIMA comparison, no external validation, no future outcomes as input."},all_rows

def main():
    p=argparse.ArgumentParser();p.add_argument("--db",required=True,type=Path);p.add_argument("--detail",type=Path);a=p.parse_args()
    if not a.db.is_file():p.error("existing mart database required")
    if a.detail and a.detail.exists():p.error("detail destination already exists")
    with duckdb.connect(str(a.db),read_only=True) as c:
        c.execute("SET threads=1");c.execute("SET memory_limit='512MB'")
        summary,rows=from_db(c)
    if a.detail:
        a.detail.parent.mkdir(parents=True,exist_ok=True)
        with a.detail.open("x") as out:out.write(json.dumps(rows,indent=2,allow_nan=False)+"\n")
    print(json.dumps(summary,indent=2,allow_nan=False))
if __name__=="__main__":main()
