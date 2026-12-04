import type {CasePanel} from './extended-case-model.mjs';
export type BridgePoint={label:string;from:number;to:number;delta:number};
import type {ProductEvidence} from './product-evidence.mjs';
export type CaseCharts={product:ProductEvidence|null;panels:CasePanel[];revenue:{status:string;points:BridgePoint[]};survival:{day:number;value:number;atRisk:number;events:number;censored:number}[];funnel:{step:string;completed:number;prior:number;rate:number|null}[];experiments:{id:string;metric:string;unit:string;displayUnit:string|null;effect:number|null;interval:[number,number]|null;status:string}[]};
export function parseCaseCharts(raw:unknown):CaseCharts;
