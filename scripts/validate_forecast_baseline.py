"""Forecast baseline checks; no additional simulation."""
from datetime import date,timedelta
from collections import defaultdict
from statistics import mean
import math
from forecast_baseline import predict,backtest,score,from_db,MIN_TRAIN,HOLDOUT_DAYS

def validate(con):
    # Perfect weekday periodic series, signed values and zero denominator.
    start=date(2024,1,1)
    series=[(start+timedelta(days=i),float(i%7-3)) for i in range(MIN_TRAIN+HOLDOUT_DAYS)]
    for h in (7,28):
        rows=backtest(series,"net_receipts_minor",h)
        s=score(rows);assert s["forecast_mae"]==s["forecast_rmse"]==s["forecast_bias"]==0 and s["forecast_interval_coverage"]==1
        # Perturb holdout actuals; first fold's forecast and intervals must not change.
        modified=series[:MIN_TRAIN]+[(d,v+1000) for d,v in series[MIN_TRAIN:]]
        altered=backtest(modified,"net_receipts_minor",h)
        for a,b in zip(rows[:h],altered[:h]):
            assert {k:v for k,v in a.items() if k!="actual"}=={k:v for k,v in b.items() if k!="actual"}
    zero=[(d,0.) for d,v in series]
    assert score(backtest(zero,"dau",7))["forecast_wape"] is None
    try:predict(series[:MIN_TRAIN-1],7)
    except ValueError:pass
    else:raise AssertionError("short training accepted")
    try:backtest(series[:10]+series[11:],"dau",7)
    except ValueError:pass
    else:raise AssertionError("missing date accepted")
    summary,rows=from_db(con)
    assert len(rows)==4*HOLDOUT_DAYS
    groups=defaultdict(list)
    for r in rows:
        assert r["training_cutoff"]==r["forecast_origin"]<r["target_date"] and r["lower"]<=r["upper"]
        groups[(r["target_id"],r["horizon"])].append(r)
    for (target,h),rs in groups.items():
        actual=dict(con.execute("SELECT CAST(date_key AS VARCHAR),actual_value FROM mart_forecast_inputs WHERE target_id=?",[target]).fetchall())
        assert len({r["target_date"] for r in rs})==HOLDOUT_DAYS
        for r in rs:
            d=date.fromisoformat(r["target_date"]);o=date.fromisoformat(r["forecast_origin"])
            lag=7*math.ceil((d-o).days/7)
            assert r["prediction"]==actual[(d-timedelta(days=lag)).isoformat()] and r["actual"]==actual[r["target_date"]]
        errors=[r["prediction"]-r["actual"] for r in rs];s=summary["summaries"][f"{target}_{h}d"]
        denom=sum(abs(r["actual"]) for r in rs)
        expected={"forecast_mae":sum(map(abs,errors))/len(rs),"forecast_rmse":math.sqrt(sum(e**2 for e in errors)/len(rs)),"forecast_wape":sum(map(abs,errors))/denom if denom else None,"forecast_bias":sum(errors)/len(rs),"forecast_interval_coverage":sum(r["lower"]<=r["actual"]<=r["upper"] for r in rs)/len(rs)}
        for k,v in expected.items():assert (s[k] is None and v is None) or math.isclose(s[k],v,rel_tol=1e-10,abs_tol=1e-10)
    summary.update(status="PASS",candidate_forecast_metrics=5,independent_comparisons=20,leakage_perturbation_checked=True,zero_denominator_checked=True)
    return summary
