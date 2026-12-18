// Shared dashboard for sample data, public research, and imported observations.
let dash={};
function dashboardReset(){dash={metric:'',range:-1,network:'',sort:'',find:'',limit:6}}
dashboardReset();
const swatches=['#3567ef','#9f85f5','#ffac63','#26b69a','#e879ab','#51bade','#8f9ab4'];
function glyph(k){
 const paths={
 grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 find:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0 M15 15l6 6',
 chart:'M4 20V9m6 11V4m6 16v-7m5 7H2',calendar:'M4 5h16v16H4z M4 10h16 M8 3v4m8-4v4',
 post:'M5 3h11l4 4v14H5z M15 3v5h5 M9 12h7m-7 4h5',
 views:'M2 12Q12-3 22 12Q12 27 2 12Z M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
 heart:'M12 21 4 13C-3 5 7 0 12 7 17 0 27 5 20 13Z',
 chat:'M21 11a9 9 0 0 1-12 9l-6 1 1-6A9 9 0 1 1 21 11Z M8 11h8',
 arrow:'M4 12h16m-6-6 6 6-6 6',add:'M12 5v14M5 12h14',
 link:'M9 15l6-6 M10 6l2-2a5.7 5.7 0 0 1 8 8l-3 3 M14 18l-2 2a5.7 5.7 0 0 1-8-8l3-3',
 export:'M12 3v13m-5-5 5 5 5-5M4 16v5h16v-5',
 edit:'M4 16 16 4a2.8 2.8 0 0 1 4 4L8 20l-5 1z M14 6l4 4',panel:'M3 4h18v16H3zM9 4v16',
 refresh:'M20 5v6h-6 M4 19v-6h6 M20 11a8 8 0 0 0-15-3 M4 13a8 8 0 0 0 15 3',
 pie:'M10 3a9 9 0 1 0 11 11H10z M14 3v7h7A9 9 0 0 0 14 3z',
 };
 return `<svg class="fw-icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[k]}"/></svg>`
}
function setupWorkspace(){
 const nav=$('.sidebar nav'),side=$('.sidebar');
 const item=(text,k,attr)=>`<button class="nav" ${attr}><span class="nav-icon">${glyph(k)}</span>${text}</button>`;
 nav.insertAdjacentHTML('afterbegin','<small>Workspace</small>'+item('Dashboard','grid','data-flow="overview"'));
 const studio=nav.querySelector('[data-view=studio]');
 studio.insertAdjacentHTML('beforebegin',item('Compare posts','chart','data-compare')+'<small>Publishing</small>');
 studio.querySelector('span').innerHTML=glyph('edit');
 nav.append(nav.querySelector('[data-view=library]'));
 nav.insertAdjacentHTML('beforeend','<small>Manage</small>'+item('Social accounts','link','data-connect'));
 nav.append(nav.querySelector('[data-view=settings]'));
 for(const [target,short] of [['studio','Studio'],['daily','Planner']]){
 const b=nav.querySelector('[data-view='+target+']');
 b.lastChild.nodeType===3?b.lastChild.remove():b.childNodes[1].remove();
 b.insertAdjacentHTML('beforeend',`<span class="long-nav">${target==='studio'?'Content studio':'Daily workflow'}</span><span class="short-nav">${short}</span>`)
 }
 nav.insertAdjacentHTML('beforeend',item('More','panel','data-mobile-menu'));
 nav.querySelector('[data-mobile-menu]').onclick=()=>{
 openModal(modalHead('Workspace',esc(org?.name||'Sample workspace'))+'<div class="side-menu-list"><button class="button" data-org-menu>Organizations</button><button class="button" data-connect>Social accounts</button><button class="button" data-compare>Compare posts</button><button class="button" data-view="library">Asset library</button><button class="button" data-view="settings">Business &amp; sources</button></div>');
 $('.side-menu-list').onclick=()=>$('#modal').close()
 };
 $('.wordmark').onclick=e=>{e.preventDefault();nav.querySelector('[data-flow]').click()};
 $('.wordmark').insertAdjacentHTML('afterend',`<button id="collapse-nav" title="Toggle sidebar" aria-label="Toggle sidebar">${glyph('panel')}</button>`);
 $('#collapse-nav').onclick=()=>document.body.classList.toggle('compact');
 $('.sidebar-bottom').insertAdjacentHTML('afterbegin','<div id="side-plan"></div>');
 $('.breadcrumb').insertAdjacentHTML('afterend',`<form id="global-search">${glyph('find')}<input aria-label="Research a company or social link" placeholder="Research a website or social link" maxlength="500" autocomplete="off" required><button title="Start research" aria-label="Start research">${glyph('arrow')}</button></form>`);
 $('#global-search').onsubmit=e=>{e.preventDefault();e.stopPropagation();const q=e.target.querySelector('input').value.trim();if(q){attachTo='';view='research';sub='lookup';report=null;draw();window.scrollTo(0,0);lookup(q);e.target.reset()}};
 $('.top-actions').insertAdjacentHTML('afterbegin',`<button class="button" id="channels" data-connect></button><button class="button primary" id="compose-shortcut" data-idea="" aria-label="New draft">${glyph('add')}<span>New draft</span></button>`);
 side.querySelectorAll('.nav').forEach(x=>x.title=x.querySelector('.long-nav')?.textContent||x.textContent.trim());
 const mq=matchMedia('(max-width:780px)'),placeholder=()=>$('#global-search input').placeholder=mq.matches?'Website or social link':'Research a website or social link';mq.addEventListener('change',placeholder);placeholder();
 document.addEventListener('keydown',e=>{if((e.metaKey||e.ctrlKey)&&e.key==='k'&&!$('#modal').open){e.preventDefault();$('#global-search input').focus()}})
}
function syncWorkspace(){
 document.body.classList.toggle('first-run',isNew());cleanRefs();
 if(isNew()){
 $('#breadcrumb').textContent='New workspace';$('.workspace small').textContent='Manage organizations';$('.org-switch').textContent='Organizations';$('#side-plan').replaceChildren();return
 }
 document.querySelectorAll('[data-editor-thumb]').forEach(loadThumb);
 
 const overview=view==='research'&&sub==='overview',compare=view==='research'&&sub==='compare';
 for(const el of document.querySelectorAll('.sidebar .nav')){
 const active=el.dataset.flow?overview:'compare'in el.dataset?compare:el.dataset.view===view&&!overview&&!compare;
 el.classList.toggle('active',active);if(active)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current')
 }
 $('#breadcrumb').textContent=org?.name||'Sample workspace';$('.org-switch').textContent=org?org.name+' ⌄':'Workspace ⌄';
 $('.workspace small').textContent=org?'Organization':'Sample workspace';
 $('.workspace').title='Switch or manage organizations';
 $('#channels').innerHTML=glyph('link')+(connected()?'Channels · '+connected().channels.length:'Connect accounts');
 $('.sidebar-bottom small').textContent='Private to this device';
 const active=S.drafts.filter(d=>d.status!=='archived'),approved=active.filter(d=>d.status==='approved').length;
 $('#side-plan').innerHTML=`<button data-flow="studio"><b>Editorial queue</b><span>${approved}/${active.length}</span><i><i style="width:${100*approved/(active.length||1)}%"></i></i>${active.length-approved} awaiting review</button>`;
 $('#compose-shortcut').hidden=view==='studio';$('#channels').hidden=['studio','daily','settings'].includes(view)&&!!org;
 if(['settings','studio'].includes(view)&&org)$('#page .heading').insertAdjacentHTML('afterend',channelPanel());
 if(view==='studio'&&org){
 $('#draft-filter').insertAdjacentHTML('beforeend','<option value="delivery">Sent to Buffer</option>');$('#draft-filter').value=draftFilter;
 $('#page .studio-summary button:last-child').outerHTML=`<button data-pipeline-filter="delivery"><strong>${active.filter(d=>d.receipt).length}</strong><span>Sent to Buffer</span></button>`;
 for(const b of document.querySelectorAll('[data-pipeline-filter]'))b.setAttribute('aria-pressed',b.dataset.pipelineFilter===draftFilter);
 if(!S.jobs.length)$('#studio-jobs').hidden=true;
 $('#page .heading').insertAdjacentHTML('afterend',creativeGuide());
 $('#page .heading p').textContent='Create a post, preview it and mark it ready. Publishing is optional.';
 $('#page .pipeline-toolbar .hint').textContent='List, board and calendar show the same posts. Open any draft to edit it.';
 $('#page .studio-summary [data-pipeline-filter=approved] span').textContent='Ready';
 $('#draft-filter option[value=approved]').textContent='Ready';
 $('#page .heading [data-action=toggle-compose]').textContent='+ Create post';
 
 }
}
function sampleSettings(){return heading('','Sample workspace','Fictional data for exploring Fieldwork.','<button class="button primary" data-org-menu>Manage organizations</button>')+channelPanel()+card('Start your own workspace','Enter your company website or social link.','<button class="button" data-view="research">Research a company</button>')}
function sampleDaily(){return heading('','Daily workflow','Research your company to prepare daily drafts from its sources.','<button class="button primary" data-view="research">Start research</button>')+planStrip(14)+card('Sample queue','Review saved work',S.drafts.filter(d=>d.status!=='archived').map(d=>`<button class="queue-line" data-draft="${d.id}">${esc(d.caption.slice(0,80))}</button>`).join(''))}
function planStrip(n){
 const cells=Array.from({length:n},(_,i)=>{
 const d=new Date();d.setDate(d.getDate()+i);
 const day=localDay(d),list=S.drafts.filter(x=>x.planned_date===day&&x.status!=='archived');
 return `<button data-slot="${day}" title="${day} · ${list.length} planned" class="${list.some(x=>x.receipt)?'booked':list.length?'planned':''}"><small>${d.toLocaleDateString('en',{weekday:'narrow'})}</small><b>${d.getDate()}</b></button>`
 });
 return `<section class="fw-box week-plan"><header><h2>${glyph('calendar')}${n===7?'Next 7 days':'Next 14 days'}</h2><button class="quiet" ${n===7?'data-flow="daily"':'data-calendar'}>${n===7?'Plan':'Calendar'} ${glyph('arrow')}</button></header><div>${cells.join('')}</div><small><i class="key-dot"></i>Planned <i class="key-dot solid"></i>Sent to Buffer</small></section>`
}
const dayMs=86400000;
function metricsData(){
 const r=org?.research||{},now=Date.now(),start=now-days*dayMs;
 const scoped=p=>(!brand||brand===p.brand)&&(!platform||platform===p.platform);
 const sources=(org?org.posts.filter(p=>p.collectedFromLink||p.brand===org.name):S.analytics.posts).filter(scoped);
 const posts=sources.filter(p=>!p.published_at||Date.parse(p.published_at)>=start);
 const shares=(r.discussions||[]).filter(x=>Date.parse(x.date)>=start).map(x=>({...x,published_at:x.date,platform:'Hacker News',hn:true,brand:r.domain}));
 const pages=sourceCards(org).filter(x=>x.platform==='Website');
 const values=(list,get)=>list.map(get).filter(Number.isFinite);
 const total=(list,get)=>{const v=values(list,get);return v.length?v.reduce((a,b)=>a+b,0):null};
 const replies=p=>p.replies??p.comments;
 const hasEngagement=posts.some(x=>[x.likes,x.reposts,replies(x),x.views,x.reactions,x.impressions,x.clicks].some(Number.isFinite));
 const count=()=>1,metrics=[['Posts',count,'post'],['Views',p=>p.views,'views'],['Likes',p=>p.likes,'heart'],['Replies',replies,'chat']];
 if(hasEngagement&&!posts.some(x=>Number.isFinite(x.views)))metrics[1]=['Reposts',p=>p.reposts,'link'];
 if(!hasEngagement)metrics.splice(0,4,['Published items',count,'post'],['Pages',count,'views',pages],['Social links',count,'link',allProfiles()],['To review',count,'edit',S.drafts.filter(d=>d.status==='draft_needs_review')]);
 if(org&&hasEngagement){
 const measured=[...metrics.slice(1),['Reactions',p=>p.reactions,'heart'],['Impressions',p=>p.impressions,'views'],['Clicks',p=>p.clicks,'link']].filter(([,get])=>posts.some(x=>Number.isFinite(get(x)))).slice(0,3);
 const extra=[['Social links',count,'link',allProfiles()],['To review',count,'edit',S.drafts.filter(d=>d.status==='draft_needs_review')]];
 metrics.splice(1,3,...measured,...extra.slice(0,3-measured.length))
 }
 const rows=posts;
 const span=org?Math.min(days,Math.max(12,Math.ceil(Math.max(0,...rows.map(x=>(now-Date.parse(x.published_at))/dayMs).filter(Number.isFinite))))):days;
 const origin=now-span*dayMs,buckets=Array.from({length:12},()=>[]);
 for(const x of rows){
 const i=Math.floor(12*(Date.parse(x.published_at)-origin)/(now-origin));
 if(i>=0&&i<=12)buckets[Math.min(i,11)].push(x)
 }
 const label=i=>new Date(origin+span*dayMs*i/12).toLocaleDateString('en-GB',{day:'numeric',month:'short'});
 const nets=[...new Set(rows.map(x=>x.platform))].sort((a,b)=>rows.filter(x=>x.platform===b).length-rows.filter(x=>x.platform===a).length);
 return {span,r,posts,pages,shares,rows,metrics,buckets,total,values,label,nets,hasEngagement}
}
function numberTiles(data){
 const {metrics,buckets,posts,shares,total,values}=data;
 return metrics.map(([label,get,icon,fixed],i)=>{
 const list=fixed||(label.startsWith('HN ')?shares:posts);
 const value=total(list,get)??(fixed||!i?0:null);
 const nums=buckets.map(b=>total(b.filter(x=>!!x.hn===label.startsWith('HN ')),get)||0);
 const points=nums.map((n,j)=>j*6+','+(25-22*n/Math.max(...nums,1))).join(' ');
 const hint=fixed?({'To review':'In editorial queue','Pages':'In saved research','Social links':'Discovered or added'}[label]):i===0?new Set(posts.map(p=>p.platform)).size===1?'1 channel':new Set(posts.map(p=>p.platform)).size+' channels':label.startsWith('HN ')?'Hacker News · domain':values(list,get).length+' of '+list.length+' posts measured';
 return `<button class="fw-box metric t${i}" data-stat="${i}"><span>${label}<i>${glyph(icon)}</i></span><strong>${num(value)}</strong>${!fixed&&nums.some(Boolean)?`<svg class="spark" viewBox="0 0 66 30"><polyline points="${points}" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-width="2"/></svg>`:''}<small>${hint}</small></button>`
 }).join('')
}
function prettyNet(n){return ({linkedin:'LinkedIn',youtube:'YouTube',instagram:'Instagram'})[n]||n}
function series(data){
 const {metrics,buckets,label,nets,total,rows,r,pages,span}=data;
 if(!buckets.flat().length&&org){
 const cards=pages.length?pages:rows;
 return `<section class="fw-box coverage-panel"><header><h2>${glyph('post')}${pages.length?'Website research':'Available sources'}</h2><button class="quiet" data-bulk>Import posts ${glyph('arrow')}</button></header>
 ${cards.slice(0,3).map(p=>`<article>${sourceLine(p)}<p>${esc(p.text)}</p></article>`).join('')||'<p>No posts in this period. Try a longer reporting period or add a source.</p><button class="button" data-view="research">Research a website</button>'}
 <small>Public engagement was unavailable for this period. Connect a channel or import measured posts.</small></section>`
 }
 const allowed=[['Activity',()=>1],...metrics.slice(1).filter(x=>!x[3])];
 const [metric,get]=allowed.find(x=>x[0]===dash.metric)||allowed[0];
 const colors=nets.map((_,i)=>swatches[i%swatches.length]);
 const counts=buckets.map(b=>nets.map(n=>total(b.filter(p=>p.platform===n),p=>p.hn&&metric!=='Activity'&&!metric.startsWith('HN ')?null:get(p))));
 const sums=counts.map(row=>row.reduce((a,b)=>a+(b||0),0)),maximum=Math.max(...sums);
 const step=Math.max(1,Math.ceil(maximum/4)),max=4*step;
 const dateLabel=i=>label(i)+' – '+label(i+1);
 const bars=counts.map((row,i)=>{
 const detail=nets.map((n,j)=>`<span><i style="background:${colors[j]}"></i>${esc(prettyNet(n))} <b>${num(row[j])}</b></span>`).join('');
 return `<button class="fw-bar" data-bucket="${i}" aria-label="${dateLabel(i)}, ${sums[i]} ${metric}" aria-pressed="${dash.range===i}">${row.map((n,j)=>n?`<i style="height:${100*n/max}%;background:${colors[j]}"></i>`:'').join('')}<small>${label(i)}</small><span class="bar-tip"><b>${dateLabel(i)}</b>${detail}</span></button>`
 }).join('');
 const path=sums.map((n,i)=>(i?'L':'M')+(i*10+5)+' '+(100-100*n/max)).join(' ');
 return `<section class="fw-box graph"><header><h2>${glyph('chart')}${metric==='Activity'?('Publishing activity'):metric+' by post date'}</h2><select id="chart-type" aria-label="Chart metric">${allowed.map(([k])=>`<option ${k===metric?'selected':''}>${k}</option>`).join('')}</select></header>
 <div class="legend">${span<days?`<small>Latest ${span} days with coverage</small>`:''}${nets.map((n,i)=>`<button data-net="${esc(n)}" aria-pressed="${dash.network===n}"><i style="background:${colors[i]}"></i>${esc(prettyNet(n))}</button>`).join('')}</div>
 ${buckets.flat().length?`<div class="plot ${metric==='Activity'?'':'line-plot'}">${[0,1,2,3,4].map(i=>`<span style="bottom:${25*i}%"><small>${num(step*i)}</small></span>`).join('')}${metric==='Activity'?'':`<svg viewBox="0 0 120 100" preserveAspectRatio="none"><defs><linearGradient id="area" x2="0" y2="1"><stop stop-color="#3567ef" stop-opacity=".22"/><stop offset="1" stop-color="#3567ef" stop-opacity=".02"/></linearGradient></defs><path fill="url(#area)" d="${path}L115 100H5Z"/><path fill="none" stroke="#3567ef" stroke-width="2.5" vector-effect="non-scaling-stroke" d="${path}"/></svg>`}${bars}</div>`:`<div class="no-series">${rows.length?'No publication dates in this sample.':'No dated posts found in this period.'}<button class="button" data-bulk>Import post data</button></div>`}
 </section>`
}
function mixPanel(data){
 const {nets,rows,pages,r}=data;
 const parts=rows.length?nets.map(n=>[n,rows.filter(x=>x.platform===n).length]):[['Pages',pages.length],['Social links',allProfiles().length]];
 const size=parts.reduce((a,v)=>a+v[1],0);
 let start=0;
 const circles=parts.map(([n,k],i)=>{
 const w=k/(size||1)*100;
 const circle=`<circle r="45" cx="55" cy="55" pathLength="100" stroke="${swatches[i%7]}" stroke-dasharray="${Math.max(0,w-(w===100?0:.65))} 100" stroke-dashoffset="-${start}"/>`;
 start+=w;return circle
 }).join('');
 return `<section class="fw-box distribution"><header><h2>${glyph('pie')}${rows.length?'Channel mix':'Source mix'}</h2><button class="quiet" data-compare>Compare ${glyph('arrow')}</button></header>
 <div class="wheel"><svg viewBox="0 0 110 110" fill="none" stroke-width="14">${circles||'<circle r="45" cx="55" cy="55" stroke="#eee"/>'}</svg><strong>${size}<small>${rows.length?'items':'sources'}</small></strong></div>
 <div class="net-list">${parts.map(([n,k],i)=>`<button ${rows.length?'data-net="'+esc(n)+'"':'data-report'}><i style="background:${swatches[i%7]}"></i>${esc(prettyNet(n))}<b>${k}</b><span>${Math.round(100*k/(size||1))}%</span></button>`).join('')}</div></section>`
}

