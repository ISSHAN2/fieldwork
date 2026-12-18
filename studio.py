"""Local Marketing Studio. Standard-library server, no hosted AI or publishing."""
import argparse
import csv
import io
import json
import mimetypes
import re
import secrets
import sqlite3
import threading
import urllib.parse
import zipfile
from datetime import datetime,timedelta,timezone
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from campaign import validate_campaign
from studio_data import DATA,ENGINE,Store,analytics,canonical_url,hashtag_candidates,import_keywords,import_series,parse_csv,utcnow
from studio_jobs import Worker,enqueue,schedule_daily,seed_existing
from studio_planning import editorial_fields,opportunities,business_topics

STATIC=ENGINE/'studio-web'


def research_state(store):
    path=store.get('research_path')
    if not path or not Path(path).is_file():return {'sources':[],'evidence':{},'questions':[],'note':'Run company research to build a source ledger.'}
    value=json.loads(Path(path).read_text(encoding='utf-8'))
    result={key:value.get(key) for key in ('created_at','research_created_at','research_origin','sources','evidence','questions','trends')}
    strategy=Path(path).parent/'strategy.md'
    result['editorial_note']=strategy.read_text(encoding='utf-8') if strategy.is_file() else ''
    return result


def state(store,query=None):
    query=query or {}
    try:days=int(query.get('days',['90'])[0])
    except ValueError:raise ValueError('Invalid date window')
    if days not in (30,90,180,365):raise ValueError('Use a 30, 90, 180 or 365 day window')
    brand=query.get('brand',[''])[0];platform=query.get('platform',[''])[0]
    settings=store.get('daily')
    posts=store.posts()
    report=analytics(posts,days,brand,platform,settings.get('offset_minutes',330))
    seeds=store.get('profile')['research']['keywords']
    for field in ('keywords','phrases'):
        report[field].sort(key=lambda r:(not any(seed.casefold() in r['term'].casefold() for seed in seeds),-r['posts'],r['term']))
    report['opportunities']=opportunities(report)
    report['business_topics']=business_topics(report,seeds)
    report['hashtag_candidates']=hashtag_candidates(report['hashtags'],store.get('profile'),[p['brand'] for p in posts])
    drafts=store.drafts()
    for draft in drafts:
        for i,media in enumerate(draft.get('media',[])):
            media['url']='/media/'+urllib.parse.quote(draft['id'])+'/'+str(i)
            media.pop('path',None)
    with store.connect() as db:
        runs=db.execute('SELECT data,created FROM feed_runs ORDER BY id DESC LIMIT 1').fetchone()
        series=[json.loads(r['data']) for r in db.execute('SELECT data FROM series ORDER BY id DESC LIMIT 5')]
        events=[dict(r) for r in db.execute('SELECT created,kind,detail FROM events ORDER BY id DESC LIMIT 20')]
    jobs=store.jobs()
    for job in jobs:job.pop('request',None)
    return {'profile':store.get('profile'),'daily':settings,'feeds':store.get('feeds'),'analytics':report,'research':research_state(store),'drafts':drafts,'jobs':jobs,
            'feed_runs':json.loads(runs['data']) if runs else [],'series':series,'events':events,'local_insights':store.get('local_insights'),'keyword_estimates':store.get('keyword_estimates'),
            'filters':{'brands':sorted({p['brand'] for p in posts}),'platforms':sorted({p['platform'] for p in posts})},
            'system':{'local':True,'publishing':False,'scheduler':'Runs only while this app is running and the laptop is awake. One catch-up draft at most per day; no backlog flood.',
                      'time':utcnow(),'sources':'Public website research, limited official YouTube feeds, and operator imports. No paid social-listening dataset connected.'}}


def validate_daily(value):
    if not isinstance(value,dict):raise ValueError('Invalid daily settings')
    for key in ('enabled','use_local_model'):
        if not isinstance(value.get(key),bool):raise ValueError(key+' must be true or false')
    for key,low,high in (('hour',0,23),('minute',0,59),('offset_minutes',-720,840),('refresh_hours',6,168)):
        if isinstance(value.get(key),bool) or not isinstance(value.get(key),int) or not low<=value[key]<=high:raise ValueError('Invalid '+key)
    if value.get('mode') not in ('caption','image','video'):raise ValueError('Invalid daily output mode')
    return value


