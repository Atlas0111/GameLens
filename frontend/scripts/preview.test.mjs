import test from 'node:test';
import assert from 'node:assert/strict';
import { parseBundle, matchingRows, series, retention } from '../src/preview/model.mjs';

const cell = (value,unit='count',state=value===null?'undefined':'observed')=>({value,unit,state});
const row=(slice,metrics)=>({slice,metrics});
const contract={start:'2024-02-01',as_of:'2024-02-02',timezone:'UTC',queries:[
  {id:'executive_daily',grain:['date'],filters:{},metrics:['dau']},
  {id:'retention_cohort',grain:['registration_date','registration_region','age_day'],filters:{registration_region:['ALL','NA'],age_day:[1,3]},metrics:['d1_retention','d3_retention']}
],metric_units:{dau:'count',d1_retention:'ratio',d3_retention:'ratio'}};
const payload=(id,grain,rows)=>({query_id:id,grain,as_of:contract.as_of,timezone:'UTC',synthetic:true,publication:'private_only',rows});
const fixture=()=>({schema:'private_pilot_preview_v1',publication:'private_only',synthetic:true,presentation_sha256:'a'.repeat(64),queries:{
  executive_daily:payload('executive_daily',['date'],[row({date:'2024-02-02'},{dau:cell(null)}),row({date:'2024-02-01'},{dau:cell(0)})]),
  retention_cohort:payload('retention_cohort',['registration_date','registration_region','age_day'],[
    row({registration_date:'2024-02-01',registration_region:'ALL',age_day:1},{d1_retention:cell(.5,'ratio')}),
    row({registration_date:'2024-02-01',registration_region:'ALL',age_day:3},{d3_retention:cell(null,'ratio','immature')}),
    row({registration_date:'2024-02-01',registration_region:'NA',age_day:1},{d1_retention:cell(0,'ratio')})])}});
test('exact rows, genuine zero, undefined, immature and disjoint region selections',()=>{
  const b=parseBundle(fixture(),contract);
  assert.deepEqual(series(b.queries.executive_daily,{},'date','dau').map(x=>x.value),[0,null]);
  assert.deepEqual(retention(b.queries.retention_cohort,'ALL').map(x=>x.state),['observed','immature']);
  assert.equal(retention(b.queries.retention_cohort,'NA')[0].value,0);
  assert.throws(()=>matchingRows(b.queries.retention_cohort,{},['registration_date','age_day']),/filter/);
  assert.throws(()=>retention(b.queries.retention_cohort,'EU'),/slice/);
});
test('reject duplicate grain, foreign fields, invalid values and public mode',()=>{
  const a=fixture();a.queries.executive_daily.rows.push(a.queries.executive_daily.rows[0]);assert.throws(()=>parseBundle(a,contract),/Duplicate/);
  const b=fixture();b.queries.executive_daily.rows[0].player_id='private';assert.throws(()=>parseBundle(b,contract),/shape/);
  const c=fixture();c.queries.executive_daily.rows[0].metrics.dau.value=0;assert.throws(()=>parseBundle(c,contract),/null state/);
  const d=fixture();d.publication='public';assert.throws(()=>parseBundle(d,contract),/private/);
  const e=fixture();e.queries.retention_cohort.rows[0].metrics.d1_retention.value=1.1;assert.throws(()=>parseBundle(e,contract),/ratio/);
});
