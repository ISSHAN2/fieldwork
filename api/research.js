const sky='https://public.api.bsky.app/xrpc/app.bsky.';
async function read(endpoint){
 const r=await fetch(endpoint,{redirect:'error',signal:AbortSignal.timeout(7000),headers:{Accept:'application/json'}});
 if(!r.ok)throw Error('Provider unavailable');
 return r.json()
}
function parseLink(input){
 if(typeof input!=='string'||input.length>500)return;
 let u;try{u=new URL(/^https?:\/\//i.test(input)?input:'https://'+input)}catch{return}
 if(u.username||u.password||u.port||!/^https?:$/.test(u.protocol))return;
 const h=u.hostname.replace(/^(www|m|mobile)\./,''),p=u.pathname.split('/').filter(Boolean);
 if(h==='bsky.app'&&p[0]==='profile'&&/^[a-z0-9.-]+$|^did:plc:[a-z0-9]+$/i.test(p[1]||'')&&(p.length===2||(p.length===4&&p[2]==='post'&&/^[a-z0-9]+$/i.test(p[3]))))return ['Bluesky',p[1],p[3]];
 if(['youtube.com','youtu.be'].includes(h)){
 if(h==='youtube.com'&&(/^@[\w.-]+$/.test(p[0])||['channel','user','c'].includes(p[0])&&/^[\w.-]+$/.test(p[1])))return ['YouTube channel','https://www.youtube.com/'+p.slice(0,p[0].startsWith('@')?1:2).join('/')];
 const id=h==='youtu.be'?p[0]:p[0]==='watch'?u.searchParams.get('v'):['shorts','embed','live'].includes(p[0])?p[1]:'';
 if(/^[\w-]{11}$/.test(id||''))return ['YouTube','https://www.youtube.com/watch?v='+id]
 }
 if(h==='vimeo.com'&&/^\d+$/.test(p[0]))return ['Vimeo','https://vimeo.com/'+p[0]];
 if(h==='mastodon.social'&&/^@[a-z0-9_]+$/i.test(p[0])&&(p.length===1||p.length===2&&/^\d+$/.test(p[1])))return ['Mastodon',p[0].slice(1),p[1]];
 if(h==='tiktok.com'&&/^@[\w.]+$/.test(p[0])&&p[1]==='video'&&/^\d+$/.test(p[2]))return ['TikTok','https://www.tiktok.com/'+p.slice(0,3).join('/')];
 if(['x.com','twitter.com'].includes(h)&&/^\w+$/.test(p[0])&&p[1]==='status'&&/^\d+$/.test(p[2]))return ['X','https://twitter.com/'+p[0]+'/status/'+p[2]];
}
async function research([platform,key,post]){
 if(platform==='YouTube channel')return require('../lib/collect').youtube(key);
 if(platform==='Bluesky'){
 const actor=encodeURIComponent(key);
 let items;
 if(post){
 const who=await read(sky+'actor.getProfile?actor='+actor);
 const uri='at://'+who.did+'/app.bsky.feed.post/'+post;
 items=(await read(sky+'feed.getPosts?uris='+encodeURIComponent(uri))).posts;
 }else{
 const result=await read(sky+'feed.getAuthorFeed?actor='+actor+'&filter=posts_no_replies&limit=50');
 items=result.feed.filter(x=>!x.reason&&!x.post.record.reply).map(x=>x.post);
 }
 return items.filter(x=>x.record.text?.trim()).slice(0,20).map(x=>({platform,brand:x.author.handle,title:x.record.text.slice(0,350),text:x.record.text.slice(0,1800),published_at:x.record.createdAt,url:'https://bsky.app/profile/'+encodeURIComponent(x.author.handle)+'/post/'+encodeURIComponent(x.uri.split('/').pop()),likes:x.likeCount,replies:x.replyCount,reposts:x.repostCount,views:null}))
 }
 if(platform==='Mastodon'){
 const root='https://mastodon.social/api/v1/';
 let rows;
 if(post)rows=[await read(root+'statuses/'+post)];
 else{
 const actor=await read(root+'accounts/lookup?acct='+encodeURIComponent(key));
 rows=await read(root+'accounts/'+encodeURIComponent(actor.id)+'/statuses?exclude_reblogs=true&exclude_replies=true&limit=20')
 }
 return rows.filter(r=>r.visibility==='public'&&!r.sensitive&&r.content&&r.account.acct.toLowerCase()===key.toLowerCase()).map(r=>{
 const text=r.content.replace(/<[^>]+>/g,' ').replace(/&amp;/g,'&').replace(/&#39;/g,"'").replace(/\s+/g,' ').trim();
 return {platform,brand:r.account.acct,title:text.slice(0,350),text:text.slice(0,1800),published_at:r.created_at,url:'https://mastodon.social/@'+key+'/'+encodeURIComponent(r.id),likes:r.favourites_count,replies:r.replies_count,reposts:r.reblogs_count,views:null}
 }).filter(r=>r.text)
 }
 const endpoint={Vimeo:'https://vimeo.com/api/oembed.json?url=',YouTube:'https://www.youtube.com/oembed?format=json&url=',TikTok:'https://www.tiktok.com/oembed?url=',X:'https://publish.twitter.com/oembed?omit_script=true&url='}[platform];
 const r=await read(endpoint+encodeURIComponent(key));
 const title=(platform==='X'?r.html?.match(/<p[^>]*>([\s\S]*?)<\/p>/)?.[1]?.replace(/<[^>]+>/g,' ').replace(/&amp;/g,'&').replace(/&#39;/g,"'"):r.title)?.trim();
 if(!title)return [];
 return [{platform,brand:r.author_name||platform,title:title.slice(0,350),text:title.slice(0,1800),url:key,views:null,published_at:null}]
}
module.exports=async(req,res)=>{
 if(req.method!=='POST')return res.status(405).json({error:'POST required'});
 const input=typeof req.body?.url==='string'?req.body.url.trim():'';
 const parts=parseLink(input);
 if(!parts&&input&&input.length<500){
 const {social,company}=require('../lib/company');
 try{
 const u=new URL(/^https?:\/\//i.test(input)?input:'https://'+input);
 if(!social.test(u.hostname)&&!u.username&&!u.password&&!u.port&&/^https?:$/.test(u.protocol)&&/^[a-z0-9.-]+\.[a-z]{2,}$/i.test(u.hostname)){
 u.protocol='https:';
 res.setHeader('Cache-Control','no-store');
 return res.json(await require('../lib/signals').investigate(u,company));
 }
 }catch{return res.status(422).json({error:'No public page could be read. Check the domain or try a public product page. Sign-in walls and JavaScript-only sites can block extraction.'})}
 }
 if(!parts)return res.status(400).json({error:'Try Bluesky or mastodon.social profiles, video links from Vimeo, YouTube or TikTok, or an X post. Instagram and LinkedIn require additional access. You can import their exported posts in an organization.'});
 try{
 const posts=await research(parts);if(!posts.length)throw Error();
 res.setHeader('Cache-Control','no-store');return res.json({posts,at:new Date().toISOString()})
 }catch{return res.status(422).json({error:parts[0]+' returned no readable public text. Check that the link opens without signing in, or try another source.'})}
};
module.exports.parseLink=parseLink;
module.exports.research=research;
