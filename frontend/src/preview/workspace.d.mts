import type {Snapshot} from './domain-snapshot.mjs';
import type {CaseCharts} from './case-model.mjs';
type Domain={id:string;metrics:string[];cases:string[]};
export type Workspace={snapshot:Snapshot;cases:CaseCharts;source_sha256:Record<string,string>};
export function allowedScopes(domains:Domain[],domain:string):string[];
export function selectedScope(domains:Domain[],domain:string,requested:string|null):string|null;
export function checkEnvelope(raw:unknown):unknown;
export function parseWorkspace(raw:unknown,domains:Domain[]):Workspace;
