"""Persistent local research corpus and deterministic, inspectable analytics."""
import collections
import csv
import hashlib
import io
import json
import math
import re
import sqlite3
import statistics
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
DATA = ENGINE/'studio-data'
IST = timezone(timedelta(minutes=330))
DEFAULT_FEEDS = []
STOP = set('the and for with your this that from have are was were you our their into how what why when can does using use more best software business businesses app video learn www https com channel subscribe also get all not will has to of in a an on is it as at by or be we do us ka ki ke aur hai se ko mein kya kaise bhi ek'.split())
PILLARS = [
    ('GST & compliance',r'\bgst\b|gstr|e.?invoice|e.?way|tax|compliance|hsn'),
    ('Stock & inventory',r'inventory|stock|godown|warehouse|batch|expiry'),
    ('Billing & invoicing',r'invoic|billing|receipt|quotation|billbook'),
    ('Payments & cash flow',r'payment|receivable|payable|cash.?flow|dues|khata'),
    ('Pricing & offers',r'pricing|discount|free trial|subscription|offer'),
    ('How-to & education',r'how to|tutorial|guide|kaise|step.by.step|demo'),
]


def utcnow():
    return datetime.now(timezone.utc).isoformat()


def parsed_date(value):
    if not isinstance(value,str):raise ValueError('A timestamp with timezone is required')
    result=datetime.fromisoformat(value.replace('Z','+00:00'))
    if result.tzinfo is None:raise ValueError('Timestamp must include a timezone, e.g. +05:30')
    return result.astimezone(timezone.utc)


