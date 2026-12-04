import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {fromContracts} from './generate-catalog.mjs';
import {parseSnapshot} from '../src/preview/domain-snapshot.mjs';
const s=parseSnapshot(JSON.parse(readFileSync(0,'utf8')),fromContracts().domains);
assert.equal(new Set(s.rows.map(r=>r.domain)).size,12);
console.log(JSON.stringify({status:'PASS',domains:12,metrics:s.rows.length,sql_values:s.rows.filter(r=>r.state==='observed').length,sql_undefined:s.rows.filter(r=>r.state==='undefined').length,separate_context:s.rows.filter(r=>r.state==='separate_context').length,not_executed:s.rows.filter(r=>r.state==='not_executed').length,public_release_eligible:false}));