class Server(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,port,store):
        self.store=store;self.token=secrets.token_urlsafe(32);self.port=port
        super().__init__(('127.0.0.1',port),Handler)
        self.port=self.server_address[1]


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass

    def guard(self,write=False):
        allowed={'127.0.0.1:'+str(self.server.port),'localhost:'+str(self.server.port)}
        if self.headers.get('Host') not in allowed or self.headers.get('Sec-Fetch-Site')=='cross-site':raise ValueError('Invalid local host or cross-site request')
        if write:
            if self.headers.get('Origin') not in {'http://'+h for h in allowed}:raise ValueError('Write requires the local studio origin')
            if not secrets.compare_digest(self.headers.get('X-Studio-Token',''),self.server.token):raise ValueError('Invalid local session token; refresh the page')

    def headers_out(self,status,mime,length,extra=None):
        self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(length))
        self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self'; connect-src 'self'; frame-ancestors 'none'")
        for key,value in (extra or {}).items():self.send_header(key,value)
        self.end_headers()

    def send_json(self,value,status=200):
        data=json.dumps(value,ensure_ascii=False).encode('utf-8')
        self.headers_out(status,'application/json; charset=utf-8',len(data));self.wfile.write(data)

    def send_file(self,path):
        path=Path(path);size=path.stat().st_size;start=0;end=size-1;status=200;extra={'Accept-Ranges':'bytes'}
        value=self.headers.get('Range')
        if value:
            match=re.fullmatch(r'bytes=(\d+)-(\d*)',value)
            if not match:raise ValueError('Unsupported byte range')
            start=int(match[1]);end=min(int(match[2]) if match[2] else end,end)
            if start>end or start>=size:raise ValueError('Range outside file')
            status=206;extra['Content-Range']=f'bytes {start}-{end}/{size}'
        mime=mimetypes.guess_type(str(path))[0] or 'application/octet-stream'
        if path.suffix in ('.html','.js','.css'):mime+='; charset=utf-8'
        self.headers_out(status,mime,end-start+1,extra)
        with path.open('rb') as stream:
            stream.seek(start);remaining=end-start+1
            while remaining:
                block=stream.read(min(65536,remaining))
                if not block:break
                self.wfile.write(block);remaining-=len(block)

    def do_GET(self):
        try:
            self.guard();u=urllib.parse.urlsplit(self.path);path=u.path
            if path in ('/','/app.js','/style.css'):
                return self.send_file(STATIC/('index.html' if path=='/' else path[1:]))
            if path=='/api/state':
                result=state(self.server.store,urllib.parse.parse_qs(u.query));result['token']=self.server.token
                return self.send_json(result)
            if path=='/api/health':return self.send_json({'ok':True,'local':True,'app_id':'fieldwork_local_marketing_v1'})
            if path.startswith('/media/'):
                parts=path.strip('/').split('/')
                if len(parts)!=3:raise ValueError('Invalid media reference')
                draft=next((d for d in self.server.store.drafts() if d['id']==urllib.parse.unquote(parts[1])),None)
                index=int(parts[2])
                if not draft or not 0<=index<len(draft.get('media',[])):raise ValueError('Unknown asset')
                source=Path(draft['media'][index]['path']).resolve()
                if not any(source.is_relative_to(root.resolve()) for root in (ENGINE/'runs',DATA)) or source.suffix.lower() not in ('.png','.jpg','.jpeg','.webp','.mp4','.webm'):raise ValueError('Asset outside permitted library')
                return self.send_file(source)
            if path.startswith('/api/log/'):
                identifier=path.rsplit('/',1)[-1]
                if not re.fullmatch('[0-9a-f]{32}',identifier) or not self.server.store.job(identifier):raise ValueError('Unknown job')
                log=DATA/'jobs'/identifier/'worker.log'
                if not log.is_file():return self.send_json({'text':'No command log yet. See job stage for progress.'})
                with log.open('rb') as stream:stream.seek(max(0,log.stat().st_size-24000));body=stream.read().decode('utf-8',errors='replace')
                return self.send_json({'text':body})
            if path=='/api/export':
                result=state(self.server.store)
                return self.send_json({'exported_at':utcnow(),'profile':result['profile'],'analytics':result['analytics'],'research':result['research'],'drafts':result['drafts'],'limits':result['system']})
            return self.send_json({'error':'Not found'},404)
        except (OSError,ValueError,TypeError,KeyError,IndexError) as error:
            try:self.send_json({'error':str(error)},400)
            except (BrokenPipeError,ConnectionResetError):pass

    def do_POST(self):
        try:
            self.guard(True)
            length=int(self.headers.get('Content-Length','0'))
            if not 1<=length<=4_000_000:raise ValueError('Request must contain 1 byte–4 MB of JSON')
            if self.headers.get('Content-Type','').split(';')[0]!='application/json':raise ValueError('Use JSON')
            value=json.loads(self.rfile.read(length).decode('utf-8'))
            if not isinstance(value,dict):raise ValueError('Expected JSON object')
            path=urllib.parse.urlsplit(self.path).path;store=self.server.store
            if path=='/api/jobs':
                kind=value.get('kind');request=value.get('request',{})
                if not isinstance(request,dict):raise ValueError('Invalid job request')
                if kind in ('draft','daily') and request.get('mode','image') not in ('caption','image','video'):raise ValueError('Invalid output mode')
                if kind in ('draft','daily'):
                    editorial_fields(request)
                    if request.get('source_id') and not any(p['id']==request['source_id'] for p in store.posts()):raise ValueError('Unknown research source')
                if kind=='daily':
                    settings=store.get('daily');day=datetime.now(timezone(timedelta(minutes=settings['offset_minutes']))).date().isoformat()
                    request.update(date=day,mode=settings['mode'],use_local_model=settings['use_local_model'])
                    identifier=enqueue(store,kind,request,'daily:'+day)
                else:
                    nonce=value.get('request_id')
                    if not isinstance(nonce,str) or not re.fullmatch('[0-9a-f-]{32,36}',nonce):raise ValueError('Missing request id')
                    identifier=enqueue(store,kind,request,'manual:'+nonce)
                return self.send_json({'job_id':identifier},202)
            if path=='/api/import/posts':
                items=parse_csv(value['csv']) if 'csv' in value else value.get('posts')
                return self.send_json(store.import_posts(items))
            if path=='/api/import/trends':return self.send_json(import_series(store,value.get('csv',''),value.get('source',''),value.get('context','')))
            if path=='/api/import/keywords':return self.send_json(import_keywords(store,value.get('csv',''),value.get('source',''),value.get('country','')))
            if path=='/api/settings':
                if ('profile' in value or 'feeds' in value) and any(j['status'] in ('queued','running') for j in store.jobs()):
                    raise ValueError('Finish the queued/running jobs before changing the business or source watchlist. Your form input is retained.')
                updates={}
                if 'profile' in value:
                    profile=validate_campaign(value['profile'])
                    if profile['research'].get('website'):canonical_url(profile['research']['website'])
                    updates['profile']=profile
                if 'daily' in value:updates['daily']=validate_daily(value['daily'])
                if 'feeds' in value:
                    feeds=value['feeds']
                    if not isinstance(feeds,list) or len(feeds)>12:raise ValueError('Use at most 12 public feeds')
                    for feed in feeds:
                        if not isinstance(feed,dict) or not isinstance(feed.get('brand'),str) or not re.fullmatch('UC[A-Za-z0-9_-]{22}',feed.get('channel_id','')):raise ValueError('Invalid channel feed')
                    updates['feeds']=feeds
                with store.connect() as db:
                    for key,data in updates.items():db.execute('INSERT OR REPLACE INTO settings VALUES (?,?)',(key,json.dumps(data,ensure_ascii=False)))
                store.event('settings','Settings updated by local operator')
                return self.send_json({'saved':True})
            if path=='/api/shutdown':
                if any(j['status']=='running' for j in store.jobs()):raise ValueError('A job is running. Let it finish before stopping the studio.')
                if getattr(self.server,'worker',None):self.server.worker.stop.set()
                self.send_json({'stopping':True})
                threading.Thread(target=self.server.shutdown,daemon=True).start()
                return
            if path=='/api/drafts':
                draft=next((d for d in store.drafts() if d['id']==value.get('id')),None)
                if not draft:raise ValueError('Unknown draft')
                if draft['status']=='generating':raise ValueError('Wait for generation to finish before editing')
                caption=value.get('caption',draft['caption'])
                status=value.get('status',draft['status'])
                if not isinstance(caption,str) or not 1<=len(caption)<=6000:raise ValueError('Caption must contain 1–6000 characters')
                if status not in ('draft_needs_review','approved','archived'):raise ValueError('Invalid review status')
                draft.update(caption=caption,status=status,edited_at=utcnow(),**editorial_fields({**draft,**value}));store.save_draft(draft)
                return self.send_json({'saved':True})
            return self.send_json({'error':'Not found'},404)
        except (OSError,ValueError,TypeError,KeyError,IndexError,sqlite3.Error) as error:self.send_json({'error':str(error)},400)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=8210)
    parser.add_argument('--no-worker',action='store_true',help='Read-only/testing server; no scheduler or execution')
    args=parser.parse_args()
    store=Store();seed_existing(store)
    server=Server(args.port,store)
    worker=None
    if not args.no_worker:
        worker=Worker(store);server.worker=worker;worker.start()
    print(f'Local Marketing Studio: http://127.0.0.1:{args.port}',flush=True)
    print('No hosted AI or publishing. Daily drafts run only while this app is running.',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:
        if worker:worker.stop.set()
        server.server_close()


if __name__=='__main__':main()

