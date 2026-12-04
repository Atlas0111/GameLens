export function verifyModules(chunks:{modules:Record<string,{renderedLength:number}>}[]):void;
export function verifyFiles(files:Record<string,string>):void;
export function permittedModule(id:string):boolean;
export const expectedHeaders:string;
export const publicModules:string[];
