#!/usr/bin/env python3
"""Static design integrity, not analytical validation. Standard-library only."""
import csv, json, re
from datetime import date, timedelta
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def load(name): return json.loads((R/name).read_text())
def check(condition, msg):
    if not condition: raise AssertionError(msg)
def ids(records, key='id'):
    values=[r[key] for r in records]; check(len(values)==len(set(values)),f'duplicate {key}'); return set(values)
d=load('contracts/domains.json'); c=load('contracts/cases.json'); e=load('contracts/experiments.json'); a=load('contracts/analytics.json'); m=load('contracts/metrics.json'); w=load('contracts/warehouse.json'); ev=load('contracts/events.json'); sch=load('contracts/event.schema.json'); game=load('config/game.json'); s=load('config/scenarios.json')
di,ci,ei,ai,mi,wi,ma,evs,si=ids(d),ids(c),ids(e),ids(a),ids(m),ids(w['core'],'name'),ids(w['marts'],'name'),ids(ev,'name'),ids(s)
for actual,expected,name in [(len(di),12,'domains'),(len(ci),8,'cases'),(len(ei),12,'experiments'),(len(ai),6,'analytics'),(len(wi),40,'core'),(len(ma),19,'marts'),(len(si),16,'scenarios')]:check(actual==expected,name)
check(len(mi)>=100,'metric count');check(len(list((R/'docs').glob('SP*.md')))==15,'spec count');check(set(sch['properties']['event_name']['enum'])==evs,'event schema enum');check(len(sch['allOf'])==len(evs),'event schema branches')
for x in w['marts']:check(set(x['parents'])<=wi|ma,f"mart parents {x['name']}")
for x in d:check(set(x['cases'])<=ci and set(x['marts'])<=ma and set(x['metrics'])<=mi,f"domain {x['id']}")
for x in m:check(x['mart'] in ma and x['domain'] in di,f"metric {x['id']}")
for x in c:
    check(set(x['domains'])<=di and set(x['experiments'])<=ei and set(x['metrics'])<=mi,f"case {x['id']}")
    for exp in x['experiments']:check(x['id'] in next(z for z in e if z['id']==exp)['cases'],'case/exp reciprocity')
for x in e:
    check(x['primary_metric'] in mi and all(g['metric_id'] in mi for g in x['guardrails']),f"exp metrics {x['id']}")
    check(set(x['cases'])<=ci and x['iid_n_per_arm']>0,f"exp {x['id']}")
    for case in x['cases']:check(x['id'] in next(z for z in c if z['id']==case)['experiments'],'exp/case reciprocity')
    start,end=map(date.fromisoformat,(x['enrollment_start'],x['enrollment_end']));check(date.fromisoformat(game['start'])<=start<=end and end+timedelta(days=x['followup_days'])<=date.fromisoformat(game['end']),f"maturity {x['id']}")
    if x['unit']=='server':check(2*x['cluster_plan']['minimum_servers_per_arm']<=game['servers'],'server count theoretical bound')
for x in a:check(set(x['cases'].split(','))<=ci and set(x['marts'].split(','))<=ma,f"analytics {x['id']}")
with (R/'contracts/traceability.csv').open() as f: tr=list(csv.DictReader(f))
check(ids(tr,'metric_id')==mi,'trace coverage')
check(len(ids(tr,'test_id'))==len(mi),'trace test IDs')
for x in tr:check(x['domain'] in di and x['mart'] in ma and set(x['cases'].split(','))-{''}<=ci and set(x['experiments'].split(','))-{''}<=ei,'trace references')
print(f'PASS static design: {len(di)} domains, {len(ci)} cases, {len(ei)} experiments, {len(ai)} analytics, {len(wi)} core, {len(ma)} marts, {len(evs)} events, {len(mi)} metrics, {len(tr)} trace rows, 15 specs')
print('LIMITATION: static structure only; semantic coverage, SQL, simulator, power, runtime, UI, cloud release and freeze are not verified.')
