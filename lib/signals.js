const mediumHost=h=>h==='medium.com'||h.endsWith('.medium.com');
function feedFor(u){
 if(!mediumHost(u.hostname))return null;
 if(u.hostname!=='medium.com'&&u.hostname!=='www.medium.com')return u.origin+'/feed';
 let [p,q]=u.pathname.split('/').filter(Boolean);
 if(p==='feed')p=q;
 if(!p)p='blog';
 if(!/^@?[a-z0-9_-]+$/i.test(p)||p==='tag'||p==='p')return null;
 return 'https://medium.com/feed/'+p
}
async function medium(u){
 const url=feedFor(u);
 if(!url)return [];
 const r=await fetch(url,{signal:AbortSignal.timeout(7000),redirect:'error',headers:{Accept:'application/rss+xml,application/xml'}});
 if(!r.ok)throw Error();
 const $=require('cheerio').load(await r.text(),{xmlMode:true});
 const brand=$('channel>title').first().text().trim();
 return $('item').slice(0,15).toArray().flatMap(el=>{
  try{
   const e=$(el),link=new URL(e.find('link').text().trim());
   if(link.protocol!=='https:'||!mediumHost(link.hostname))return [];
   link.search='';link.hash='';
   const title=e.find('title').text().trim().slice(0,220);
   const encoded=e.children().filter((_,x)=>x.name==='content:encoded').text();
   const content=require('cheerio').load(encoded||'');
   const summary=content('p').toArray().map(x=>content(x).text().replace(/\s+/g,' ').trim()).find(t=>t.length>48)?.slice(0,270)||'';
   return [{summary,brand:brand||'Medium',platform:'Medium',url:link.href,title,text:title,published_at:new Date(e.find('pubDate').text()).toISOString(),topics:e.find('category').toArray().map(x=>$(x).text().trim()).slice(0,8),views:null}]
  }catch{return []}
 })
}
async function discussion(host){
 const params=new URLSearchParams({tags:'story',query:host,restrictSearchableAttributes:'url',hitsPerPage:'60',numericFilters:'created_at_i>'+Math.floor(Date.now()/1000-365*86400)});
 const r=await fetch('https://hn.algolia.com/api/v1/search_by_date?'+params,{signal:AbortSignal.timeout(6500),redirect:'error'});
 if(!r.ok)throw Error();
 const {hits}=await r.json();
 return hits.flatMap(x=>{
  try{
   const url=new URL(x.url);
   if(!['https:','http:'].includes(url.protocol)||!(url.hostname===host||url.hostname.endsWith('.'+host))||!/^\d+$/.test(x.objectID))return [];
   return [{title:String(x.title||url.pathname).slice(0,220),url:url.href,thread:'https://news.ycombinator.com/item?id='+x.objectID,points:x.points,comments:x.num_comments,date:x.created_at}]
  }catch{return []}
 }).slice(0,30)
}
async function investigate(u,company){
 const host=u.hostname.replace(/^www\./,'');
 const [site,stories,mentions]=await Promise.allSettled([company(u.href),medium(u),discussion(host)]);
 const articles=stories.value||[],discussions=mentions.value||[];
 if(!site.value&&!articles.length&&!discussions.length)throw Error();
 const result=site.value||{name:host,pages:[],profiles:[],at:new Date().toISOString()};
 result.domain=host;result.discussions=discussions;result.discussionStatus=mentions.status;
 result.articles=articles.length?articles:result.articles||[];result.mediumFeed=feedFor(u);
 if(result.mediumFeed)result.name=articles[0]?.brand?.replace(/ - Medium$/,'')||result.name;
 if(mediumHost(host))result.workspace=feedFor(u)||u.href;
 return result
}
module.exports={investigate,discussion,feedFor};
