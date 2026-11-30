"""Bounded recruitment feasibility model; no experiment treatment or event-level output."""
import argparse, csv, json, math, time
from datetime import date,timedelta
from pathlib import Path
from statistics import NormalDist
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
NORM=NormalDist()
def load(p): return json.loads((ROOT/p).read_text())
def logistic(x): return 1/(1+np.exp(-x))
def power(n1,n2,x):
    if min(n1,n2)<=0: return 0.
    sd=math.sqrt(x['baseline_or_sd']*(1-x['baseline_or_sd'])) if x['outcome_type']=='binary' else x['baseline_or_sd']
    z=x['mde']/(sd*math.sqrt(1/n1+1/n2)); c=NORM.inv_cdf(1-x['alpha']/2)
    return NORM.cdf(z-c)+NORM.cdf(-z-c)
def run(profile,seed,*,candidate=False,e02_end=None):
    t=time.perf_counter(); game=load('config/game.json'); cfg=load('config/pilot.json'); exps=load('contracts/experiments.json'); n=game['profiles'][profile]
    start=date.fromisoformat(game['start']); days=(date.fromisoformat(game['end'])-start).days+1
    rng=np.random.default_rng(seed); weights=np.array([cfg['registration_weights'][(start+timedelta(days=i)).year*12+(start+timedelta(days=i)).month-start.year*12-start.month] for i in range(days)])
    reg=rng.choice(days,n,p=weights/weights.sum()); engagement=rng.normal(size=n); skill=.25*engagement+rng.normal(size=n); spend=.3*engagement+rng.normal(size=n)
    server=rng.integers(game['servers'],size=n); consent=rng.random(n)<cfg['consent_probability']; low=rng.random(n)<cfg['low_device_share']
    last=np.full(n,-999); last_store=last.copy(); level=np.ones(n,dtype=np.int16); ever_paid=np.zeros(n,bool); guild=np.zeros(n,bool); activated=np.zeros(n,bool)
    eligible={e['id']:np.zeros(n,bool) for e in exps}; expwindows={e['id']:((date.fromisoformat(e['enrollment_start'])-start).days,(date.fromisoformat(e['enrollment_end'])-start).days) for e in exps}
    if candidate:
        a,_=expwindows["E01"]; expwindows["E01"]=(a,(date(2024,3,29)-start).days)
    if e02_end is not None:
        if not candidate: raise ValueError("E02 sensitivity requires candidate policy")
        a,_=expwindows["E02"]; expwindows["E02"]=(a,(date.fromisoformat(e02_end)-start).days)
    first_enrolled={eid:np.full(n,-999,dtype=np.int16) for eid in ("E02","E03")}
    last_enrolled={eid:np.full(n,-999,dtype=np.int16) for eid in ("E04","E05","E06")}
    activity_days=0; payer_days=0; retention={k:[0,0] for k in (1,7,30)}; peak=0
    for d in range(days):
        registered=reg<=d; age=np.maximum(0,d-reg); new=reg==d; recent=(d-last)<=7
        p=logistic(cfg['activity_logit_intercept']+cfg['activity_trait_coefficient']*engagement+cfg['recent_activity_boost']*recent+cfg['age_log_coefficient']*np.log1p(age))
        active=registered&(rng.random(n)<np.where(new,cfg['initial_activity_probability'],p)); prev_active=(last>=0)&((d-last)<=7); dormant=activated&((d-last)>=7)&((d-last)<30)
        # All recruitment predicates use pre-treatment/pre-update state. Same-day new registration is pre-tutorial.
        masks={'E01':new,'E02':registered&prev_active&(level==3),'E03':registered&prev_active&~ever_paid,'E04':registered&((d-last_store)<=7),'E05':registered&prev_active,'E06':registered&prev_active&(level>=5),'E07':registered&prev_active,'E08':registered&prev_active&(level<10),'E09':registered&dormant&consent,'E10':registered&prev_active&~guild&(level>=5),'E11':registered&prev_active&low,'E12':registered&prev_active}
        for eid,(a,b) in expwindows.items():
            if a<=d<=b:
                mask=masks[eid]
                if candidate:
                    if eid=="E02": mask=mask & ~eligible["E01"] & (age<=30)
                    if eid=="E05": mask=mask & ~ever_paid & ((d-last_enrolled["E04"])>30)
                    if eid=="E06": mask=mask & ((d-last_enrolled["E04"])>30) & ((d-last_enrolled["E05"])>14)
                    if eid=="E05": mask=mask & ((d-last_enrolled["E06"])>30)
                    if eid in last_enrolled:
                        last_enrolled[eid][mask & ~eligible[eid]]=d
                if eid in first_enrolled:
                    first_enrolled[eid][mask & ~eligible[eid]]=d
                eligible[eid]|=mask
        win=active&(rng.random(n)<logistic(cfg['level_win_logit_intercept']+skill-.025*level)); level=np.minimum(game['level_cap'],level+win); activated|=win
        store=active&(level>=3)&(rng.random(n)<cfg['store_visit_probability']); last_store[store]=d
        pay=store&(rng.random(n)<np.minimum(.5,cfg['purchase_daily_active_probability']*np.exp(.5*spend))); ever_paid|=pay; guild|=active&(level>=5)&(rng.random(n)<cfg['guild_join_daily_active_probability']); last[active]=d
        activity_days+=int(active.sum()); payer_days+=int(pay.sum()); peak=max(peak,int(active.sum()))
        for k,(a,b) in retention.items():
            m=(reg==d-k); retention[k]=[a+int((m&active).sum()),b+int(m.sum())]
    rows=[]
    for e in exps:
        m=eligible[e['id']]; total=int(m.sum()); row={'id':e['id'],'unit':e['unit'],'eligible_players':total,'iid_target_per_arm':e['iid_n_per_arm']}
        if e['unit']=='server':
            sizes=np.bincount(server[m],minlength=game['servers']); order=np.random.default_rng(seed+int(e['id'][1:])).permutation(game['servers']); arms=[sizes[order[::2]],sizes[order[1::2]]]
            row['nonempty_clusters_per_arm']=[int((a>0).sum()) for a in arms]; row['players_per_arm']=[int(a.sum()) for a in arms]; row['power_by_icc']={}
            for icc in cfg['cluster_icc_grid']:
                eff=[float(a.sum()**2/((1-icc)*a.sum()+icc*np.square(a.astype(float)).sum())) if a.sum() else 0 for a in arms]; row['power_by_icc'][str(icc)]=round(power(*eff,e),4)
            row['approx_power']=row['power_by_icc'][str(e['cluster_plan']['icc_assumption'])]
        else:
            row['players_per_arm']=[total//2,total-total//2]; row['approx_power']=round(power(*row['players_per_arm'],e),4)
        row['recruitment_status']='candidate' if row['approx_power']>=e['power'] and (min(row['players_per_arm'])>=e['iid_n_per_arm'] if e['unit']=='player' else min(row['nonempty_clusters_per_arm'])>=e['cluster_plan']['minimum_servers_per_arm']) else 'insufficient_under_assumptions'; rows.append(row)
    e2,e3=first_enrolled["E02"],first_enrolled["E03"]
    overlap=int(((e2>=0)&(e3>=0)&(e2<=e3+14)&(e3<=e2+7)).sum())
    return {'e02_e03_followup_overlap':overlap,'profile':profile,'seed':seed,'players':n,'days':days,'player_days_active':activity_days,'mean_dau':round(activity_days/days,2),'peak_dau':peak,'purchase_player_days':payer_days,'ever_payer_share':round(float(ever_paid.mean()),4),'exact_retention':{str(k):round(a/b,4) for k,(a,b) in retention.items()},'experiments':rows,'runtime_seconds':round(time.perf_counter()-t,3),'limitations':'Recruitment proxy only: no event logging, scenarios, treatment, refunds, sessions, or calibrated effects. Power is normal approximation under prior baseline/SD; guardrail and cluster finite-sample power not tested.'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--profile',choices=['SMOKE','DEV','STANDARD','STRESS'],default='DEV');p.add_argument('--seed',type=int,default=202601);p.add_argument('--out',default='build/phase0b/recruitment.json');a=p.parse_args(); result=run(a.profile,a.seed); out=ROOT/a.out;out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
