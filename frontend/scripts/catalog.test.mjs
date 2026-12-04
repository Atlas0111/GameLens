import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { catalog, fromContracts } from './generate-catalog.mjs';
const read = name => JSON.parse(readFileSync(new URL('../../contracts/' + name + '.json', import.meta.url), 'utf8'));

test('design-only catalog contains 12 domains, 8 cases and 4 BI pages', () => {
  const c = fromContracts();
  assert.equal(c.domains.length, 12); assert.equal(c.cases.length, 8);
  assert.equal(c.powerBi.pages.length, 4); assert.equal(c.release, 'not_approved');
  assert.deepEqual(Object.keys(c.domains[0]).sort(), ['acceptance', 'cases', 'decision', 'filters', 'id', 'metrics', 'title', 'visuals']);
  assert.deepEqual(Object.keys(c.cases[0]).sort(), ['decision','domains','id','methods','metrics','question','stakeholder','title','validation']);
  assert.deepEqual(c, fromContracts());
});
test('reject embed, unreviewed assets and invalid registry IDs', () => {
  const d = read('domains'), c = read('cases'), p = read('web_presentation');
  const bad = structuredClone(p);
  bad.power_bi_showcase.embed_url = 'https://app.powerbi.com/view?r=unreviewed';
  assert.throws(() => catalog(d, c, bad), /embed/);
  bad.power_bi_showcase.embed_url = null;
  bad.power_bi_showcase.fallback.screenshots = ['unreviewed.png'];
  assert.throws(() => catalog(d, c, bad), /asset/);
  assert.throws(() => catalog(d.slice(1), c, p), /registry/);
});
