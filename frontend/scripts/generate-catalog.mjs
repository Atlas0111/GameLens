import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { resolve } from 'node:path';

const read = name => JSON.parse(readFileSync(new URL('../../contracts/' + name + '.json', import.meta.url), 'utf8'));
const require = (ok, reason) => { if (!ok) throw new Error(reason); };

export function catalog(domains, cases, presentation) {
  const ids = (rows, prefix, count) => {
    const expected = Array.from({ length: count }, (_, i) => prefix + String(i + 1).padStart(2, '0'));
    require(JSON.stringify(rows.map(r => r.id).sort()) === JSON.stringify(expected), 'Invalid registry IDs');
  };
  ids(domains, 'M', 12); ids(cases, 'C', 8);
  const d = new Set(domains.map(x => x.id)), c = new Set(cases.map(x => x.id));
  const text = x => { require(typeof x === 'string' && x.trim(), 'Invalid design metadata'); return x; };
  const links = (a, known) => {
    require(Array.isArray(a) && a.length > 0 && new Set(a).size === a.length && a.every(x => known.has(x)), 'Invalid catalog links');
    return a;
  };
  const metrics = a => { require(Array.isArray(a) && a.length > 0 && new Set(a).size === a.length && a.every(x => typeof x === 'string' && /^[a-z][a-z0-9_]*$/.test(x)), 'Invalid metric IDs'); return a; };
  const b = presentation.power_bi_showcase;
  require(b.mode === 'fallback_only' && b.embed_url === null && b.approved_release_id === null, 'Public embed not reviewed');
  require(b.fallback.status === 'runtime_unverified' && b.fallback.screenshots.length === 0 && b.fallback.report_download === null, 'Unapproved showcase asset');
  const pages = b.fallback.report_pages.map(text);
  require(pages.length === 4 && new Set(pages).size === 4, 'BI page scope drift');
  // Explicit allowlist: no results, private evidence, raw identifiers or arbitrary URLs.
  return {
    schema: 'design_catalog_v1', synthetic: true, release: 'not_approved',
    domains: domains.map(x => ({ id: x.id, title: text(x.title), decision: text(x.decision), cases: links(x.cases, c), metrics: metrics(x.metrics), visuals: text(x.visuals), filters: text(x.filters), acceptance: text(x.acceptance) })),
    cases: cases.map(x => ({ id: x.id, title: text(x.title), question: text(x.question), domains: links(x.domains, d), stakeholder: text(x.stakeholder), methods: text(x.methods), validation: text(x.validation), decision: text(x.decision), metrics: metrics(x.metrics) })),
    powerBi: { pages, status: 'runtime_unverified' }
  };
}
export function fromContracts() {
  return catalog(read('domains'), read('cases'), read('web_presentation'));
}
if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const out = new URL('../src/generated/', import.meta.url);
  mkdirSync(out, { recursive: true });
  writeFileSync(new URL('catalog.json', out), JSON.stringify(fromContracts(), null, 2) + '\n');
}
