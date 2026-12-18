// Media stays in IndexedDB. Only an explicit delivery confirmation sends draft bytes.
let assetDB;
function mediaStore(key,blob){
 assetDB??=new Promise((resolve,reject)=>{
 const req=indexedDB.open('Fieldwork media',1);
 req.onupgradeneeded=()=>req.result.createObjectStore('files');
 req.onerror=()=>reject(req.error);req.onsuccess=()=>resolve(req.result)
 });
 return assetDB.then(db=>new Promise((resolve,reject)=>{
 const tx=db.transaction('files',blob===undefined?'readonly':'readwrite');
 const store=tx.objectStore('files'),op=blob===undefined?store.get(key):blob?store.put(blob,key):store.delete(key);
 tx.oncomplete=()=>resolve(op.result);tx.onabort=()=>reject(tx.error)
 }))
}
const assetRefs=new Map();
function placeMedia(el,file,mini=false){
 if(assetRefs.has(el))URL.revokeObjectURL(assetRefs.get(el));
 assetRefs.delete(el);el.replaceChildren();if(!file)return;
 const video=file.type.startsWith('video/'),node=document.createElement(video?'video':'img');
 if(video){node.controls=!mini;node.playsInline=true;node.preload='metadata';node.muted=mini}
 else node.alt='Attached post image';
 const url=URL.createObjectURL(file);assetRefs.set(el,url);node.src=url;
 node.onerror=()=>{if(el.isConnected)el.textContent='This browser could not display the file. Try PNG, JPEG or MP4.'};
 el.append(node)
}
function cleanRefs(){
 for(const [el,url] of assetRefs)if(!el.isConnected||el.closest('dialog:not([open])')){el.querySelector('video')?.pause();URL.revokeObjectURL(url);assetRefs.delete(el)}
}
async function loadThumb(el){
 cleanRefs();
 try{const blob=await mediaStore(el.dataset.editorThumb);if(el.isConnected&&blob)placeMedia(el,blob,true)}
 catch{el.textContent='Media unavailable'}
}
function localAssets(){
 const items=S.drafts.filter(d=>d.attachment);
 return heading('','Asset library','Files saved with posts in this browser.',`<button class="button primary" data-compose-media>${glyph('add')} New post</button>`)+`<div class="asset-shelf">${items.map(d=>`<button data-draft="${d.id}" class="fw-box"><div data-editor-thumb="${esc(d.attachment.key)}"></div><strong>${esc(d.caption.split('\n')[0].slice(0,75))}</strong><small>${esc(d.attachment.name)}</small></button>`).join('')||'<section class="fw-box"><h2>No saved media yet</h2><p>Create a post and attach a photo, video or a graphic. Save it to see it here.</p></section>'}</div>`+creativeGuide()+workflowSetup()
}
function creativeGuide(){
 return `<details class="fw-box media-guide"><summary>How to make a post with photos or video</summary><ol>
 <li>Choose a source or start a new post. Edit the text and select a channel. The preview updates as you write.</li>
 <li>Choose a photo or video from your device, or make a title graphic here. Download your caption and file independently. Saved media stays in this browser.</li>
 <li>For AI renders, <a href="https://github.com/ISSHAN2/design-engineering/blob/fieldwork/analytics-editorial-workspace/projects/fieldwork/WORKFLOWS.md" target="_blank" rel="noreferrer">open the local setup guide ↗</a>. Download the entire repository. Run <code>python studio.py</code> in <code>projects/fieldwork</code>. ComfyUI needs a separate installation, matching nodes and model weights.</li>
 <li>In the local studio, select caption + image or caption + image + video. Verify the job in the generation queue, then attach the rendered file here. The hosted workspace cannot access your local GPU.</li>
 <li>Mark the post ready. To deliver it, connect Buffer, choose a channel and time, then confirm. A planned date alone stays local.</li></ol></details>`
}
function makeArtwork(caption,brandName,theme,video){
 const canvas=document.createElement('canvas');canvas.width=canvas.height=1080;
 const c=canvas.getContext('2d'),[base,accent,ink]=[['#102957','#356cf3','#fff'],['#ffe5ca','#ff845c','#332232'],['#10382e','#57cd91','#fff']][theme];
 const words=(caption.split('\n').find(x=>x.trim())||brandName).trim().slice(0,155).split(/\s+/);
 const draw=t=>{
 c.fillStyle=base;c.fillRect(0,0,1080,1080);
 const g=c.createRadialGradient(920,970,20,920,970,810);g.addColorStop(0,accent);g.addColorStop(1,base);
 c.fillStyle=g;c.fillRect(0,0,1080,1080);c.lineWidth=2;
 for(let i=0;i<19;i++){c.strokeStyle=ink;c.globalAlpha=.22;c.beginPath();c.ellipse(945,1080,210+i*26,390+i*9,i*.044+t*Math.PI*2,0,Math.PI*2);c.stroke()}
 c.globalAlpha=1;c.fillStyle=ink;c.font='600 39px system-ui';c.fillText(brandName,76,115,920);
 c.font='700 76px system-ui';const lines=[''];for(const word of words){const l=lines.length-1;const line=(lines[l]+' '+word).trim();if(lines[l]&&c.measureText(line).width>920)lines.push(word);else lines[l]=line}
 lines.slice(0,7).forEach((line,i)=>c.fillText(line+(i===6&&lines.length>7?'…':''),76,300+i*89,920))
 };
 draw(0);
 if(!video)return new Promise(resolve=>canvas.toBlob(resolve,'image/png'));
 return new Promise((resolve,reject)=>{
 if(!canvas.captureStream||!window.MediaRecorder)return reject(Error('Video recording is unavailable here. Attach a video from your device.'));
 const stream=canvas.captureStream(25),mimeType=['video/mp4','video/webm'].find(x=>MediaRecorder.isTypeSupported(x));
 if(!mimeType){stream.getTracks().forEach(x=>x.stop());return reject(Error('Use an uploaded video in this browser.'))}
 const recorder=new MediaRecorder(stream,{mimeType}),chunks=[];
 recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};
 recorder.onerror=()=>reject(Error('Recording failed. Try a shorter title or attach a file.'));
 recorder.onstop=()=>{stream.getTracks().forEach(x=>x.stop());resolve(new Blob(chunks,{type:mimeType}))};
 recorder.start();const start=performance.now();
 function animate(now){const t=Math.min(1,(now-start)/5000);draw(t);if(t===1)recorder.stop();else requestAnimationFrame(animate)}
 requestAnimationFrame(animate)
 })
}
async function composePost(id=null,p=null,initial='',planned=''){
 const o=org,prev=demoData.drafts.find(d=>d.id===id);
 if(!o||prev?.sending||prev?.receipt||id&&!prev)return;
 const item=prev||{id:crypto.randomUUID(),brand:o.name,created_at:new Date().toISOString(),mode:'caption',media:[],channel:o.channel||'LinkedIn',planned_date:planned,caption:p?suggestion(o,p):initial,research_basis:p?{post_id:p.id,sources:[p.url],rationale:'Adapted from '+p.platform}:null,generation:'Written in Fieldwork',flags:[]};
 let blob=null,meta=item.attachment,loading=!!meta,changed=false;
 const basis=item.research_basis?.sources?.[0],options=sourceCards(o);
 openModal(modalHead(prev?'Edit post':'Create post',esc(o.name)+' · Saved on this device')+`<div class="post-builder"><section>
 <div class="field-pair"><label>Channel<select id="post-network">${channelOptions(item.channel)}</select></label><label>Planned date<input id="post-day" type="date" value="${esc(item.planned_date)}"></label></div>
 ${basis?`<p>${articleLink(basis,'View source')} · Check the wording before sharing.</p>`:!prev&&options.length?`<label>Start from research<select id="from-research"><option value="">Write your own post</option>${options.map((x,i)=>`<option value="${i}">${esc(x.title?.slice(0,96)||x.url)}</option>`).join('')}</select></label>`:''}
 <label>Caption<textarea id="editor-copy" rows="7" maxlength="10000" placeholder="What do you want people to take away?">${esc(item.caption)}</textarea></label>
 <div class="actions"><button class="quiet" id="save-text">${glyph('export')} Save text</button><button class="quiet" id="copy-text">Copy caption</button><small id="post-length"></small></div>
 <div class="attach-tools"><h3>Photo or video</h3><div class="actions"><button class="button" id="choose-file">${glyph('add')} Attach file</button><input type="file" id="local-media" accept="image/jpeg,image/png,image/webp,video/mp4,video/webm,video/quicktime" hidden><select id="art-theme" aria-label="Graphic theme"><option>Ocean</option><option>Peach</option><option>Forest</option></select></div>
 <div class="actions"><button class="button" id="still">Create graphic</button><button class="button" id="motion">Make 5s video</button></div>
 <small>Graphics use the first line of your caption. Recreate after editing. Files up to 40 MB.</small><div id="attachment-info"></div></div>
 ${creativeGuide()}</section>
 <section class="preview-area"><div><span class="preview-name">${esc(o.name.charAt(0))}</span><div><strong>${esc(o.name)}</strong><small id="network-label"></small></div></div>
 <p id="live-text"></p><div id="live-media"></div></section>
 </div><div id="edit-status" role="status"></div><div class="actions post-footer">${prev?'<button class="quiet" id="archive-item">Archive</button>':''}<button class="button" id="save-item">Save draft</button><button class="button primary" id="ready-item">Mark ready ${glyph('arrow')}</button></div>`);
 const dialog=$('#modal'),copy=$('#editor-copy'),net=$('#post-network'),day=$('#post-day'),info=$('#attachment-info'),out=$('#live-media'),msg=$('#edit-status');
 cleanRefs();dialog.addEventListener('close',cleanRefs,{once:true});
 function update(){
 $('#live-text').textContent=copy.value||'Your post preview appears here.';
 $('#network-label').textContent=net.value+' · Preview';$('#post-length').textContent=copy.value.length+' characters'
 }
 copy.oninput=net.onchange=update;update();
 if($('#from-research'))$('#from-research').onchange=e=>{
 const selected=options[e.target.value];if(!selected){item.research_basis=null;return}
 if(copy.value&& !confirm('Replace the current caption with a draft from this source?')){e.target.value='';return}
 copy.value=suggestion(o,selected);item.research_basis={post_id:selected.id,sources:[selected.url]};update()
 };
 function render(){
 placeMedia(out,blob);
 info.innerHTML=meta?`<small>${esc(meta.name)} · ${Math.ceil(meta.size/1024)} KB</small><div class="actions"><button class="quiet" id="download-file">Download media</button><button class="quiet" id="remove-file">Remove</button></div>`:'';
 if(meta){
 $('#download-file').onclick=()=>{if(blob)download(meta.name,blob,blob.type)};
 $('#remove-file').onclick=()=>{meta=blob=null;changed=true;msg.textContent='';render()}
 }
 }
 function attach(file,name){
 if(!file?.size||file.size>40*1024*1024||! /^(image\/(png|jpeg|webp)|video\/(mp4|webm|quicktime))$/.test(file.type)){msg.textContent='Choose a JPEG, WebP, PNG, MP4, MOV or WebM up to 40 MB.';return}
 blob=file;meta={key:crypto.randomUUID(),type:file.type,name,size:file.size};changed=true;msg.textContent='';render()
 }
 $('#choose-file').onclick=()=>{if(!loading)$('#local-media').click()};
 $('#local-media').onchange=e=>{const f=e.target.files[0];if(f)attach(f,f.name)};
 for(const k of ['still','motion'])$('#'+k).onclick=async()=>{
 if(loading)return;
 if(!copy.value.trim()){msg.textContent='Write a headline first.';return}
 loading=true;msg.textContent=k==='motion'?'Rendering five seconds of video. Keep this tab visible…':'Creating graphic…';
 try{const result=await makeArtwork(copy.value,o.name,$('#art-theme').selectedIndex,k==='motion');
 if(copy.isConnected)attach(result,'fieldwork.'+result.type.split('/')[1])
 }catch(err){msg.textContent=err.message}finally{loading=false}
 };
 $('#save-text').onclick=()=>download('fieldwork-post.txt',copy.value,'text/plain');
 $('#copy-text').onclick=async()=>{try{await navigator.clipboard.writeText(copy.value);msg.textContent='Caption copied.'}catch{copy.select();msg.textContent='Copy the selected text.'}};
 async function save(state){
 if(loading){msg.textContent='Wait for the media to finish.';return}
 if(!copy.value.trim()&&state!=='archived'){msg.textContent='Add a caption first.';copy.focus();return}
 if(meta&&!blob&&state!=='archived'){msg.textContent='Replace or remove the missing file.';return}
 const d={...item,caption:copy.value.trim(),channel:net.value,planned_date:day.value,status:state,attachment:meta};
 loading=true;
 try{
 if(changed&&blob)await mediaStore(meta.key,blob);
 const data={...demoData,drafts:prev?demoData.drafts.map(x=>x.id===id?d:x):[d,...demoData.drafts]};
 localStorage.setItem(draftKey,JSON.stringify(data));demoData=data;
 if(changed&&item.attachment)mediaStore(item.attachment.key,null).catch(()=>{});
 dialog.close();draftQuery='';draftFilter='all';view='studio';draftLayout='list';composeOpen=false;
 history.replaceState(null,'','#studio');await load();window.scrollTo(0,0);
 toast(state==='approved'?'Post ready. Download it now or choose delivery.':state==='archived'?'Post archived.':'Draft saved.')
 }catch{msg.textContent='Could not save locally. Download the caption and media before closing.'}finally{loading=false}
 }
 $('#save-item').onclick=()=>save('draft_needs_review');$('#ready-item').onclick=()=>save('approved');
 if(prev)$('#archive-item').onclick=()=>save('archived');
 if(meta){
 try{blob=await mediaStore(meta.key);if(!blob)throw Error();if(info.isConnected)render()}catch{msg.textContent='Media missing on this device. Replace or remove it.';if(info.isConnected)render()}finally{loading=false}
 }
}
document.addEventListener('click',e=>{if(e.target.closest('[data-compose-media]'))composePost()});

