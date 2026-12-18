// The key lives in this tab only and is never part of formMemory or workspace exports.
let provider=null;
const connected=()=>org&&provider?.owner===org.id?provider:null;
async function bufferCall(key,body){
 const response=await fetch('/api/buffer',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+key},body:JSON.stringify(body),redirect:'error',signal:AbortSignal.timeout(17000)});
 const result=await response.json();
 if(!response.ok||result?.error)throw Error(result?.error||'Check the Buffer connection.');
 return result
}
function connectDialog(after){
 if(!org){openModal(modalHead('Choose a workspace','Connect a channel to a real organization.')+'<button class="button primary" id="choose-org">Open organizations</button>');$('#choose-org').onclick=manage;return}
 const owner=org.id;
 const c=connected();
 openModal(modalHead('Social accounts',esc(org.name))+`<div class="link-manager">
 ${c?`<strong>Connected to ${esc(c.account.name)}</strong><button class="button primary" data-insights-account>Channel performance</button><button class="button" id="disconnect">Disconnect this tab</button>`:''}
 <p>Connect your social profiles in <a href="https://publish.buffer.com/" target="_blank" rel="noreferrer">Buffer</a>. In Settings → API, create a key with access to your channels and posts, plus assets:write for media.</p>
 <p class="hint">The key can access all your Buffer organizations. This tab sends it through Fieldwork’s server to Buffer for each request. It is discarded on reload or disconnect.</p>
 <label>Buffer API key<input type="password" id="buffer-key" autocomplete="off" spellcheck="false"></label><button class="button primary" id="authorize">Find organizations</button>
 <div id="account-choice"></div><p id="connect-msg" role="status"></p></div>`);
 if(c)$('#disconnect').onclick=()=>{provider=null;$('#modal').close();draw()};
 const msg=$('#connect-msg'),choice=$('#account-choice'),auth=$('#authorize');
 auth.onclick=async()=>{
 const key=$('#buffer-key').value.trim();if(!key){msg.textContent='Enter the key created in Buffer.';return}
 auth.disabled=true;choice.replaceChildren();msg.textContent='Checking Buffer…';
 try{
 const {account}=await bufferCall(key,{action:'organizations'});if(!msg.isConnected||!$('#modal').open)return;
 if(!account?.organizations?.length)throw Error('No accessible Buffer organizations.');
 $('#buffer-key').value='';msg.textContent='';
 choice.innerHTML='<label>Buffer organization<select id="account-id">'+account.organizations.map((o,i)=>'<option value="'+i+'">'+esc(o.name)+'</option>').join('')+'</select></label><button class="button primary" id="choose-account">Connect channels</button>';
 $('#choose-account').onclick=async()=>{
 const selected=account.organizations[+$('#account-id').value];
 try{
 msg.textContent='Loading channels…';const result=await bufferCall(key,{action:'channels',organization:selected.id});
 if(!msg.isConnected||!$('#modal').open||owner!==org?.id)return;
 if(!result.channels?.length)throw Error('Add a social profile in Buffer, then try again.');
 provider={key,owner,account:selected,channels:result.channels};
 $('#modal').close();draw();toast(result.channels.length+' channels connected for this tab');
 if(after)delivery(after)
 }catch(err){msg.textContent=err.message}
 }
 }catch(err){msg.textContent=err.message}finally{auth.disabled=false}
 };
 $('#modal').addEventListener('close',()=>{auth.onclick=null;choice.replaceChildren();auth.closest('.link-manager')?.remove()},{once:true})
}
function channelPanel(){
 const c=connected();
 return `<section class="channels-panel"><div><h2>Social accounts</h2><p>${c?esc(c.account.name)+' · '+c.channels.map(x=>esc(x.name)+' ('+esc(x.service)+')').join(', '):'Optional · Connect Buffer to schedule or publish a finished post.'}</p></div>${c?'<button class="button primary" data-insights-account>Channel performance</button>':''}<button class="button" data-connect>${c?'Manage accounts':'Connect accounts'}</button></section>`
}
function delivery(id){
 const d=demoData.drafts.find(x=>x.id===id);
 if(!d||d.status!=='approved'||d.receipt||!d.caption.trim())return;
 const c=connected();if(!c)return connectDialog(id);
 const choices=c.channels.filter(x=>/^(twitter|linkedin|facebook|threads|bluesky|mastodon)$/i.test(x.service)||(d.attachment&&x.service==='instagram'));
 const zone=Intl.DateTimeFormat().resolvedOptions().timeZone;
 openModal(modalHead('Publish with Buffer',esc(org.name))+`<div class="link-manager">
 <label>Destination<select id="destination"><option value="">Choose an account</option>${choices.map((x,i)=>`<option value="${i}">${esc(x.service)} · ${esc(x.name)}</option>`).join('')}</select></label>
 <p class="hint">${d.attachment?'Confirmation uploads '+esc(d.attachment.name)+' to Buffer with this caption.':'Text-only post. Add media to use Instagram.'} Each network has its own requirements.</p>
 <div class="post-preview">${esc(d.caption)}</div><div id="delivery-media"></div>
 <label>Delivery<select id="send-mode"><option value="schedule">Schedule</option><option value="now">Publish now</option></select></label>
 <label id="time-box">Local date and time · ${esc(zone)}<input id="send-time" type="datetime-local" value="${esc(d.planned_date||localDay())}T${esc(org.postTime||'10:00')}"></label>
 <button id="send-review" class="button primary">Review delivery</button><div id="delivery-review" role="status"></div></div>`);
 if(d.attachment){const el=$('#delivery-media');mediaStore(d.attachment.key).then(blob=>{if(blob&&el.isConnected)placeMedia(el,blob)}).catch(()=>{});$('#modal').addEventListener('close',cleanRefs,{once:true})}
 const mode=$('#send-mode'),dest=$('#destination'),time=$('#send-time'),panel=$('#delivery-review'),review=$('#send-review');
 for(const el of [mode,dest,time])el.oninput=()=>{panel.replaceChildren();$('#time-box').hidden=mode.value==='now'};
 review.onclick=()=>{
 const ch=choices[dest.value],scheduled=mode.value==='schedule',when=new Date(time.value);
 if(!ch){panel.textContent='Choose the destination account.';return}
 if(scheduled&&!(when.getTime()>Date.now()+120000)){panel.textContent='Choose a time at least two minutes ahead.';return}
 const action=mode.value,at=scheduled?when.toISOString():null,caption=d.caption;
 panel.innerHTML=`<p>${scheduled?'Schedule for '+esc(when.toLocaleString())+' '+esc(zone):'Publish now'} to <strong>${esc(ch.name)} · ${esc(ch.service)}</strong>?</p><button class="button primary" id="confirm-delivery">${scheduled?'Confirm schedule':'Confirm and publish'}</button>`;
 $('#confirm-delivery').onclick=async()=>{
 if(c!==connected()||d.receipt||d.status!=='approved'||d.caption!==caption||d.sending)return;
 d.sending=true;const data=demoData,storage=draftKey;
 const controls=[mode,dest,time,review,$('#confirm-delivery')];controls.forEach(x=>x.disabled=true);
 panel.textContent='Waiting for Buffer…';
 try{
 const asset=await sendAttachment(c,d,panel);
 if(d.attachment&&!asset||c!==connected())throw Error('Delivery interrupted.');
 const result=await bufferCall(c.key,{action,channel:ch.id,text:caption,time:at,confirmed:true,asset});
 const post=result.createPost?.post;
 if(!post?.id||!['sent','scheduled','needs_approval','sending','draft'].includes(post.status))throw Error('Delivery unconfirmed. Check Buffer before retrying.');
 d.receipt={id:post.id,service:ch.service,account:ch.name,status:post.status,at:post.dueAt||at,requestedAt:new Date().toISOString()};
 d.channel=ch.service;d.planned_date=scheduled?time.value.slice(0,10):localDay();delete d.sending;
 localStorage.setItem(storage,JSON.stringify(data));
 if(panel.isConnected)$('#modal').close();if(demoData===data)await load();toast('Buffer confirmed · '+post.status)
 }catch(err){delete d.sending;panel.textContent=err.message+' Check Buffer before retrying.';controls.forEach(x=>x.disabled=false)}
 }
 }
}
function receipt(d){
 const r=d.receipt;
 return `<small class="receipt">Buffer · ${esc(r.status)} · ${esc(r.account)}${r.at?' · '+esc(new Date(r.at).toLocaleString()):''}</small>`
}
function managePost(d){
 if(d.receipt)return receipt(d)+'<a href="https://publish.buffer.com/" rel="noreferrer" target="_blank">Manage in Buffer ↗</a>';
 if(d.status==='approved')return `<button class="button primary small" data-deliver="${esc(d.id)}">Publish or schedule</button><button class="button small" data-draft="${esc(d.id)}">View & edit</button>`;
 if(d.status==='draft_needs_review')return `<button class="button small" data-draft="${esc(d.id)}">Review draft</button>`;
 return `<button class="button small" data-return="${esc(d.id)}">Restore</button>`
}
function workflowRows(drafts){
 if(draftLayout==='calendar')return calendarView(drafts);
 const row=d=>`<article class="editor-row">${d.attachment?`<button class="tiny-thumb" data-draft="${esc(d.id)}" data-editor-thumb="${esc(d.attachment.key)}" aria-label="Preview media"></button>`:''}<div><small>${esc(d.channel)} · ${esc(d.planned_date||'No date')}</small><h3>${esc(d.caption.split('\n')[0].slice(0,120))}</h3>${d.research_basis?.sources?.[0]?articleLink(d.research_basis.sources[0],'Source'):''}</div><span class="state-label">${d.receipt?'Sent to Buffer':d.status==='approved'?'Ready':d.status==='archived'?'Archived':'Needs review'}</span><div class="actions">${managePost(d)}</div></article>`;
 if(!drafts.length)return '<p class="hint">No matching drafts.</p>';
 if(draftLayout==='list')return drafts.map(row).join('');
 return [['draft_needs_review','Needs review'],['approved','Ready'],['delivery','Sent to Buffer'],...(showArchived?[['archived','Archived']]:[])].map(([id,label])=>{
 const list=drafts.filter(d=>(d.receipt?'delivery':d.status)===id);
 return `<section class="pipeline-lane"><header><h3>${label}</h3><span>${list.length}</span></header>${list.map(row).join('')||'<p class="hint">No items</p>'}</section>`
 }).join('')
}
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return;
 const a=b.dataset;
 if('connect' in a)connectDialog();
 if(a.deliver)delivery(a.deliver);
 if(a.return){const d=demoData.drafts.find(x=>x.id===a.return);if(d&&!d.receipt&&!d.sending){d.status='draft_needs_review';if($('#modal').open)$('#modal').close();saveDemo();load()}}
 if(a.draft&&org){
 const item=demoData.drafts.find(x=>x.id===a.draft);
 if(item?.sending||item?.receipt){
 e.stopImmediatePropagation();if(item.receipt)openModal(modalHead('Buffer delivery')+managePost(item)+'<p class="post-preview">'+esc(item.caption)+'</p>');else toast('Waiting for Buffer…')
 }
 }
},true)

