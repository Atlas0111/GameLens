import {useState} from 'react';
import type {CasePanel} from './preview/extended-case-model.mjs';
const colors=['#75dac7','#9bbcff','#e9be7c','#c0a0e9'];
const fmt=(n:number|null)=>n===null?'Unavailable':n.toLocaleString('en-US',{maximumFractionDigits:3});
function Panel({p}:{p:CasePanel}){
 const vals=p.rows.flatMap(r=>r.values).filter((n):n is number=>n!==null),lo=Math.min(0,...vals),hi=Math.max(0,...vals),span=hi-lo||1;
 const zero=100*(0-lo)/span;
 return <section className="link-card extended-panel"><h2>{p.id} · {p.title}</h2><p>{p.scope} · {p.unit}</p><p>{p.note}</p><div className="chart-legend">{p.series.map((s,i)=><span key={s}><i style={{background:colors[i]}}/>{s}</span>)}</div><div className="signed-chart" role="img" aria-label={p.title+'; exact values and missing states in table'}>{p.rows.map(r=><div className="signed-group" key={r.label}><span>{r.label}</span>{r.values.map((v,i)=><div className="signed-row" key={i}><span>{p.series[i]}</span><div className="signed-track"><i className="zero-line" style={{left:zero+'%'}}/>{v!==null&&<i className="signed-bar" style={{left:(100*(Math.min(0,v)-lo)/span)+'%',width:(100*Math.abs(v)/span)+'%',background:colors[i]}}/>}</div><span>{fmt(v)}</span></div>)}</div>)}</div><details><summary>Exact data table ({p.unit})</summary><table><thead><tr><th>Slice</th>{p.series.map(s=><th key={s}>{s}</th>)}</tr></thead><tbody>{p.rows.map(r=><tr key={r.label}><td>{r.label}</td>{r.values.map((v,i)=><td key={i}>{fmt(v)}</td>)}</tr>)}</tbody></table></details></section>;
}
export default function ExtendedCases({panels,initialScope='C04',fixed=false}:{panels:CasePanel[];initialScope?:string;fixed?:boolean}){
 const [caseId,setCaseId]=useState(initialScope);
 const rows=panels.filter(p=>p.id===(fixed?initialScope:caseId));
 return <section><h2>Additional flagship cases</h2>{!fixed&&<label className="preview-filter">Case<select value={caseId} onChange={e=>setCaseId(e.target.value)}>{['C04','C05','C06','C07','C08'].map(id=><option key={id}>{id}</option>)}</select></label>}{rows.length?rows.map(p=><Panel key={p.id+'/'+p.title+'/'+p.scope} p={p}/>):<p>No observed eligible rows for this case.</p>}</section>;
}
