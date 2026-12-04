import {readdirSync,readFileSync,lstatSync} from 'node:fs';
import {resolve,relative,join} from 'node:path';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {verifyFiles} from './production-guard.mjs';
const root=fileURLToPath(new URL('../dist/',import.meta.url));
const files={},manifest=[];
let total=0;
function walk(dir){
 for(const name of readdirSync(dir).sort()){
  const full=join(dir,name),s=lstatSync(full);
  if(s.isSymbolicLink())throw Error('Symlink in production output');
  if(s.isDirectory()){if(relative(root,full)!=='assets')throw Error('Unexpected production directory');walk(full);continue}
  if(!s.isFile())throw Error('Nonregular production output');
  total+=s.size;if(total>1_000_000)throw Error('Design-only build exceeds 1 MB');
  const data=readFileSync(full),path=relative(root,full).replaceAll('\\','/');
  files[path]=data.toString('utf8');manifest.push({path,bytes:data.length,sha256:createHash('sha256').update(data).digest('hex')});
 }
}
walk(root);verifyFiles(files);
console.log(JSON.stringify({status:'PASS',scope:'design_only_not_approved',files:manifest.length,bytes:total,manifest_sha256:createHash('sha256').update(JSON.stringify(manifest)).digest('hex'),deployment_authorized:false}));
