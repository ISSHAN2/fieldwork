import copy
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio_data import Store,analytics,clean_post,fetch_feed,import_keywords,import_series,tokens
from studio_jobs import Worker,build_draft_brief,enqueue,schedule_daily,seed_existing
from studio import Server,validate_daily
from studio_insights import validate as validate_insights


class StudioDataTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.store=Store(self.root/'test.sqlite3')
    def tearDown(self):self.temp.cleanup()
    def post(self,**changes):
        value={'brand':'Fixture brand','platform':'youtube','url':'https://example.com/post/1','published_at':'2026-11-16T09:00:00+05:30','title':'GST billing tutorial','text':'GST billing for inventory. #GSTBilling','views':100}
        value.update(changes);return value

    def test_recorded_collection_date_survives_reimport(self):
        post=clean_post(self.post(collected_at='2026-10-01T10:00:00+00:00'))
        self.assertEqual(post['collected_at'],'2026-10-01T10:00:00+00:00')
        self.assertIn('imported_at',post)

    def test_expensive_research_requests_share_active_job(self):
        for kind in ('feeds','research','insights'):
            first=enqueue(self.store,kind)
            self.assertEqual(first,enqueue(self.store,kind))

    def test_empty_local_findings_are_not_accepted(self):
        with self.assertRaises(ValueError):validate_insights({'findings':[],'opportunities':[]},{'source1'})

    def test_import_is_atomic_and_deduplicates_tracking_urls(self):
        self.store.import_posts([self.post(url='https://example.com/post/1?utm_source=test')])
        result=self.store.import_posts([self.post(views=200)])
        self.assertEqual(result['updated'],1);self.assertEqual(len(self.store.posts()),1)
        self.assertEqual(self.store.posts()[0]['views'],200)
        with self.assertRaises(ValueError):self.store.import_posts([self.post(url='https://example.com/new'),self.post(views=-1)])
        self.assertEqual(len(self.store.posts()),1)
        self.assertIsNone(self.store.posts()[0]['likes'])

    def test_metric_validation_and_timezone_required(self):
        for changes in ({'views':True},{'views':'NaN'},{'published_at':'2026-11-16T09:00:00'},{'url':'file:///secret'}):
            with self.assertRaises(ValueError):clean_post(self.post(**changes))

    def test_document_frequency_and_literal_phrase_support(self):
        p=clean_post(self.post(text='GST billing for inventory. GST billing GST billing #GSTBilling'))
        result=analytics([p],30,now=datetime(2026,11,17,tzinfo=timezone.utc))
        self.assertEqual(next(x['posts'] for x in result['keywords'] if x['term']=='billing'),1)
        self.assertNotIn('billing inventory',[x['term'] for x in result['phrases']])
        self.assertEqual(result['hashtags'][0]['term'],'gstbilling')
        self.assertFalse(any(x['eligible_for_timing_test'] for x in result['timing']))

    def test_unicode_marks_and_hashtags_preserved(self):
        self.assertIn('बिलिंग',tokens('बिलिंग और स्टॉक'))
        p=clean_post(self.post(text='बिलिंग और स्टॉक #बिलिंग'))
        result=analytics([p],30,now=datetime(2026,11,17,tzinfo=timezone.utc))
        self.assertEqual(result['hashtags'][0]['term'],'बिलिंग')

    def test_timing_gate_requires_comparable_metrics_in_same_bucket(self):
        posts=[clean_post(self.post(url='https://example.com/'+str(i),likes=i,comments=2,published_at=f'2026-11-{2+i*7:02d}T09:00:00+05:30')) for i in range(3)]
        result=analytics(posts,30,now=datetime(2026,11,18,tzinfo=timezone.utc))
        self.assertEqual(len([r for r in result['timing'] if r['eligible_for_timing_test']]),1)
        self.assertEqual(result['timing'][0]['hour'],9)
        self.assertEqual(result['timing'][0]['median_likes_comments'],3)

    def test_trends_import_retains_censoring_and_rejects_fabricated_scale(self):
        csv='Category: All categories\n\nWeek,GST billing: (India)\n2026-11-01,100\n2026-11-08,<1\n'
        result=import_series(self.store,csv,'https://trends.google.com/trends/','India; same query and date window')
        self.assertIsNone(result['series'][0]['points'][1]['value'])
        self.assertTrue(result['series'][0]['points'][1]['censored_below_one'])
        with self.assertRaises(ValueError):import_series(self.store,'Date,term\n2026-11-01,101','https://example.com','India')

    def test_search_estimates_are_separate_from_observed_language(self):
        result=import_keywords(self.store,'keyword,volume,difficulty,intent\ngst billing,100,20,commercial','https://example.com/report','India')
        self.assertEqual(result['imported'],1)
        self.assertIn('provider_estimates',self.store.get('keyword_estimates')['kind'])
        self.assertEqual(self.store.posts(),[])

    def test_daily_slot_persists_and_is_exactly_once_per_local_date(self):
        settings=self.store.get('daily');settings.update(enabled=True,hour=9,minute=0,offset_minutes=330);self.store.set('daily',settings)
        self.assertIsNone(schedule_daily(self.store,datetime(2026,11,17,3,0,tzinfo=timezone.utc)))
        first=schedule_daily(self.store,datetime(2026,11,17,4,0,tzinfo=timezone.utc))
        self.assertEqual(first,schedule_daily(Store(self.store.path),datetime(2026,11,17,15,0,tzinfo=timezone.utc)))
        self.assertNotEqual(first,schedule_daily(self.store,datetime(2026,11,18,4,0,tzinfo=timezone.utc)))
        self.assertEqual(len(self.store.jobs()),2)

    def test_manual_custom_topic_is_not_mislabeled_observed_demand(self):
        self.store.import_posts([self.post(brand='ExampleInvoice')])
        brief,basis=build_draft_brief(self.store,'fixture',topic='My editorial idea')
        self.assertIn('Operator-supplied',basis['rationale'])
        self.assertIn('My editorial idea',brief['caption_draft'])

    def test_caption_workflow_end_to_end_without_inference_or_media(self):
        seed_existing(self.store)
        identifier=enqueue(self.store,'draft',{'mode':'caption'},'fixture-caption')
        folder=self.root/'job';folder.mkdir()
        result=Worker(self.store).create(self.store.job(identifier),folder)
        draft=next(d for d in self.store.drafts() if d['id']==result['draft_id'])
        self.assertEqual(draft['status'],'draft_needs_review')
        self.assertEqual(draft['media'],[])
        self.assertTrue((folder/'caption.txt').is_file())
        self.assertIn('no LLM',draft['generation'])

    def test_model_insights_reject_unknown_source_ids(self):
        value={'findings':[{'summary':'Claim','uncertainty':'Needs review','evidence_ids':['invented']}],'opportunities':[]}
        with self.assertRaises(ValueError):validate_insights(value,{'real'})

    def test_feed_ratings_never_become_likes(self):
        xml=b'''<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:m="http://search.yahoo.com/mrss/"><entry><yt:videoId>abcdefghijk</yt:videoId><title>Fixture title</title><published>2026-11-16T00:00:00Z</published><m:group><m:description>Fixture</m:description><m:community><m:statistics views="123"/><m:starRating count="50"/></m:community></m:group></entry></feed>'''
        class Response:
            url='https://www.youtube.com/feeds/videos.xml'
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def read(self,n):return xml
        with patch('studio_data.urllib.request.build_opener') as opener:
            opener.return_value.open.return_value=Response()
            posts,meta=fetch_feed({'brand':'Fixture','channel_id':'UC'+'a'*22})
        normalized=clean_post(posts[0]);self.assertEqual(normalized['views'],123);self.assertIsNone(normalized['likes'])
        self.assertIn('not complete',meta['coverage'])


class StudioHTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.store=Store(Path(self.temp.name)/'test.sqlite3')
        self.server=Server(0,self.store);self.base='http://127.0.0.1:'+str(self.server.port)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    def tearDown(self):self.server.shutdown();self.server.server_close();self.thread.join();self.temp.cleanup()
    def get(self,path):
        with urllib.request.urlopen(self.base+path) as response:return json.load(response)
    def post(self,path,value,origin=None,token=None):
        req=urllib.request.Request(self.base+path,data=json.dumps(value).encode(),headers={'Content-Type':'application/json','Origin':origin or self.base,'X-Studio-Token':token or self.server.token})
        with urllib.request.urlopen(req) as response:return json.load(response)

    def test_live_state_and_duplicate_requests(self):
        state=self.get('/api/state');self.assertEqual(state['profile']['brand'],'ExampleInvoice')
        body={'kind':'draft','request':{'mode':'caption'},'request_id':'a'*32}
        first=self.post('/api/jobs',body)
        self.assertEqual(first,self.post('/api/jobs',body));self.assertEqual(len(self.store.jobs()),1)

    def test_cross_origin_and_bad_token_cannot_write(self):
        for kwargs in ({'origin':'https://untrusted.test'},{'token':'invalid'}):
            with self.assertRaises(urllib.error.HTTPError):self.post('/api/settings',{'daily':self.store.get('daily')},**kwargs)

    def test_settings_batch_is_atomic(self):
        profile=copy.deepcopy(self.store.get('profile'));profile['brand']='Changed'
        with self.assertRaises(urllib.error.HTTPError):self.post('/api/settings',{'profile':profile,'daily':{'enabled':'invalid'}})
        self.assertEqual(self.store.get('profile')['brand'],'ExampleInvoice')

    def test_media_cannot_expose_arbitrary_local_file(self):
        self.store.save_draft({'id':'unsafe','created_at':'2026-11-17','media':[{'path':'C:/Windows/win.ini','kind':'image'}]})
        with self.assertRaises(urllib.error.HTTPError):urllib.request.urlopen(self.base+'/media/unsafe/0')
