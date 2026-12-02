export type Cell = {value:number|null;unit:string;state:'observed'|'undefined'|'immature'};
export type Row = {slice:Record<string,string|number>;metrics:Record<string,Cell>};
export type Payload = {query_id:string;grain:string[];as_of:string;timezone:string;synthetic:true;publication:'private_only';rows:Row[]};
export type Bundle = {schema:'private_pilot_preview_v1';publication:'private_only';synthetic:true;presentation_sha256:string;queries:Record<string,Payload>};
export function parseBundle(raw:unknown,contract:unknown):Bundle;
export function matchingRows(payload:Payload,filters:Record<string,string|number>,axes:string[]):Row[];
export function series(payload:Payload,filters:Record<string,string|number>,axis:string,metric:string):(Cell&{label:string})[];
export function retention(payload:Payload,region:string):(Cell&{date:string;age:number})[];
