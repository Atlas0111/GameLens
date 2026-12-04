import {product} from './product-evidence.mjs';
import {extended} from './extended-case-model.mjs';
function need(ok,msg){if(!ok)throw Error(msg)}
function numeric(n){return typeof n==="number"&&Number.isFinite(n)}
function count(n){return Number.isSafeInteger(n)&&n>=0}
function revenue(r){
  need(count(r.before_minor)&&count(r.after_minor),"Invalid revenue totals");
  const b=r.bridge,change=r.after_minor-r.before_minor;
  need(b.gross_change_minor===change&&Number.isSafeInteger(b.exception_change_minor),"Revenue delta mismatch");
  if(b.status==="undefined_factor_denominator"){
    need(b.drivers===null&&b.residual_minor===null,"Invalid missing factors");
    return {status:b.status,points:[]};
  }
  need(b.status==="candidate_descriptive"&&b.residual_minor===0,"Invalid bridge");
  const order=["activity","conversion","frequency","basket"];
  need(Object.keys(b.drivers).sort().join()===order.slice().sort().join(),"Driver mismatch");
  const parts=order.map(k=>{const v=b.drivers[k];need(numeric(v.minor_units),"Invalid driver");return {label:k,delta:v.minor_units/100}});
  parts.push({label:"exception orders",delta:b.exception_change_minor/100});
  need(Math.abs(parts.reduce((s,x)=>s+x.delta,0)-change/100)<=1e-8*Math.max(1,Math.abs(change/100)),"Nonzero bridge residual");
  let running=r.before_minor/100;
  return {status:b.status,points:[{label:"Before",from:0,to:running,delta:running},...parts.map(p=>{const from=running;running+=p.delta;return {...p,from,to:running}}),{label:"After",from:0,to:r.after_minor/100,delta:r.after_minor/100}]};
}
function survival(s){
  need(count(s.population)&&count(s.events)&&count(s.censored)&&s.events+s.censored===s.population,"Survival population mismatch");
  let risk=s.population,last=-1,prob=1,events=0,censored=0;
  const rows=s.curve.map(r=>{
    need(count(r.day)&&r.day>last&&risk>0&&r.at_risk===risk&&count(r.events)&&count(r.censored)&&r.events+r.censored<=risk,"Invalid risk set");
    prob*=1-r.events/risk;
    need(numeric(r.survival)&&r.survival>=0&&r.survival<=1&&Math.abs(r.survival-prob)<1e-10,"Survival mismatch");
    last=r.day;risk-=r.events+r.censored;events+=r.events;censored+=r.censored;
    return {day:r.day,value:r.survival,atRisk:r.at_risk,events:r.events,censored:r.censored};
  });
  need(risk===0&&events===s.events&&censored===s.censored,"Unreconciled risk population");
  return rows;
}
function funnel(rows){
  need(Array.isArray(rows)&&rows.length>0,"Missing funnel");
  let previous=rows[0].mature_registrations;
  const population=previous,seen=new Set();
  need(count(previous),"Invalid funnel denominator");
  return rows.map(r=>{
    need(typeof r.step==="string"&&r.step&&!seen.has(r.step)&&r.mature_registrations===population&&r.prior_ordered_completed===previous&&count(r.ordered_completed)&&r.ordered_completed<=previous,"Invalid funnel sequence");
    const rate=previous?r.ordered_completed/previous:null;
    need(rate===null?r.ordered_transition_rate===null:numeric(r.ordered_transition_rate)&&Math.abs(rate-r.ordered_transition_rate)<1e-12,"Transition mismatch");
    seen.add(r.step);previous=r.ordered_completed;
    return {step:r.step,completed:r.ordered_completed,prior:r.prior_ordered_completed,rate};
  });
}
function experiments(rows){
  need(Array.isArray(rows)&&rows.length===12&&new Set(rows.map(r=>r.experiment)).size===12,"Experiment registry mismatch");
  return rows.map(r=>{
    need(/^E(0[1-9]|1[0-2])$/.test(r.experiment)&&r.ship_eligible===false&&typeof r.observed_fixture_available==="boolean","Unsafe experiment");
    const observed=["E01","E07"].includes(r.experiment);
    need(r.observed_fixture_available===observed,"Observed experiment scope mismatch");
    const expected=r.experiment==="E01"?["d7_retention","player"]:r.experiment==="E07"?["experiment_net_receipts_per_eligible","server"]:null;
    if(expected)need(r.primary_metric===expected[0]&&r.randomized_unit===expected[1],"Estimand mismatch");
    if(!observed)need(r.effect===null&&r.ci===null,"Unobserved result must be null");
    const scale=r.experiment==="E01"?100:1;
    need(r.effect===null||numeric(r.effect),"Invalid estimate type");
    const effect=r.effect===null?null:r.effect*scale;
    need(effect===null||numeric(effect),"Invalid estimate");
    let interval=null;
    if(r.ci!==null){
      need(Array.isArray(r.ci)&&r.ci.length===2,"Invalid interval");
      const [lo,hi]=r.ci;
      if(lo!==null||hi!==null){need(numeric(lo)&&numeric(hi)&&lo<=hi&&effect!==null,"Invalid confidence interval");interval=[lo*scale,hi*scale]}
    }
    return {id:r.experiment,metric:r.primary_metric,unit:r.randomized_unit,displayUnit:observed?(r.experiment==="E01"?"percentage points":"USD per eligible player"):null,effect,interval,status:!observed?"no_observed_inference":effect===null?"undefined_effect":interval===null?"interval_unavailable":"candidate_interval"};
  });
}
export function parseCaseCharts(raw){
  need(raw&&["private_case_charts_v1","private_case_charts_v2","private_case_charts_v3"].includes(raw.schema)&&raw.publication==="private_only"&&raw.synthetic===true&&/^[a-f0-9]{64}$/.test(raw.manifest_sha256),"Invalid private chart envelope");
  const f=funnel(raw.funnel);
  return {revenue:revenue(raw.revenue),survival:survival(raw.survival),funnel:f,experiments:experiments(raw.experiments),panels:raw.schema==="private_case_charts_v1"?[]:extended(raw.extended),product:raw.schema==="private_case_charts_v3"?product(raw.product,f):null};
}
