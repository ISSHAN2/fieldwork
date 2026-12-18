// Discover candidates from public company records. No company-specific overrides.
const normalize=h=>h.toLowerCase().replace(/^www\./,'');
const validHost=h=>typeof h==='string'&&h.length<200&&/^(?:[a-z0-9-]+\.)+[a-z]{2,}$/i.test(h);
function candidates(entities,domain){
 const claims=(e,k)=>(e.claims?.[k]||[]).map(x=>x.mainsnak?.datavalue?.value).map(v=>v?.id||v).filter(Boolean);
 const rows=Object.values(entities).flatMap(e=>{
 const name=e.labels?.en?.value;
 if(!name)return [];
 return claims(e,'P856').flatMap(x=>{
 try{
 const u=new URL(x),host=normalize(u.hostname);
 if(!/^https?:$/.test(u.protocol)||!validHost(host))return [];
 return [{name,domain:host,industry:claims(e,'P452'),product:claims(e,'P1056'),country:claims(e,'P17'),evidence:'https://www.wikidata.org/wiki/'+e.id}]
 }catch{return []}
 })
 });
 const own=rows.find(r=>r.domain===domain);if(!own)return [];
 const unique=new Map();
 for(const other of rows){
 if(other.evidence===own.evidence||other.domain===domain)continue;
 const shares=k=>other[k].some(id=>own[k].includes(id));
 if(!shares('industry')&&!shares('product'))continue;
 if(unique.has(other.evidence))continue;
 unique.set(other.evidence,{name:other.name,url:'https://'+other.domain,source:other.evidence,basis:own.evidence,reason:shares('product')?'Shared product category':'Shared industry',score:Number(shares('country'))+2*Number(shares('product'))})
 }
 return [...unique.values()].sort((a,b)=>b.score-a.score).slice(0,5)
}
async function discover(domain){
 const signal=AbortSignal.timeout(13000);
 const read=async(origin,params)=>{
 const response=await fetch('https://'+origin+'/w/api.php?'+new URLSearchParams({format:'json',...params}),{signal,redirect:'error',headers:{'User-Agent':'Fieldwork/1.0 (https://github.com/ISSHAN2/design-engineering)'}});
 if(!response.ok)throw Error();
 return response.json()
 };
 const key=domain.split('.')[0].replace(/-/g,' ');
 const wiki=p=>read('en.wikipedia.org',{action:'query',prop:'pageprops',ppprop:'wikibase_item',...p});
 const found=await wiki({generator:'search',gsrsearch:key,gsrlimit:4});
 const pages=Object.values(found.query?.pages||{}).sort((a,b)=>a.index-b.index);
 if(!pages.length)return [];
 const more=await wiki({generator:'links',titles:pages.slice(0,2).map(x=>x.title).join('|'),gpllimit:180,gplnamespace:0,redirects:1});
 const ids=[...new Set([...pages,...Object.values(more.query?.pages||{})].map(p=>p.pageprops?.wikibase_item).filter(x=>/^Q\d+$/.test(x)))].slice(0,95);
 if(!ids.length)return [];
 const groups=await Promise.all([ids.slice(0,48),ids.slice(48)].filter(x=>x.length).map(chunk=>read('www.wikidata.org',{action:'wbgetentities',props:'labels|claims',languages:'en',ids:chunk.join('|')})));
 return candidates(Object.assign({},...groups.map(g=>g.entities||{})),domain)
}
module.exports=async(req,res)=>{
 const domain=req.query?.domain;
 if(req.method!=='GET'||!validHost(domain))return res.status(400).json({error:'A public domain is required.'});
 try{
 const peers=await discover(normalize(domain));
 res.setHeader('Cache-Control','public, s-maxage=86400');return res.json({peers})
 }catch{return res.status(503).json({error:'The company directory did not respond.'})}
};
module.exports.candidates=candidates;
