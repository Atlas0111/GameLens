import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {formatMetric,filterMetrics} from '../src/preview/metric-presentation.mjs';
const read=n=>JSON.parse(readFileSync(new URL('../../contracts/'+n+'.json',import.meta.url),'utf8'));
test('all registry units explicitly mapped',()=>{
 const ids=read('metrics').map(r=>r.id).sort(),u=read('metric_presentation_units').units;
 assert.deepEqual(Object.keys(u).sort(),ids);assert.equal(ids.length,119);
 for(const unit of Object.values(u))assert.doesNotThrow(()=>formatMetric(0,'observed',unit));
});
test('one conversion only, signed values, no false zero',()=>{
 assert.equal(formatMetric(12345,'observed','USD_minor'),'$123.45');
 assert.equal(formatMetric(-12345,'observed','USD_minor'),'-$123.45');
 assert.equal(formatMetric(.125,'observed','fraction'),'12.5%');
 assert.equal(formatMetric(-.5,'observed','multiple'),'-0.5 ×');
 assert.equal(formatMetric(0,'observed','count'),'0');
 assert.equal(formatMetric(null,'undefined','fraction'),'undefined');
 assert.equal(formatMetric(null,'separate_context','context_specific'),'separate context');
 assert.throws(()=>formatMetric(1,'observed','bogus'),/Unregistered/);
});
test('filter is nonaggregating and searches registry definitions',()=>{
 const rows=[{id:'dau',state:'observed',independent:true},{id:'wau',state:'undefined',independent:false}];
 const meta={dau:{definition:'Daily active users',mart:'daily'},wau:{definition:'Weekly active users',mart:'daily'}};
 assert.deepEqual(filterMetrics(rows,meta,'weekly','all',false),[rows[1]]);
 assert.deepEqual(filterMetrics(rows,meta,'daily','all',true),[rows[0]]);
 assert.deepEqual(filterMetrics(rows,meta,'','undefined',false),[rows[1]]);
});
