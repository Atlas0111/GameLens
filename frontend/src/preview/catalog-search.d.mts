export type CatalogItem={id:string;title:string;description:string;metrics:string[];href:string};
export function matchesCatalog<T extends {id:string;title:string;description:string;metrics:string[]}>(items:T[],query:string):T[];
