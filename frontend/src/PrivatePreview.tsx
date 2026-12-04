import {useEffect,useRef,useState} from 'react';
import * as echarts from 'echarts';
import type {EChartsOption} from 'echarts';
import contract from '../../contracts/static_query_phase0c.json';
import {parseBundle,series,retention,matchingRows} from './preview/model.mjs';
import type {Bundle,Cell} from './preview/model.mjs';

const regions=contract.queries.find(q=>q.id==='activity_daily')!.filters.registration_region!;
const platforms=contract.queries.find(q=>q.id==='revenue_daily')!.filters.platform!;
const periods=contract.queries.find(q=>q.id==='activity_period')!.filters.period!;
const fmt=(c:Cell)=>c.value===null?c.state:c.unit==='USD'?new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(c.value):c.unit==='ratio'?new Intl.NumberFormat('en-US',{style:'percent',maximumFractionDigits:1}).format(c.value):new Intl.NumberFormat('en-US',{maximumFractionDigits:2}).format(c.value);
const axis={axisLabel:{color:'#a7b4c9'},axisLine:{lineStyle:{color:'#52617a'}},splitLine:{lineStyle:{color:'#303c50'}}};
function Chart({option,label}:{option:EChartsOption;label:string}){
  const ref=useRef<HTMLDivElement>(null),instance=useRef<echarts.ECharts|null>(null);
  useEffect(()=>{
    if(!ref.current)return;
    const chart=echarts.init(ref.current,undefined,{renderer:'canvas'});instance.current=chart;
    const observer=new ResizeObserver(()=>chart.resize());observer.observe(ref.current);
    return()=>{observer.disconnect();instance.current=null;chart.dispose()};
  },[]);
  useEffect(()=>{instance.current?.setOption(option,{notMerge:true})},[option]);
  return <div ref={ref} className="preview-chart" role="img" aria-label={label}/>;
}
function Trend({title,points}:{title:string;points:(Cell&{label:string})[]}){
  const option:EChartsOption={animation:false,aria:{enabled:true},color:['#75dac7'],grid:{left:65,right:18,top:16,bottom:48,containLabel:true},tooltip:{trigger:'axis',renderMode:'richText'},xAxis:{type:'category',data:points.map(p=>p.label),...axis,axisLabel:{...axis.axisLabel,hideOverlap:true}},yAxis:{type:'value',...axis},series:[{type:'line',connectNulls:false,data:points.map(p=>p.value),showSymbol:false}]};
  return <section className="link-card"><h2>{title}</h2><Chart option={option} label={title+'; exact daily slices, missing values are gaps'}/><details><summary>Data table</summary><table><thead><tr><th>Date</th><th>Value</th></tr></thead><tbody>{points.map(p=><tr key={p.label}><td>{p.label}</td><td>{fmt(p)}</td></tr>)}</tbody></table></details></section>;
}
function Heatmap({cells}:{cells:ReturnType<typeof retention>}){
  const dates=[...new Set(cells.map(x=>x.date))].sort(),ages=[...new Set(cells.map(x=>x.age))].sort((a,b)=>a-b);
  const option:EChartsOption={animation:false,aria:{enabled:true},grid:{left:100,right:25,top:10,bottom:80},tooltip:{renderMode:'richText',formatter:params=>{const p=Array.isArray(params)?params[0]:params;const v=p.value as number[];return dates[v[1]]+' · D'+ages[v[0]]+' · '+(v[2]*100).toFixed(1)+'%'}},xAxis:{type:'category',data:ages.map(a=>'D'+a),...axis},yAxis:{type:'category',data:dates,...axis},visualMap:{min:0,max:1,orient:'horizontal',left:'center',bottom:10,textStyle:{color:'#a7b4c9'},inRange:{color:['#243449','#75dac7']}},series:[{type:'heatmap',data:cells.filter(c=>c.value!==null).map(c=>[ages.indexOf(c.age),dates.indexOf(c.date),c.value])}]};
  return <section className="link-card"><h2>Registration cohort retention</h2><p>Blank cells have no observed ratio. See maturity states in the table.</p><Chart option={option} label="Retention heatmap; observed cohort and age ratios only"/><details><summary>Data table and maturity</summary><table><thead><tr><th>Cohort</th><th>Age</th><th>Retention</th></tr></thead><tbody>{cells.map(c=><tr key={c.date+'/'+c.age}><td>{c.date}</td><td>D{c.age}</td><td>{fmt(c)}</td></tr>)}</tbody></table></details></section>;
}
function Select({label,value,options,onChange}:{label:string;value:string;options:string[];onChange:(v:string)=>void}){
  return <label className="preview-filter">{label}<select value={value} onChange={e=>onChange(e.target.value)}>{options.map(o=><option key={o}>{o}</option>)}</select></label>;
}
function Dashboard({bundle,scope}:{bundle:Bundle;scope:string}){
  const [region,setRegion]=useState('ALL'),[market,setMarket]=useState('ALL'),[platform,setPlatform]=useState('ALL'),[period,setPeriod]=useState(periods[periods.length-1]);
  const [day,setDay]=useState(contract.as_of);
  const q=bundle.queries;
  // Select only exported grains; no summation across overlapping ALL/detail rows.
  const daily=matchingRows(q.executive_daily,{date:day},[])[0];
  const [start,end]=period.split('/');
  const activity=matchingRows(q.activity_period,{start,end,registration_region:region},[])[0];
  return <><p className="lede">Private isolated pilot · {contract.start} through {contract.as_of} UTC · not approved for publication.</p>{(scope==='ALL'||scope==='M01')&&<><div className="preview-controls"><Select label="Executive date" value={day} options={q.executive_daily.rows.map(r=>String(r.slice.date)).sort()} onChange={setDay}/></div><div className="scope-grid">{Object.entries(daily.metrics).map(([id,v])=><div className="scope" key={id}><b>{fmt(v)}</b><span>{id} · {day}</span></div>)}</div><div className="preview-grid"><Trend title="Daily active players" points={series(q.executive_daily,{},'date','dau')}/><Trend title="Net receipts (USD)" points={series(q.executive_daily,{},'date','net_receipts')}/></div></>}{(scope==='ALL'||scope==='M05')&&<><h2>Monetization</h2><div className="preview-controls"><Select label="Market" value={market} options={marketOptions()} onChange={setMarket}/><Select label="Platform" value={platform} options={platforms} onChange={setPlatform}/></div><Trend title="Net receipts by selected market/platform (USD)" points={series(q.revenue_daily,{market,platform},'date','net_receipts')}/></>}{(scope==='ALL'||scope==='M02')&&<><h2>Lifecycle & product</h2><div className="preview-controls"><Select label="Registration region" value={region} options={regions} onChange={setRegion}/><Select label="Exact activity period" value={period} options={periods} onChange={setPeriod}/></div><div className="scope-grid">{Object.entries(activity.metrics).map(([id,v])=><div className="scope" key={id}><b>{fmt(v)}</b><span>{id} · {v.unit}</span></div>)}</div><div className="preview-grid"><Trend title="Sessions by registration region" points={series(q.activity_daily,{registration_region:region},'date','sessions')}/><Heatmap cells={retention(q.retention_cohort,region)}/></div></>}</>;
}
function marketOptions(){return contract.queries.find(q=>q.id==='revenue_daily')!.filters.market!}
export default function PrivatePreview({scope='ALL'}:{scope?:string}){
  const [bundle,setBundle]=useState<Bundle|null>(null),[error,setError]=useState('');const request=useRef(0);
  return <><h1>Local dashboard preview</h1><p className="lede">Development-only. Load the generated private presentation JSON. The browser checks schema, not source authenticity. No upload, network request or persistence is performed by this component.</p><section className="pending"><label>Private preview JSON <input type="file" accept=".json,application/json" onChange={async e=>{const token=++request.current;setBundle(null);setError('');const file=e.target.files?.[0];if(!file)return;try{if(file.size>2_000_000)throw new Error('Preview exceeds 2 MB');const parsed=parseBundle(JSON.parse(await file.text()),contract);
    // Require the exact pilot series and fixed filter coverage needed by this screen.
    for(const q of contract.queries){const rows=parsed.queries[q.id].rows;const expected=q.id==='executive_daily'?21:q.id==='activity_daily'?105:q.id==='activity_period'?20:q.id==='revenue_daily'?420:175;if(rows.length!==expected)throw new Error('Incomplete pilot query: '+q.id)}
    // Retention export is sparse by registered date, so verify each region is selectable.
    for(const r of regions){retention(parsed.queries.retention_cohort,r);for(const p of periods){const [start,end]=p.split('/');matchingRows(parsed.queries.activity_period,{start,end,registration_region:r},[])}if(series(parsed.queries.activity_daily,{registration_region:r},'date','sessions').length!==21)throw new Error('Incomplete activity series')}
    for(const market of marketOptions())for(const platform of platforms)if(series(parsed.queries.revenue_daily,{market,platform},'date','net_receipts').length!==21)throw new Error('Incomplete revenue series');
    if(token===request.current)setBundle(parsed)}catch(err){if(token===request.current)setError(err instanceof Error?err.message:'Invalid preview')}}}/></label>{error&&<p role="alert">{error}</p>}</section>{bundle&&<Dashboard bundle={bundle} scope={scope}/>}</>;
}
