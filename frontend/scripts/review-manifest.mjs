import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {inspectDist} from './verify-dist.mjs';
import {candidate,verifyCandidate,hash} from './release-manifest.mjs';
const root=fileURLToPath(new URL('../../',import.meta.url));
const read=p=>readFileSync(new URL('../../'+p,import.meta.url));
const git=(...args)=>execFileSync('git',args,{cwd:root,encoding:'utf8'}).trim();
// Bind a review candidate to a clean tracked source tree. Ignore dist/generated build output only via gitignore.
if(git('status','--porcelain','--untracked-files=normal'))throw Error('Review requires clean checkout');
const commit=git('rev-parse','HEAD');
if(process.env.GITHUB_SHA&&process.env.GITHUB_SHA!==commit)throw Error('CI commit mismatch');
const acceptance=read('contracts/phase0_acceptance.json');
const context={commit,files:inspectDist().files,nodeVersion:process.version,acceptance:JSON.parse(acceptance),inputs:{acceptance:hash(acceptance),package_lock:hash(read('frontend/package-lock.json')),public_policy:hash(read('contracts/public_candidate_policy.json')),web_contract:hash(read('contracts/web_presentation.json'))}};
const args=process.argv.slice(2),manifest=candidate(context);
const path=new URL('../../build/release/design_candidate.json',import.meta.url);
if(args.length===0){console.log(JSON.stringify(verifyCandidate(manifest,context)))}
else if(args.join()==='--write'){
 mkdirSync(new URL('../../build/release/',import.meta.url),{recursive:true});
 writeFileSync(path,JSON.stringify(manifest,null,2)+'\n',{flag:'wx'});
 console.log('Private review manifest written outside dist; deployment not authorized');
}else if(args.join()==='--verify'){
 console.log(JSON.stringify(verifyCandidate(JSON.parse(readFileSync(path,'utf8')),context)));
}else throw Error('Unsupported arguments');
