import test from 'node:test';
import assert from 'node:assert/strict';
import {fromContracts} from './generate-catalog.mjs';
import {allowedScopes,selectedScope,checkEnvelope} from '../src/preview/workspace.mjs';
const domains=fromContracts().domains;
test('all 12 domains expose only registered linked cases; M12 includes experiment charts',()=>{
 for(const d of domains){
  const scopes=allowedScopes(domains,d.id);
  assert.deepEqual(scopes,[...d.cases,...(d.id==='M12'?['M12']:[])]);
  assert.equal(selectedScope(domains,d.id,'C99'),scopes[0]??null);
  for(const c of scopes)assert.equal(selectedScope(domains,d.id,c),c);
 }
 assert.throws(()=>allowedScopes(domains,'M99'),/Unknown domain/);
});
test('private v2 evidence envelope requires complete provenance and rejects public or stale schemas',()=>{
 const f={schema:'private_workspace_v1',synthetic:true,publication:'private_only',source_sha256:{marts:'a'.repeat(64),E01:'b'.repeat(64),E07:'c'.repeat(64)},snapshot:{},cases:{schema:'private_case_charts_v2'}};
 assert.equal(checkEnvelope(f),f);
 assert.throws(()=>checkEnvelope({...f,publication:'public'}),/envelope/);
 assert.throws(()=>checkEnvelope({...f,source_sha256:{marts:'a'.repeat(64)}}),/provenance/);
 assert.throws(()=>checkEnvelope({...f,cases:{schema:'private_case_charts_v1'}}),/v2/);
});
