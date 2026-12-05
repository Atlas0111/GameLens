import test from 'node:test';
import assert from 'node:assert/strict';
import {fromContracts} from './generate-catalog.mjs';
import {parseSnapshot} from '../src/preview/domain-snapshot.mjs';
const domains=fromContracts().domains;
const fixture=()=>({schema:'private_domain_snapshot_v1',synthetic:true,publication:'private_only',registry_sha256:'a'.repeat(64),window:{start:'2024-02-01',end_inclusive:'2024-02-21',as_of_exclusive:'2024-02-22',sku_id:'s',currency_id:'gold',item_id:'i',step_id:'step',feature_id:'feature'},rows:domains.flatMap(d=>d.metrics.map(id=>({id,domain:d.id,value:null,state:'not_executed',contexts:[],independent:false})))});
test('all 119 registered metrics with distinct observed, undefined and separate states',()=>{
 const f=fixture();Object.assign(f.rows[0],{value:0,state:'observed',contexts:['integrated_private_sql']});Object.assign(f.rows[1],{state:'undefined',contexts:['integrated_private_sql']});Object.assign(f.rows[2],{state:'separate_context',contexts:['forecast_holdout_fixture']});
 assert.equal(parseSnapshot(f,domains).rows[0].value,0);assert.equal(f.rows[1].value,null);
 f.rows[2].value=0;assert.throws(()=>parseSnapshot(f,domains),/absent metric/);
});
test('reject duplicated or wrongly owned metrics and invalid vintage',()=>{
 const a=fixture();a.rows[1]=a.rows[0];assert.throws(()=>parseSnapshot(a,domains),/metric row/);
 const b=fixture();b.rows[0].domain='M99';assert.throws(()=>parseSnapshot(b,domains),/metric row/);
 const c=fixture();c.window.as_of_exclusive=c.window.end_inclusive;assert.throws(()=>parseSnapshot(c,domains),/vintage/);
});

test('experience scenario never masquerades as integrated SQL',()=>{
 const f=fixture(),r=f.rows.find(r=>r.id==='network_error_rate');Object.assign(r,{state:'separate_context',contexts:['experience_observation_fixture'],independent:true});assert.doesNotThrow(()=>parseSnapshot(f,domains));r.value=.25;assert.throws(()=>parseSnapshot(f,domains),/absent metric/);r.value=null;const wrong=f.rows.find(r=>r.id==='dau');Object.assign(wrong,{state:'separate_context',contexts:['experience_observation_fixture']});assert.throws(()=>parseSnapshot(f,domains),/experience context ownership/);
});

test('registered power assumptions stay outside the observed SQL vintage',()=>{
 const f=fixture(),r=f.rows.find(r=>r.id==='experiment_power');Object.assign(r,{state:'separate_context',contexts:['experiment_planning_assumptions'],independent:true});assert.doesNotThrow(()=>parseSnapshot(f,domains));r.value=.8;assert.throws(()=>parseSnapshot(f,domains),/absent metric/);r.value=null;const wrong=f.rows.find(r=>r.id==='dau');Object.assign(wrong,{state:'separate_context',contexts:['experiment_planning_assumptions']});assert.throws(()=>parseSnapshot(f,domains),/planning context ownership/);
});

test('E09 constructed optout stays separate from canonical outcomes',()=>{
 const f=fixture(),r=f.rows.find(r=>r.id==='experiment_optout_rate');Object.assign(r,{state:'separate_context',contexts:['E09_optout_observation_fixture'],independent:true});assert.doesNotThrow(()=>parseSnapshot(f,domains));r.value=.125;assert.throws(()=>parseSnapshot(f,domains),/absent metric/);r.value=null;const wrong=f.rows.find(r=>r.id==='experiment_power');Object.assign(wrong,{state:'separate_context',contexts:['E09_optout_observation_fixture']});assert.throws(()=>parseSnapshot(f,domains),/optout context ownership/);
});
