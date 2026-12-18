// The same analysis is used for every workspace. No example data in a new one.
let sampleMode=!org&&activeId==='',reading=null,readMessage='',compareNetwork='';
function isNew(){return !org&&!sampleMode}
function welcome(){
 return `<section class="welcome"><div class="start-kicker">${glyph('grid')} Set up your workspace</div>
 <h1>Which company are you working on?</h1><p>Start with its website. Fieldwork looks for the company’s offer, public posts and social accounts. You can add a competitor now or later.</p>
 <form id="lookup" class="start-form"><label>Company website or public profile<input id="start-url" placeholder="https://yourcompany.com" required maxlength="500" inputmode="url" autocomplete="off"></label>
 <div><label>Competitor <small>Optional</small><input id="first-peer" placeholder="Website or social profile" maxlength="500"></label><label>What’s your goal?<select id="first-goal"><option>Explain the product</option><option>Start a discussion</option><option>Drive site visits</option></select></label></div>
 <button class="button primary" type="submit">Research company ${glyph('arrow')}</button><div id="lookup-msg" role="status"></div></form>
 <div class="start-steps">${[['link','Check sources','See what was found and which networks need access.'],['chart','Find an angle','Compare topics, publishing habits and gaps.'],['edit','Make a post','Preview, save or download. Connect Buffer only to publish.']].map(([k,h,p])=>`<div>${glyph(k)}<h3>${h}</h3><p>${p}</p></div>`).join('')}</div>
 <div class="actions"><button class="quiet" data-switch="">Explore a fictional workspace ↗</button><button class="quiet" data-edit-org="">Start without a website</button></div>
 <small>Use public URLs only. Research and drafts stay in this browser. Sources refresh every six hours while open and on return. Change this under Manage tracking.</small></section>`
}
const ignored=new Set(('how who why now and the can may get for are you our was has had his him her its their via per one two all new won top yet out off before day ago explained simple guide use any did does should could then here not must need best have over into will ways more next too behind about available every never always did just news tool take your know easy using beginners when like full step from would avoid for that these this there will about with from some what when where they your into five learn today more than just each only which have make start their here guide best week first using over time help need everything ways should were could would take while after before between other news blog story stories update updates simple also ready tips easy join read most right easily want many people year years been part latest site access build world find work company through know post posts really better every much whether business sign online click explore digital create things step steps').split(' '));
function terms(list,brandName=''){
 const counts=new Map(),skip=new Set(brandName.toLowerCase().split(/\W+/));
 list.forEach((p,i)=>{
 const words=(p.title||p.text||'').replace(/https?:\/\/\S+/g,'').match(/[\p{L}][\p{L}\p{N}-]{2,}/gu)||[];
 const phrases=Array.from((p.title||'').matchAll(/\b([\p{L}]{3,})\s+(?=([\p{L}]{3,})\b)/gu)).map(m=>[m[1],m[2]]).filter(pair=>pair.every(w=>!ignored.has(w.toLowerCase())&&!skip.has(w.toLowerCase()))).map(pair=>pair.join(' '));
 const tokens=[...(p.topics||[]),...phrases,...words];
 for(const t of tokens){
 const term=String(t).trim(),k=term.toLowerCase();
 if(term.length<3||term.length>38||ignored.has(k)||skip.has(k)||/^http|^www/.test(k))continue;
 if(!counts.has(k))counts.set(k,{label:term,key:k,items:new Set()});
 counts.get(k).items.add(i)
 }
 });
 return [...counts.values()].map(x=>({...x,n:x.items.size})).sort((a,b)=>b.n-a.n||Number(b.key.includes(' '))-Number(a.key.includes(' ')))
}
function rhythm(rows){
 const dated=rows.filter(x=>x.exactTime!==false&&/[T ]\d\d:\d\d/.test(x.published_at)&&Number.isFinite(Date.parse(x.published_at)));
 const slots=new Map(),week=new Array(7).fill(0);
 for(const p of dated){
 const d=new Date(p.published_at),slot=Math.floor(d.getHours()/3)*3;
 week[(d.getDay()+6)%7]++;slots.set(slot,(slots.get(slot)||0)+1)
 }
 const [hour,count]=[...slots].sort((a,b)=>b[1]-a[1])[0]||[];
 const fmt=h=>String(h%24).padStart(2,'0')+':00';
 return {hour,week,count,n:dated.length,window:dated.length>=4&&count>=2?fmt(hour)+'–'+fmt(hour+3):''}
}
function tagsFor(p,all){
 const explicit=[...new Set((p.text||'').match(/#[\p{L}\d_]+/gu)||[])];
 return [...new Set([...explicit,...terms([p],org?.name||'').sort((a,b)=>(all.find(t=>t.key===b.key)?.n||0)-(all.find(t=>t.key===a.key)?.n||0)).map(t=>'#'+t.label.replace(/[^\p{L}\d]/gu,'')).filter(t=>t.length>=4)])].slice(0,3)
}
function suggestion(o,p){
 const title=(p.title||p.text||'').split(/ [|–—] /)[0].replace(/https?:\/\/\S+/g,'').trim().slice(0,150);
 const detail=(p.summary||p.text||'').replace(/https?:\/\/\S+/g,'').split(/(?<=[.!?])\s+/).find(x=>x.length>25&&x.length<210&&!title.includes(x)&&!x.includes(title));
 const picks=terms([p],o.name);
 const topic=(picks.find(x=>x.key.includes(' '))||picks[0])?.label;
 const audience=o.audience?.trim();
 const end=o.goal==='Start a discussion'&&topic?'What’s the hardest part of '+topic+' for '+(audience||'you')+'?':o.goal==='Drive site visits'?(o.cta||'Read the full story'):'';
 return [title,detail,o.message&&detail!==o.message?o.message:'',end,p.url,topic?tagsFor(p,terms(o.posts,o.name)).join(' '):''].filter(Boolean).join('\n\n')
}
function companyInsight(data){
 const {posts,pages,r}=data;
 const all=posts.length?posts:pages,topics=terms(all,org.name);
 const recurring=topics.find(t=>t.n>=2&&t.key.includes(' '))||topics.find(t=>t.n>=2);
 const win=performanceLead(posts);
 const replies=posts.filter(p=>Number.isFinite(p.replies??p.comments)).sort((a,b)=>(b.replies??b.comments)-(a.replies??a.comments));
 const post=win?.post||(replies[0]&&(replies[0].replies??replies[0].comments)>0?replies[0]:all[recurring?.items.values().next().value??0]);
 const flow=rhythm(win?posts.filter(p=>p.platform===post.platform):posts);
 const evidence=briefEvidence(r,posts,org.name);
 const offer=org.message||evidence.text||'No company description found. Add an audience and product message to guide the drafts.';
 const countLabel=posts.length?'posts':'pages';
 return `<section class="fw-box strategy"><div><header><h2>${glyph('grid')}Company brief</h2><button class="quiet" data-edit-org="${org.id}">Edit</button></header>
 <p>${esc(offer)} ${!org.message&&evidence.url?articleLink(evidence.url,'Source'):''}</p><small>Goal · ${esc(org.goal||'Explain the product')}</small>${org.audience?`<small>Audience · ${esc(org.audience)}</small>`:''}
 <div class="topics">${evidence.offers.map(x=>`<span>${esc(x)}</span>`).join('')}</div>
 <button class="quiet" data-sources>${glyph('link')}Review ${allProfiles().length} social links & feeds ${glyph('arrow')}</button></div>
 <div><header><h2>${glyph('edit')}What to post next</h2><button class="quiet" data-compare>Compare ${glyph('arrow')}</button></header>
 ${post?`<p>${win?`This ${esc(post.platform)} post received <b>${num(win.value)} ${win.metric}</b>, ${win.ratio.toFixed(1)}× the median of ${win.n} comparable posts. ${win.idea}`:post===replies[0]&&(post.replies??post.comments)>0?`The most discussed post has ${num(post.replies??post.comments)} replies. Follow up with an answer to a reader question.`:recurring?`<b>${esc(recurring.label)}</b> appears in ${recurring.n} of ${all.length} ${countLabel}. Try a short explainer on one specific case.`:'Start with a walkthrough of this source. There is too little data to rank themes.'}</p>
 <strong>${articleLink(post.url,post.title||post.text)}</strong><small>Suggested tags · ${esc(tagsFor(post,topics).join(' ')||'No clear keywords')}</small>
 <div class="actions"><button class="button small primary" data-inspire="${esc(post.id)}">Create post ${glyph('arrow')}</button>${flow.window?`<small>${flow.count}/${flow.n} ${win?esc(post.platform):''} published ${flow.window} local</small>`:''}</div>`:'<p>Add a public feed or import a channel export to get a topic recommendation.</p><button class="button" data-sources>Set up sources</button>'}</div></section>`
}
function discussionBlock(rows){
 if(!rows.length)return '';
 return `<section class="fw-box public-talk"><header><h2>${glyph('chat')}Public discussion</h2><small>Hacker News · up to 30 recent shares</small></header>
 <p>${rows.length} links to ${esc(org.research.domain)} · ${num(rows.reduce((n,p)=>n+(p.comments||0),0))} comments. These include independent authors and are excluded from company activity.</p>${rows.slice().sort((a,b)=>b.comments-a.comments).slice(0,4).map(x=>`<div>${articleLink(x.thread,x.title)}<small>${num(x.points)} points · ${num(x.comments)} comments</small></div>`).join('')}</section>`
}
function allProfiles(o=org){
 const map=new Map();
 for(const link of [...(o.research?.profiles||[]),...(o.extra||[])]){
 try{
 const u=new URL(link),h=u.hostname.replace(/^www\./,'').replace(/^twitter\.com$/,'x.com');
 const path=u.pathname.replace(/\/$/,'').replace(h==='youtube.com'?/^\/(c|user)\//:/^$/,'/');
 const key=h+(/^(facebook|instagram|x|youtube)\.com$/.test(h)&&!path.startsWith('/channel/')?path.toLowerCase():path)+u.search;
 if(!map.has(key)||o.extra?.includes(link)||link.includes('/c/')||u.hostname==='x.com')map.set(key,link)
 }catch{}
 }
 return [...map.values()]
}
function readable(url){try{const u=new URL(url);return /(^|\.)(bsky\.app|mastodon\.social|youtube\.com|medium\.com)$/.test(u.hostname)}catch{return false}}
function webURL(x){try{const u=new URL(/^https?:\/\//i.test(x)?x:'https://'+x);if(u.username||u.password||u.port||!u.hostname.includes('.')||!/^https?:$/.test(u.protocol))return '';u.protocol='https:';return u.href}catch{return ''}}
async function readSource(url){
 const res=await fetch('/api/research',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url}),signal:AbortSignal.timeout(23000)});
 if(!res.ok)throw Error('Source unavailable');
 return res.json()
}
function upsertPosts(o,posts){
 for(const p of posts){
 const old=o.posts.find(x=>x.url===p.url);
 if(old&&!old.collectedFromLink)continue;
 const row={...p,id:'link:'+p.url,collectedFromLink:true,collected_at:new Date().toISOString()};
 if(old){for(const k of ['likes','replies','views','reposts'])if(row[k]==null)delete row[k];Object.assign(old,row)}
 else o.posts.push(row)
 }
}
async function readChannels(o){
 const links=allProfiles(o).filter(x=>readable(x)||o.extra?.includes(x)).slice(0,6);
 o.health||={};
 await Promise.all(links.map(async url=>{
 try{
 const data=await readSource(url),items=data.posts||data.articles||[];
 o.health[url]=items.length?items.length+' items':'No dated posts';upsertPosts(o,items)
 }catch{o.health[url]='Could not read'}
 }))
}
function updateRead(text){
 readMessage=text;
 document.querySelectorAll('[data-read-status]').forEach(el=>{el.textContent=text})
}
async function scan(o,refresh=false){
 if(!o||reading===o.id){if(reading)toast('Source check in progress.');return}
 const token=o.id;reading=token;
 const current=()=>org===o&&reading===token;
 const original=o.research,source=original?.input;
 let failed=false;
 updateRead(refresh?'Refreshing website and channels…':'Checking public channels and possible competitors…');
 try{
 if(refresh&&source){
 try{
 const data=await readSource(source);if(!current())return;
 const next={...data,input:source};
 if(!next.pages?.length&&original.pages?.length)next.pages=original.pages;
 if(!next.profiles?.length&&original.profiles?.length)next.profiles=original.profiles;
 o.research=next;upsertPosts(o,[...(next.posts||[]),...(next.articles||[])])
 }catch{failed=true}
 }
 const domain=o.research?.domain;
 const peerSearch=domain&&!o.directoryAt?fetch('/api/peers?domain='+encodeURIComponent(domain),{signal:AbortSignal.timeout(15000)}).then(r=>r.json()).then(x=>{if(x.peers){o.suggestions=x.peers;o.directoryAt=Date.now()}}).catch(()=>{}):Promise.resolve();
 await Promise.all([peerSearch,readChannels(o),refreshOwned(o),...(o.peers||[]).map(async peer=>{
 try{
 const data=await readSource(peer.input);
 const copy={...peer,research:data,posts:peer.posts||[]};upsertPosts(copy,[...(data.posts||[]),...(data.articles||[])]);await readChannels(copy);
 peer.name=data.name||data.posts?.[0]?.brand||peer.name;peer.posts=copy.posts;peer.at=data.at;peer.error=false;
 peer.headline=data.pages?.[0]?.headline||data.pages?.[0]?.description
 }catch{peer.error=true}
 })]);
 if(!current())return;
 o.attempted=Date.now();if(!failed)o.lastCheck=Date.now();
 if(!persistOrgs()){updateRead('Storage full. Refresh could not be saved.');return}
 if(report===original)report=o.research;
 updateRead(failed?'Website unavailable. Previous results kept.':'Last checked '+new Date().toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}));
 await load(view==='research'&&!$('#modal').open&&document.activeElement?.closest('form')==null);
 }finally{if(reading===token)reading=null}
}
function watch(){
 const o=org;if(!o||document.hidden||reading||o.refresh===false||(!o.research&&!o.peers?.length&&!o.extra?.length)||Date.now()-(o.attempted||o.lastCheck||0)<6*3600000||$('#modal').open)return;
 scan(o,true)
}
function sourceManager(){
 const r=org.research||{};
 openModal(modalHead('Sources & tracking',esc(org.name))+`<div class="tracking">
 <h3>Company website</h3>${r.input?articleLink(webURL(r.input),r.input):'<button class="button" data-attach-site>Add company website</button>'}
 <label><input type="checkbox" id="refresh-track" ${org.refresh!==false?'checked':''}> Check every six hours while Fieldwork is open and on return</label>
 <p>${esc(org.lastCheck?'Last check · '+new Date(org.lastCheck).toLocaleString():'Checks run in this browser.')} Refreshing keeps your drafts and earlier observations.</p>
 <h3>Social profiles and publications</h3>
 ${allProfiles().map((u,i)=>`<div class="source-status">${articleLink(u,new URL(u).hostname.replace(/^www\./,'')+new URL(u).pathname)}<small>${esc(org.health?.[u]||(readable(u)?'Check public feed':'Link only · needs account data'))}</small>${org.extra?.includes(u)?`<button class="quiet" data-drop-link="${i}">Remove</button>`:''}</div>`).join('')||'<p>No social links detected. Add one below.</p>'}
 <form id="add-feed"><label>Link a profile, blog or supported post<input required placeholder="Public URL" maxlength="500"></label><button class="button">Add source</button></form>
 <p>We check public RSS, Atom, YouTube channels, Bluesky and mastodon.social. Some platforms require permission. Connect Buffer for recent sent posts or import a spreadsheet for historical metrics.</p>
 <div class="actions"><button class="button" data-bulk>Import posts</button><button class="button" data-connect>Connect accounts</button><button class="button primary" data-rescan>Check now</button></div></div>`);
 $('#refresh-track').onchange=e=>{org.refresh=e.target.checked;persistOrgs()};
 $('#add-feed').onsubmit=e=>{
 e.preventDefault();e.stopPropagation();const url=webURL(e.target.querySelector('input').value.trim());
 if(!url)return toast('Enter a valid public URL',true);
 if(reading)return toast('Wait for the current check to finish.');
 org.extra=[...new Set([...(org.extra||[]),url])];persistOrgs();$('#modal').close();scan(org)
 }
}
function peerPanel(){
 const own=org.posts.filter(p=>p.collectedFromLink||p.brand===org.name);
 const peers=[{name:org.name,posts:own},...(org.peers||[])];
 for(const p of org.posts.filter(p=>!p.collectedFromLink&&p.brand!==org.name)){
 let peer=peers.find(x=>x.name===p.brand&&x.imported);if(!peer){peer={name:p.brand,imported:true,posts:[]};peers.push(peer)}peer.posts.push(p)
 }
 const recent=p=>Date.parse(p.published_at)>=Date.now()-days*dayMs;
 const nets=[...new Set(peers.flatMap(x=>x.posts.filter(recent).map(p=>p.platform)))];
 if(!nets.includes(compareNetwork))compareNetwork='';
 const entries=peers.map(x=>{
 const posts=x.posts.filter(p=>recent(p)&&(!compareNetwork||p.platform===compareNetwork));
 return {...x,posts,rhythm:rhythm(posts),topics:terms(posts,x.name)}
 });
 const top=entries[0],peak=Math.max(1,...entries.flatMap(e=>e.rhythm.week));
 const gaps=entries.slice(1).flatMap(p=>p.topics.filter(t=>t.n>=2&&!top.topics.some(x=>x.key===t.key)).map(t=>({...t,peer:p}))).sort((a,b)=>b.n-a.n||Number(b.key.includes(' '))-Number(a.key.includes(' ')));
 const gap=top.posts.length&&(gaps.find(t=>t.key.includes(' '))||gaps[0]);
 const choices=(org.suggestions||[]).filter(x=>!peers.some(p=>p.input===x.url));
 return heading('','Competitor comparison','Only posts attributed to each source are counted. Times use '+esc(Intl.DateTimeFormat().resolvedOptions().timeZone)+'.','<button class="button" data-flow="overview">Dashboard</button><button class="button" data-sources>Sources</button>')+`<div class="research-stack">
 <section class="fw-box tracking"><header><h2>Track another company</h2><button class="quiet" data-rescan>${glyph('refresh')} Check now</button></header>
 <form id="peer-form"><input required maxlength="500" placeholder="Competitor website or public profile" aria-label="Competitor URL"><button class="button primary">Track company</button></form>
 <small data-read-status role="status">${esc(readMessage)}</small>
 ${choices.length?'<small>Possible peers from public records. Check their product fit before tracking.</small>':''}${choices.map((x,i)=>`<div class="source-status"><strong>${esc(x.name)}</strong>${articleLink(x.source,x.reason)} ${articleLink(x.basis,'Your record')}<button class="button small" data-track="${esc(x.url)}">Track</button></div>`).join('')||(!org.peers?.length?'<p>Suggestions require a matching public company record with a shared industry or product. You can also paste a competitor link above. Fieldwork collects its posts for you.</p>':'')}
 ${(org.research?.alternatives||[]).map(x=>articleLink(x.url,x.label)).join(' · ')}</section>
 <div class="actions"><select id="filter-days" aria-label="Reporting period">${[30,90,180,365].map(n=>`<option value="${n}" ${days===n?'selected':''}>Last ${n} days</option>`).join('')}</select><select id="peer-channel" aria-label="Compare by channel"><option value="">All publications</option>${nets.map(n=>`<option ${n===compareNetwork?'selected':''}>${esc(n)}</option>`).join('')}</select><button class="quiet" data-sub="benchmark">Compare individual posts ↗</button></div>
 ${gap?`<section class="fw-box highlight"><h2>Topic to test · ${esc(gap.label)}</h2><p>${esc(gap.peer.name)} mentioned this in ${gap.n} of ${gap.peer.posts.length} sampled posts. None of your ${top.posts.length} sampled titles or topic tags included it. Check the fit with your audience before drafting.</p>${articleLink(gap.peer.posts[[...gap.items][0]].url,'See example')} <button class="button small" data-gap="${esc(gap.label)}">Draft an angle</button></section>`:''}
 <div class="peer-grid">${entries.map((x,i)=>`<section class="fw-box peer"><header><h2>${esc(x.name)}</h2>${i&&x.input?`<button class="quiet" data-untrack="${i-1}">Stop tracking</button>`:'<small>'+(!i?'Your company':'Imported')+'</small>'}</header>
 ${x.input?articleLink(x.input,new URL(x.input).hostname):''}<p>${esc(x.error?'Public source unavailable. Showing saved observations.':x.headline||'')}</p>
 <strong>${x.posts.length} dated posts</strong>${compareCount(x.posts)}<small>${x.rhythm.window?x.rhythm.count+' of '+x.rhythm.n+' timed posts appeared between '+x.rhythm.window:'No recurring time window established'}</small>
 <div class="weekday-chart">${x.rhythm.week.map((n,j)=>`<span><b>${n}</b><i style="height:${n/peak*55}px"></i>${'MTWTFSS'[j]}</span>`).join('')}</div>
 <p>${x.rhythm.window?'Test this window against another time on the same channel. This describes cadence, not reach.':'At least four timestamped posts and a repeated window are needed. Date-only records are excluded.'}</p>
 <div class="topics">${x.topics.slice(0,5).map(t=>`<span>${esc(t.label)} · ${t.n}</span>`).join('')}</div>
 ${x.posts.slice().sort((a,b)=>Date.parse(b.published_at)-Date.parse(a.published_at)).slice(0,4).map(p=>`<div><small>${esc(p.platform)} · ${date(p.published_at)}</small>${articleLink(p.url,p.title)}</div>`).join('')}</section>`).join('')}</div></div>`
}
function addPeer(raw){
 const input=webURL(raw);
 if(!input||input===webURL(org.research?.input||''))return toast('Use a different company’s public website or profile.',true);
 if(reading)return toast('A source check is in progress. Try again when it finishes.');
 org.peers||=[];
 if(org.peers.some(p=>p.input===input))return toast('Already tracking this company.');
 org.peers.push({input,name:new URL(input).hostname,posts:[]});persistOrgs();draw();scan(org)
}
document.addEventListener('submit',e=>{
 if(e.target.id==='peer-form'){e.preventDefault();e.stopImmediatePropagation();addPeer(e.target.querySelector('input').value.trim())}
},true);
document.addEventListener('change',e=>{if(e.target.id==='peer-channel'){compareNetwork=e.target.value;draw()}});
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return;const d=b.dataset;
 if('sources'in d)sourceManager();
 if('rescan'in d){$('#modal').close();scan(org,true)}
 if('track'in d)addPeer(d.track);
 if('untrack'in d){org.peers.splice(+d.untrack,1);persistOrgs();draw()}
 if('dropLink'in d){const u=allProfiles()[+d.dropLink];org.extra=org.extra.filter(x=>x!==u);persistOrgs();sourceManager()}
 if('attachSite'in d){attachTo=org.id;$('#modal').close();view='research';sub='lookup';report=null;draw();$('#lookup input').focus()}
 if('inspire'in d){const p=sourceCards(org).concat(org.posts).find(x=>x.id===d.inspire);if(p)composePost(null,p)}
 if('gap'in d)composePost(null,null,'What does '+d.gap+' mean for '+(org.audience||'our customers')+'?')
});
setInterval(watch,60000);
document.addEventListener('visibilitychange',watch);

