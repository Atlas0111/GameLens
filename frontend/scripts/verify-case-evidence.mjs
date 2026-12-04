import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {parseCaseCharts} from '../src/preview/case-model.mjs';
// Actual validated private evidence piped from Python, never written to dist or artifacts.
const raw=JSON.parse(readFileSync(0,'utf8'));
assert.equal(raw.schema,'private_case_charts_v3');
const charts=parseCaseCharts(raw);
assert.equal(charts.experiments.length,12);
assert.equal(charts.funnel.length,raw.funnel.length);
assert.equal(charts.product.population,raw.product.mature_population);
assert.equal(charts.product.difficulty.length,raw.product.difficulty.length);
assert.equal(charts.product.outcomes.reduce((s,r)=>s+r.count,0),raw.product.mature_population);
assert.equal(charts.survival.length,raw.survival.curve.length);
assert.equal(charts.panels.filter(p=>p.id==='C08').length,4);
assert.equal(charts.panels.filter(p=>p.id==='C04').length,raw.extended.liveops.length);
assert.equal(charts.panels.filter(p=>p.id==='C05').length,2*new Set(raw.extended.economy.map(r=>JSON.stringify([r.universe,r.currency]))).size);
assert.equal(charts.panels.filter(p=>p.id==='C07').length,new Set(raw.extended.reliability.map(r=>r.universe)).size);
assert.equal(charts.panels.filter(p=>p.id==='C06').length,new Set(raw.extended.acquisition.filter(r=>r.age_day===90).map(r=>r.universe)).size+raw.extended.budget.length);
for(const p of charts.panels)for(const row of p.rows){
  assert.equal(row.values.length,p.series.length);
  assert(row.values.every(v=>v===null||Number.isFinite(v)));
}
console.log(JSON.stringify({status:'PASS',candidate_case_chart_models:8,extended_panels:charts.panels.length,experiment_registry:charts.experiments.length,public_release_eligible:false}));
