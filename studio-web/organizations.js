const orgKey='fieldwork-organizations-v1';
let orgs=JSON.parse(localStorage.getItem(orgKey)||'[]');
const activeId=location.hash.startsWith('#org-')?location.hash.slice(5):sessionStorage.getItem('fw-active')??localStorage.getItem('fw-last-workspace');
let org=orgs.find(o=>o.id===activeId&&!o.archived);
let draftKey=org?'fw-drafts-'+org.id:'fieldwork-demo-v3';
function switchOrg(id){
 sampleMode=id==='';attachTo='';reading=null;readMessage='';compareNetwork='';
 sessionStorage.setItem('fw-active',id);localStorage.setItem('fw-last-workspace',id);
 history.replaceState(null,'',location.pathname);
 org=orgs.find(x=>x.id===id&&!x.archived);
 draftKey=org?'fw-drafts-'+org.id:'fieldwork-demo-v3';
 weekFocus=-1;demoData=null;sourceSelection=null;composeOpen=false;showArchived=false;
 view='research';sub='overview';provider=null;dashboardReset();report=org?.research||null;runId++;days=90;brand=platform=draftQuery=postQuery='';
 draftFilter='all';calendarOffset=0;S=null;
 $('#modal').close();$('#page').replaceChildren();
 for(const key of Object.keys(formMemory))delete formMemory[key];
 window.scrollTo(0,0);load().then(watch);
}
function persistOrgs(){
 try{localStorage.setItem(orgKey,JSON.stringify(orgs));return true}
 catch{toast('Storage full. Changes could not be saved.',true);return false}
}
function manage(){
 orgs=JSON.parse(localStorage.getItem(orgKey)||'[]');
 if(org)org=orgs.find(o=>o.id===org.id)||org;
 openModal(modalHead('Organizations','Saved in this browser on this device.')+
 '<div class="org-list"><button class="button" data-switch="">ExampleInvoice · Sample</button>'+
 orgs.map(o=>`<div class="org-row"><button class="button" data-switch="${o.id}" ${o.archived?'disabled':''}>${esc(o.name)}${o.id===org?.id?' ✓':''}</button><button class="button" data-edit-org="${o.id}">Edit</button><button class="button" data-archive-org="${o.id}">${o.archived?'Restore':'Archive'}</button></div>`).join('')+
 '<button class="button primary" data-edit-org="">+ Add organization</button></div>');
}
function orgEditor(id){
 const o=orgs.find(x=>x.id===id);
 openModal(modalHead(o?'Edit organization':'Add organization')+`<form class="org-list" id="org-edit">
 <label>Organization name<input required maxlength="70" name="name" value="${esc(o?.name)}"></label>
 <label>Editorial goal<select name="goal">${['Explain the product','Start a discussion','Drive site visits'].map(g=>`<option ${o?.goal===g?'selected':''}>${g}</option>`).join('')}</select></label>
 <label>Audience<input name="audience" maxlength="160" value="${esc(o?.audience)}" placeholder="Who are you writing for?"></label>
 <label>Approved message<textarea name="message" maxlength="500" placeholder="A product benefit you can substantiate">${esc(o?.message)}</textarea></label>
 <label>Call to action<input name="cta" maxlength="200" value="${esc(o?.cta)}"></label>
 <button class="button primary" type="submit">${o?'Save changes':'Create organization'}</button></form>`);
 $('#org-edit').onsubmit=e=>{
  e.preventDefault();e.stopPropagation();
  const fields=Object.fromEntries(new FormData(e.target));fields.name=fields.name.trim();
  if(!fields.name||[...orgs,{name:'ExampleInvoice',id:'sample'}].some(x=>x.id!==id&&x.name.toLowerCase()===fields.name.toLowerCase()))return toast('Enter a unique organization name.',true);
  const next=o||{id:crypto.randomUUID(),posts:[],refresh:true,auto:true};
  Object.assign(next,fields);if(!o)orgs.push(next);
  if(persistOrgs())switchOrg(next.archived?org?.id||'':next.id);
 };
}
function addPost(old){
 openModal(modalHead(old?'Edit competitor post':'Add competitor post','Enter an observation from a public post.')+`<form id="observation" class="org-list">
 <label>Brand<input name="brand" required maxlength="80"></label>
 <label>Post URL<input name="url" required type="url" pattern="https?://.+" placeholder="https://"></label>
 <label>Topic or headline<input name="title" required maxlength="250"></label>
 <div class="planning-fields"><label>Channel<select name="platform">${channelOptions('LinkedIn')}</select></label>
 <label>Published<input name="published_at" required type="date" value="${new Date().toISOString().slice(0,10)}"></label></div>
 <div class="planning-fields">${['views','likes','replies','reposts'].map(k=>`<label>${k[0].toUpperCase()+k.slice(1)}<input type="number" min="0" name="${k}" placeholder="Unknown"></label>`).join('')}</div>
 <button type="submit" class="button primary">Save post</button></form>`);
 if(old)$('#observation').insertAdjacentHTML('beforeend','<button type="button" class="button" data-remove-post="'+esc(old.id)+'">Remove post</button>');if(old)for(const input of $('#observation').elements)if(input.name)input.value=input.name==='published_at'?old.published_at?.slice(0,10)||'':old[input.name]??'';
 $('#observation').onsubmit=e=>{
  e.preventDefault();e.stopPropagation();
  const p=Object.fromEntries(new FormData(e.target));
  if(!p.brand.trim()||!p.title.trim()||org.posts.some(x=>x.url===p.url&&x.id!==old?.id))return toast('Check the brand, headline and duplicate URLs.',true);
  p.id=crypto.randomUUID();for(const k of ['views','likes','replies','reposts'])p[k]=p[k]===''?null:Number(p[k]);p.text=p.title;p.collected_at=new Date().toISOString();
  if(old)Object.assign(old,p,{id:old.id});else org.posts.unshift(p);if(!persistOrgs())return;
  brand=platform='';days=365;$('#modal').close();load();
 };
}
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return;const d=b.dataset;
 if('orgMenu' in d)manage();
 if('switch' in d)switchOrg(d.switch);
 if('editOrg' in d)orgEditor(d.editOrg);
 if('archiveOrg' in d){const o=orgs.find(x=>x.id===d.archiveOrg);o.archived=!o.archived;if(persistOrgs()){if(org?.id===o.id)switchOrg('');else manage()}}
 if('observe' in d)addPost();
 if(d.editPost)addPost(org.posts.find(p=>p.id===d.editPost));
 if('removePost' in d&&confirm('Remove this observation? Existing drafts keep their source links.')){$('#modal').close();org.posts=org.posts.filter(p=>p.id!==d.removePost);brand=platform='';if(persistOrgs())load()}
});
function ownState(){
 const posts=org.posts.filter(p=>(!brand||p.brand===brand)&&(!platform||p.platform===platform)&&Date.parse(p.published_at)>=Date.now()-days*86400000);
 return {profile:{brand:org.name,audience:org.audience,approved_claims:[org.message],cta:org.cta},filters:{brands:[...new Set(org.posts.map(p=>p.brand))],platforms:[...new Set(org.posts.map(p=>p.platform))]},analytics:{posts,count:posts.length,opportunities:[...sourceCards(org).filter(p=>p.platform==="Website"),...posts].map(p=>({...p,topic:p.title,source_url:p.url})),questions:[],pillars:[]},drafts:[],jobs:[],token:'demo'};
}
function orgResearch(){
 return heading('','Competitor research',esc(org.audience||org.name),button('Export','export')+'<button class="button primary" data-observe>+ Add post</button>')+filters()+comparison()+
 card('Source posts',S.analytics.posts.length+' in this period',S.analytics.posts.map(p=>`<div class="org-row"><div><small>${esc(p.brand)} · ${esc(p.platform)} · ${esc(p.published_at)}</small><br><a href="${esc(p.url)}" target="_blank" rel="noreferrer">${esc(p.title)} ↗</a></div>${evidenceAction(p,'Draft')}<button class="button small" data-edit-post="${esc(p.id)}">Edit</button><button class="button small" data-remove-post="${p.id}">Remove</button></div>`).join('')||'<p>Save a competitor post to compare brands and start a draft from its source.</p>');
}

