function require(ok,msg){if(!ok)throw new Error(msg)}
function keys(obj,expected){return obj!==null&&typeof obj==="object"&&!Array.isArray(obj)&&JSON.stringify(Object.keys(obj).sort())===JSON.stringify([...expected].sort())}
export function parseBundle(raw,contract){
  require(keys(raw,["schema","publication","synthetic","presentation_sha256","queries"]),"Invalid preview envelope");
  require(raw.schema==="private_pilot_preview_v1"&&raw.publication==="private_only"&&raw.synthetic===true&&typeof raw.presentation_sha256==="string"&&/^[a-f0-9]{64}$/.test(raw.presentation_sha256),"Not a private synthetic preview");
  require(keys(raw.queries,contract.queries.map(q=>q.id)),"Unexpected query set");
  const validDay=x=>typeof x==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(x)&&x>=contract.start&&x<=contract.as_of&&Number.isFinite(Date.parse(x))&&new Date(x).toISOString().slice(0,10)===x;
  for(const q of contract.queries){
    const p=raw.queries[q.id];
    require(keys(p,["query_id","grain","as_of","timezone","synthetic","publication","rows"])&&p.query_id===q.id&&JSON.stringify(p.grain)===JSON.stringify(q.grain)&&p.as_of===contract.as_of&&p.timezone===contract.timezone&&p.synthetic===true&&p.publication==="private_only"&&Array.isArray(p.rows)&&p.rows.length>0&&p.rows.length<=10000,"Invalid query metadata");
    const seen=new Set();
    for(const r of p.rows){
      require(keys(r,["slice","metrics"])&&keys(r.slice,q.grain),"Invalid slice shape");
      for(const k of q.grain){
        if(["date","registration_date","start","end"].includes(k))require(validDay(r.slice[k]),"Invalid observation date");
        else require(Array.isArray(q.filters[k])&&q.filters[k].includes(r.slice[k]),"Unsupported filter");
      }
      if(q.filters.period)require(q.filters.period.includes(r.slice.start+"/"+r.slice.end),"Unsupported period");
      const key=JSON.stringify(q.grain.map(k=>r.slice[k]));require(!seen.has(key),"Duplicate exact slice");seen.add(key);
      const expected=q.id==="retention_cohort"?["d"+r.slice.age_day+"_retention"]:q.metrics;
      require(keys(r.metrics,expected),"Unexpected metric set");
      for(const [metric,v] of Object.entries(r.metrics)){
        const unit=contract.metric_units[metric]==="USD_minor"?"USD":contract.metric_units[metric];
        require(keys(v,["value","unit","state"])&&v.unit===unit&&["observed","undefined","immature"].includes(v.state),"Invalid metric metadata");
        require(v.state==="observed"?typeof v.value==="number"&&Number.isFinite(v.value):v.value===null,"Invalid value or null state");
        require(v.state!=="immature"||q.id==="retention_cohort","Invalid maturity state");
        if(v.value!==null&&unit==="ratio")require(v.value>=0&&v.value<=1,"Invalid retention ratio");
        if(v.value!==null&&unit==="count")require(Number.isInteger(v.value)&&v.value>=0,"Invalid count");
      }
    }
  }
  return raw;
}
export function matchingRows(payload,filters,axes){
  require(Array.isArray(axes)&&new Set(axes).size===axes.length&&axes.every(k=>payload.grain.includes(k)),"Invalid chart axes");
  require(keys(filters,payload.grain.filter(k=>!axes.includes(k))),"Incomplete or unsupported filter");
  const found=payload.rows.filter(r=>Object.entries(filters).every(([k,v])=>r.slice[k]===v));
  require(found.length>0,"Unsupported slice");
  return found.slice().sort((a,b)=>{for(const k of axes){if(a.slice[k]!==b.slice[k])return a.slice[k]<b.slice[k]?-1:1}return 0});
}
export function series(payload,filters,axis,metric){
  return matchingRows(payload,filters,[axis]).map(r=>{
    require(Object.hasOwn(r.metrics,metric),"Metric unavailable");
    return {label:String(r.slice[axis]),...r.metrics[metric]};
  });
}
export function retention(payload,region){
  return matchingRows(payload,{registration_region:region},["registration_date","age_day"]).map(r=>{
    const v=r.metrics["d"+r.slice.age_day+"_retention"];
    require(v!==undefined,"Missing retention metric");
    return {date:r.slice.registration_date,age:r.slice.age_day,...v};
  });
}
