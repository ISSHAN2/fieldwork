"""Generate an interactive browser-local demo using wholly fictional fixture data."""
import json
import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from studio import state
from studio_data import Store
from studio_jobs import Worker, enqueue

ROOT = Path(__file__).resolve().parent
DEMO = ROOT / 'demo'

def build():
    DEMO.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        store = Store(Path(tmp) / 'fixture.sqlite3')
        posts = []
        topics = [
          ('How to reconcile invoices?', 'Invoice reconciliation checklist for freelancers. Match each payment to an invoice. #Invoicing', 'carousel'),
          ('What causes inventory discrepancies?', 'Stock counts, returned items and missing receipts. #Inventory', 'video'),
          ('How to reconcile invoices?', 'A walkthrough of invoice and receipt consistency. #Bookkeeping', 'tutorial'),
          ('How do I track overdue invoices?', 'Review due dates and follow up with customers. #Invoicing', 'article'),
          ('GST billing checklist', 'Check invoice details before filing. #GSTBilling', 'carousel'),
          ('How do I organize supplier records?', 'Compare purchase orders with delivery records. #Inventory', 'article'),
          ('What causes inventory discrepancies?', 'Review warehouse transfers and stock counts. #Inventory', 'video'),
          ('Invoice reminders without awkward calls', 'A practical communication workflow for outstanding bills. #CashFlow', 'article'),
          ('How do I track overdue invoices?', 'A method for organizing receivables by due date. #Invoicing', 'carousel'),
          ('Recurring invoice workflow', 'Set a review cadence for regular customers. #Invoicing', 'tutorial'),
          ('What should an expense record include?', 'Capture receipts and verify the transaction. #Bookkeeping', 'article'),
          ('Stock count checklist', 'Review stock records and document corrections. #Inventory', 'carousel')]
        for i in range(36):
            brand = ('ExampleInvoice','ExampleLedger','ExampleStock')[i%3]
            title,copy,format=topics[(i+(i//12)*2)%len(topics)]
            date = datetime.now(timezone.utc) - timedelta(days=(i*i*85)//1296 + 1)
            platform = ('linkedin','youtube','instagram')[(i+i//3)%3]
            posts.append(dict(brand=brand,platform=platform,url=f'https://example.com/fixture/{i}',
                              published_at=date.isoformat(),title=title,text=copy,format=format,
                              views=None if i%7==0 else 120+(i*173)%3200,
                              likes=None if i%5==0 else 12+(i*19)%200,
                              comments=None if i%5==0 else 2+i%13,source_kind='synthetic_fixture'))
        store.import_posts(posts)
        job = enqueue(store, 'draft', {'mode': 'caption'}, 'fixture')
        folder = Path(tmp) / 'draft'; folder.mkdir()
        Worker(store).create(store.job(job), folder)
        with store.connect() as db:
            db.execute("UPDATE jobs SET status='succeeded',stage='Fictional sample draft prepared' WHERE id=?", (job,))
        store.save_draft({**store.drafts()[0], 'campaign_path': None, 'flags': ['Fictional sample draft, not a published post.']})
        snapshots = {}
        for days in (30,90,180,365):
            for brand in ('','ExampleInvoice','ExampleLedger','ExampleStock'):
                for platform in ('','linkedin','youtube','instagram'):
                    row = state(store, {'days':[str(days)], 'brand':[brand], 'platform':[platform]})
                    row['token']='demo'
                    row['system']['sources']='Synthetic sample records only. Not live marketing data.'
                    snapshots[f'{days}|{brand}|{platform}'] = row
        for key, row in snapshots.items():
            name = key.replace('|', '--') or 'default'
            (DEMO / f'state-{name}.json').write_text(json.dumps(row, ensure_ascii=False, separators=(',',':')), encoding='utf-8')
    html = (ROOT / 'studio-web/index.html').read_text()
    html = html.replace('Fieldwork — Local Marketing Studio', 'Fieldwork — Company research')
    html = html.replace('%23105942','%232756dc').replace('%2395e4be','%2398d7ff').replace('<body>','<body class="browser-app">').replace('>LOCAL<','>WEB<').replace('>LIVE<','>SAMPLE<').replace('Local workspace','Sample workspace').replace('Runs on your laptop','Browser-local sample')
    (DEMO / 'index.html').write_text(html, encoding='utf-8')
    if os.environ.get('VERCEL_ENV') == 'preview':
        (DEMO / 'responsive.html').write_text('<title>Fieldwork width checks</title><style>body{background:#eceef4;display:flex;gap:15px}iframe{border:0;height:940px;flex:none}</style><iframe width="390" title="Phone" src="/"></iframe><iframe width="1024" title="Tablet" src="/"></iframe>')
    app = (ROOT / 'studio-web/app.js').read_text()
    start = app.index('async function request(path,body)')
    end = app.index('\nasync function load',start)
    app = app[:start] + """window.FIELDWORK_DEMO=true;
let demoData;const demoCache=new Map();
function sampleState(key){if(!/^(30|90|180|365)\\|(ExampleInvoice|ExampleLedger|ExampleStock)?\\|(linkedin|youtube|instagram)?$/.test(key))key='90||';if(!demoCache.has(key))demoCache.set(key,fetch('/state-'+key.replaceAll('|','--')+'.json').then(r=>{if(!r.ok)throw Error('Sample data unavailable');return r.json()}).catch(e=>{demoCache.delete(key);throw e}));return demoCache.get(key);}
function saveDemo(){try{localStorage.setItem(draftKey,JSON.stringify(demoData));}catch(e){toast('Local storage unavailable. Changes last only for this session.',true);}}
async function request(path,body){
 if(isNew())return {profile:{brand:'Get started'},drafts:[],jobs:[],analytics:{posts:[]},token:'demo'};
 const base=org?ownState():await sampleState('90||');
 if(!demoData){
  try{demoData=JSON.parse(localStorage.getItem(draftKey)||(!org&&localStorage.getItem('fieldwork-demo-v2')));}catch(e){}
  if(!demoData||!Array.isArray(demoData.drafts)||!Array.isArray(demoData.jobs)){demoData={drafts:structuredClone(base.drafts),jobs:structuredClone(base.jobs)};saveDemo();}
 }
 if(path.startsWith('/api/state?')){
  if(org?.research&&org.auto&&workday(org,new Date())&&!demoData.drafts.some(d=>d.slot===localDay())&&prepareDay(org,demoData))saveDemo();
  const q=new URLSearchParams(path.split('?')[1]);const key=[q.get('days')||'90',q.get('brand')||'',q.get('platform')||''].join('|');
  return {...structuredClone(org?base:await sampleState(key)),drafts:structuredClone(demoData.drafts),jobs:structuredClone(demoData.jobs)};
 }
 if(path==='/api/jobs'&&body?.kind==='draft'&&body.request?.mode==='caption'){
  const selected=base.analytics.posts.find(p=>p.id===body.request.source_id)||(org&&sourceCards(org).find(p=>p.id===body.request.source_id));if(body.request.source_id&&!selected)throw Error('Selected source unavailable');
  const topic=(body.request.topic||selected?.title||base.analytics.questions?.[0]?.question||'Invoice checklist').trim().slice(0,500);
  const created=new Date().toISOString(),id=crypto.randomUUID();
  if(org&&!body.request.topic?.trim()&&!selected)throw Error('Enter a topic or choose a source post.');const claim=base.profile.approved_claims?.[0]||'Keep records organized and review before sending.';
  const caption=org?[topic,selected?.text!==topic?selected?.text:'',org.message,org.cta,selected?.url].filter(Boolean).join('\\n\\n'):topic+'\\n\\n'+claim+'\\n\\n'+(base.profile.cta||'Review the checklist before your next invoice.');
  demoData.drafts.unshift({id,brand:base.profile.brand,created_at:created,caption,status:'draft_needs_review',mode:'caption',media:[],channel:body.request.channel||'Unassigned',planned_date:body.request.planned_date||'',research_basis:{rationale:org?(selected?'Based on your saved competitor post.':'Based on your organization brief.'):selected?'Fictional editorial topic linked to the selected sample observation.':'Original editorial topic and fictional business brief.',post_id:selected?.id||null,sources:selected?[selected.url]:[]},generation:org?'Prepared locally for review':'Browser-local sample',flags:org?[]:['Fictional example. Review before using any copy.'],daily:false});
  demoData.jobs.unshift({id:crypto.randomUUID(),kind:'draft',status:'succeeded',stage:'Sample caption prepared',created_at:created,updated_at:created});saveDemo();return {id};
 }
 if(path==='/api/drafts'&&body){const d=demoData.drafts.find(x=>x.id===body.id);if(!d||d.sending||d.receipt)throw Error('This draft is no longer editable.');if(!['draft_needs_review','approved','archived'].includes(body.status))throw Error('Unsupported draft state');d.caption=String(body.caption||'').slice(0,10000);d.status=body.status;d.channel=body.channel||d.channel||'Unassigned';d.planned_date=body.planned_date??d.planned_date??'';saveDemo();return {ok:true};}
 if(path==='/api/export')return {competitors:org?.peers,linkedSources:org?.extra,observations:org?.posts,...structuredClone(base),...(org?{research:org.research}:{}),drafts:structuredClone(demoData.drafts),jobs:structuredClone(demoData.jobs)};
 if(path.startsWith('/api/log/'))return {text:'Fictional sample execution. Caption generated deterministically in this browser; no real collection or AI model ran.'};
 throw Error('This action requires the local Fieldwork application.');
}
""" + app[end:]
    app = app.replace('window.FIELDWORK_DEMO=true;', 'window.FIELDWORK_DEMO=true;\n'+(ROOT / 'studio-web/organizations.js').read_text()+'\n'+(ROOT / 'studio-web/desk.js').read_text()+'\n'+(ROOT / 'studio-web/flow.js').read_text()+'\n'+(ROOT / 'studio-web/publish.js').read_text()+'\n'+(ROOT / 'studio-web/dashboard.js').read_text()+'\n'+(ROOT / 'studio-web/insights.js').read_text()+'\n'+(ROOT / 'studio-web/editor.js').read_text())
    (DEMO / 'app.js').write_text(app, encoding='utf-8')
    (DEMO / 'style.css').write_text('\n'.join((ROOT / 'studio-web' / name).read_text() for name in ('style.css','product.css','studio.css')), encoding='utf-8')

if __name__ == '__main__':
    build()