let sourceOrder='lift',weekFocus=-1;
function benchmark(){
 const posts=S.analytics.posts,now=Date.now(),width=Math.ceil(days/12);
 const buckets=Array.from({length:Math.ceil(days/width)},()=>[]);
 const groups=new Map();
 for(const p of posts){
  const k=JSON.stringify([p.brand,p.platform]);if(!groups.has(k))groups.set(k,[]);
  groups.get(k).push(p);
  const offset=Math.floor((now-Date.parse(p.published_at))/86400000/width);
  buckets[Math.max(0,Math.min(buckets.length-1,offset))]?.push(p);
 }
 const data=(buckets[weekFocus]||posts).map(p=>{
  const v=groups.get(JSON.stringify([p.brand,p.platform])).filter(x=>x.id!==p.id&&Number.isFinite(x.views)).map(x=>x.views).sort((a,b)=>a-b);
  const mid=Math.floor(v.length/2),base=v.length>=3?(v[mid]+v[(v.length-1)>>1])/2:null;
  return {p,base,count:v.length,lift:base>0&&Number.isFinite(p.views)?p.views/base:null};
 });
 data.sort((a,b)=>sourceOrder==='new'?Date.parse(b.p.published_at)-Date.parse(a.p.published_at):sourceOrder==='views'?(b.p.views??-1)-(a.p.views??-1):(b.lift??-1)-(a.lift??-1)||(b.p.views??-1)-(a.p.views??-1));
 const peak=Math.max(1,...buckets.map(x=>x.length));
 const label=i=>new Date(now-86400000*Math.min(days,(i+1)*width-1)).toLocaleDateString('en-GB',{day:'numeric',month:'short'});
 const toolbar=org?'<button class="button" data-bulk>Import posts</button><button class="button primary" data-observe>+ Add post</button>':'<button class="button primary" data-edit-org="">+ New organization</button>';
 const first=!posts.length&&org&&!org.posts.length;
 const title=heading('',first?'Add your first source':'Post performance',first?'Start with a public post or paste rows from your spreadsheet.':esc(S.profile.brand)+' · '+posts.length+' posts across '+new Set(posts.map(p=>p.brand)).size+' brands',toolbar);
 if(first)return title+'<section class="start-here"><h2>What to bring</h2><p>Brand, channel, post link, headline and publication date. Views are optional.</p><p>With four measured posts from the same brand and channel, you can compare each post against its peers.</p>'+button('Write a draft without research','studio')+'</section>';
 const networks=[...new Set(posts.map(x=>x.platform))];
 const chart=`<section class="pulse"><div><h2>Publishing activity</h2><small>Posts per ${width} days · select a column to filter</small></div><div class="sticks">${buckets.map((rows,i)=>`<button data-period="${i}" title="${label(i)} · ${rows.length} posts" aria-label="From ${label(i)}, ${rows.length} posts" aria-pressed="${weekFocus===i}" ${rows.length?'':'disabled'}><b>${rows.length||''}</b><i style="height:${Math.max(2,rows.length/peak*82)}px"></i></button>`).reverse().join('')}</div><div class="ends"><span>${label(buckets.length-1)}</span><span>Today</span></div></section>
 <aside class="mix"><h2>Channel mix</h2>${networks.map(n=>{const count=posts.filter(p=>p.platform===n).length;return `<button data-network="${esc(n)}"><span>${esc(n)}</span><b>${count}</b><i style="width:${count/posts.length*100}%"></i></button>`}).join('')||'No posts in this range'}</aside>`;
 return title+filters()+`<div class="performance">${chart}</div>
 <section class="ledger"><header><h2>Source posts ${weekFocus>=0?'<button class="button small" data-period="-1">Clear period ×</button>':''}</h2><select id="order-posts" aria-label="Sort posts">${[['lift','Relative performance'],['views','Most views'],['new','Newest first']].map(([k,l])=>`<option value="${k}" ${sourceOrder===k?'selected':''}>${l}</option>`).join('')}</select></header>
 <p class="method">Relative performance compares views with the median of at least three other posts by the same brand on the same channel. Missing counts stay blank.</p>
 ${data.map(({p,base,count,lift})=>`<article class="source-line"><div><small>${esc(p.brand)} · ${esc(p.platform)} · ${date(p.published_at)}</small><a target="_blank" rel="noreferrer" href="${esc(p.url)}">${esc(p.title||p.text)} ↗</a></div><div><strong>${num(p.views)}</strong><small>Views</small></div><div><strong class="${lift>1?'positive':''}">${lift==null?'—':lift.toFixed(2)+'×'}</strong><small>${base!=null?'Median '+num(base):count+' peers'}</small></div><div class="row-tools">${org?`<button class="button small" data-edit-post="${esc(p.id)}">Edit</button>`:''}<button class="button small" data-write="${esc(p.id)}">Write draft</button></div></article>`).join('')||'<p>Try a wider time range or clear the brand filter.</p>'}</section>
 <details class="bench-extra"><summary>Compare brands</summary>${comparison()}</details>${org?button('Export organization','export'):button('Export sample','export')+card('Editorial opportunities','Questions across the selected posts',opportunitiesPanel())}`;
}
function bulk(){
 openModal(modalHead('Import posts','Copy rows from a spreadsheet, including the column names. Tab-separated and CSV rows are supported.')+`<form class="org-list" id="bulk-form"><label>Spreadsheet rows<textarea rows="8" required placeholder="brand,platform,url,title,published_at,views,likes,replies,reposts"></textarea></label><p>Use YYYY-MM-DD for dates. Views, likes, replies and reposts are optional. Leave unknown values blank.</p><output role="status"></output><button type="submit" class="button primary">Review import</button></form>`);
 const f=$('#bulk-form'),input=f.querySelector('textarea'),status=f.querySelector('output'),submit=f.querySelector('button');let ready=null;
 input.oninput=()=>{ready=null;submit.textContent='Review import';status.textContent=''};
 f.onsubmit=e=>{
  e.preventDefault();e.stopPropagation();
  if(ready){org.posts.unshift(...ready);if(!persistOrgs()){org.posts.splice(0,ready.length);return}brand=platform='';days=365;weekFocus=-1;$('#modal').close();load();toast(ready.length+' posts imported');return}
  const lines=input.value.trim().split(/\r?\n/),sep=lines[0].includes('\t')?'\t':',';
  function split(line){let row=[''],quote=false;for(let i=0;i<line.length;i++){const ch=line[i];if(ch==='"'){if(quote&&line[i+1]==='"'){row[row.length-1]+='"';i++}else quote=!quote}else if(ch===sep&&!quote)row.push('');else row[row.length-1]+=ch}return row.map(s=>s.trim())}
  const cols=split(lines.shift().toLowerCase()),seen=new Set(org.posts.map(p=>p.url)),batch=[];let duplicates=0;
  for(const [i,line] of lines.entries()){
   const values=split(line),get=k=>values[cols.indexOf(k)]||'';
   const channel=channels.find(x=>x.toLowerCase()===get('platform').toLowerCase()),dt=get('published_at'),v=get('views');
   if(!get('brand')||!get('title')||!channel||!/^https?:\/\/[^\s]+$/i.test(get('url'))||!/^\d{4}-\d\d-\d\d$/.test(dt)||!Number.isFinite(Date.parse(dt))||new Date(dt).toISOString().slice(0,10)!==dt||Date.parse(dt)>Date.now()||['views','likes','replies','reposts'].some(k=>get(k)&&!/^\d+$/.test(get(k)))){status.textContent='Check row '+(i+2)+' for missing fields, unsupported channel, date, URL or views.';return}
   if(seen.has(get('url'))){duplicates++;continue}
   seen.add(get('url'));batch.push({id:crypto.randomUUID(),brand:get('brand'),title:get('title'),text:get('title'),platform:channel,url:get('url'),published_at:dt,...Object.fromEntries(['views','likes','replies','reposts'].map(k=>[k,get(k)?Number(get(k)):null])),collected_at:new Date().toISOString()});
  }
  status.textContent=batch.length+' new posts · '+duplicates+' duplicates skipped';if(batch.length){ready=batch;submit.textContent='Import '+batch.length+' posts'}
 };
}
document.addEventListener('change',e=>{if(e.target.id==='order-posts'){sourceOrder=e.target.value;draw()}if(e.target.id.startsWith('filter-'))weekFocus=-1});
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return;const d=b.dataset;
 if('bulk' in d)bulk();
 if('period' in d){weekFocus=weekFocus===+d.period?-1:+d.period;draw()}
 if('network' in d){platform=platform===d.network?'':d.network;weekFocus=-1;load()}
 if(d.write){
 const p=researchSource(d.write)||(org&&sourceCards(org).find(x=>x.id===d.write))||org?.posts.find(x=>x.id===d.write)||S.analytics.posts.find(x=>x.id===d.write);if(!p)return;
 const existing=S.drafts.find(x=>x.status!=='archived'&&x.research_basis?.post_id===p.id);
 if(existing){openDraft(existing.id);return}if(org){composePost(null,p);return}
 openModal(modalHead('Write a draft',esc(org?.name||p.brand))+`<form class="org-list" id="quick-write"><a target="_blank" rel="noreferrer" href="${esc(p.url)}">${esc(p.title)} ↗</a><small>${esc(p.brand)} · ${p.views==null?esc(p.platform):num(p.views)+' views'}</small><label>Caption<textarea rows="6" required placeholder="Write your take on this post"></textarea></label><div class="planning-fields"><label>Channel<select>${channelOptions(channels.find(c=>c.toLowerCase()===p.platform.toLowerCase())||'Other')}</select></label><label>Planned date<input type="date"></label></div><button type="submit" class="button primary">Save for review</button></form>`);
 const f=$('#quick-write');
 if(org&&String(p.id).startsWith('link:')){
 const entry=sourceCards(org).find(x=>x.id===p.id)||p;
 f.querySelector('textarea').value=preparedDraft(org,entry,'',org.channel).caption;
 if(!channels.includes(entry.platform))f.querySelector('select').value=org.channel||'LinkedIn';
 }
 f.querySelector('textarea').focus();
 f.onsubmit=async ev=>{ev.preventDefault();ev.stopPropagation();const caption=f.querySelector('textarea').value.trim();if(!caption)return;
 const draft={id:crypto.randomUUID(),brand:org?.name||p.brand,created_at:new Date().toISOString(),caption,status:'draft_needs_review',mode:'caption',media:[],channel:f.querySelector('select').value,planned_date:f.querySelector('input').value,research_basis:{post_id:p.id,sources:[p.url],rationale:'Written from '+p.brand+' · '+p.platform},generation:'Manually written',flags:[],daily:false};
 demoData.drafts.unshift(draft);saveDemo();$('#modal').close();await load();openDraft(draft.id)};
 }
});