function tableRows(data){
 const {rows,buckets,pages}=data;
 const list=(dash.range<0?[...rows,...pages]:buckets[dash.range]).filter(x=>(!dash.network||x.platform===dash.network)&&[x.title,x.text,x.brand,x.platform,...(x.topics||[])].join(' ').toLowerCase().includes(dash.find.toLowerCase()));
 const rank=p=>dash.sort==='responses'?p.replies??p.comments??-1:dash.sort==='views'?p.views??-1:Date.parse(p.published_at)||0;
 list.sort((a,b)=>rank(b)-rank(a));
 return `<div class="source-list">${list.slice(0,dash.limit).map(p=>{
 const existing=S.drafts.find(d=>d.status!=='archived'&&d.research_basis?.post_id===p.id&&p.id!=null);
 const title=p.title||p.text||p.url;
 const net=prettyNet(p.platform);
 return `<article><div><span class="net-icon" data-icon="${esc(net)}">${esc(({YouTube:'▶',LinkedIn:'in',Instagram:'◎','Hacker News':'Y',Website:'↗'})[net]||net[0])}</span><div>${org?articleLink(p.url,title):'<strong>'+esc(title)+'</strong>'}<small>${esc(net)} · ${esc(p.brand)} ${p.published_at?' · '+date(p.published_at):''}</small></div></div><div>${p.hn?num(p.points)+' pts':num(p.views)}</div><div>${num(p.replies??p.comments)}</div>${p.hn?articleLink(p.thread,'Thread'):`<button class="button small" data-write="${esc(p.id)}">${existing?'Review':'Draft'} ${glyph('arrow')}</button>`}</article>`
 }).join('')||'<p class="hint">No matches. Try another source or a wider date range.</p>'}</div><div class="list-foot"><small>${Math.min(list.length,dash.limit)} of ${list.length} sources</small>${list.length>dash.limit?'<button class="quiet" data-expand>Show more ↓</button>':''}${org?'<button class="quiet" data-observe>+ Add post</button><button class="quiet" data-bulk>Import posts</button>':'<button class="quiet" data-sub="competitors">Explore sample research ↗</button>'}</div>`
}
function analyticsBoard(){
 const data=metricsData(),{r,posts,pages,shares,rows}=data;
 const pending=S.drafts.filter(x=>x.status==='draft_needs_review');
 const top=posts.filter(p=>Number.isFinite(p.replies??p.comments)).sort((a,b)=>(b.replies??b.comments)-(a.replies??a.comments))[0];
 const topics=new Map();
 for(const p of posts)for(const t of new Set(p.topics||p.text?.match(/#[\p{L}0-9_]+/gu)||[]))topics.set(t,(topics.get(t)||0)+1);
 const filters=[dash.network,dash.range>=0?data.label(dash.range)+' – '+data.label(dash.range+1):'',brand,platform].filter(Boolean);
 const subtitle=org?esc(org.name)+(r.at?' · Updated '+date(r.at):' · Add research to get started'):'Fictional sample · Enter a company website above to build your dashboard';
 return `<div class="overview">
 <div class="dash-head"><div><h1>Performance overview</h1><p>${subtitle}</p></div><div class="actions">
 <label class="range">${glyph('calendar')}<select id="filter-days" aria-label="Reporting period">${[30,90,180,365].map(n=>`<option value="${n}" ${days===n?'selected':''}>Last ${n} days</option>`).join('')}</select></label>
 <button class="button" data-action="export">${glyph('export')}Export</button>
 ${r.input?`<button class="button" title="Refresh research" aria-label="Refresh research" data-update-company>${glyph('refresh')}</button><button class="button primary" data-report>View research ${glyph('arrow')}</button>`:`<button class="button primary" data-view="research">${glyph('find')}New research</button>`}
 </div></div>
 ${filters.length?`<button class="quiet" data-clear>Clear filters · ${esc(filters.join(' · '))} ×</button>`:''}
 ${org?`<div class="check-strip"><span role="status" data-read-status>${esc(readMessage||(org.lastCheck?'Last checked '+new Date(org.lastCheck).toLocaleString():'Review your data sources'))}</span><button class="quiet" data-sources>Manage tracking ${glyph('arrow')}</button></div>${companyInsight(data)}`:''}
 <div class="metric-grid">${numberTiles(data)}</div>
 <div class="dash-grid">${series(data)}${mixPanel(data)}</div>
 ${r.mediumFeed?`<small>${articleLink(r.mediumFeed,'Medium RSS')} · ${r.articles?.length||0} articles. Reads and private views require author data.</small>`:''}
  <div class="dash-grid detail-grid"><div class="fw-box sources-table" id="source-table"><header><h2>${glyph('post')}Content & sources</h2><div class="actions"><input id="source-find" aria-label="Search sources" type="search" value="${esc(dash.find)}" placeholder="Search sources"><select aria-label="Sort sources" id="source-sort"><option value="">Newest</option><option value="responses" ${dash.sort==='responses'?'selected':''}>Most replies</option><option value="views" ${dash.sort==='views'?'selected':''}>Most views</option></select></div></header>
 ${filters.length?`<button data-clear class="quiet">${esc(filters.join(' · '))} ×</button>`:''}
 <div class="list-header"><span>Source</span><span>Views</span><span>Replies</span><span>Action</span></div>
 <div id="source-rows">${tableRows(data)}</div></div>
 <div class="dash-rail">${planStrip(7)}<section class="fw-box upcoming"><header><h2>${glyph('edit')}Needs review</h2><button class="quiet" data-flow="studio">Studio ${glyph('arrow')}</button></header>${pending.slice(0,2).map(queueLine).join('')||'<p>All caught up.</p>'}</section>
 ${top||topics.size?`<section class="fw-box highlight"><h2>${top?'Most replies':'Article topics'}</h2>${top?`<button data-write="${esc(top.id)}">${esc(top.title)}<strong>${num(top.replies??top.comments)} replies ${glyph('arrow')}</strong></button>`:''}${[...topics].sort((a,b)=>b[1]-a[1]).slice(0,4).map(([t,n])=>`<button data-topic="${esc(t)}">${esc(t)} · ${n}</button>`).join('')}</section>`:''}</div></div>
 ${org?suggestedTests(posts)+discussionBlock(shares)+channelPanel():''}
 </div>`
}
function filterRows(){
 const rows=$('#source-rows');if(rows)rows.innerHTML=tableRows(metricsData())
}
document.addEventListener('input',e=>{if(e.target.id==='source-find'){dash.find=e.target.value;dash.limit=6;filterRows()}});
document.addEventListener('change',e=>{
 if(e.target.id==='chart-type'){dash.metric=e.target.value;draw()}
 if(e.target.id==='source-sort'){dash.sort=e.target.value;filterRows()}
 if(e.target.id==='filter-days')dashboardReset()
},true);
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return;
 const d=b.dataset;
 if('compare' in d){brand=platform='';dashboardReset();view='research';sub='compare';draw();window.scrollTo(0,0);return}
 if('report' in d){if(org&&!org.research)return sourceManager();view='research';sub='lookup';report=org?.research||null;delete formMemory.lookup;draw();window.scrollTo(0,0);return}
 if('calendar' in d){draftLayout='calendar';calendarOffset=0;draftFilter='all';draftQuery='';view='studio';draw();$('#draft-results').scrollIntoView({block:'center'});return}
 if('slot' in d){
 const list=S.drafts.filter(x=>x.planned_date===d.slot&&x.status!=='archived');
 openModal(modalHead(date(d.slot+'T12:00:00'),'Editorial plan')+list.map(x=>`<button class="queue-line" data-draft="${x.id}">${esc(x.caption.slice(0,100))}</button>`).join('')+'<button class="button primary" id="fill-slot">New draft for this day</button>');
 $('#fill-slot').onclick=()=>{$('#modal').close();if(org)return composePost(null,null,'',d.slot);view='studio';composeOpen=true;draw();$('#compose [name=planned_date]').value=d.slot;$('#topic').focus()};return
 }
 if('stat' in d){
 const [label,,,fixed]=metricsData().metrics[+d.stat];
 if(fixed){if(label==='Social links')sourceManager();else if(label==='To review'){view='studio';draw()}else $('[data-report]')?.click();return}
 dash.metric=+d.stat===0?'Activity':label;draw();($('.graph')||$('.coverage-panel'))?.scrollIntoView({block:'nearest'});return
 }
 if('expand' in d){dash.limit+=12;filterRows();return}
 if('net' in d)dash.network=dash.network===d.net?'':d.net;
 else if('bucket' in d)dash.range=dash.range===+d.bucket?-1:+d.bucket;
 else if('topic' in d)dash.find=d.topic;
 else if('clear' in d){dashboardReset();brand=platform='';load();return}
 else return;
 dash.limit=6;draw();$('#source-table').scrollIntoView({block:'start',behavior:'smooth'})
});