def canonical_url(value):
    if not isinstance(value,str) or len(value)>3000:raise ValueError('Invalid source URL')
    u=urllib.parse.urlsplit(value)
    if u.scheme not in ('http','https') or not u.hostname or u.username or u.password:raise ValueError('Use an HTTP(S) source URL without credentials')
    query=[(k,v) for k,v in urllib.parse.parse_qsl(u.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid')]
    return urllib.parse.urlunsplit((u.scheme,u.netloc.lower(),u.path,urllib.parse.urlencode(query),''))


def count(value,name):
    if value in (None,''):return None
    if isinstance(value,bool) or not re.fullmatch(r'\d+',str(value).strip()):raise ValueError(name+' must be a nonnegative integer or blank')
    n=int(value)
    if n>10**15:raise ValueError(name+' exceeds supported range')
    return n


def clean_post(raw):
    if not isinstance(raw,dict):raise ValueError('Each post must be an object')
    result={}
    for field in ('brand','platform','text'):
        value=raw.get(field)
        if not isinstance(value,str) or not value.strip():raise ValueError('Post requires '+field)
        result[field]=value.strip()[:12000 if field=='text' else 150]
    result['platform']=result['platform'].lower()
    result['url']=canonical_url(raw.get('url'))
    result['published_at']=parsed_date(raw.get('published_at')).isoformat()
    result['title']=str(raw.get('title') or result['text'].split('\n')[0])[:400]
    result['format']=str(raw.get('format') or 'unknown')[:60]
    result['language']=str(raw.get('language') or 'unknown')[:40]
    result['source_kind']=str(raw.get('source_kind') or 'user_import')[:100]
    result['paid_status']=raw.get('paid_status') if raw.get('paid_status') in ('paid','organic','unknown') else 'unknown'
    for field in ('likes','comments','shares','views','followers','impressions','reach','saves','clicks','leads'):
        result[field]=count(raw.get(field),field)
    result['collected_at']=parsed_date(raw['collected_at']).isoformat() if raw.get('collected_at') else utcnow()
    result['imported_at']=utcnow()
    result['id']=hashlib.sha256((result['brand']+'|'+result['platform']+'|'+result['url']).encode()).hexdigest()[:24]
    return result


class Store:
    def __init__(self,path=None):
        self.path=Path(path or DATA/'studio.sqlite3')
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS posts(id TEXT PRIMARY KEY,data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,kind TEXT NOT NULL,status TEXT NOT NULL,stage TEXT NOT NULL,request TEXT NOT NULL,result TEXT,error TEXT,created TEXT NOT NULL,updated TEXT NOT NULL,dedup TEXT UNIQUE);
            CREATE TABLE IF NOT EXISTS drafts(id TEXT PRIMARY KEY,data TEXT NOT NULL,created TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,created TEXT NOT NULL,kind TEXT NOT NULL,detail TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS feed_runs(id INTEGER PRIMARY KEY,created TEXT NOT NULL,data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS series(id INTEGER PRIMARY KEY,created TEXT NOT NULL,data TEXT NOT NULL);''')
        if self.get('profile') is None:
            profile=json.loads((ENGINE/'examples/sample-campaign.json').read_text(encoding='utf-8'))
            self.set('profile',profile)
            self.set('feeds',[])
            self.set('daily',{'enabled':False,'hour':9,'minute':0,'offset_minutes':330,'mode':'image','use_local_model':False,'refresh_hours':48})

    def connect(self):
        db=sqlite3.connect(self.path,timeout=20)
        db.row_factory=sqlite3.Row
        db.execute('PRAGMA journal_mode=WAL')
        return db

    def get(self,key,default=None):
        with self.connect() as db:row=db.execute('SELECT value FROM settings WHERE key=?',(key,)).fetchone()
        return json.loads(row['value']) if row else default

    def set(self,key,value):
        with self.connect() as db:db.execute('INSERT OR REPLACE INTO settings VALUES (?,?)',(key,json.dumps(value,ensure_ascii=False)))

    def event(self,kind,detail):
        with self.connect() as db:db.execute('INSERT INTO events(created,kind,detail) VALUES(?,?,?)',(utcnow(),kind,str(detail)[:2000]))

    def import_posts(self,items):
        if not isinstance(items,list) or not 1<=len(items)<=1000:raise ValueError('Import 1–1000 posts at a time')
        posts=[clean_post(item) for item in items]  # Validate entire batch before any mutation.
        added=updated=0
        with self.connect() as db:
            for post in posts:
                exists=db.execute('SELECT 1 FROM posts WHERE id=?',(post['id'],)).fetchone()
                db.execute('INSERT OR REPLACE INTO posts VALUES (?,?)',(post['id'],json.dumps(post,ensure_ascii=False)))
                if exists:updated+=1
                else:added+=1
        self.event('post_import',f'{added} new, {updated} updated')
        return {'added':added,'updated':updated,'total_batch':len(posts)}

    def posts(self):
        with self.connect() as db:rows=db.execute('SELECT data FROM posts').fetchall()
        return sorted([json.loads(r['data']) for r in rows],key=lambda p:p['published_at'],reverse=True)

    def job(self,identifier):
        with self.connect() as db:row=db.execute('SELECT * FROM jobs WHERE id=?',(identifier,)).fetchone()
        if not row:return None
        value=dict(row)
        for field in ('request','result'):value[field]=json.loads(value[field]) if value[field] else None
        return value

    def jobs(self):
        with self.connect() as db:ids=[r['id'] for r in db.execute('SELECT id FROM jobs ORDER BY created DESC LIMIT 40')]
        return [self.job(i) for i in ids]

    def drafts(self):
        with self.connect() as db:rows=db.execute('SELECT data FROM drafts ORDER BY created DESC').fetchall()
        return [json.loads(r['data']) for r in rows]

    def save_draft(self,value):
        with self.connect() as db:db.execute('INSERT OR REPLACE INTO drafts VALUES (?,?,?)',(value['id'],json.dumps(value,ensure_ascii=False),value.get('created_at',utcnow())))


def parse_csv(body):
    if not isinstance(body,str) or len(body)>3_000_000:raise ValueError('CSV exceeds 3 MB')
    return list(csv.DictReader(io.StringIO(body.lstrip('\ufeff'))))


def fetch_feed(feed):
    cid=feed.get('channel_id','')
    if not re.fullmatch(r'UC[A-Za-z0-9_-]{22}',cid):raise ValueError('Use a verified YouTube channel ID beginning UC')
    brand=str(feed.get('brand','')).strip()
    if not brand:raise ValueError('Feed needs a brand name')
    url='https://www.youtube.com/feeds/videos.xml?channel_id='+cid
    request=urllib.request.Request(url,headers={'User-Agent':'LocalMarketingStudio/1.0 (public feed reader)'})
    # Fixed public endpoint, direct requests, no proxy or arbitrary target URLs.
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request,timeout=20) as response:
        final=urllib.parse.urlsplit(response.url)
        if final.scheme!='https' or final.hostname not in ('www.youtube.com','youtube.com'):raise ValueError('Unexpected feed redirect')
        body=response.read(1_000_001)
    if len(body)>1_000_000 or b'<!DOCTYPE' in body.upper() or b'<!ENTITY' in body.upper():raise ValueError('Unsupported or oversized feed XML')
    root=ET.fromstring(body)
    ns={'a':'http://www.w3.org/2005/Atom','m':'http://search.yahoo.com/mrss/','yt':'http://www.youtube.com/xml/schemas/2015'}
    posts=[]
    for entry in root.findall('a:entry',ns)[:30]:
        title=entry.findtext('a:title','',ns)
        vid=entry.findtext('yt:videoId','',ns)
        if not re.fullmatch(r'[A-Za-z0-9_-]{11}',vid):continue
        description=entry.findtext('m:group/m:description','',ns)
        stats=entry.find('m:group/m:community/m:statistics',ns)
        posts.append({'brand':brand,'platform':'youtube','url':'https://www.youtube.com/watch?v='+vid,'title':title,'text':title+'\n'+description[:8000],
                      'published_at':entry.findtext('a:published','',ns),'format':'video_or_short_unspecified','views':stats.get('views') if stats is not None else None,
                      'source_kind':'official_youtube_public_feed','paid_status':'unknown'})
    return posts,{'brand':brand,'url':url,'entries':len(posts),'checked_at':utcnow(),'status':'collected',
                  'coverage':'Recent feed entries only; not complete history. Views are current observations. Rating count is not treated as likes. No impressions, comments or retention supplied.'}


def refresh_feeds(store):
    runs=[]
    for feed in store.get('feeds',[]):
        try:
            posts,run=fetch_feed(feed)
            run['import']=store.import_posts(posts) if posts else {'added':0,'updated':0}
        except (OSError,ValueError,ET.ParseError) as error:
            run={'brand':feed.get('brand'),'status':'unavailable','error':str(error)[:500],'checked_at':utcnow()}
        runs.append(run)
    with store.connect() as db:db.execute('INSERT INTO feed_runs(created,data) VALUES (?,?)',(utcnow(),json.dumps(runs)))
    return runs


STOP.update('है हैं के की का और में को से लिए कैसे क्या एक यह पर भी करने करें आप अपने'.split())
STOP.update('try subscribe download click follow welcome learn today helps help one across multiple while keep'.split())


def word_sequence(text):
    value=re.sub(r'https?://\S+',' ',unicodedata.normalize('NFC',text.lower()))
    value=''.join(c if c.isalnum() or unicodedata.category(c).startswith('M') or c=='-' else ' ' for c in value)
    return value.split()


def tokens(text):
    return [w for w in word_sequence(text) if len(w)>2 and w not in STOP and any(c.isalpha() for c in w)]


def topic_text(post,repeated=None):
    title=post['title']
    lines=[]
    for line in post['text'].splitlines():
        cleaned=line.strip().lstrip('👉🔗➡️📲 ')
        if cleaned==title or cleaned.startswith('#'):continue
        if re.match(r'^(try|download|subscribe|click|follow|visit|watch|sign up|book a|learn more|join|get started)\b',cleaned,re.I):continue
        if re.search(r"don't forget|do not forget|if .*helpful|like (?:this|the) video|subscribe (?:to|for)",cleaned,re.I):continue
        if repeated and (post['brand'],cleaned.casefold()) in repeated:continue
        lines.append(cleaned)
    return title+'\n'+'\n'.join(lines)[:900]


def hashtag_candidates(tags,profile,brands):
    normalize=lambda value:''.join(c for c in value.lower() if c.isalnum())
    own=normalize(profile['brand'])
    rivals=[normalize(b) for b in brands if normalize(b)!=own]
    seeds=[normalize(w) for w in profile['research']['keywords'] if len(normalize(w))>=3]
    out=[]
    for row in tags:
        term=normalize(row['term'])
        if any(r and r in term for r in rivals):continue
        if (own and own in term) or any(seed in term for seed in seeds):
            out.append({**row,'basis':'Observed tag matched to the business brief; relevance candidate, not a proven performance driver.'})
    return out[:6]


def analytics(posts,days=90,brand='',platform='',offset=330,now=None):
    now=now or datetime.now(timezone.utc)
    start=now-timedelta(days=days)
    selected=[p for p in posts if start<=parsed_date(p['published_at'])<=now and (not brand or p['brand']==brand) and (not platform or p['platform']==platform)]
    previous=[p for p in posts if start-timedelta(days=days)<=parsed_date(p['published_at'])<start and (not brand or p['brand']==brand) and (not platform or p['platform']==platform)]
    words=collections.defaultdict(list);phrases=collections.defaultdict(list);tags=collections.defaultdict(list);pillars=collections.defaultdict(list)
    brand_terms={w for p in selected for w in word_sequence(p['brand'])}
    line_counts=collections.Counter((p['brand'],line.strip().casefold()) for p in selected for line in set(p['text'].splitlines()) if len(line.strip())>35 and line.strip()!=p['title'])
    repeated={key for key,n in line_counts.items() if n>=3}
    daily=collections.defaultdict(list);timing=collections.defaultdict(list)
    for post in selected:
        # Title/first 600 chars reduce boilerplate domination; evidence remains inspectable.
        cleaned=topic_text(post,repeated)
        ts=[w for w in tokens(cleaned) if w not in brand_terms]
        for word in set(ts):words[word].append(post)
        pairs=set()
        for segment in re.split(r'[\n.!?;]',cleaned):
            sequence=word_sequence(segment)
            for i in range(len(sequence)-1):
                pair=sequence[i:i+2]
                if all(len(w)>2 and w not in STOP and w not in brand_terms and any(c.isalpha() for c in w) for w in pair):pairs.add(' '.join(pair))
        for phrase in pairs:phrases[phrase].append(post)
        for raw in set(re.findall(r'#([^\s#.,!?;:()\[\]{}]+)',post['text'])):
            tag=''.join(c for c in raw.lower() if c.isalnum() or unicodedata.category(c).startswith('M') or c=='_')
            if tag:tags[tag].append(post)
        found=False
        for label,pattern in PILLARS:
            if re.search(pattern,post['title']+' '+post['text'][:1200],re.I):pillars[label].append(post);found=True
        if not found:pillars['Other / review'].append(post)
        local=parsed_date(post['published_at']).astimezone(timezone(timedelta(minutes=offset)))
        daily[local.date().isoformat()].append(post)
        timing[(post['platform'],local.weekday(),local.hour)].append(post)
    def result(group):
        out=[]
        for term,rows in group.items():
            views=[p['views'] for p in rows if p.get('views') is not None]
            interactions=[p['likes']+p['comments'] for p in rows if p.get('likes') is not None and p.get('comments') is not None]
            out.append({'term':term,'posts':len(rows),'median_views':statistics.median(views) if views else None,'view_sample':len(views),
                        'median_likes_comments':statistics.median(interactions) if interactions else None,'interaction_sample':len(interactions),
                        'examples':[{'id':p['id'],'title':p['title'],'url':p['url'],'brand':p['brand']} for p in rows[:20]]})
        return sorted(out,key=lambda x:(-x['posts'],x['term']))
    comparisons=[]
    for b in sorted({p['brand'] for p in selected}):
        rows=[p for p in selected if p['brand']==b]
        views=[p['views'] for p in rows if p.get('views') is not None]
        comparisons.append({'brand':b,'posts':len(rows),'platforms':sorted({p['platform'] for p in rows}),'median_views':statistics.median(views) if views else None,
                            'first_post':min(p['published_at'] for p in rows),'last_post':max(p['published_at'] for p in rows)})
    heat=[]
    for (network,weekday,hour),rows in timing.items():
        interactions=[p['likes']+p['comments'] for p in rows if p.get('likes') is not None and p.get('comments') is not None]
        heat.append({'platform':network,'weekday':weekday,'hour':hour,'posts':len(rows),'median_likes_comments':statistics.median(interactions) if interactions else None,
                     'eligible_for_timing_test':len(interactions)>=3})
    questions=[]
    for post in selected:
        title=post['title']
        if '?' in title or re.search(r'\b(how|what|why|kaise|kya)\b',title,re.I):questions.append({'question':title,'url':post['url'],'brand':post['brand'],'basis':'Question in published brand content, not independently observed customer demand'})
    return {'posts':selected,'count':len(selected),'previous_count':len(previous),'period':{'days':days,'from':start.isoformat(),'to':now.isoformat(),'offset_minutes':offset},
            'brands':comparisons,'keywords':result(words)[:35],'phrases':result(phrases)[:30],'hashtags':result(tags)[:30],'pillars':result(pillars),
            'timeline':[{'date':d,'posts':len(rows),'known_views':sum(p['views'] for p in rows if p.get('views') is not None),'view_sample':sum(p.get('views') is not None for p in rows)} for d,rows in sorted(daily.items())],
            'timing':heat,'questions':questions[:30],
            'limits':['Collected/imported sample, not complete platform coverage.','Views are snapshots, not daily view growth; post age and promotion can affect comparisons.',
                      'Keyword frequency is document frequency, not search volume. Hashtag presence is not proof of effectiveness.',
                      'Timing recommendations require at least three posts with likes AND comments in the same platform/day/hour bucket; this is a pilot heuristic, not statistical proof.',
                      'Pillars are multi-label rule classifications; inspect examples. Question-shaped brand content is not the same as customer questions.']}


def import_series(store,body,source,context):
    canonical_url(source)
    if not isinstance(context,str) or not context.strip():raise ValueError('Describe geography, filters and comparison settings')
    rows=list(csv.reader(io.StringIO(body.lstrip('\ufeff'))))
    header_index=next((i for i,row in enumerate(rows) if row and row[0].strip().lower() in ('day','week','month','date')),None)
    if header_index is None:raise ValueError('No Day/Week/Month/Date header found in Trends CSV')
    header=rows[header_index];series=[]
    for col in range(1,len(header)):
        points=[]
        for row in rows[header_index+1:]:
            if len(row)<=col or not re.fullmatch(r'\d{4}-\d{2}(?:-\d{2})?',row[0].strip()):continue
            raw=row[col].strip()
            if raw=='<1':points.append({'date':row[0],'value':None,'censored_below_one':True});continue
            try:value=float(raw)
            except ValueError:continue
            if not math.isfinite(value) or not 0<=value<=100:raise ValueError('Trends indices must be 0–100')
            points.append({'date':row[0],'value':value})
        if points:series.append({'name':header[col],'points':points})
    if not series:raise ValueError('No valid index series found')
    result={'source':source,'context':context.strip(),'kind':'user_imported_relative_search_interest_not_volume','series':series,'imported_at':utcnow()}
    with store.connect() as db:db.execute('INSERT INTO series(created,data) VALUES (?,?)',(utcnow(),json.dumps(result)))
    return result


def import_keywords(store,body,source,country):
    canonical_url(source)
    if not isinstance(country,str) or not country.strip():raise ValueError('Provide the keyword dataset geography')
    rows=parse_csv(body)
    if not 1<=len(rows)<=1000:raise ValueError('Import 1–1000 keyword rows')
    output=[]
    for raw in rows:
        row={k.strip().lower().replace(' ','_'):v for k,v in raw.items() if k}
        word=row.get('keyword','').strip()
        if not 1<=len(word)<=300:raise ValueError('Each keyword row requires a keyword')
        volume=row.get('volume',row.get('search_volume','')).replace(',','').strip()
        if volume.lower() in ('n/a','-'):volume=''
        difficulty=row.get('difficulty',row.get('keyword_difficulty','')).strip()
        if difficulty.lower() in ('n/a','-'):difficulty=''
        kd=float(difficulty) if difficulty else None
        if kd is not None and (not math.isfinite(kd) or not 0<=kd<=100):raise ValueError('Difficulty must be 0–100 or blank')
        output.append({'keyword':word,'volume':count(volume,'estimated volume'),'difficulty':kd,'intent':row.get('intent','unknown')[:100]})
    result={'source':source,'country':country.strip(),'imported_at':utcnow(),'kind':'operator_imported_provider_estimates_not_social_reach','rows':output}
    store.set('keyword_estimates',result)
    return {'imported':len(output)}
