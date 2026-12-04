export const caseScopes=["C01","C02","C03","C04","C05","C06","C07","C08","M12"];
export const pilotScopes=["M01","M02","M05"];
export function scope(search,key,allowed){
 try{
  const values=search.replace(/^\?/,"").split("&").filter(Boolean).map(pair=>{const i=pair.indexOf("=");return [decodeURIComponent((i<0?pair:pair.slice(0,i)).replace(/\+/g," ")),decodeURIComponent((i<0?"":pair.slice(i+1)).replace(/\+/g," "))]}).filter(p=>p[0]===key).map(p=>p[1]);
  return values.length===0?"ALL":values.length===1&&allowed.includes(values[0])?values[0]:null;
 }catch{return null}
}
