import copy
import json
import sys
import unittest
import tempfile
import hashlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from campaign import package, validate_cache, validate_campaign
from media import IMAGE_TEMPLATE, VIDEO_SOURCE, VIDEO_TEMPLATE, image_graph, output_records, validate_graph, video_graph
from bundle_campaign import bundle


class CampaignTests(unittest.TestCase):
    def brief(self):
        return {'brand':'Demo', 'goal':'Explain the offering', 'audience':'Freelancers', 'customer_problem':'Invoice admin?', 'cta':'Review the demo', 'visual_brief':'A freelancer at a desk', 'data_classification':'hypothetical', 'approved_claims':['Create invoices'], 'research':{'name':'Research','category':'invoicing','country':'India','target_customer':'freelancers','keywords':['invoice']}}

    def test_competitor_claims_never_become_client_promises(self):
        brief=validate_campaign(self.brief())
        report={'created_at':'2026-11-11', 'sources':[{'id':'S1','name':'Competitor','status':'collected','url':'https://example.com','evidence':[{'id':'S1E1','text':'UNVERIFIED_COMPETITOR_SUPERLATIVE'}]}]}
        value=package(brief,report,'cache')
        self.assertIn('S1E1',value['evidence'])
        self.assertNotIn('UNVERIFIED_COMPETITOR_SUPERLATIVE',json.dumps(value['posts']))
        self.assertIn('Create invoices',value['posts'][0]['caption'])
        self.assertEqual(value['publishing'],'out_of_scope')

    def test_mismatched_market_cache_is_rejected(self):
        brief=self.brief()['research']
        report={'brief':copy.deepcopy(brief),'sources':[]}
        self.assertEqual(validate_cache(report,brief),report)
        report['brief']['country']='Canada'
        with self.assertRaises(ValueError):validate_cache(report,brief)

    def test_public_brand_claim_is_not_labeled_owner_approved(self):
        brief=self.brief()
        brief.update(claim_sources=['https://example.com/product'],caption_draft='An independent editorial draft.')
        value=package(validate_campaign(brief),{'sources':[]},'fixture')
        self.assertEqual(value['claims'][0]['kind'],'vendor_published_not_independently_verified')
        self.assertEqual(value['claims'][0]['source'],'https://example.com/product')
        self.assertEqual(value['posts'][0]['caption'],'An independent editorial draft.')

    @unittest.skipUnless((VIDEO_SOURCE and VIDEO_SOURCE.is_file()) or VIDEO_TEMPLATE.is_file(), "Optional local media workflow not installed")
    def test_square_video_profile_uses_requested_geometry(self):
        graph=video_graph('A shopkeeper','new-frame.png',42,'campaign/test',512,512)
        latents=[n for n in graph.values() if n['class_type']=='EmptyLTXVLatentVideo']
        self.assertTrue(latents)
        self.assertTrue(any(n['inputs']['width']==256 and n['inputs']['height']==256 for n in latents))

    @unittest.skipUnless(IMAGE_TEMPLATE.is_file(), "Optional local media workflow not installed")
    def test_image_reuse_removes_character_adapters_and_old_prompt(self):
        graph=image_graph('A commercial product photo',42,'campaign/test')
        self.assertNotIn('4',graph)
        self.assertNotIn('11',graph)
        self.assertEqual(graph['8']['inputs']['model'],['1',0])
        self.assertNotIn('minnieperson',json.dumps(graph).lower())
        self.assertEqual(graph['5']['inputs']['text'],'A commercial product photo')

    @unittest.skipUnless((VIDEO_SOURCE and VIDEO_SOURCE.is_file()) or VIDEO_TEMPLATE.is_file(), "Optional local media workflow not installed")
    def test_video_reuse_replaces_project_specific_prompt_and_first_frame(self):
        graph=video_graph('A product explainer shot','new-frame.png',42,'campaign/test')
        encoded=json.dumps(graph)
        self.assertIn('new-frame.png',encoded)
        self.assertIn('A product explainer shot',encoded)
        self.assertNotIn('mother',encoded)

    def test_outputs_require_real_output_records(self):
        self.assertEqual(output_records({'outputs':{}}),[])
        value=output_records({'outputs':{'1':{'images':[{'filename':'x.png','type':'temp'},{'filename':'y.png','type':'output'}]}}})
        self.assertEqual([x['filename'] for x in value],['y.png'])

    def test_unavailable_model_is_rejected_before_submission(self):
        graph={'1':{'class_type':'CLIPLoader','inputs':{'clip_name':'missing.safetensors'}}}
        schema={'CLIPLoader':{'input':{'required':{'clip_name':[['installed.safetensors']]}}}}
        with self.assertRaises(ValueError):validate_graph(graph,schema)

    def test_bundle_checks_campaign_provenance_and_escapes_untrusted_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            brief=validate_campaign(self.brief())
            brief['brand']='<script>untrusted()</script>'
            campaign=root/'campaign.json'
            campaign.write_text(json.dumps(package(brief,{'sources':[]},'fixture')),encoding='utf-8')
            digest=hashlib.sha256(campaign.read_bytes()).hexdigest()
            for kind,suffix in (('image','.png'),('video','.mp4')):
                folder=root/kind;folder.mkdir()
                (folder/('asset-1'+suffix)).write_bytes(b'unit fixture; not a real encoded asset')
                (folder/'job.json').write_text(json.dumps({'status':'rendered_needs_visual_review','kind':kind,'campaign_sha256':digest,'prompt_id':'fixture'}))
            target=bundle(campaign,root/'image',root/'video',root/'bundle')
            self.assertNotIn('<script>',(target/'index.html').read_text(encoding='utf-8'))
            (root/'video'/'job.json').write_text(json.dumps({'status':'rendered_needs_visual_review','kind':'video','campaign_sha256':'wrong'}))
            with self.assertRaises(ValueError):bundle(campaign,root/'image',root/'video',root/'rejected')
            self.assertFalse((root/'rejected').exists())

