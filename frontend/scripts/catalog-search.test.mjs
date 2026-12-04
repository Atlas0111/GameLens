import test from 'node:test';
import assert from 'node:assert/strict';
import {matchesCatalog} from '../src/preview/catalog-search.mjs';
const rows=[{"id":"M01","title":"Executive Intelligence","description":"Daily revenue","metrics":["dau"]},{"id":"C03","title":"FTUE","description":"Tutorial","metrics":["d7_retention"]}];
test('search matches IDs, titles, decision text and registered metric IDs without reordering',()=>{
 assert.deepEqual(matchesCatalog(rows,'  '),rows);
 assert.deepEqual(matchesCatalog(rows,'M01 DAU'),[rows[0]]);
 assert.deepEqual(matchesCatalog(rows,'tutorial d7_retention'),[rows[1]]);
 assert.deepEqual(matchesCatalog(rows,'executive tutorial'),[]);
 assert.deepEqual(matchesCatalog(rows,'<script>'),[]);
});
