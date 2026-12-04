export function matchesCatalog(items,query){
 const terms=query.trim().toLowerCase().split(/\s+/).filter(Boolean);
 return items.filter(item=>{const text=[item.id,item.title,item.description,...item.metrics].join(" ").toLowerCase();return terms.every(term=>text.includes(term))});
}
