import json
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def load(p):return json.loads((R/p).read_text())
w=load('contracts/warehouse.json'); c=load('contracts/physical_core_candidate.json'); q=load('contracts/query_policy_candidate.json'); m=load('contracts/metric_implementation_status.json'); e=load('contracts/events.json'); s=load('contracts/event.schema.json');
assert {x['name'] for x in c}=={x['name'] for x in w['core']} and len(c)==40
for x in c:
 fields=[f['name'] for f in x['columns']];assert len(fields)==len(set(fields)) and set(x['primary_key'])<=set(fields)
 assert all(not f['nullable'] for f in x['columns'] if f['name'] in x['primary_key'])
assert len(q)==19 and {x['mart'] for x in q}=={x['name'] for x in w['marts']}
assert len(m)==119 and {x['metric_id'] for x in m}=={x['id'] for x in load('contracts/metrics.json')}
assert sum(x['status']=='bounded_fixture_verified_sqlite' for x in m)==13
for x in e:
 branch=next(b for b in s['allOf'] if b['if']['properties']['event_name']['const']==x['name']);assert set(x['required_payload'])==set(branch['then']['properties']['properties']['required'])
assert 'unit_type' in next(x for x in e if x['name']=='experiment_assigned')['required_payload']
print('PASS Phase 0B static candidate coverage: 40 physical core drafts, 19 mart policies, 119 metric statuses, 13 metric fixture mappings; no production SQL verified.')
