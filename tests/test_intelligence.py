import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from acquisition import TextBlocks, structured_offers
from engine import run_research, select_evidence, validate_report, validate_brief, markdown
from intelligence import company_dossier


class IntelligenceTests(unittest.TestCase):
    def brief(self):
        return {'name':'Client', 'category':'web invoicing software', 'country':'Canada',
                'target_customer':'freelancers', 'keywords':['invoicing','invoices','recurring'],
                'goal':'Compare supported options without guessing.',
                'questions':['Do they support recurring invoices?', 'Do they offer payroll integration?'],
                'competitors':[{'name':'Alpha', 'url':'https://alpha.example/'}]}
    def source(self, **changes):
        value = {'id':'S1', 'name':'Alpha', 'url':'https://alpha.example/', 'role':'candidate',
                 'status':'collected', 'final_url':'https://alpha.example/', 'observed_at':'2026-11-11T00:00:00+00:00',
                 'blocks':['We do not support recurring invoices.', 'Simple invoicing for freelancers.'],
                 'fields':{}, 'evidence':[], 'follower_count':None, 'engagement_rate':None}
        value.update(changes)
        return value
    def report(self):
        owner = self
        class Pages:
            def collect(self, source): return owner.source(**source)
        return run_research(self.brief(), Pages())
    def test_preserves_complete_statement_and_negation(self):
        source = select_evidence(self.source(), self.brief())
        self.assertIn('We do not support recurring invoices.', [e['text'] for e in source['evidence']])
        self.assertLessEqual(sum(len(e['text'].split()) for e in source['evidence']),24)
    def test_custom_questions_show_matches_and_unknowns_not_invented_answers(self):
        questions = self.report()['decision_brief']['custom_questions']
        self.assertEqual(questions[0]['status'],'relevant_vendor_passages_found')
        self.assertEqual(questions[1]['status'],'not_answered_by_collected_evidence')
        self.assertTrue(any(a['source_id'] is None for a in self.report()['decision_brief']['next_actions']))
    def test_decision_citations_cannot_point_to_another_source(self):
        report = self.report()
        report['decision_brief']['next_actions'][0]['evidence_ids'] = ['S2E1']
        with self.assertRaises(ValueError): validate_report(report)
    def test_regional_url_is_cue_not_verified_eligibility(self):
        source = select_evidence(self.source(final_url='https://alpha.example/us/product'), self.brief())
        dossier = company_dossier(source, self.brief())
        self.assertEqual(dossier['bucket'],'verify_market')
        self.assertEqual(dossier['market_context']['url_region_cue'],'United States')
        self.assertIn('not proof',dossier['market_context']['note'])
    def test_parser_ignores_navigation_and_handles_structured_offer(self):
        parser = TextBlocks()
        parser.feed('<nav>invoicing menu</nav><p>Invoice software.</p><script type="application/ld+json">'+json.dumps({
            '@type':'Offer','name':'Pro','price':'12','priceCurrency':'USD'})+'</script>')
        parser.flush()
        self.assertNotIn('invoicing menu', parser.blocks)
        offers = structured_offers(parser.structured,'https://alpha.example/pricing')
        self.assertEqual(offers[0]['amount'],'12')
        self.assertEqual(offers[0]['currency'],'USD')
        self.assertIsNone(offers[0]['billing_period'])
        self.assertFalse(offers[0]['independent_verification'])
    def test_missing_pricing_is_not_claimed_to_be_unpublished(self):
        source = select_evidence(self.source(), self.brief())
        self.assertEqual(company_dossier(source,self.brief())['pricing_status'],'not_extracted')
        self.assertIn('does not mean no pricing exists', markdown(self.report()))
    def test_questions_are_optional_and_bounded(self):
        brief = self.brief(); brief['questions'] = ['x']*6
        with self.assertRaises(ValueError): validate_brief(brief)
    def test_full_sentence_page_provenance_retained(self):
        source = self.source(block_urls=['https://alpha.example/pricing','https://alpha.example/'])
        selected = select_evidence(source,self.brief())
        self.assertEqual(selected['evidence'][0]['page_url'],'https://alpha.example/pricing')
        self.assertNotIn('block_urls',selected)
    def test_faq_question_alone_is_not_claimed_as_answer_evidence(self):
        source = select_evidence(self.source(blocks=['Do you support recurring invoices?']),self.brief())
        self.assertEqual(source['evidence'],[])
    def test_faq_answer_keeps_question_context_and_conditions(self):
        source = select_evidence(self.source(blocks=['Do you support recurring invoices?','Yes, on paid plans only.']),self.brief())
        self.assertEqual(source['evidence'][0]['text'],'Yes, on paid plans only.')
        self.assertIn('recurring',source['evidence'][0]['preceding_question_terms'])
    def test_pricing_questions_use_existing_structured_fields(self):
        owner = self
        class Pages:
            def collect(self, source):
                return owner.source(**source, structured_offers=[{'amount':'12','currency':'USD','plan':None,'billing_period':None,'page_url':'https://alpha.example/pricing'}])
        brief = self.brief(); brief['questions'] = ['What are the published prices?']
        report = run_research(brief,Pages())
        self.assertEqual(report['decision_brief']['custom_questions'][0]['status'],'partial_pricing_evidence_found')
        report['decision_brief']['custom_questions'][0]['matches'][0]['structured_offer_indices']=[99]
        with self.assertRaises(ValueError): validate_report(report)


if __name__ == '__main__': unittest.main(verbosity=2)