async function sendAttachment(c,d,panel){
 if(!d.attachment)return;
 const file=await mediaStore(d.attachment.key);
 if(!file)throw Error('This attachment is missing. Reattach it first.');
 const post=async values=>{
 if(c!==connected()||!panel.isConnected||!$('#modal').open)throw Error('Upload interrupted.');
 const res=await fetch('/api/media',{method:'POST',redirect:'error',headers:{Authorization:'Bearer '+c.key,'Content-Type':'application/json'},body:JSON.stringify({...values,confirmed:true}),signal:AbortSignal.timeout(30000)});
 const data=await res.json();if(!res.ok)throw Error(data.error);return data
 };
 const {upload}=await post({start:true,size:file.size,organization:c.account.id,ext:file.type.split('/')[1].replace('quicktime','mov')});
 let offset=0;
 while(offset<file.size){
 panel.textContent='Uploading to Buffer · '+Math.floor(100*offset/file.size)+'%';
 const part=file.slice(offset,offset+2*1024*1024);
 const data=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=reject;reader.readAsDataURL(part)});
 const result=await post({upload,data,offset});offset+=part.size;
 if(result.asset&&offset===file.size)return result.asset;
 if(result.offset!==offset)break
 }
 throw Error('The attachment upload was not confirmed.')
}
