import {parseSnapshot} from './domain-snapshot.mjs';
import {parseCaseCharts} from './case-model.mjs';
export function allowedScopes(domains,domain){
 const d=domains.find(r=>r.id===domain);
 if(!d)throw Error("Unknown domain");
 const scopes=[...d.cases,...(domain==="M12"?["M12"]:[])];
 if(new Set(scopes).size!==scopes.length||scopes.some(x=>!/^C0[1-8]$|^M12$/.test(x)))throw Error("Invalid case scope");
 return scopes;
}
export function selectedScope(domains,domain,requested){
 const allowed=allowedScopes(domains,domain);
 return allowed.includes(requested)?requested:allowed[0]??null;
}
export function checkEnvelope(raw){
 if(!raw||raw.schema!=="private_workspace_v1"||raw.synthetic!==true||raw.publication!=="private_only"||Object.keys(raw).sort().join()!=="cases,publication,schema,snapshot,source_sha256,synthetic")throw Error("Invalid workspace envelope");
 const h=raw.source_sha256;
 if(!h||Object.keys(h).sort().join()!=="E01,E07,marts"||!Object.values(h).every(x=>typeof x==="string"&&/^[a-f0-9]{64}$/.test(x)))throw Error("Invalid evidence provenance");
 if(!["private_case_charts_v2","private_case_charts_v3"].includes(raw.cases?.schema))throw Error("Workspace requires v2 or v3 case charts");
 return raw;
}
export function parseWorkspace(raw,domains){
 const d=checkEnvelope(raw);
 return {snapshot:parseSnapshot(d.snapshot,domains),cases:parseCaseCharts(d.cases),source_sha256:d.source_sha256};
}
