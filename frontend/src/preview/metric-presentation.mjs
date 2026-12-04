export function formatMetric(value,state,unit){
 if(value===null)return state.replaceAll("_"," ");
 if(typeof value!=="number"||!Number.isFinite(value))throw Error("Invalid metric value");
 if(unit==="USD_minor")return new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(value/100);
 if(unit==="fraction")return new Intl.NumberFormat("en-US",{style:"percent",maximumFractionDigits:2}).format(value);
 const labels={count:"",minutes:"min",minutes_per_active:"min / active player",days:"days",days_per_player:"days / player",sessions_per_active:"sessions / DAU",orders_per_payer:"orders / payer",attempts:"attempts",seconds:"s",xp_per_active_day:"XP / active day",player_event_days:"player-event-days",currency_units:"currency units",item_units:"item units",multiple:"×",milliseconds:"ms",rating_points:"rating points",context_specific:"source units (context-specific)",probability:""};
 if(!Object.hasOwn(labels,unit))throw Error("Unregistered unit");
 const n=value.toLocaleString("en-US",{maximumFractionDigits:unit==="probability"?8:4});
 return labels[unit]?n+" "+labels[unit]:n;
}
export function filterMetrics(rows,metadata,query,state,independentOnly){
 const term=query.trim().toLowerCase();
 return rows.filter(r=>(state==="all"||r.state===state)&&(!independentOnly||r.independent)&&(!term||[r.id,metadata[r.id]?.definition??"",metadata[r.id]?.mart??""].some(x=>x.toLowerCase().includes(term))));
}
