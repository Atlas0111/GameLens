export type CasePanel={id:string;title:string;scope:string;unit:string;series:string[];rows:{label:string;values:(number|null)[]}[];note:string};
export function extended(raw:unknown):CasePanel[];
