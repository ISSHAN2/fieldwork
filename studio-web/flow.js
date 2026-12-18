// One company record owns its sources, editorial defaults and daily queue.
function localDay(d=new Date()){
 return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')
}
function sourceCards(o){
 const r=o?.research;
 if(!r)return o?.posts?.filter(p=>p.collectedFromLink)||[];
 const pages=(r.pages||[]).map(p=>({id:'link:'+p.url,brand:o.name,url:p.url,title:p.title||p.headline,text:p.description||p.headline||p.title,platform:'Website'}));
 return [...o.posts.filter(p=>p.collectedFromLink).sort((a,b)=>(Date.parse(b.published_at)||0)-(Date.parse(a.published_at)||0)),...pages]
}
function preparedDraft(o,p,day,channel){
 const text=p.text||p.title||p.url;
 const about=/\/about(?:[-/]|$)/i.test(p.url);
 const body=text.replace(/([a-z])([A-Z][a-z])/g,'$1 $2').replace(/\s+([.,!?])/g,'$1').trim();
 const call=about?'Our story':o.cta?.replace(/\s*(?:->|→|↗)$/,'').trim();
 const lines=[body,p.summary?'“'+p.summary+(p.summary.length>=270?'…':'')+'” — '+p.brand:'',o.message!==text?o.message:'',call?call+' → '+p.url:p.url].filter(Boolean);
 return {id:crypto.randomUUID(),brand:o.name,created_at:new Date().toISOString(),caption:typeof suggestion==='function'?suggestion(o,p):[...new Set(lines)].join('\n\n'),status:'draft_needs_review',mode:'caption',media:[],channel,planned_date:day,research_basis:{post_id:p.id,sources:[p.url],rationale:'Prepared from '+p.brand+' · '+p.platform+'. Verify wording and attribution before posting.'},generation:'Source excerpt · editable',flags:[],daily:true,slot:day};
}
function prepareDay(o,data,day=localDay(),index=0){
 const cards=sourceCards(o);if(!cards.length)return;
 const existing=data.drafts.find(d=>d.slot===day||d.planned_date===day&&d.status!=='archived');
 if(existing)return existing;
 const used=new Set(data.drafts.map(d=>d.research_basis?.post_id));
 const p=cards.find(c=>!used.has(c.id));
 if(!p)return;
 const d=preparedDraft(o,p,day,o.channel||'LinkedIn');
 data.drafts.unshift(d);return d
}
function recordResearch(r){
 const home=r.pages?.[0],author=r.posts?.[0];
 const identity=r.workspace||r.domain||(home?new URL(home.url).hostname.replace(/^www\./,''):author.platform+':'+author.brand);
 let target=(r.attachTo&&orgs.find(o=>o.id===r.attachTo))||orgs.find(o=>!o.archived&&(o.identity===identity||r.input&&(o.research?.feedUrl===r.input||o.research?.profiles?.includes(r.input))));
 const titleName=home?.title?.split(/[:|–—]/)[0].trim();
 const name=(titleName&&titleName.length<45&&identity.split('.')[0]===titleName.toLowerCase().replace(/[^a-z0-9]/g,'')?titleName:r.name||author?.brand||identity).slice(0,70);
 if(!target)target=orgs.find(o=>!o.archived&&!o.identity&&o.name.toLowerCase()===name.toLowerCase());
 if(!target){
 target={id:crypto.randomUUID(),name,posts:[],channel:'LinkedIn',auto:true,refresh:true};
 orgs.push(target)
 }
 target.identity||=identity;
 if(home||r.domain||!target.research?.pages)target.research=r;
 else target.research.feed=r.posts;
 const fresh=[...(r.articles||[]),...(r.feed||r.posts||[])];
 for(const p of fresh){
 const old=target.posts.find(x=>x.url===p.url);
 if(old&&!old.collectedFromLink)continue;
 const row={...p,id:'link:'+p.url,collectedFromLink:true,collected_at:r.at};
 if(old){if(old.views!=null&&row.views==null)row.views=old.views;Object.assign(old,row)}else target.posts.push(row)
 }
 target.cta??=home?.actions?.find(a=>/^(try|book|start|get started|sign up|download|shop|buy)/i.test(a))||'';
 target.message??='';target.audience??='';
 if(!persistOrgs())return false;
 if(org?.id===target.id)org=target;else{
 if(typeof provider!=='undefined')provider=null;
 org=target;draftKey='fw-drafts-'+org.id;sessionStorage.setItem('fw-active',org.id);
 localStorage.setItem('fw-last-workspace',org.id);
 demoData=null;composeOpen=false;sourceSelection=null;draftFilter='all';draftQuery=brand=platform='';days=90;weekFocus=-1;calendarOffset=0;showArchived=false;
 for(const k of Object.keys(formMemory))delete formMemory[k];
 }
 return true
}
function sourceLine(p){
 const d=S.drafts.find(d=>d.status!=='archived'&&d.research_basis?.post_id===p.id);
 return `<div class="task-row"><div><small>${esc(p.platform)}</small>${articleLink(p.url,p.title)}</div><button class="button small" ${d?'data-draft="'+d.id+'"':'data-write="'+esc(p.id)+'"'}>${d?'Open draft':'Write draft'}</button></div>`
}
function handoff(d){
 if(d.receipt)return managePost(d);
 return d.status==='approved'?`<div class="actions">${managePost(d)}<button class="button small" data-copy-ready="${d.id}">Copy caption</button>${navigator.share?'<button class="button small" data-share-ready="'+d.id+'">Share…</button>':''}</div>`:''
}
function queueLine(d){
 return `<button class="queue-line" data-draft="${d.id}"><small>${esc(d.channel)} · ${esc(d.planned_date||'Unplanned')} · ${d.receipt?'Sent to Buffer':d.status==='approved'?'Approved':'Needs review'}</small><strong>${esc(d.caption.split('\n')[0].slice(0,100))}</strong></button>${handoff(d)}`
}
function workday(o,d){return !o.weekdays?.length||o.weekdays.includes(d.getDay())}
function dailyBoard(){
 const today=localDay(),list=S.drafts.filter(d=>d.status!=='archived').sort((a,b)=>String(a.planned_date||'z').localeCompare(b.planned_date||'z'));
 const remaining=sourceCards(org).filter(p=>!S.drafts.some(d=>d.research_basis?.post_id===p.id)).length;
 return heading('','Daily workflow',esc(org.name)+' · '+today,'<button class="button" data-flow="studio">Content studio ↗</button>')+`${channelPanel()}${planStrip(14)}<div class="company-grid"><section><h2>Editorial queue</h2>${list.map(queueLine).join('')||'<p>No active drafts. Add research or write a draft.</p>'}
 <button class="button primary" data-plan-next ${remaining?'':'disabled'}>Plan next available day</button><p class="hint">${remaining} unused source${remaining===1?'':'s'}. Each source is prepared once.</p></section>
 <aside><h2>Draft automation</h2><label class="checkbox"><input type="checkbox" id="flow-auto" ${org.auto?'checked':''}>Prepare one draft per day on open</label><label>Default channel<select id="flow-channel">${channelOptions(org.channel||'LinkedIn')}</select></label><label>Preferred local time<input type="time" id="post-time" value="${esc(org.postTime||'10:00')}"></label><p>Preparation days</p><div class="workdays">${['Su','Mo','Tu','We','Th','Fr','Sa'].map((v,i)=>`<button data-day="${i}" aria-pressed="${!org.weekdays?.length||org.weekdays.includes(i)}">${v}</button>`).join('')}</div><p>Drafts are prepared when you open Fieldwork. Dates are plans until you approve and confirm delivery in Buffer.</p><button class="button" ${org.research?'data-update-company':'data-view="research"'}>Refresh research</button></aside></div>`
}
document.addEventListener('change',e=>{
 if(!org)return;
 if(e.target.id==='flow-auto'){org.auto=e.target.checked;persistOrgs();if(org.auto)load()}
 if(e.target.id==='post-time'){org.postTime=e.target.value;persistOrgs()}
 if(e.target.id==='flow-channel'){org.channel=e.target.value;persistOrgs()}
});
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return;
 const d=b.dataset;
 if(d.copyReady||d.shareReady){
 const item=S.drafts.find(x=>x.id===(d.copyReady||d.shareReady)&&x.status==='approved');if(!item)return;
 if(d.shareReady)navigator.share({text:item.caption}).catch(()=>{});
 else navigator.clipboard.writeText(item.caption).then(()=>toast('Caption copied')).catch(()=>openDraft(item.id));
 return
 }
 if('day' in d){
 const prev=org.weekdays||[0,1,2,3,4,5,6],n=+d.day;
 const next=prev.includes(n)?prev.filter(x=>x!==n):[...prev,n];
 if(!next.length)return toast('Choose at least one day or pause daily preparation.');
 org.weekdays=next;persistOrgs();draw();return
 }
 if('planNext' in d){
 const day=new Date();while(!workday(org,day)||S.drafts.some(x=>x.slot===localDay(day)||x.planned_date===localDay(day)))day.setDate(day.getDate()+1);
 const draft=prepareDay(org,demoData,localDay(day));if(draft){saveDemo();load().then(()=>openDraft(draft.id))}return
 }
 if('updateCompany' in d){scan(org,true);return}
 if(!d.flow)return;
 if(['posts','sources'].includes(d.flow)){$(d.flow==='posts'?'#company-posts':'#company-profiles')?.scrollIntoView({block:'start'});return}
 view=['lookup','overview'].includes(d.flow)?'research':d.flow;
 if(view==='research'){sub=d.flow;if(sub==='lookup')report=null}
 history.replaceState(null,'','#'+view);draw();window.scrollTo(0,0)
});
