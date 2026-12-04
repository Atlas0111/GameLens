// Fail-closed production allowlist; separate from release authorization.
export const publicModules=["frontend/src/main.tsx","frontend/src/styles.css","frontend/src/CatalogExplorer.tsx","frontend/src/PowerBIShowcase.tsx","frontend/src/generated/catalog.json","frontend/src/preview/catalog-search.mjs","frontend/src/preview/scope.mjs","contracts/native_bi_blueprint.json"];
export const expectedHeaders="/*\n  Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'none'; object-src 'none'; frame-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'\n  X-Content-Type-Options: nosniff\n  X-Frame-Options: DENY\n  Referrer-Policy: no-referrer\n  Permissions-Policy: camera=(), microphone=(), geolocation=()\n  X-Robots-Tag: noindex, nofollow\n";
export function permittedModule(raw){
 const id=raw.replaceAll("\\","/").replace(/^\0/,"").split("?")[0];
 if(id.startsWith("commonjsHelpers.js")||id==="vite/modulepreload-polyfill.js"||id==="vite/preload-helper.js"||id==="vite/legacy-polyfill")return true;
 const marker="/node_modules/";
 if(id.includes(marker)){const p=id.slice(id.lastIndexOf(marker)+marker.length);return /^(react|react-dom|scheduler)\//.test(p)}
 return publicModules.some(p=>id===p||id.endsWith("/"+p))||id.endsWith("/frontend/index.html")||id==="frontend/index.html";
}
export function verifyModules(chunks){
 for(const c of chunks)for(const [id,m] of Object.entries(c.modules))if(m.renderedLength>0&&!permittedModule(id))throw Error("Non-allowlisted production module: "+id);
}
export function verifyFiles(files){
 const names=Object.keys(files);
 if(!names.includes("index.html")||!names.includes("_headers"))throw Error("Missing entry or security headers");
 if(!names.some(n=>/^assets\/[A-Za-z0-9_-]+\.js$/.test(n))||!names.some(n=>/^assets\/[A-Za-z0-9_-]+\.css$/.test(n)))throw Error("Missing compiled assets");
 for(const n of names){
  if(n!=="index.html"&&n!=="_headers"&&!/^assets\/[A-Za-z0-9_-]+\.(js|css)$/.test(n))throw Error("Unexpected public file: "+n);
  const text=files[n];if(typeof text!=="string")throw Error("Expected text asset");
  if(/private_(domain_snapshot|case_charts|workspace|native_product|presentation_preview)_v\d|GAME_LENS_LOCK_CHUNK|analytical_marts_evidence\.json|warehouse_pilot_evidence\.json|bi_export_pilot|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|sourceMappingURL=/.test(text))throw Error("Private payload or source map marker: "+n);
 }
 if(files._headers!==expectedHeaders)throw Error("Security headers drift");
 const html=files["index.html"];
 if(/<iframe\b|<script\b(?![^>]*\bsrc\s*=)/i.test(html))throw Error("Unexpected frame or inline script");
 const refs=[...html.matchAll(/(?:src|href)=["'](\/assets\/[^"']+)["']/g)].map(m=>m[1].slice(1));
 if(!refs.some(n=>n.endsWith(".js"))||!refs.some(n=>n.endsWith(".css"))||refs.some(n=>!Object.hasOwn(files,n)))throw Error("Broken entry asset reference");
}
