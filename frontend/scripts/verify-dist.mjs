import {readdirSync,readFileSync,lstatSync} from 'node:fs';
import {resolve,relative,join} from 'node:path';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {verifyFiles} from './production-guard.mjs';
export function inspectDist(root=fileURLToPath(new URL('../dist/',import.meta.url))){
const files=Object.create(null),manifest=[];
let total=0;
if(lstatSync(root).isSymbolicLink())throw Error('Symlink production root');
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
return {files:manifest,bytes:total,manifest_sha256:createHash('sha256').update(JSON.stringify(manifest)).digest('hex')};
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
 const result=inspectDist();console.log(JSON.stringify({status:'PASS',scope:'design_only_not_approved',files:result.files.length,bytes:result.bytes,manifest_sha256:result.manifest_sha256,deployment_authorized:false}));
}
