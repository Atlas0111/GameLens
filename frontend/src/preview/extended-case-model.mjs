function need(ok,msg){if(!ok)throw Error(msg)}
function finite(n){return typeof n==="number"&&Number.isFinite(n)}
function integer(n){return Number.isSafeInteger(n)}
function count(n){return integer(n)&&n>=0}
function close(a,b){return finite(a)&&finite(b)&&Math.abs(a-b)<=1e-9*Math.max(1,Math.abs(a),Math.abs(b))}
function distinct(rows,fields){need(Array.isArray(rows),"Expected chart rows");const seen=new Set();for(const r of rows){const k=JSON.stringify(fields.map(f=>r[f]));need(!seen.has(k),"Duplicate chart grain");seen.add(k);}}
function label(v){need(typeof v==="string"&&v.length>0,"Invalid label");return v}
function ratio(v,n,d){need(d===0?v===null:close(v,n/d),"Ratio mismatch");return v}
function panel(id,title,scope,unit,series,rows,note){return {id,title,scope,unit,series,rows,note}}
export function extended(raw){
  need(raw&&Object.keys(raw).sort().join(",")==="acquisition,budget,economy,forecast,liveops,reliability","Invalid extended chart groups");
  const out=[];
  distinct(raw.liveops,["universe","event"]);
  for(const r of raw.liveops){
    const keys=["pre","event","post"],w=r.windows;
    need(Object.keys(w).sort().join()==="event,post,pre","Incomplete LiveOps window");
    for(const k of keys){const v=w[k];need(count(v.days)&&v.days>0&&count(v.players)&&v.players>0&&v.days===w.pre.days&&v.players===w.pre.players,"Unmatched exposure");need(integer(v.net_receipts_minor)&&integer(v.pass_net_minor)&&integer(v.other_sku_net_minor)&&v.net_receipts_minor===v.pass_net_minor+v.other_sku_net_minor&&count(v.active_days)&&v.active_days<=v.players*v.days,"Invalid event ledger")}
    out.push(panel("C04","Matched LiveOps net receipts",label(r.universe)+" / "+label(r.event),"USD",["Total net","Pass net","Other SKU net"],keys.map(k=>({label:k,values:[w[k].net_receipts_minor/100,w[k].pass_net_minor/100,w[k].other_sku_net_minor/100]})),"Equal-duration pre/event/post windows. Other SKU does not mean non-event spend. Not causal incrementality."));
  }
  distinct(raw.economy,["universe","currency","credit_pct","debit_pct"]);
  const groups=new Map();
  for(const r of raw.economy){const k=JSON.stringify([label(r.universe),label(r.currency)]);if(!groups.has(k))groups.set(k,[]);groups.get(k).push(r)}
  for(const [key,rs] of groups){
    const expected=["90/100","100/100","110/100","100/90","100/110"],by=new Map(rs.map(r=>[r.credit_pct+"/"+r.debit_pct,r]));
    need(rs.length===5&&expected.every(k=>by.has(k)),"Incomplete currency stress scenarios");
    const base=by.get("100/100");
    for(const r of rs){need(count(r.players)&&r.players>0&&r.players===base.players&&count(r.players_with_negative_daily_path)&&r.players_with_negative_daily_path<=r.players&&finite(r.closing_balance_hundredths)&&finite(r.closing_p90_hundredths),"Invalid currency scenario")}
    need(base.players_with_negative_daily_path===0,"Baseline negative path");
    const scope=JSON.parse(key).join(" / ");
    out.push(panel("C05","Negative daily path exposure",scope,"%",["Players with negative path"],expected.map(k=>({label:k,values:[100*by.get(k).players_with_negative_daily_path/base.players]})),"Credit/debit percentages. Static replay, not behavior or feasible intervention."));
    out.push(panel("C05","Closing balance P90",scope,"Currency units",["P90"],expected.map(k=>({label:k,values:[by.get(k).closing_p90_hundredths/100]})),"Separate currency units; negative values indicate accounting stress."));
  }
  distinct(raw.acquisition,["universe","channel","age_day"]);
  const channels=new Map();
  for(const r of raw.acquisition){
    need([0,30,90].includes(r.age_day)&&typeof r.paid==="boolean"&&count(r.spend_minor),"Invalid acquisition grain");
    need(r.paid?integer(r.paid_install_net_minor):r.paid_install_net_minor===null,"Invalid paid receipts");
    ratio(r.roas,r.paid_install_net_minor,r.paid?r.spend_minor:0);
    if(r.age_day===90){const k=label(r.universe);if(!channels.has(k))channels.set(k,[]);channels.get(k).push({label:label(r.channel),values:[r.roas]})}
  }
  for(const [scope,rows] of channels)out.push(panel("C06","D90 paid-channel net ROAS",scope,"×",["Net ROAS"],rows,"Mature install cohorts. Organic and zero-cost ratios undefined; not causal marginal ROI."));
  distinct(raw.budget,["universe"]);
  for(const g of raw.budget){
    const rs=g.scenarios;
    distinct(rs,["scenario"]);need(count(g.historical_mature_paid_cost_minor)&&g.historical_mature_paid_cost_minor>0,"Invalid historical budget");
    const keys=new Set(rs.map(r=>r.scenario));
    need(["observed_mix","budget_minus20pct","budget_plus20pct"].every(k=>keys.has(k))&&[...keys].every(k=>["observed_mix","budget_minus20pct","budget_plus20pct","illustrative_10pct_channel_tilt"].includes(k)),"Invalid budget scenarios");
    for(const r of rs){
      need(count(r.budget_minor)&&Object.values(r.allocation_minor).every(count)&&Object.values(r.allocation_minor).reduce((a,b)=>a+b,0)===r.budget_minor,"Budget conservation failure");
      const total=g.historical_mature_paid_cost_minor;
      need(r.budget_minor===(r.scenario==="budget_minus20pct"?Math.floor(total*0.8):r.scenario==="budget_plus20pct"?Math.floor(total*1.2):total),"Budget scenario drift");
      need(finite(r.illustrative_net_receipts_minor)&&finite(r.receipt_stress_low_minor)&&finite(r.receipt_stress_high_minor)&&r.receipt_stress_low_minor<=r.illustrative_net_receipts_minor&&r.illustrative_net_receipts_minor<=r.receipt_stress_high_minor,"Invalid receipt stress");
      ratio(r.illustrative_net_roas,r.illustrative_net_receipts_minor,r.budget_minor);
    }
    out.push(panel("C06","Conditional budget stress",label(g.universe),"USD",["Budget","Net receipts","Stress low","Stress high"],rs.map(r=>({label:r.scenario,values:[r.budget_minor,r.illustrative_net_receipts_minor,r.receipt_stress_low_minor,r.receipt_stress_high_minor].map(x=>x/100)})),"Static signed receipt stress; not a confidence interval or spend recommendation."));
  }
  distinct(raw.reliability,["universe","platform","version","device_tier"]);
  const rel=new Map();
  for(const r of raw.reliability){
    need(count(r.sessions)&&count(r.recorded_crashes)&&count(r.sampled_sessions)&&r.recorded_crashes<=r.sessions&&r.sampled_sessions<=r.sessions,"Invalid reliability counts");
    ratio(r.recorded_crash_free_rate,r.sessions-r.recorded_crashes,r.sessions);ratio(r.latency_session_coverage,r.sampled_sessions,r.sessions);
    const k=label(r.universe);if(!rel.has(k))rel.set(k,[]);
    rel.get(k).push({label:[r.platform,r.version,r.device_tier].map(label).join(" / "),values:[r.recorded_crash_free_rate,r.latency_session_coverage].map(v=>v===null?null:v*100)});
  }
  for(const [scope,rows] of rel)out.push(panel("C07","Reliability and telemetry coverage",scope,"%",["Recorded crash-free","Latency session coverage"],rows,"Latency coverage is not crash-detection coverage. No causal experience inference."));
  const expected=["dau_7d","dau_28d","net_receipts_minor_7d","net_receipts_minor_28d"];
  need(Object.keys(raw.forecast).sort().join()===expected.slice().sort().join(),"Forecast comparison groups drift");
  for(const k of expected){
    const r=raw.forecast[k],c=r.candidate;
    need(c.observations===168&&typeof r.holdout_start==="string"&&typeof r.holdout_end==="string"&&r.holdout_start<=r.holdout_end&&finite(r.baseline_mae)&&r.baseline_mae>=0&&finite(c.forecast_mae)&&c.forecast_mae>=0&&close(r.mae_delta_candidate_minus_baseline,c.forecast_mae-r.baseline_mae),"Forecast comparison mismatch");
    const usd=k.startsWith("net_receipts"),scale=usd?100:1;
    out.push(panel("C08","Matched holdout MAE",k+" · "+r.holdout_start+" to "+r.holdout_end,usd?"USD":"Players",["MAE"],[{label:"Seasonal naive",values:[r.baseline_mae/scale]},{label:"Weekday mean",values:[c.forecast_mae/scale]}],"168 rolling-origin observations. Lower MAE is better; no model promotion."));
  }
  return out;
}
