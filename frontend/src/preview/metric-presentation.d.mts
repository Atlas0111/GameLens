import type {SnapshotRow} from './domain-snapshot.mjs';
export function formatMetric(value:number|null,state:string,unit:string):string;
export function filterMetrics(rows:SnapshotRow[],metadata:Record<string,{definition:string;mart:string}>,query:string,state:string,independentOnly:boolean):SnapshotRow[];
