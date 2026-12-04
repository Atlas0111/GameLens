export function product(raw,funnel){
 const need=(ok,msg)=>{if(!ok)throw Error(msg)};
 const count=n=>Number.isSafeInteger(n)&&n>=0;
 const rate=(n,d)=>d?n/d:null;
 const eq=(a,b)=>a===null?b===null:typeof b==="number"&&Number.isFinite(b)&&Math.abs(a-b)<1e-12;
 need(raw&&count(raw.mature_population)&&funnel.length>0&&raw.mature_population===funnel[0].prior,"Product population mismatch");
 const categories=["ordered_complete","skip_observed","no_step_started","incomplete_by_d1"];
 need(raw.outcomes&&Object.keys(raw.outcomes).every(k=>categories.includes(k)),"Unknown D1 outcome");
 const outcomes=categories.map(label=>({label,count:raw.outcomes[label]??0}));
 need(outcomes.every(r=>count(r.count))&&outcomes.reduce((a,b)=>a+b.count,0)===raw.mature_population&&outcomes[0].count===funnel.at(-1).completed,"D1 outcomes mismatch");
 need(Array.isArray(raw.difficulty),"Missing difficulty rows");
 const seen=new Set();
 const difficulty=raw.difficulty.map(r=>{
  need(typeof r.level==="string"&&r.level&&typeof r.version==="string"&&r.version,"Invalid level/version");
  const k=JSON.stringify([r.level,r.version]);need(!seen.has(k),"Duplicate level/version");seen.add(k);
  need([r.starts,r.terminal,r.wins,r.fails,r.abandons].every(count)&&r.wins+r.fails+r.abandons===r.terminal&&r.terminal<=r.starts&&eq(rate(r.wins,r.terminal),r.win_rate),"Terminal outcome mismatch");
  return {...r,fail_rate:rate(r.fails,r.terminal),abandon_rate:rate(r.abandons,r.terminal)};
 });
 const names=["time_to_value_24h","d7_retention","progression_milestone_d14"];
 need(raw.metrics&&Object.keys(raw.metrics).sort().join()===names.slice().sort().join()&&names.every(k=>raw.metrics[k]===null||typeof raw.metrics[k]==="number"&&Number.isFinite(raw.metrics[k])&&raw.metrics[k]>=0&&raw.metrics[k]<=1),"Invalid product KPI");
 return {population:raw.mature_population,outcomes,difficulty,metrics:raw.metrics};
}