async function channelInsights(){
 const c=connected();if(!c)return connectDialog();
 openModal(modalHead('Channel performance',esc(c.account.name)+' · recent sent posts')+`<div class="link-manager"><select id="insight-account" aria-label="Connected channel">${c.channels.map((x,i)=>`<option value="${i}">${esc(x.name)} · ${esc(x.service)}</option>`).join('')}</select><p>Metrics depend on the network. A zero may mean Buffer has no measurement yet.</p><div id="sent-insights" role="status"></div></div>`);
 const picker=$('#insight-account'),panel=$('#sent-insights');
 let version=0;
 picker.onchange=async()=>{
 const id=++version;panel.textContent='Reading sent posts…';
 try{
 const data=await bufferCall(c.key,{action:'performance',organization:c.account.id,channel:c.channels[picker.value].id});
 if(id!==version||c!==connected()||!panel.isConnected)return;
 panel.innerHTML=(data.posts?.edges||[]).map(({node:p})=>`<article class="post-preview"><small>${date(p.sentAt)}</small><p>${esc(p.text)}</p><strong>${(p.metrics||[]).map(x=>esc(x.type)+' '+num(x.value)).join(' · ')||'No metrics returned'}</strong></article>`).join('')||'No sent posts found.'
 const channel=c.channels[picker.value],rows=ownedRows(c,channel,data);
 if(rows.length){
 panel.insertAdjacentHTML('afterbegin','<button class="button primary" id="save-performance"></button><p>Only dated posts with external links are included. Zero metrics stay unknown.</p>');
 const save=$('#save-performance'),enabled=org.syncChannels?.includes(channel.id);
 save.textContent=enabled?'Stop refreshing this channel':'Add '+rows.length+' posts to dashboard';
 save.onclick=()=>{
 if(enabled)org.syncChannels=org.syncChannels.filter(id=>id!==channel.id);
 else{upsertPosts(org,rows);org.syncChannels=[...(org.syncChannels||[]),channel.id]}
 persistOrgs();$('#modal').close();view='research';sub='overview';load()
 }
 }
 }catch(err){if(version===id)panel.textContent=err.message}
 };
 picker.onchange()
}
document.addEventListener('click',e=>{if(e.target.closest('[data-insights-account]'))channelInsights()});

