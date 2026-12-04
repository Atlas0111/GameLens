import {createHash} from 'node:crypto';
const hex=(s,n)=>typeof s==='string'&&new RegExp('^[a-f0-9]{'+n+'}$').test(s);
const require=(ok,msg)=>{if(!ok)throw Error(msg)};
export const hash=x=>createHash('sha256').update(x).digest('hex');
export function candidate({commit,files,inputs,acceptance,nodeVersion}){
 require(hex(commit,40),'Invalid commit');
 require(nodeVersion==='v22.16.0','Unreviewed Node version');
 require(Array.isArray(files)&&files.length>=4&&files.length<=64,'Invalid asset inventory');
 const names=new Set();
 for(const f of files){
  require(Object.keys(f).sort().join()==='bytes,path,sha256'&&typeof f.path==='string'&&(f.path==='index.html'||f.path==='_headers'||/^assets\/[A-Za-z0-9_-]+\.(js|css)$/.test(f.path))&&!names.has(f.path)&&Number.isSafeInteger(f.bytes)&&f.bytes>0&&hex(f.sha256,64),'Invalid asset entry');
  names.add(f.path);
 }
 require(names.has('index.html')&&names.has('_headers')&&[...names].some(n=>n.endsWith('.js'))&&[...names].some(n=>n.endsWith('.css')),'Incomplete assets');
 const inventory=[...files].sort((a,b)=>a.path<b.path?-1:a.path>b.path?1:0);
 const bytes=inventory.reduce((n,f)=>n+f.bytes,0);
 require(bytes<=1_000_000,'Asset budget exceeded');
 const keys=['acceptance','package_lock','public_policy','web_contract'];
 require(inputs&&Object.keys(inputs).sort().join()===keys.join()&&keys.every(k=>hex(inputs[k],64)),'Incomplete input fingerprints');
 require(acceptance&&acceptance.production_release===false&&acceptance.formal_freeze===false&&acceptance.phase1_formal_entry===false,'Acceptance state changed; separate release review required');
 require(Array.isArray(acceptance.gates)&&acceptance.gates.map(g=>g.id).sort().join()==='F01,F02,F03,F04,F05,F06,F07,F08','Acceptance gate drift');
 const gateStates=acceptance.gates.map(g=>{require(['open','partial','closed'].includes(g.status),'Unknown gate status');return {id:g.id,status:g.status}}).sort((a,b)=>a.id.localeCompare(b.id));
 return {schema:'design_release_candidate_v1',scope:'design_only_not_approved',commit,node_version:nodeVersion,inputs:Object.fromEntries(keys.map(k=>[k,inputs[k]])),assets:inventory,asset_bytes:bytes,asset_manifest_sha256:hash(JSON.stringify(inventory)),gates:gateStates,approval:null,deployment_authorized:false};
}
export function verifyCandidate(manifest,context){
 const expected=candidate(context);
 require(JSON.stringify(manifest)===JSON.stringify(expected),'Candidate manifest mismatch');
 return {status:'PASS',commit:expected.commit,manifest_sha256:hash(JSON.stringify(expected)),asset_manifest_sha256:expected.asset_manifest_sha256,deployment_authorized:false};
}
export function requireDeploymentAuthorization(){
 throw Error('Deployment disabled: protected release authorization not implemented');
}
