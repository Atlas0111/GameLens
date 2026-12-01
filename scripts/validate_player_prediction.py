"""A01/A02 bounded temporal player prediction using observed D0-D7 only."""
from collections import defaultdict
from datetime import date,timedelta
from pathlib import Path
from statistics import mean
from math import isfinite
SQL=Path(__file__).with_name("player_prediction.sql").read_text()
SPLIT=date(2025,1,1)
PRIOR=10

def partition(rows,split):
    train=[];test=[];gap=[]
    for r in rows:
        if r[0]+timedelta(days=90)<split:train.append(r)
        elif r[0]>=split:test.append(r)
        else:gap.append(r)
    return train,test,gap

def group(r,task):
    _,active,early,_,_=r
    band=0 if active==0 else 1 if active<=3 else 2
    return (band,early!=0) if task=="ltv" else (band,)

def label(r,task):
    return int(r[3]==0) if task=="inactivity" else r[4]

def fit(rows,task):
    if not rows:raise ValueError("empty training set")
    prior=mean(label(r,task) for r in rows)
    groups=defaultdict(list)
    for r in rows:groups[group(r,task)].append(label(r,task))
    return prior,{k:(sum(v)+PRIOR*prior)/(len(v)+PRIOR) for k,v in groups.items()}

def predictions(model,rows,task):
    prior,groups=model
    return [groups.get(group(r,task),prior)+(r[2] if task=="ltv" else 0) for r in rows]

def evaluate(train,test,task):
    if not train or not test:
        return {"status":"insufficient_temporal_population","train_players":len(train),"test_players":len(test)}
    model=fit(train,task);prior=model[0]
    actual=[label(r,task)+(r[2] if task=="ltv" else 0) for r in test]
    candidate=predictions(model,test,task)
    baseline=predictions((prior,{}),test,task)
    assert all(isfinite(x) for x in candidate+baseline+actual)
    if task=="inactivity":
        assert all(0<=x<=1 for x in candidate+baseline)
        # Ties at contact-budget cutoff are handled by fractional expected hits.
        budget=max(1,(len(test)+9)//10)
        cutoff=sorted(candidate,reverse=True)[budget-1]
        above=[i for i,p in enumerate(candidate) if p>cutoff]
        ties=[i for i,p in enumerate(candidate) if p==cutoff]
        hits=sum(actual[i] for i in above)+(budget-len(above))*mean(actual[i] for i in ties)
        result={"candidate_brier":mean((p-y)**2 for p,y in zip(candidate,actual)),
                "baseline_brier":mean((p-y)**2 for p,y in zip(baseline,actual)),
                "observed_prevalence":mean(actual),"mean_predicted_probability":mean(candidate),
                "contact_budget_players":budget,"expected_precision_at_budget":hits/budget}
    else:
        result={"candidate_mae_minor":mean(abs(p-y) for p,y in zip(candidate,actual)),
                "baseline_mae_minor":mean(abs(p-y) for p,y in zip(baseline,actual)),
                "candidate_bias_minor":mean(p-y for p,y in zip(candidate,actual)),
                "actual_mean_d90_net_minor":mean(actual)}
    return {"status":"candidate_evaluated","train_players":len(train),"test_players":len(test),**result}

def focused():
    a=date(2024,1,1);b=SPLIT
    rows=[(a,0,0,0,0),(a,8,10,3,50),(b-timedelta(days=90),2,0,1,5),
          (b,0,-2,0,-5),(b,8,12,2,40)]
    train,test,gap=partition(rows,b)
    assert (len(train),len(test),len(gap))==(2,2,1)
    for task in ("inactivity","ltv"):
        model=fit(train,task)
        changed=[(d,x,e,30 if y==0 else 0,z+1000) for d,x,e,y,z in test]
        assert predictions(model,test,task)==predictions(model,changed,task)
        assert evaluate(train,test,task)["status"]=="candidate_evaluated"
        assert evaluate([],test,task)["status"]=="insufficient_temporal_population"

def validate(c):
    focused()
    rows=[];seen=set()
    for u,p,d,active,early,future_active,future,ltv in c.execute(SQL).fetchall():
        assert (u,p) not in seen and 0<=active<=8 and 0<=future_active<=30
        assert early+future==ltv
        seen.add((u,p));rows.append((d,active,early,future_active,future))
    expected=c.execute("SELECT count(*) FROM registration_ltv_detail WHERE age_day=90 AND mature").fetchone()[0]
    assert len(rows)==expected
    train,test,gap=partition(rows,SPLIT)
    assert len(train)+len(test)+len(gap)==len(rows)
    return {"status":"candidate_private_fixture_only","split_date":SPLIT.isoformat(),
            "feature_window":"registration D0-D7 inclusive","maturity":"D90 complete for both tasks",
            "purged_players":len(gap),"population":len(rows),"leakage_perturbation_checked":True,
            "inactivity":evaluate(train,test,"inactivity"),"ltv":evaluate(train,test,"ltv"),
            "limitations":"Fixed smoothed activity-band model vs training-only mean. D8-D37 no qualified activity is a registration-anchored proxy, not official activation-conditioned churn. D90 account net LTV includes D0-D7 known receipts. Single synthetic temporal split; no causal recall, allocation or model promotion."}
