import { StrictMode, lazy, Suspense } from 'react';
import { createRoot } from 'react-dom/client';
import catalog from './generated/catalog.json';
import './styles.css';

const domainPath = (id: string) => '/domains/' + id.toLowerCase();
const casePath = (id: string) => '/cases/' + id.toLowerCase();
const domains = catalog.domains;
const cases = catalog.cases;
const path = window.location.pathname.replace(/\/+$/, '') || '/';
const selectedDomain = domains.find(d => domainPath(d.id) === path);
const selectedCase = cases.find(c => casePath(c.id) === path);
const PrivatePreview = import.meta.env.DEV && ['localhost','127.0.0.1','[::1]'].includes(window.location.hostname) ? lazy(() => import('./PrivatePreview')) : null;
const CasePreview = import.meta.env.DEV && ['localhost','127.0.0.1','[::1]'].includes(window.location.hostname) ? lazy(() => import('./CasePreview')) : null;
const isActive = (href: string) => href === path ? 'page' as const : undefined;

function LinkCard({ href, id, title, description }: { href: string; id: string; title: string; description: string }) {
  return <a className="link-card" href={href}><span className="eyebrow">{id}</span><h3>{title}</h3><p>{description}</p><span className="card-link">Explore →</span></a>;
}
function Pending({ children }: { children: string }) {
  return <section className="pending" aria-label="Evidence availability"><strong>Evidence not published</strong><p>{children}</p></section>;
}
function DomainGrid() {
  return <div className="card-grid">{domains.map(d => <LinkCard key={d.id} href={domainPath(d.id)} id={d.id} title={d.title} description={d.decision}/>)}</div>;
}
function CaseGrid() {
  return <div className="card-grid">{cases.map(c => <LinkCard key={c.id} href={casePath(c.id)} id={c.id} title={c.title} description={c.question}/>)}</div>;
}
function Content() {
  if (path === '/local-case-preview' && CasePreview) return <Suspense fallback={<p>Loading case charts…</p>}><CasePreview/></Suspense>;
  if (path === '/local-preview' && PrivatePreview) return <Suspense fallback={<p>Loading local preview…</p>}><PrivatePreview/></Suspense>;
  if (path === '/') return <>
    <section className="hero"><span className="eyebrow">PROJECT AETHER / SYNTHETIC GAME ANALYTICS</span><h1>Game Product & Commercial Intelligence</h1><p>Explore the analytical design of a fictional cross-platform live-service RPG. From player lifecycle to commercial performance and experimentation.</p><div className="actions"><a className="primary" href="/domains">Explore business domains</a><a className="secondary" href="/cases">Flagship case studies</a></div></section>
    <div className="scope-grid">{[[domains.length,'Business domains'],[cases.length,'Flagship cases'],[catalog.powerBi.pages.length,'Planned BI pages']].map(([n,t]) => <div className="scope" key={t}><b>{n}</b><span>{t}</span></div>)}</div>
    <h2>Business intelligence</h2><DomainGrid/>
  </>;
  if (path === '/domains') return <><h1>Business domains</h1><p className="lede">Twelve decision-oriented analytical areas.</p><DomainGrid/></>;
  if (path === '/cases') return <><h1>Flagship cases</h1><p className="lede">Eight business questions with reproducible analytical methods.</p><CaseGrid/></>;
  if (selectedDomain) return <><a href="/domains" className="back">← All domains</a><span className="eyebrow">{selectedDomain.id}</span><h1>{selectedDomain.title}</h1><p className="lede">{selectedDomain.decision}</p><Pending>Reviewed data, filter controls and charts will appear only after the presentation and release gates pass.</Pending><h2>Related case studies</h2><div className="card-grid">{cases.filter(c => selectedDomain.cases.includes(c.id)).map(c => <LinkCard key={c.id} href={casePath(c.id)} id={c.id} title={c.title} description={c.question}/>)}</div></>;
  if (selectedCase) return <><a href="/cases" className="back">← All cases</a><span className="eyebrow">{selectedCase.id}</span><h1>{selectedCase.title}</h1><p className="lede">{selectedCase.question}</p><Pending>Private candidate results are not public findings. No charts or business recommendations have been fabricated.</Pending><h2>Related business domains</h2><div className="card-grid">{domains.filter(d => selectedCase.domains.includes(d.id)).map(d => <LinkCard key={d.id} href={domainPath(d.id)} id={d.id} title={d.title} description={d.decision}/>)}</div></>;
  if (path === '/power-bi') return <><h1>Power BI Showcase</h1><p className="lede">One compact native report demonstrating Power Query, dimensional modeling and DAX.</p><Pending>Power BI Desktop execution and public embedding have not been verified. A reviewed iframe or approved static report material can be added later.</Pending><div className="card-grid">{catalog.powerBi.pages.map((page,i) => <section className="link-card" key={page}><span className="eyebrow">PAGE {i+1} / PLANNED</span><h3>{page}</h3><p>Native report evidence pending.</p></section>)}</div></>;
  if (path === '/methodology') return <><h1>Methodology & evidence</h1><p className="lede">Synthetic data. Private computation. Reviewed aggregates only.</p><div className="card-grid">{['Data simulation & warehouse','Metric contracts & reconciliation','Experiment inference & predictive methods','Publication & privacy review'].map(t => <section className="link-card" key={t}><h3>{t}</h3><p>Candidate analytical design. Formal acceptance and public result release remain blocked.</p></section>)}</div></>;
  return <><h1>Page not found</h1><p className="lede">This route is not in the current portfolio catalog.</p><a className="primary" href="/">Return to overview</a></>;
}
function App() {
  return <><a className="skip" href="#main">Skip to content</a><header className="topbar"><a className="brand" href="/">Game<span>Lens</span><small>INTELLIGENCE</small></a><span className="status">Design preview · Synthetic</span></header><div className="layout"><aside className="sidebar"><nav aria-label="Primary navigation">{[['/','Overview'],['/domains','Business domains'],['/cases','Case studies'],['/power-bi','Power BI Showcase'],['/methodology','Methodology']].map(([href,label]) => <a key={href} href={href} aria-current={isActive(href)}>{label}</a>)}</nav><nav className="domain-nav" aria-label="Business domains"><span className="eyebrow">BUSINESS DOMAINS</span>{domains.map(d => <a key={d.id} href={domainPath(d.id)} aria-current={isActive(domainPath(d.id))}><small>{d.id}</small> {d.title}</a>)}</nav></aside><main id="main" tabIndex={-1}><Content/><footer>GameLens · Fictional Project Aether · Design metadata only. Public analytical release not approved.</footer></main></div></>;
}
createRoot(document.getElementById('root')!).render(<StrictMode><App/></StrictMode>);
