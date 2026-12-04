import { StrictMode, lazy, Suspense, useState, useRef } from 'react';
import { createRoot } from 'react-dom/client';
import catalog from './generated/catalog.json';
import './styles.css';
import PowerBIShowcase from './PowerBIShowcase';
import CatalogExplorer from './CatalogExplorer';
import {scope,caseScopes,pilotScopes} from './preview/scope.mjs';

const domainPath = (id: string) => '/domains/' + id.toLowerCase();
const casePath = (id: string) => '/cases/' + id.toLowerCase();
const domains = catalog.domains;
const cases = catalog.cases;
const path = window.location.pathname.replace(/\/+$/, '') || '/';
const selectedDomain = domains.find(d => domainPath(d.id) === path);
const selectedCase = cases.find(c => casePath(c.id) === path);
const local = import.meta.env.DEV && ['localhost','127.0.0.1','[::1]'].includes(window.location.hostname);
const PrivatePreview = local ? lazy(() => import('./PrivatePreview')) : null;
const CasePreview = local ? lazy(() => import('./CasePreview')) : null;
const DomainSnapshot = local ? lazy(() => import('./DomainSnapshot')) : null;
const DomainWorkspace = local ? lazy(() => import('./DomainWorkspace')) : null;
const isActive = (href: string) => href === path ? 'page' as const : undefined;

