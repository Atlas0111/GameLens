function need(ok,msg){if(!ok)throw Error(msg)}
export function parseSnapshot(raw,domains){
 need(raw&&raw.schema==="private_domain_snapshot_v1"&&raw.publication==="private_only"&&raw.synthetic===true&&/^[a-f0-9]{64}$/.test(raw.registry_sha256),"Invalid private snapshot");
 const expected=new Map();for(const d of domains)for(const id of d.metrics){need(!expected.has(id),"Duplicate registry metric");expected.set(id,d.id)}
 need(expected.size===119&&Array.isArray(raw.rows)&&raw.rows.length===expected.size,"Metric scope mismatch");
 const w=raw.window,fields=["start","end_inclusive","as_of_exclusive","sku_id","currency_id","item_id","step_id","feature_id"];
 need(w&&Object.keys(w).sort().join()===fields.slice().sort().join()&&fields.every(k=>typeof w[k]==="string"&&w[k].length>0),"Invalid observation window");
 const date=x=>/^\d{4}-\d{2}-\d{2}$/.test(x)&&Number.isFinite(Date.parse(x))&&new Date(x).toISOString().slice(0,10)===x;
 need([w.start,w.end_inclusive,w.as_of_exclusive].every(date)&&w.start<=w.end_inclusive&&Date.parse(w.as_of_exclusive)-Date.parse(w.end_inclusive)===86400000,"Invalid observation vintage");
 const seen=new Set();
 for(const r of raw.rows){
  need(r&&Object.keys(r).sort().join()==="contexts,domain,id,independent,state,value"&&expected.get(r.id)===r.domain&&!seen.has(r.id)&&typeof r.independent==="boolean","Unexpected metric row");seen.add(r.id);
  need(Array.isArray(r.contexts)&&new Set(r.contexts).size===r.contexts.length&&r.contexts.every(x=>["integrated_private_sql","forecast_holdout_fixture","E01_observed_fixture","E07_observed_fixture","experience_observation_fixture","experiment_planning_assumptions","E09_optout_observation_fixture"].includes(x)),"Invalid execution context");
  if(r.contexts.includes("experience_observation_fixture"))need(r.domain==="M10"&&["network_error_rate","support_ticket_rate","survey_rating_mean","survey_response_rate"].includes(r.id)&&r.contexts.length===1,"Invalid experience context ownership");
  if(r.contexts.includes("experiment_planning_assumptions"))need(r.domain==="M12"&&r.id==="experiment_power"&&r.contexts.length===1,"Invalid planning context ownership");
  if(r.contexts.includes("E09_optout_observation_fixture"))need(r.domain==="M12"&&r.id==="experiment_optout_rate"&&r.contexts.length===1,"Invalid optout context ownership");
  const sql=r.contexts.includes("integrated_private_sql");
  if(sql){need(r.contexts.length===1&&((r.state==="observed"&&typeof r.value==="number"&&Number.isFinite(r.value))||(r.state==="undefined"&&r.value===null)),"Invalid SQL value")}
  else need(r.value===null&&r.state===(r.contexts.length?"separate_context":"not_executed")&&(r.contexts.length>0||r.independent===false),"Invalid absent metric");
 }
 return raw;
}
