// Generic discovery. Use only first-party pages or their explicitly linked public profiles.
const cheerio=require('cheerio');
const clean=s=>String(s||'').replace(/\s+/g,' ').trim();
const host=u=>u.hostname.replace(/^www\./,'');
function local(value,base){
 try{
 const u=new URL(value,base);
 if(u.protocol!=='https:'||u.port||u.username||u.password||!(host(u)===host(base)||host(u).endsWith('.'+host(base))))return;
 u.hash='';u.search='';return u.href
 }catch{}
}
function time(value){
 const t=Date.parse(value);return t<=Date.now()+60000&&t>946684800000?new Date(t).toISOString():null
}
function inspect([u,body],social){
 const $=cheerio.loadBuffer(body),profiles=new Set(),feeds=new Set(),blogs=new Set(),items=[],offers=new Set(),alternatives=[];
 const profile=v=>{
 try{
 const x=new URL(v,u);
 if(x.protocol!=='https:'||x.port||x.username||x.password||!social.test(x.hostname)||x.pathname==='/'||/\/(login|signup|share|sharer|intent|watch|post|posts|status|video|embed|reel|shorts|plugins|hashtag|feed)([/.]|$)/i.test(x.pathname))return;
 x.search='';x.hash='';profiles.add(x.href.replace(/\/$/,''))
 }catch{}
 };
 function story(url,title,date,summary='',topics=[]){
 const link=local(url,u),published_at=time(date);title=clean(title);
 if(!link||!published_at||title.length<5)return;
 items.push({url:link,title:title.slice(0,220),text:title.slice(0,220),summary:clean(summary).slice(0,260),published_at,exactTime:/[T ]\d{1,2}:\d\d/.test(date),topics,platform:'Blog',views:null})
 }
 function structured(o,depth=0){
 if(depth>6||!o||typeof o!=='object')return;
 if(Array.isArray(o))return o.slice(0,80).forEach(x=>structured(x,depth+1));
 if(/organization|corporation|business|website/i.test(o['@type']))[o.sameAs].flat().filter(Boolean).forEach(profile);
 if(/posting|article/i.test(o['@type']))story(o.url||o.mainEntityOfPage?.['@id']||u.href,o.headline||o.name,o.datePublished,o.description);
 for(const k of ['@graph','publisher','mainEntity','itemListElement','item'])structured(o[k],depth+1)
 }
 $('script[type="application/ld+json"]').each((_,e)=>{try{structured(JSON.parse($(e).text()))}catch{}});
 $('link[type*="rss"],link[type*="atom"]').each((_,e)=>{const x=local($(e).attr('href'),u);if(x&&!/comment/i.test(x))feeds.add(x)});
 $('a[href]').each((_,el)=>{
 const a=$(el),v=a.attr('href'),label=clean(a.text()||a.attr('aria-label')),url=local(v,u);
 profile(v);
 if(!url)return;
 if(/\/(feed|rss|atom)(\.xml)?\/?$/i.test(url)&&!/comment/i.test(url))feeds.add(url);
 if(/\/(blog|news|stories|updates|press|insights|articles|resources|journal|newsroom|changelog)\/?$/i.test(url))blogs.add(url);
 if(/\/(vs|compare|alternatives|comparison|competitors)\//i.test(url)&&label.length>2&&label.length<90)alternatives.push({label,url});
 if(a.closest('nav,header,main,section,[role="navigation"]').length&&label.length>3&&label.length<46&&!/^(log in|sign in|home|contact|about|learn more|read more|get started|download|privacy|terms|careers|support|blog|company|help|legal|open menu)/i.test(label))offers.add(label)
 });
 $('article,time,[itemprop="datePublished"],.post-date,.entry-date,[class*="blog-card"],[class*="post-card"]').slice(0,100).each((_,el)=>{
 const e=$(el),box=e.closest('article,li,[class*="card"],[class*="post-item"],[class*="blog-item"],a[href]');
 const card=box.length?box:e.parent().parent();
 const a=card.is('a')?card:card.find('h2 a,h3 a,h4 a,a[rel=bookmark]').first();
 const title=clean(card.find('h1,h2,h3,h4').first().text()||a.text());
 const t=card.find('time,.post-date,.entry-date,[itemprop=datePublished]').first();
 const value=t.attr('datetime')||t.attr('content')||t.text()||clean(card.text()).match(/\b(?:[A-Z][a-z]+ \d{1,2},? \d{4}|\d{1,2} [A-Z][a-z]+ \d{4})\b/)?.[0];
 story(a.attr('href')||card.find('a[href]').first().attr('href'),title,value)
 });
 return {profiles:[...profiles].slice(0,16),feeds:[...feeds],blogs:[...blogs],items,offers:[...offers].slice(0,30),alternatives:alternatives.slice(0,8)}
}
function feedItems(body,base){
 const $=cheerio.load(body.toString(),{xmlMode:true});
 return $('item,entry').slice(0,35).toArray().flatMap(node=>{
 const e=$(node),link=e.find('link[rel="alternate"],link:not([rel])').first();
 const url=local(link.attr('href')||link.text().trim(),base);
 const stamp=e.find('pubDate,published,dc\\:date').first().text(),published_at=time(stamp);
 const title=clean(e.find('title').text()).slice(0,220);
 if(!title||!url||!published_at)return [];
 const desc=cheerio.load(e.find('description,summary,content').first().text().slice(0,5000));
 desc('style,script').remove();
 const topics=e.find('category').toArray().map(x=>clean($(x).attr('term')||$(x).text()).slice(0,60)).filter(Boolean).slice(0,6);
 return [{url,title,text:title,summary:clean(desc.text()).slice(0,260),published_at,topics,platform:'Blog',views:null,exactTime:/\d{1,2}:\d\d/.test(stamp)}]
 })
}
async function publications(root,meta,get,signal){
 const blogs=[...new Set([...meta.blogs,root.origin+'/blog/'])].slice(0,2);
 const lists=await Promise.allSettled(blogs.filter(x=>x!==root.href).map(x=>get(x,signal).then(data=>{
 if(!local(data[0],root))throw Error();
 return inspect(data,require('./company').social)
 })));
 const sources=[meta,...lists.filter(x=>x.value).map(x=>x.value)];
 const links=[...new Set([...sources.flatMap(x=>x.feeds),...blogs.map(x=>x.replace(/\/?$/,'/feed/')),root.origin+'/feed/',root.origin+'/rss.xml'])].filter(x=>local(x,root)).slice(0,4);
 const feeds=await Promise.allSettled(links.map(async x=>{
 const [url,body]=await get(x,signal,2,true);
 if(!local(url,root))return [];
 return feedItems(body,root)
 }));
 const posts=[...feeds.flatMap(x=>x.value||[]),...sources.flatMap(x=>x.items)];
 return {posts:[...new Map(posts.reverse().map(x=>[x.url,x])).values()].sort((a,b)=>b.published_at.localeCompare(a.published_at)).slice(0,35),profiles:sources.flatMap(x=>x.profiles)}
}
async function youtube(url){
 const u=new URL(url);
 if(!/^(www\.)?youtube\.com$/.test(u.hostname)||u.protocol!=='https:'||u.username||u.password||u.port)throw Error();
 let id=u.pathname.match(/^\/channel\/(UC[\w-]{22})/)?.[1];
 const signal=AbortSignal.timeout(8000);
 if(!id){
 const page=await fetch(u.origin+u.pathname,{signal,redirect:'error'});
 if(!page.ok)throw Error();
 const html=await page.text();
 id=html.match(/(?:feeds\/videos\.xml\?channel_id=|"externalId":\s*"|itemprop="channelId" content=")(UC[\w-]{22})/)?.[1]
 }
 if(!id)throw Error();
 const res=await fetch('https://www.youtube.com/feeds/videos.xml?channel_id='+id,{signal,redirect:'error'});
 if(!res.ok)throw Error();
 const $=cheerio.load(await res.text(),{xmlMode:true});
 return $('entry').toArray().flatMap(el=>{
 const e=$(el),url=e.find('link').attr('href'),published_at=time(e.find('published').text()),title=clean(e.find('title').first().text()),views=e.find('media\\:statistics').attr('views');
 if(!published_at||!/^https:\/\/www\.youtube\.com\/(watch\?v=|shorts\/)/.test(url))return [];
 return [{title,text:title,brand:e.find('author name').text(),platform:'YouTube',published_at,url,views:views&&Number.isFinite(+views)?+views:null}]
 })
}
module.exports={inspect,publications,feedItems,youtube};