function ownedRows(c,channel,data){
 return (data.posts?.edges||[]).flatMap(({node:p})=>{
 if(!p.sentAt||!p.externalLink||!/^https:\/\//.test(p.externalLink)||!webURL(p.externalLink))return [];
 const metrics=Object.fromEntries((p.metrics||[]).filter(x=>x.value>0).map(x=>[x.type,x.value]));
 return [{brand:org.name,platform:channels.find(x=>x.toLowerCase()===channel.service.toLowerCase())||channel.service,title:p.text?.slice(0,190)||'Media post',text:p.text?.slice(0,1800)||'',url:p.externalLink,published_at:p.sentAt,providerChannel:channel.id,providerOrg:c.account.id,views:metrics.views??null,reactions:metrics.reactions,likes:metrics.likes,replies:metrics.comments,reposts:metrics.reposts,impressions:metrics.impressions,clicks:metrics.clicks}]
 })
}
async function refreshOwned(o){
 const c=connected();if(!c)return;
 for(const channel of c.channels.filter(ch=>o.syncChannels?.includes(ch.id))){
 try{
 const data=await bufferCall(c.key,{action:'performance',organization:c.account.id,channel:channel.id});
 if(o===org&&connected()===c)upsertPosts(o,ownedRows(c,channel,data))
 }catch{if(o===org)toast('Could not refresh '+channel.name)}
 }
}