function LinkCard({ href, id, title, description }: { href: string; id: string; title: string; description: string }) {
  return <a className="link-card" href={href}><span className="eyebrow">{id}</span><h3>{title}</h3><p>{description}</p><span className="card-link">Explore →</span></a>;
}
function Pending({ children }: { children: string }) {
  return <section className="pending" aria-label="Evidence availability"><strong>Evidence not published</strong><p>{children}</p></section>;
}
function DomainGrid() {
  return <CatalogExplorer label="Business domains" items={domains.map(d=>({...d,description:d.decision,href:domainPath(d.id)}))}/>;
}
function CaseGrid() {
  return <CatalogExplorer label="Flagship cases" items={cases.map(c=>({...c,description:c.question,href:casePath(c.id)}))}/>;
}
function DesignMetrics({ids}:{ids:string[]}) {return <section className="link-card design-detail"><h2>Registered metric scope</h2><p>Definitions in the design registry; values and availability are not implied.</p><div className="metric-tags">{ids.map(id=><code key={id}>{id}</code>)}</div></section>}
function LocalCaseLink({id}:{id:string}) {return local&&caseScopes.includes(id)?<a className="secondary" href={'/local-case-preview?case='+id}>Open private {id} chart preview</a>:null;}
function Content() {
  if(path==='/local-workspace'&&DomainWorkspace){const selected=scope(window.location.search,'domain',domains.map(d=>d.id));return selected===null?<Pending>Unsupported domain scope.</Pending>:<Suspense fallback={<p>Loading private workspace…</p>}><DomainWorkspace initialDomain={selected}/></Suspense>;}
  if (path === '/local-domain-snapshot' && DomainSnapshot) {const selected=scope(window.location.search,'domain',domains.map(d=>d.id));return selected===null?<Pending>Unsupported domain scope.</Pending>:<Suspense fallback={<p>Loading metric snapshot…</p>}><DomainSnapshot initialDomain={selected}/></Suspense>; }
  if (path === '/local-case-preview' && CasePreview) {const selected=scope(window.location.search,'case',caseScopes);return selected===null?<Pending>Unsupported case scope. Return to the case catalog and select a registered preview.</Pending>:<Suspense fallback={<p>Loading case charts…</p>}><CasePreview initialScope={selected}/></Suspense>;}
  if (path === '/local-preview' && PrivatePreview) {const selected=scope(window.location.search,'domain',pilotScopes);return selected===null?<Pending>Unsupported pilot dashboard scope. Select an available exact-grain dashboard.</Pending>:<Suspense fallback={<p>Loading local preview…</p>}><PrivatePreview scope={selected}/></Suspense>;}
  if (path === '/') return <>
    <section className="hero"><span className="eyebrow">PROJECT AETHER / SYNTHETIC GAME ANALYTICS</span><h1>Game Product & Commercial Intelligence</h1><p>Explore the analytical design of a fictional cross-platform live-service RPG. From player lifecycle to commercial performance and experimentation.</p><div className="actions"><a className="primary" href="/domains">Explore business domains</a><a className="secondary" href="/cases">Flagship case studies</a></div></section>
    <div className="scope-grid">{[[domains.length,'Business domains'],[cases.length,'Flagship cases'],[catalog.powerBi.pages.length,'Planned BI pages']].map(([n,t]) => <div className="scope" key={t}><b>{n}</b><span>{t}</span></div>)}</div>
    <h2>Business intelligence</h2><DomainGrid/>
  </>;
  if (path === '/domains') return <><h1>Business domains</h1><p className="lede">Twelve decision-oriented analytical areas.</p><DomainGrid/></>;
  if (path === '/cases') return <><h1>Flagship cases</h1><p className="lede">Eight business questions with reproducible analytical methods.</p><CaseGrid/></>;
  if (selectedDomain) return <><a href="/domains" className="back">← All domains</a><span className="eyebrow">{selectedDomain.id}</span><h1>{selectedDomain.title}</h1><p className="lede">{selectedDomain.decision}</p><Pending>Reviewed data, filter controls and charts will appear only after the presentation and release gates pass.</Pending><section className="link-card design-detail"><h2>Dashboard design</h2><p><strong>Planned visuals:</strong> {selectedDomain.visuals}</p><p><strong>Planned filters:</strong> {selectedDomain.filters}</p><p><strong>Acceptance:</strong> {selectedDomain.acceptance}</p></section><DesignMetrics ids={selectedDomain.metrics}/>{local&&<section className="design-detail"><h2>Local candidate evidence</h2><p>These links open separate private previews; case evidence does not imply complete domain metric coverage.</p><div className="actions"><a className="primary" href={'/local-workspace?domain='+selectedDomain.id}>Open private domain workspace</a><a className="secondary" href={'/local-domain-snapshot?domain='+selectedDomain.id}>Open private metric snapshot</a>{pilotScopes.includes(selectedDomain.id)&&<a className="secondary" href={'/local-preview?domain='+selectedDomain.id}>Open pilot dashboard</a>}{selectedDomain.id==='M12'&&<LocalCaseLink id="M12"/>}{selectedDomain.cases.map(id=><LocalCaseLink key={id} id={id}/>)}</div></section>}<h2>Related case studies</h2><div className="card-grid">{cases.filter(c => selectedDomain.cases.includes(c.id)).map(c => <LinkCard key={c.id} href={casePath(c.id)} id={c.id} title={c.title} description={c.question}/>)}</div></>;
  if (selectedCase) return <><a href="/cases" className="back">← All cases</a><span className="eyebrow">{selectedCase.id}</span><h1>{selectedCase.title}</h1><p className="lede">{selectedCase.question}</p><Pending>Private candidate results are not public findings. No charts or business recommendations have been fabricated.</Pending><section className="link-card design-detail"><h2>Analysis plan</h2><p><strong>Stakeholder:</strong> {selectedCase.stakeholder}</p><p><strong>Methods:</strong> {selectedCase.methods}</p><p><strong>Validation standard:</strong> {selectedCase.validation}</p><p><strong>Decision standard (not a finding):</strong> {selectedCase.decision}</p></section><DesignMetrics ids={selectedCase.metrics}/>{local&&<div className="actions"><LocalCaseLink id={selectedCase.id}/></div>}<h2>Related business domains</h2><div className="card-grid">{domains.filter(d => selectedCase.domains.includes(d.id)).map(d => <LinkCard key={d.id} href={domainPath(d.id)} id={d.id} title={d.title} description={d.decision}/>)}</div></>;
  if (path === '/power-bi') return <PowerBIShowcase/>;
  if (path === '/methodology') return <><h1>Methodology & evidence</h1><p className="lede">Synthetic data. Private computation. Reviewed aggregates only.</p><div className="card-grid">{['Data simulation & warehouse','Metric contracts & reconciliation','Experiment inference & predictive methods','Publication & privacy review'].map(t => <section className="link-card" key={t}><h3>{t}</h3><p>Candidate analytical design. Formal acceptance and public result release remain blocked.</p></section>)}</div></>;
  return <><h1>Page not found</h1><p className="lede">This route is not in the current portfolio catalog.</p><a className="primary" href="/">Return to overview</a></>;
}
function App() {
  const [navOpen,setNavOpen]=useState(false);const navToggle=useRef<HTMLButtonElement>(null);
  return <><a className="skip" href="#main">Skip to content</a><header className="topbar"><a className="brand" href="/">Game<span>Lens</span><small>INTELLIGENCE</small></a><div className="header-actions"><span className="status">Design preview · Synthetic</span><button className="nav-toggle secondary" ref={navToggle} type="button" aria-expanded={navOpen} aria-controls="sidebar-nav" onClick={()=>setNavOpen(v=>!v)}>{navOpen?'Close menu':'Menu'}</button></div></header><div className="layout"><aside id="sidebar-nav" className={'sidebar'+(navOpen?' nav-open':'')} onKeyDown={e=>{if(e.key==='Escape'&&navOpen){setNavOpen(false);navToggle.current?.focus()}}}><nav aria-label="Primary navigation">{[['/','Overview'],['/domains','Business domains'],['/cases','Case studies'],['/power-bi','Power BI Showcase'],['/methodology','Methodology']].map(([href,label]) => <a key={href} href={href} aria-current={isActive(href)}>{label}</a>)}</nav>{local&&<nav aria-label="Local development previews" className="domain-nav"><span className="eyebrow">LOCAL ONLY</span><a href="/local-workspace">Unified workspace</a><a href="/local-domain-snapshot">Domain metrics</a><a href="/local-preview">Pilot dashboard</a><a href="/local-case-preview">Case charts</a></nav>}<nav className="domain-nav" aria-label="Business domains"><span className="eyebrow">BUSINESS DOMAINS</span>{domains.map(d => <a key={d.id} href={domainPath(d.id)} aria-current={isActive(domainPath(d.id))}><small>{d.id}</small> {d.title}</a>)}</nav></aside><main id="main" tabIndex={-1}><Content/><footer>GameLens · Fictional Project Aether · Design metadata only. Public analytical release not approved.</footer></main></div></>;
}
createRoot(document.getElementById('root')!).render(<StrictMode><App/></StrictMode>);
