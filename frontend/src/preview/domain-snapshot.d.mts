export type SnapshotRow={id:string;domain:string;value:number|null;state:'observed'|'undefined'|'separate_context'|'not_executed';contexts:string[];independent:boolean};
export type Snapshot={schema:'private_domain_snapshot_v1';synthetic:true;publication:'private_only';registry_sha256:string;window:Record<string,string>;rows:SnapshotRow[]};
export function parseSnapshot(raw:unknown,domains:{id:string;metrics:string[]}[]):Snapshot;
