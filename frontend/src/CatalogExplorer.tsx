import {useId,useState} from 'react';
import {matchesCatalog} from './preview/catalog-search.mjs';
import type {CatalogItem} from './preview/catalog-search.mjs';
export default function CatalogExplorer({items,label}:{items:CatalogItem[];label:string}){
 const [query,setQuery]=useState('');const id=useId();const rows=matchesCatalog(items,query);
 return <section className="catalog-explorer" aria-label={label}><div className="catalog-toolbar"><label htmlFor={id}>Search {label.toLowerCase()}<input id={id} type="search" value={query} onChange={e=>setQuery(e.target.value)} placeholder="ID, topic or metric"/></label>{query&&<button type="button" className="secondary" onClick={()=>setQuery('')}>Clear search</button>}<span role="status">{rows.length} of {items.length}</span></div>{rows.length?<div className="card-grid">{rows.map(r=><a className="link-card" key={r.id} href={r.href}><span className="eyebrow">{r.id} · DESIGN</span><h3>{r.title}</h3><p>{r.description}</p><span className="card-link">Explore →</span></a>)}</div>:<p className="empty-state">No matching entries. Try another topic or registered metric ID.</p>}</section>;
}
