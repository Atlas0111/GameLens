export type ProductEvidence={population:number;outcomes:{label:string;count:number}[];difficulty:{level:string;version:string;starts:number;terminal:number;wins:number;fails:number;abandons:number;win_rate:number|null;fail_rate:number|null;abandon_rate:number|null}[];metrics:Record<string,number|null>};
export function product(raw:unknown,funnel:{prior:number;completed:number}[]):ProductEvidence;
