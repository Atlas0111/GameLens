import test from 'node:test';
import assert from 'node:assert/strict';
import {expectedHeaders,verifyFiles,verifyModules} from './production-guard.mjs';
const fixture=()=>({"index.html":"<script type=\"module\" src=\"/assets/index-a.js\"></script><link rel=\"stylesheet\" href=\"/assets/index-b.css\">","_headers":"/*\n  Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'none'; object-src 'none'; frame-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'\n  X-Content-Type-Options: nosniff\n  X-Frame-Options: DENY\n  Referrer-Policy: no-referrer\n  Permissions-Policy: camera=(), microphone=(), geolocation=()\n  X-Robots-Tag: noindex, nofollow\n","assets/index-a.js":"console.log('design')","assets/index-b.css":"body{}"});
test('production output admits only compiled design assets with exact security headers',()=>{
 assert.doesNotThrow(()=>verifyFiles(fixture()));
 for(const file of ['private_workspace.json','assets/app.js.map','report.pbix','events.jsonl','_worker.js','404.html'])assert.throws(()=>verifyFiles({...fixture(),[file]:'x'}),/Unexpected public file/);
 assert.throws(()=>verifyFiles({...fixture(),'assets/index-a.js':'private_workspace_v1'}),/Private payload/);
 assert.throws(()=>verifyFiles({...fixture(),_headers:'/*'}),/headers drift/);
 assert.throws(()=>verifyFiles({...fixture(),'index.html':'<script>alert(1)</script>'}),/inline script/);
});
test('production graph rejects private application and chart modules',()=>{
 const chunk=id=>[{modules:{[id]:{renderedLength:1}}}];
 assert.doesNotThrow(()=>verifyModules(chunk('/repo/frontend/src/main.tsx')));
 assert.doesNotThrow(()=>verifyModules(chunk('/repo/node_modules/react-dom/client.js')));
 for(const id of ['/repo/frontend/src/DomainWorkspace.tsx','/repo/frontend/src/PrivatePreview.tsx','/repo/frontend/src/preview/case-model.mjs','/repo/contracts/static_query_phase0c.json','/repo/node_modules/echarts/index.js','/repo/build/phase0c/private_workspace.json'])assert.throws(()=>verifyModules(chunk(id)),/Non-allowlisted/);
});
