const https=require('node:https'),dns=require('node:dns').promises,ip=require('ipaddr.js'),cheerio=require('cheerio');
const social=/(^|\.)(linkedin\.com|facebook\.com|instagram\.com|tiktok\.com|youtube\.com|youtu\.be|x\.com|twitter\.com|bsky\.app|mastodon\.social|vimeo\.com|threads\.net|threads\.com|reddit\.com)$/i;
function valid(url){
 const u=new URL(url);
 if(u.protocol!=='https:'||u.port||u.username||u.password||social.test(u.hostname)||!/^([a-z0-9-]+\.)+[a-z]{2,63}$/i.test(u.hostname)||/\.(internal|localhost|local|test|invalid)$/.test(u.hostname))throw Error();
 u.search='';u.hash='';return u
}
async function get(url,signal,redirects=2,xml=false){
 const u=valid(url),ips=await dns.resolve4(u.hostname);
 if(!ips.length||ips.some(a=>ip.parse(a).range()!=='unicast'))throw Error();
 return new Promise((resolve,reject)=>{
 const req=https.get({hostname:ips[0],servername:u.hostname,path:u.pathname,agent:false,signal,headers:{Host:u.hostname,'User-Agent':'Fieldwork/1.0 (public company research)','Accept':xml?'application/rss+xml,application/atom+xml,application/xml,text/xml':'text/html','Accept-Encoding':'identity'}},res=>{
 res.on('error',reject);
 if([301,302,303,307,308].includes(res.statusCode)&&redirects&&res.headers.location){
 try{const next=new URL(res.headers.location,u);res.destroy();resolve(get(next,signal,redirects-1,xml))}catch(e){reject(e)}return}
 if(res.statusCode!==200||!(xml?/xml/i:/^text\/html/i).test(res.headers['content-type']||'')){res.destroy();reject(Error());return}
 const chunks=[];let size=0;
 res.on('data',x=>{size+=x.length;if(size>2500000){res.destroy();reject(Error());return}chunks.push(x)});
 res.on('end',()=>resolve([u,Buffer.concat(chunks)]))
 });req.on('error',reject)
 })
}
const clean=s=>(s||'').replace(/\s+/g,' ').trim().slice(0,250);
function parse([u,body]){
 const $=cheerio.loadBuffer(body);
 $('script,style,template,noscript,svg').remove();
 $('br').replaceWith(' ');
 $('h1 span,h2 span,h1 strong,h2 strong,h1 b,h2 b').each((_,el)=>{$(el).before(' ').after(' ')});
 const links=[],profiles=[],actions=new Set(),seen=new Set();
 $('a[href]').each((_,el)=>{
 let v;try{v=new URL($(el).attr('href'),u)}catch{return}
 if(v.protocol!=='https:'||v.username||v.password||v.port)return;
 v.hash='';v.search='';
 const label=clean($(el).text()||$(el).attr('aria-label'));
 if(social.test(v.hostname)&&v.pathname!=='/'&&!/(share|intent|login|signup|\/watch$|\/status\/|\/video\/|\/post\/|\/reel\/|\/shorts\/|\/embed\/)/i.test(v.pathname))profiles.push(v.href);
 if(/^(get started|start|book|try|join|request|sign up|buy|contact|talk to|download|shop|schedule|see plans)\b/i.test(label)&&label.length<65)actions.add(label);
 if(v.origin===u.origin&&v.pathname!==u.pathname&&/\/(pricing|features|products?|solutions|about|customers|services)(\/|$|-)/i.test(v.pathname)&&!seen.has(v.href)){links.push(v.href);seen.add(v.href)}
 });
 const headings=$('h1,h2').toArray().map(el=>clean($(el).text())).filter(Boolean);
 return {url:u.href,title:clean($('title').first().text()),name:clean($('meta[property="og:site_name"]').attr('content')).split(/: | \| /)[0]||u.hostname.replace(/^www\./,''),headline:clean($('h1').first().text())||headings[0],description:clean($('meta[name="description"]').attr('content')||$('meta[property="og:description"]').attr('content')||$('main p').first().text()),headings:[...new Set(headings)].slice(0,7),actions:[...actions].slice(0,5),profiles:[...new Set(profiles)].slice(0,12),links}
}
async function company(input){
 const signal=AbortSignal.timeout(10500);
 const collect=require('./collect');
 const data=await get(input,signal),page=parse(data),meta=collect.inspect(data,social);
 const publication=collect.publications(data[0],meta,get,signal).catch(()=>({posts:[],profiles:[]}));
 page.profiles=[...new Set([...page.profiles,...meta.profiles])];
 const links=page.links.sort((a,b)=>Number(b.includes('/pricing'))-Number(a.includes('/pricing'))).slice(0,4);
 const extra=await Promise.allSettled(links.map(async url=>parse(await get(url,signal,1))));
 const pages=[page,...extra.filter(x=>x.status==='fulfilled').map(x=>x.value).filter(x=>new URL(x.url).origin===new URL(page.url).origin)].filter(p=>p.headline||p.description);
 const owned=await publication;
 if(!pages.length&&!owned.posts.length&&!page.profiles.length)throw Error();
 const profiles=[...new Set([...page.profiles,...pages.flatMap(x=>x.profiles),...owned.profiles])].slice(0,18);
 return {name:page.name,pages:pages.map(({links,...rest})=>rest),profiles,offers:meta.offers,alternatives:meta.alternatives,articles:owned.posts.map(x=>({...x,brand:page.name})),at:new Date().toISOString()}
}
module.exports={company,parse,valid,social};
