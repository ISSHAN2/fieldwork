import sys,tempfile,unittest
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio_data import Store,analytics
from studio_planning import editorial_fields,opportunities
from studio_jobs import build_draft_brief,Worker,enqueue

class PlanningTests(unittest.TestCase):
 def test_source_provenance_and_planning(self):
  with tempfile.TemporaryDirectory() as tmp:
   store=Store(Path(tmp)/'test.db')
   for i,brand in enumerate(('One','Two')):
    store.import_posts([dict(brand=brand,platform='youtube',url='https://example.com/'+str(i),published_at=datetime.now(timezone.utc).isoformat(),title='How to reconcile invoices?',text='How to reconcile invoices?')])
   report=analytics(store.posts()); rows=opportunities(report)
   self.assertEqual(len(rows),1);self.assertEqual(rows[0]['observations'],2);self.assertEqual(len(rows[0]['brands']),2)
   source=rows[0]['post_id']
   _,basis=build_draft_brief(store,'test','My review topic',source_id=source)
   self.assertEqual(basis['post_id'],source);self.assertIn(rows[0]['source_url'],basis['sources'])
   with self.assertRaises(ValueError):build_draft_brief(store,'test',source_id='missing')
   job=enqueue(store,'draft',{'mode':'caption','source_id':source,'channel':'LinkedIn','planned_date':'2027-01-01'})
   folder=Path(tmp)/'job';folder.mkdir();Worker(store).create(store.job(job),folder)
   draft=store.drafts()[0];self.assertEqual(draft['planned_date'],'2027-01-01');self.assertEqual(draft['channel'],'LinkedIn');self.assertEqual(draft['research_basis']['post_id'],source)
 def test_metadata_validation(self):
  for value in ({'channel':'unknown'},{'planned_date':'2026-02-30'},{'planned_date':None}):
   with self.assertRaises(ValueError):editorial_fields(value)

 def test_business_topic_scope_is_not_fixed_to_an_industry(self):
  from studio_planning import business_topics
  with tempfile.TemporaryDirectory() as tmp:
   store=Store(Path(tmp)/'test.db')
   store.import_posts([dict(brand='Garden Co',platform='youtube',url='https://example.com/garden',published_at=datetime.now(timezone.utc).isoformat(),title='How to grow orchids?',text='Orchid care and pruning')])
   rows=business_topics(analytics(store.posts()),['orchid','roses'])
   self.assertEqual(rows[0]['term'],'orchid');self.assertEqual(rows[0]['posts'],1);self.assertEqual(rows[1]['posts'],0)

 def test_workflow_adapters_preserve_archival_graph(self):
  import json
  from unittest.mock import patch
  import media
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'image.json'
   graph={str(i):{'inputs':{}} for i in [1,2,3,5,6,7,8,9,10]}
   path.write_text(json.dumps(graph))
   with patch.object(media,'IMAGE_TEMPLATE',path):
    made=media.image_graph('example',54,'test/image')
   self.assertEqual(made['5']['inputs']['text'],'example')
   self.assertEqual(made['8']['inputs']['seed'],54)
   self.assertEqual(json.loads(path.read_text()),graph)
   path=Path(tmp)/'video.json'
   graph={str(i):{'inputs':{}} for i in range(1,32)};path.write_text(json.dumps(graph))
   with patch.object(media,'VIDEO_TEMPLATE',path),patch.object(media,'VIDEO_SOURCE',None):
    made=media.video_graph('example','frame.png',42,'test/video')
   self.assertEqual(made['6']['inputs']['image'],'frame.png')
   self.assertEqual(made['12']['inputs']['width'],256)
   self.assertEqual(made['31']['inputs']['filename_prefix'],'test/video')
