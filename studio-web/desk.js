let attachTo='',runId=0,report=null,sortSignal='replies',focusWord='';
function historyKey(){return 'fieldwork-links-'+(org?.id||'personal')}
function reports(){try{return JSON.parse(localStorage.getItem(historyKey())||'[]')}catch{return []}}
function desk(){
 const recent=reports();
 return `<div class="desk ${report?'reading':''}">
 <section class="search-desk">
 <div class="intro"><h1>Research a company</h1><p>Start with a website, social profile or individual post.</p></div>
 <form id="lookup"><svg viewBox="0 0 24 24" width="21" height="21" stroke="currentColor" stroke-width="1.8" fill="none" aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg><input type="text" maxlength="500" inputmode="url" aria-label="Website or social link" autocomplete="off" required placeholder="Company website or social link" value="${esc(report?.input||'')}"><button type="submit">Research ↗</button></form>
 <div id="lookup-msg" role="status"></div>
 <details class="support"><summary>Supported links</summary>Public websites · Medium feeds · domain links shared on Hacker News · Bluesky and mastodon.social profiles or posts · YouTube and Vimeo video titles · TikTok video captions · X posts when available. Instagram and LinkedIn links found on websites open externally. Public sources may limit access.</details>
 </section>
 ${report?renderReport():`<section class="recent"><h2>${recent.length?'Recent research':'Where to start'}</h2>${recent.length?recent.map((r,i)=>`<button data-recall="${i}"><strong>${esc(r.name||r.posts[0].brand)}</strong><span>${r.pages?r.pages.length+' pages':r.posts.length+' posts'} · ${date(r.at)}</span>↗</button>`).join(''):`<button data-run="https://buffer.com"><strong>Explore a company website</strong><span>Read its offer, pricing and calls to action</span>↗</button><button data-run="https://bsky.app/profile/bsky.app"><strong>Analyze a public feed</strong><span>Find recurring topics and posts that drew replies</span>↗</button>`}</section>`}
 </div>`
}
function articleLink(url,label){return `<a href="${esc(url)}" target="_blank" rel="noreferrer">${esc(label)} ↗</a>`}
function renderReport(){
 const r=report;
 const head=`<div class="handoff"><strong>Saved to ${esc(org?.name)}</strong><button data-flow="overview">View dashboard ↗</button><button data-flow="studio">Review drafts ↗</button></div><header class="result-top"><button data-back>← Research</button><span>Retrieved ${date(r.at)}</span><button data-run="${esc(r.input)}">Refresh</button></header>`;
 if(r.pages){
 const lead=r.pages[0]||{title:r.articles?.[0]?.title||'Public discussion of links to this domain'},ctas=[...new Set(r.pages.flatMap(p=>p.actions))];
 return head+`<section class="readout"><div><small>${r.pages.length} website pages · ${r.articles?.length||0} articles · ${r.discussions?.length||0} discussions</small><h1>${esc(r.name)}</h1><p>${esc(lead.headline||lead.title)}</p></div><aside><h3>Calls to action</h3>${ctas.slice(0,4).map(x=>`<p>${esc(x)}</p>`).join('')||'None found in page links'}</aside></section>
 <div id="connected-feed" aria-live="polite">${feedPreview(r)}</div>
 ${r.articles?.length?`<section class="research-list"><h2>Latest articles</h2>${r.articles.map(p=>`<article><small>${date(p.published_at)} · ${esc(p.topics.join(' · '))}</small><h3>${articleLink(p.url,p.title)}</h3><p>${esc(p.summary)}</p><button data-write="${esc('link:'+p.url)}">Draft from article ↗</button></article>`).join('')}</section>`:''}
 ${r.discussions?.length?`<section class="research-list"><h2>Most discussed domain links</h2><p>Hacker News submissions can include independent writers.</p>${[...r.discussions].sort((a,b)=>b.comments-a.comments).slice(0,5).map(p=>`<article>${articleLink(p.thread,p.title)}<p>${num(p.comments)} comments · ${num(p.points)} points</p></article>`).join('')}</section>`:''}
 <section class="research-list">${r.pages.length?'<h2>Company pages</h2>':''}${r.pages.map((p,i)=>`<article><h3>${articleLink(p.url,p.title||p.headline||p.url)}</h3><p>${esc(p.description||p.headline)}</p><details><summary>Headings and actions</summary>${[...p.headings,...p.actions].map(x=>'<p>'+esc(x)+'</p>').join('')}</details><button data-write="page-${i}">Write from this page ↗</button></article>`).join('')}</section>
 ${allProfiles().length?`<section class="recent"><h2>Social links found</h2>${allProfiles().map(url=>`<div class="profile-line">${articleLink(url,new URL(url).hostname+new URL(url).pathname)}${/^(bsky\.app\/profile\/|mastodon\.social\/@)/.test(url.slice(8))?`<button data-run="${esc(url)}">Analyze feed</button>`:''}</div>`).join('')}</section>`:''}`
 }
 const posts=r.posts,measured=posts.some(p=>Number.isFinite(p.replies)),terms=new Map();
 for(const p of posts)for(const word of new Set(p.text.toLowerCase().replace(/https?:\/\/\S+/g,'').match(/[\p{L}]{4,}/gu)||[])){
 if(!/^(this|that|have|with|from|just|what|your|they|there|more|will|about|when|their|into|here|some|been|than|https|which|also|were|would|could|should|them|then|like|over|only|very|these|today|because|people|make|most|much|want|where|does|each|other|through|after|before|such|really|even|still|link)$/.test(word))terms.set(word,(terms.get(word)||0)+1)
 }
 const words=[...terms].filter(x=>x[1]>1).sort((a,b)=>b[1]-a[1]).slice(0,7);
 const sorted=posts.map((p,i)=>({...p,i})).filter(p=>!focusWord||(p.text.toLowerCase().match(/[\p{L}]{4,}/gu)||[]).includes(focusWord)).sort((a,b)=>(b[sortSignal]??-1)-(a[sortSignal]??-1));
 const best=sorted[0],vals=sorted.slice(1).map(p=>p[sortSignal]).filter(Number.isFinite).sort((a,b)=>a-b),n=vals.length,mid=n>=3?(vals[Math.floor(n/2)]+vals[Math.floor((n-1)/2)])/2:null;
 return head+`<section class="readout"><div><small>${esc(posts[0].platform)} · ${posts.length} public ${posts.length===1?'item':'posts'}</small><h1>${esc(posts[0].brand)}</h1>${measured?`<p>${mid!==null?'The leading post received '+num(best[sortSignal])+' '+sortSignal+'. The median for the other '+n+' was '+num(mid)+'.':'Showing reported counts from this sample.'}</p>`:'<p>Public text only. No engagement data was returned.</p>'}</div><aside><h3>${words.length?'Repeated terms':'Source scope'}</h3>${words.map(([w,c])=>`<button aria-pressed="${focusWord===w}" data-word="${esc(w)}">${esc(w)} · ${c}</button>`).join('')||'<p>Too few repeated terms to identify a pattern.</p>'}</aside></section>
 <section class="research-list"><header><h2>Source posts</h2>${measured?['replies','reposts','likes'].map(s=>`<button aria-pressed="${sortSignal===s}" data-rank="${s}">${s}</button>`).join(''):''}</header>
 ${sorted.map(p=>`<article><small>${articleLink(p.url,p.published_at?date(p.published_at):'Original post')}</small><p>${esc(p.text)}</p>${measured?`<span>${num(p.replies)} replies · ${num(p.reposts)} reposts · ${num(p.likes)} likes</span>`:''}<button data-write="social-${p.i}">Write from post ↗</button></article>`).join('')}</section>`
}
function feedPreview(r){
 if(!r.feed?.length)return '';
 const top=r.feed[0],count=r.feed.length;
 const words=new Set(r.pages.flatMap(p=>[p.headline,p.description,...p.headings]).join(' ').toLowerCase().match(/[a-z]{5,}/g)||[]);
 const shared=[...words].filter(w=>!['their','there','these','about','today','where','which','every','other','first','would','could','should','after','before','because','really','through','without','start','started','using','https'].includes(w)&&!r.name.toLowerCase().includes(w)).map(w=>[w,r.feed.filter(p=>p.text.toLowerCase().split(/[^a-z]/).includes(w)).length]).filter(x=>x[1]>=2).sort((a,b)=>b[1]-a[1]).slice(0,4);
 return `<section class="research-list"><header><h2>From ${esc(top.platform)}</h2><button data-run="${esc(r.feedUrl)}">All ${count} posts ↗</button></header>
 ${shared.length?`<p>Also mentioned on the website</p>${shared.map(([w,n])=>`<button data-overlap="${esc(w)}">${esc(w)} · ${n} posts</button>`).join('')}`:''}
 <article><small>Most replies in this sample · ${articleLink(top.url,date(top.published_at))}</small><p>${esc(top.title)}</p><span>${num(top.replies)} replies · ${num(top.reposts)} reposts · ${num(top.likes)} likes</span><button data-write="feed-0">Write from post ↗</button></article></section>`
}
function researchSource(id){
 if(!report||! /^(page|social|feed)-\d+$/.test(id))return;
 const i=Number(id.split('-')[1]),p=id.startsWith('feed-')?report.feed?.[i]:report.pages?.[i]||report.posts?.[i];
 if(!p)return;
 return {...p,brand:p.brand||report.name,id:'link:'+p.url,platform:p.platform||'Other',title:p.title||p.headline}
}
async function lookup(input){
 const targetId=attachTo===org?.id?attachTo:'';attachTo='';const stamp=++runId,form=$('#lookup'),msg=$('#lookup-msg');
 if(!form)return;
 form.querySelector('input').value=input;form.classList.add('working');msg.textContent='Reading the website and looking for social profiles…';
 const hint=setTimeout(()=>{if(stamp===runId&&form.isConnected)msg.textContent='Checking publications and public discussions. Some sites take a few more seconds…'},4500);
 try{
 const res=await fetch('/api/research',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url:input}),signal:AbortSignal.timeout(18000)});
 const data=await res.json();if(!res.ok)throw Error(data.error);
 if(stamp!==runId||!form.isConnected)return;
 const initialPeer=webURL($('#first-peer')?.value.trim()||''),goal=$('#first-goal')?.value;
 report={...data,input,attachTo:targetId};if(!recordResearch(report)){msg.textContent='Storage full. Free space to save this research.';return}focusWord='';sortSignal='replies';sampleMode=false;readMessage='';
 if(goal)org.goal=goal;
 if(initialPeer&&initialPeer!==webURL(input)&&!org.peers?.some(p=>p.input===initialPeer)){org.peers||=[];org.peers.push({input:initialPeer,name:new URL(initialPeer).hostname,posts:[]})}
 persistOrgs();
 try{localStorage.setItem(historyKey(),JSON.stringify([report,...reports().filter(r=>r.input!==input)].slice(0,3)))}catch{toast('Storage full. Results available for this session only.',true)}
 sub="overview";dashboardReset();await load();window.scrollTo(0,0);
 scan(org);
 }catch(err){msg.textContent=err.message?.includes('public')||err.message?.includes('Try Bluesky')?err.message:'This source did not respond. Try another public link.'}
 finally{clearTimeout(hint);form.classList.remove('working')}
}
document.addEventListener('submit',e=>{if(e.target.id==='lookup'){e.preventDefault();e.stopImmediatePropagation();lookup(e.target.querySelector('input').value.trim())}},true);
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return;const d=b.dataset;
 if(d.run)return lookup(d.run);
 if(d.overlap){focusWord=d.overlap;report={posts:report.feed,input:report.feedUrl,at:report.at};sortSignal='replies'}
 else if('back' in d){report=null;runId++}
 else if('recall' in d){report=reports()[+d.recall];focusWord='';if(report&&recordResearch(report)){sub="overview";dashboardReset();load();return}}
 else if(d.word)focusWord=d.word===focusWord?'':d.word;
 else if(d.rank)sortSignal=d.rank;
 else return;
 draw()
});
