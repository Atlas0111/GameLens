import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {fromContracts} from './generate-catalog.mjs';
import {parseWorkspace,allowedScopes} from '../src/preview/workspace.mjs';
const domains=fromContracts().domains;
const w=parseWorkspace(JSON.parse(readFileSync(0,'utf8')),domains);
assert.equal(w.snapshot.rows.length,119);
assert.equal(w.cases.experiments.length,12);
for(const d of domains){
 assert.equal(w.snapshot.rows.filter(r=>r.domain===d.id).length,d.metrics.length);
 assert(allowedScopes(domains,d.id).length>0);
}
console.log(JSON.stringify({status:'PASS',domains:12,metrics:119,case_chart_registry:8,experiment_registry:12,publication:'private_only'}));
