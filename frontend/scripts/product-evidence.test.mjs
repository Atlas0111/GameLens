import test from 'node:test';
import assert from 'node:assert/strict';
import {product} from '../src/preview/product-evidence.mjs';
const fixture=()=>({"mature_population":4,"outcomes":{"ordered_complete":2,"skip_observed":1,"incomplete_by_d1":1},"difficulty":[{"level":"L1","version":"v1","starts":5,"terminal":4,"wins":2,"fails":1,"abandons":1,"win_rate":0.5},{"level":"L2","version":"v1","starts":1,"terminal":0,"wins":0,"fails":0,"abandons":0,"win_rate":null}],"metrics":{"time_to_value_24h":0.5,"d7_retention":null,"progression_milestone_d14":0}});
const funnel=[{prior:4,completed:2}];
test('reconciles mature outcomes and terminal attempt counts, preserves null and zero',()=>{
 const p=product(fixture(),funnel);
 assert.equal(p.outcomes.find(r=>r.label==='no_step_started').count,0);
 assert.equal(p.difficulty[0].fail_rate,.25);
 assert.equal(p.difficulty[1].win_rate,null);
 assert.equal(p.metrics.d7_retention,null);
 assert.equal(p.metrics.progression_milestone_d14,0);
});
test('rejects outcome, duplicate grain and invalid terminal counts',()=>{
 const a=fixture();a.outcomes.ordered_complete=3;assert.throws(()=>product(a,funnel),/outcomes mismatch/);
 const b=fixture();b.difficulty.push(b.difficulty[0]);assert.throws(()=>product(b,funnel),/Duplicate/);
 const c=fixture();c.difficulty[0].wins=5;assert.throws(()=>product(c,funnel),/Terminal/);
 const d=fixture();d.difficulty[1].win_rate=0;assert.throws(()=>product(d,funnel),/Terminal/);
});