function median(a){
 const s=[...a].sort((a,b)=>a-b),i=s.length>>1;
 return s.length?(s[i]+s[(s.length-1)>>1])/2:null
}
function performanceLead(posts){
 const options=[];
 const group=p=>{
 const age=(Date.now()-Date.parse(p.published_at))/86400000;
 return [p.platform,p.brand,p.url?.includes('/shorts/')?'short':'standard',age<3?0:age<14?1:age<60?2:3].join('|')
 };
 for(const metric of ['replies','views','reactions','likes']){
 const val=p=>metric==='replies'?p.replies??p.comments:p[metric];
 const groups=new Map();
 for(const p of posts)if(Number.isFinite(val(p))&&Date.parse(p.published_at)<=Date.now()){
 const key=group(p);if(!groups.has(key))groups.set(key,[]);groups.get(key).push(p)
 }
 for(const groupPosts of groups.values()){
 if(groupPosts.length<4)continue;
 groupPosts.sort((a,b)=>val(b)-val(a));
 const [post,...rest]=groupPosts,base=median(rest.map(val));
 if(!base||val(post)/base<1.2)continue;
 const idea=metric==='replies'?'Try a reply post addressing one common question.':post.url?.includes('/shorts/')?'Test a second short with a different opening.':'Test the same topic with a worked example.';
 options.push({post,value:val(post),ratio:val(post)/base,n:rest.length,metric,idea,base})
 }
 }
 return options.sort((a,b)=>b.ratio-a.ratio)[0]
}
function compareCount(posts){
 const byChannel=[...new Set(posts.map(p=>p.platform))];
 return byChannel.map(n=>{
 const items=posts.filter(p=>p.platform===n),values=items.map(p=>p.views).filter(Number.isFinite);
 return `<small>${esc(n)} · ${items.length} posts${values.length?' · '+num(median(values))+' median views ('+values.length+' measured)':''}</small>`
 }).join('')
}
function suggestedTests(posts){
 const signals=[...new Set(posts.map(p=>p.platform))].map(n=>{
 const list=posts.filter(p=>p.platform===n);
 const topic=terms(list,org.name).find(t=>t.n>1),flow=rhythm(list);
 const used={};
 for(const p of list)for(const tag of new Set((p.text||'').match(/#[\p{L}\d_]+/gu)||[]))used[tag]=(used[tag]||0)+1;
 const tags=Object.entries(used).sort((a,b)=>b[1]-a[1]).slice(0,4);
 if(!topic&&!tags.length&&!flow.window)return '';
 const sample=list[topic?[...topic.items][0]:0];
 const alt=flow.window?String((flow.hour+6)%24).padStart(2,'0')+':00':'';
 return `<article><header><h3>${esc(n)} · ${list.length} posts</h3><button class="quiet" data-inspire="${esc(sample.id)}">Create post ${glyph('arrow')}</button></header>
 ${topic?`<p><b>${esc(topic.label)}</b> appears in ${topic.n} of ${list.length} posts. ${articleLink(sample.url,'Check the example')}</p>`:''}
 ${flow.window?`<p>${flow.count} of ${flow.n} timed posts went out at ${flow.window}. Try one at ${alt} with the same topic and format, then compare results at the same age.</p>`:''}
 ${tags.length?`<small>Observed tags · ${tags.map(([tag,k])=>esc(tag)+' × '+k).join(' · ')}</small>`:`<small>Tags to test · ${esc(tagsFor(sample,terms(list,org.name)).join(' ')||'Insufficient text')}</small>`}</article>`
 }).join('');
 if(!signals)return '';
 return `<section class="fw-box tests-panel"><header><h2>${glyph('chart')}Channel experiments</h2><small>${esc(Intl.DateTimeFormat().resolvedOptions().timeZone)}</small></header><div>${signals}</div><small>Times describe the observed sample. Suggested tags come from source keywords. Performance comparisons use the same brand, channel, short-form flag and post age group.</small></section>`
}

function briefEvidence(r,posts,name){
 const pages=r.pages||[],words=terms(posts,name);
 const generic=/^(?:home|products?|solutions?|resources?|pricing|contact us|plans|company|help|support|developers?|customers?|industries|partners?|enterprise|features|platforms?|about us|start now|news|newsroom|explore|documentation|articles|contact sales|for business|overview|menu|services|all products|careers|benefits|use cases|see all|security & privacy|terms and conditions)$/i;
 const offers=[...new Set((r.offers||[]).map(x=>x.trim()).filter(x=>!generic.test(x)&&!/^https|^\d|^all |^view |^see |^sign |^log /i.test(x)))];
 const ranked=pages.flatMap(p=>[p.description,p.headline].filter(Boolean).map(text=>{
 const match=words.slice(0,20).filter(x=>text.toLowerCase().includes(x.key)).length;
 const specific=offers.filter(x=>text.toLowerCase().includes(x.toLowerCase())).length;
 const score=Math.min(5,text.length/28)+Math.min(5,match)+Math.min(4,specific*2)+Math.min(3,(text.match(/,/g)||[]).length)
 +(/\/(products?|services|solutions|features)\/?$/i.test(p.url)?2:0)
 -(/^(welcome|home|about us|discover the future)|on a mission|next generation|world['’]s (first|best)/i.test(text)?6:0)
 -(/\/(prices?|pricing|contact|login)\b/.test(p.url)?4:0);
 return {text,url:p.url,score}
 })).sort((a,b)=>b.score-a.score);
 const best=ranked[0];
 const fallback=words.filter(w=>w.n>1&&!generic.test(w.label)).slice(0,3);
 const text=best?.text||(fallback.length?'Recent publications cover '+fallback.map(t=>t.label).join(', ')+'.':offers.slice(0,5).join(' · '));
 const chips=offers.length?offers:terms(pages.map(x=>({title:[x.description,...(x.headings||[])].join(' ')})),name).filter(x=>x.n>=2&&!generic.test(x.label)).map(x=>x.label);
 return {text,url:best?.url,offers:chips.slice(0,4)}
}
