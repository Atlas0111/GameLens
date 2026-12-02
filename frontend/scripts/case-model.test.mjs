import test from 'node:test';
import assert from 'node:assert/strict';
import {parseCaseCharts} from '../src/preview/case-model.mjs';
const fixture=()=>({"schema":"private_case_charts_v1","publication":"private_only","synthetic":true,"manifest_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","revenue":{"before_minor":1000,"after_minor":1200,"bridge":{"status":"candidate_descriptive","gross_change_minor":200,"exception_change_minor":0,"residual_minor":0,"drivers":{"activity":{"minor_units":300},"conversion":{"minor_units":-100},"frequency":{"minor_units":0},"basket":{"minor_units":0}}}},"survival":{"population":2,"events":1,"censored":1,"curve":[{"day":0,"at_risk":2,"events":0,"censored":1,"survival":1},{"day":30,"at_risk":1,"events":1,"censored":0,"survival":0}]},"funnel":[{"step":"a","mature_registrations":2,"prior_ordered_completed":2,"ordered_completed":1,"ordered_transition_rate":0.5},{"step":"b","mature_registrations":2,"prior_ordered_completed":1,"ordered_completed":0,"ordered_transition_rate":0}],"experiments":[{"experiment":"E01","primary_metric":"d7_retention","randomized_unit":"player","observed_fixture_available":true,"effect":0.05,"ci":[-0.01,0.1],"ship_eligible":false},{"experiment":"E02","primary_metric":"other","randomized_unit":"player","observed_fixture_available":false,"effect":null,"ci":null,"ship_eligible":false},{"experiment":"E03","primary_metric":"other","randomized_unit":"player","observed_fixture_available":false,"effect":null,"ci":null,"ship_eligible":false},{"experiment":"E04","primary_metric":"other","randomized_unit":"player","observed_fixture_available":false,"effect":null,"ci":null,"ship_eligible":false},{"experiment":"E05","primary_metric":"other","randomized_unit":"player","observed_fixture_available":false,"effect":null,"ci":null,"ship_eligible":false},{"experiment":"E06","primary_metric":"other","randomized_unit":"player","observed_fixture_available":false,"effect":null,"ci":null,"ship_eligible":false},{"experiment":"E07","primary_metric":"experiment_net_receipts_per_eligible","randomized_unit":"server","observed_fixture_available":true,"effect":0,"ci":[null,null],"ship_eligible":false},{"experiment":"E08","primary_metric":"other","randomized_unit":"player","observed_fixture_available":false,"effect":null,"ci":null,"ship_eligible":false},{"experiment":"E09","primary_metric":"other","randomized_unit":"player","observed_fixture_available":false,"effect":null,"ci":null,"ship_eligible":false},{"experiment":"E10","primary_metric":"other","randomized_unit":"player","observed_fixture_available":false,"effect":null,"ci":null,"ship_eligible":false},{"experiment":"E11","primary_metric":"other","randomized_unit":"player","observed_fixture_available":false,"effect":null,"ci":null,"ship_eligible":false},{"experiment":"E12","primary_metric":"other","randomized_unit":"player","observed_fixture_available":false,"effect":null,"ci":null,"ship_eligible":false}]});
test('bridge, tied risk sets, funnel and independent experiment units',()=>{
 const m=parseCaseCharts(fixture());
 assert.equal(m.revenue.points[2].delta,-1);
 assert.equal(m.revenue.points.at(-1).to,12);
 assert.equal(m.survival.at(-1).value,0);
 assert.equal(m.funnel.at(-1).rate,0);
 assert.equal(m.experiments[0].effect,5);
 assert.equal(m.experiments[6].effect,0);
 assert.equal(m.experiments[6].status,'interval_unavailable');
 assert.equal(m.experiments[1].status,'no_observed_inference');
});
test('reject contradictory evidence and preserve missing bridge',()=>{
 const a=fixture();a.revenue.bridge.drivers.activity.minor_units=301;assert.throws(()=>parseCaseCharts(a),/residual/);
 const b=fixture();b.survival.curve[1].at_risk=2;assert.throws(()=>parseCaseCharts(b),/risk/);
 const c=fixture();c.funnel[1].ordered_completed=2;assert.throws(()=>parseCaseCharts(c),/funnel/);
 const d=fixture();d.experiments[1].effect=0;assert.throws(()=>parseCaseCharts(d),/Unobserved/);
 const e=fixture();e.revenue.bridge={status:'undefined_factor_denominator',gross_change_minor:200,exception_change_minor:0,drivers:null,residual_minor:null};assert.deepEqual(parseCaseCharts(e).revenue.points,[]);
});
