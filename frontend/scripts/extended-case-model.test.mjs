import test from 'node:test';
import assert from 'node:assert/strict';
import {extended} from '../src/preview/extended-case-model.mjs';
const fixture=()=>({"liveops":[{"universe":"u","event":"e","windows":{"pre":{"days":7,"players":10,"net_receipts_minor":-1,"pass_net_minor":0,"other_sku_net_minor":-1,"active_days":4},"event":{"days":7,"players":10,"net_receipts_minor":0,"pass_net_minor":0,"other_sku_net_minor":0,"active_days":4},"post":{"days":7,"players":10,"net_receipts_minor":1,"pass_net_minor":0,"other_sku_net_minor":1,"active_days":4}}}],"economy":[{"universe":"u","currency":"gold","credit_pct":90,"debit_pct":100,"players":10,"players_with_negative_daily_path":2,"closing_balance_hundredths":100,"closing_p90_hundredths":50},{"universe":"u","currency":"gold","credit_pct":100,"debit_pct":100,"players":10,"players_with_negative_daily_path":0,"closing_balance_hundredths":100,"closing_p90_hundredths":50},{"universe":"u","currency":"gold","credit_pct":110,"debit_pct":100,"players":10,"players_with_negative_daily_path":0,"closing_balance_hundredths":100,"closing_p90_hundredths":50},{"universe":"u","currency":"gold","credit_pct":100,"debit_pct":90,"players":10,"players_with_negative_daily_path":0,"closing_balance_hundredths":100,"closing_p90_hundredths":50},{"universe":"u","currency":"gold","credit_pct":100,"debit_pct":110,"players":10,"players_with_negative_daily_path":0,"closing_balance_hundredths":100,"closing_p90_hundredths":50}],"acquisition":[{"universe":"u","channel":"organic","age_day":90,"paid":false,"spend_minor":0,"paid_install_net_minor":null,"roas":null},{"universe":"u","channel":"paid","age_day":90,"paid":true,"spend_minor":100,"paid_install_net_minor":-50,"roas":-0.5}],"budget":[],"reliability":[{"universe":"u","platform":"PC","version":"v1","device_tier":"low","sessions":4,"recorded_crashes":1,"sampled_sessions":2,"recorded_crash_free_rate":0.75,"latency_session_coverage":0.5}],"forecast":{"dau_7d":{"candidate":{"observations":168,"forecast_mae":50},"baseline_mae":100,"mae_delta_candidate_minus_baseline":-50,"holdout_start":"2025-01-01","holdout_end":"2025-06-17"},"dau_28d":{"candidate":{"observations":168,"forecast_mae":50},"baseline_mae":100,"mae_delta_candidate_minus_baseline":-50,"holdout_start":"2025-01-01","holdout_end":"2025-06-17"},"net_receipts_minor_7d":{"candidate":{"observations":168,"forecast_mae":50},"baseline_mae":100,"mae_delta_candidate_minus_baseline":-50,"holdout_start":"2025-01-01","holdout_end":"2025-06-17"},"net_receipts_minor_28d":{"candidate":{"observations":168,"forecast_mae":50},"baseline_mae":100,"mae_delta_candidate_minus_baseline":-50,"holdout_start":"2025-01-01","holdout_end":"2025-06-17"}}});
test('all five remaining cases preserve signed values and undefined ratios',()=>{
 const p=extended(fixture());assert.deepEqual([...new Set(p.map(x=>x.id))],['C04','C05','C06','C07','C08']);
 assert.equal(p.find(x=>x.id==='C04').rows[0].values[0],-.01);
 assert.equal(p.find(x=>x.id==='C06').rows[0].values[0],null);
 assert.equal(p.find(x=>x.id==='C06').rows[1].values[0],-.5);
 assert.equal(p.find(x=>x.id==='C08'&&x.unit==='USD').rows[0].values[0],1);
});
test('reject inconsistent exposure, currency scenarios, ratio and forecast error',()=>{
 const a=fixture();a.liveops[0].windows.post.days=8;assert.throws(()=>extended(a),/exposure/);
 const b=fixture();b.economy.pop();assert.throws(()=>extended(b),/Incomplete currency/);
 const c=fixture();c.acquisition[1].roas=0;assert.throws(()=>extended(c),/Ratio mismatch/);
 const d=fixture();d.reliability[0].sampled_sessions=5;assert.throws(()=>extended(d),/reliability/);
 const e=fixture();e.forecast.dau_7d.candidate.observations=10;assert.throws(()=>extended(e),/Forecast/);
});
test('budget conserves signed receipts and refuses false allocations',()=>{
 const a=fixture();a.budget=[{universe:'u',historical_mature_paid_cost_minor:100,scenarios:[['observed_mix',100],['budget_minus20pct',80],['budget_plus20pct',120]].map(([scenario,budget_minor])=>({scenario,budget_minor,allocation_minor:{a:budget_minor},illustrative_net_receipts_minor:-budget_minor,receipt_stress_low_minor:-budget_minor*1.2,receipt_stress_high_minor:-budget_minor*.8,illustrative_net_roas:-1}))}];
 const p=extended(a).find(x=>x.title==='Conditional budget stress');assert.equal(p.rows[0].values[1],-1);
 a.budget[0].scenarios[0].allocation_minor.a=99;assert.throws(()=>extended(a),/conservation/);
});
