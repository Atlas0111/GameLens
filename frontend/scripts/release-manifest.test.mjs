import test from 'node:test';
import assert from 'node:assert/strict';
import {candidate,verifyCandidate,requireDeploymentAuthorization} from './release-manifest.mjs';
const fixture=()=>({commit:'a'.repeat(40),nodeVersion:'v22.16.0',files:['index.html','_headers','assets/index-a.js','assets/index-b.css'].map(path=>({path,bytes:20,sha256:'b'.repeat(64)})),inputs:{acceptance:'c'.repeat(64),package_lock:'d'.repeat(64),public_policy:'e'.repeat(64),web_contract:'f'.repeat(64)},acceptance:{formal_freeze:false,phase1_formal_entry:false,production_release:false,gates:Array.from({length:8},(_,i)=>({id:'F0'+(i+1),status:'partial'}))}});
test('deterministic manifest independent of file order, no authorization',()=>{
 const c=fixture(),m=candidate(c);
 assert.deepEqual(candidate({...c,files:[...c.files].reverse()}),m);
 assert.equal(verifyCandidate(m,c).deployment_authorized,false);
 assert.throws(()=>requireDeploymentAuthorization(),/Deployment disabled/);
});
test('reject changed bytes, commit, policy, authorization and stale gate status',()=>{
 const c=fixture(),m=candidate(c);
 for(const altered of [{...m,approval:{approved:true}},{...m,deployment_authorized:true},{...m,commit:'b'.repeat(40)}])assert.throws(()=>verifyCandidate(altered,c),/mismatch/);
 const b=fixture();b.files[0].sha256='0'.repeat(64);assert.throws(()=>verifyCandidate(m,b),/mismatch/);
 const p=fixture();p.inputs.public_policy='0'.repeat(64);assert.throws(()=>verifyCandidate(m,p),/mismatch/);
 const g=fixture();g.acceptance.gates[0].status='closed';assert.throws(()=>verifyCandidate(m,g),/mismatch/);
});
test('reject missing, duplicate, private, oversized files and changed acceptance',()=>{
 const c=fixture();
 assert.throws(()=>candidate({...c,files:c.files.slice(1)}),/Invalid asset/);
 assert.throws(()=>candidate({...c,files:[...c.files,c.files[0]]}),/Invalid asset/);
 assert.throws(()=>candidate({...c,files:[...c.files,{path:'private.json',bytes:1,sha256:'b'.repeat(64)}]}),/Invalid asset/);
 const b=fixture();b.files[0].bytes=1_000_001;assert.throws(()=>candidate(b),/budget/);
 assert.throws(()=>candidate({...c,acceptance:{...c.acceptance,production_release:true}}),/Acceptance state changed/);
});
