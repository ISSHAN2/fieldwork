import json
import contextlib
import io
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from discovery import Discovery, ddg_results
from engine import validate_brief, run_research, markdown, select_evidence
from research import main


class SearchFixture:
    allow_local = True  # Fixture hostnames only; no sockets or network.
    def __init__(self, results=None, fail=False, regional_empty=False):
        self.results = results or []
        self.fail, self.regional_empty = fail, regional_empty
        self.requests = []
    def allowed(self, url):
        return False
    def read(self, url, limit):
        self.requests.append(url)
        if self.fail:
            raise OSError('fixture search unavailable')
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get('q', [''])[0]
        results = [] if self.regional_empty and 'India' in query else self.results
        return json.dumps({'results': results}).encode(), url, {}


class DiscoveryTests(unittest.TestCase):
    def brief(self):
        return {'name': 'Client', 'category': 'web invoicing software', 'country': 'India',
                'target_customer': 'freelancers', 'keywords': ['invoicing'], 'website': 'https://client.test/'}
    def test_competitors_are_not_required(self):
        self.assertEqual(validate_brief(self.brief())['name'], 'Client')
    @patch('discovery.time.sleep')
    def test_live_result_urls_not_model_names_deduped_and_self_excluded(self, _):
        fixture = SearchFixture([{'url': u, 'title': 'Invoicing software'} for u in [
            'https://client.test/pricing', 'http://alpha.test/', 'https://www.alpha.test/pricing',
            'https://g2.com/compare/tools', 'https://freepatentsonline.com/123.html',
            'https://github.com/team/repo', 'https://talks.test/speaks',
            'https://beta.test/blog/best-tools', 'https://beta.test/product']])
        result = Discovery(fixture, limit=2)(self.brief())
        self.assertEqual([c['url'] for c in result['candidates']], ['https://alpha.test/', 'https://beta.test/product'])
        self.assertTrue(all(c['origin'] == 'discovered' for c in result['candidates']))
        self.assertTrue(all(c['discovery']['search_url'] for c in result['candidates']))
    @patch('discovery.time.sleep')
    def test_empty_region_broadens_without_claiming_local_eligibility(self, _):
        fixture = SearchFixture([{'url': 'https://alpha.test/', 'title': 'Alpha Invoicing software'}], regional_empty=True)
        result = Discovery(fixture, limit=1)(self.brief())
        self.assertEqual([a['query'] for a in result['attempts']], ['web invoicing software India', 'invoicing software'])
        self.assertIn('geographic suitability remains unverified', result['limits'])
    @patch('discovery.time.sleep')
    def test_optional_hint_is_not_duplicated(self, _):
        brief = self.brief(); brief['competitors'] = [{'name':'Alpha', 'url':'https://alpha.test/'}]
        fixture = SearchFixture([{'url':'https://alpha.test/pricing','title':'Alpha Invoicing software'}, {'url':'https://beta.test/','title':'Beta Invoicing software'}])
        result = Discovery(fixture, limit=2)(brief)
        self.assertEqual([c['name'] for c in result['candidates']], ['beta.test'])
    def test_unavailable_search_never_invents_candidates(self):
        result = Discovery(SearchFixture(fail=True))(self.brief())
        self.assertEqual(result['candidates'], [])
        self.assertEqual(result['status'], 'unavailable_or_no_candidates')
        self.assertLessEqual(len(result['attempts']), 3)
    def test_html_redirect_links_decoded(self):
        body = b'<a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Falpha.test%2F">Alpha</a>'
        self.assertEqual(ddg_results(body), [{'url':'https://alpha.test/', 'title':'Alpha'}])
    def test_challenge_is_not_parsed_or_bypassed(self):
        with self.assertRaises(ValueError): ddg_results(b'<form id="challenge-form">Blocked</form>')
    def test_empty_discovery_still_produces_honest_report(self):
        brief = self.brief(); brief['website'] = None
        result = run_research(brief, None, discoverer=lambda _: {
            'status':'unavailable_or_no_candidates', 'candidates':[], 'attempts':[], 'queries':[]})
        self.assertEqual(result['sources'], [])
        self.assertIn('not evidence that there are no competitors', markdown(result))
    def test_web_brief_marks_desktop_candidate_as_adjacent(self):
        source = {'id':'S1', 'status':'collected', 'blocks':['Invoicing Software for Mac'], 'evidence':[]}
        selected = select_evidence(source, self.brief())
        self.assertEqual(selected['relevance'], 'adjacent_platform')
    def test_discovered_alias_redirect_to_client_is_excluded(self):
        class Pages:
            def collect(self, source):
                return dict(source, status='collected', final_url='https://client.test/', blocks=['invoicing'], evidence=[], fields={}, follower_count=None, engagement_rate=None)
        result = run_research(self.brief(), Pages(), discoverer=lambda _: {'status':'candidates_found', 'attempts':[],
            'candidates':[{'name':'alias.test','url':'https://alias.test/','origin':'discovered'}]})
        self.assertEqual(result['sources'][1]['status'], 'excluded_self_redirect')
        self.assertEqual(result['sources'][1]['evidence'], [])
    @patch('discovery.time.sleep')
    def test_does_not_fill_shortlist_with_ambiguous_category_results(self, _):
        fixture = SearchFixture([{'url':'https://ambiguous.test/','title':'General company home'}])
        self.assertEqual(Discovery(fixture)(self.brief())['candidates'], [])
    @patch('discovery.time.sleep')
    def test_catalog_fallback_resolves_recorded_official_url(self, _):
        class Catalog(SearchFixture):
            def read(self, url, limit):
                if 'list=search' in url:
                    payload = {'query': {'search': [{'pageid': 10, 'title': 'Fixture product'}]}}
                elif 'pageids=' in url:
                    payload = {'query': {'pages': {'10': {'title':'Fixture product', 'extract':'An invoicing software application.', 'pageprops':{'wikibase_item':'Q10'}}}}}
                elif 'wbgetentities' in url:
                    payload = {'entities': {'Q10': {'claims': {'P856': [{'mainsnak': {'datavalue': {'value':'https://alpha.test/app'}}}]}}}}
                else:
                    payload = {'results': []}
                return json.dumps(payload).encode(), url, {}
        result = Discovery(Catalog(), limit=1)(self.brief())
        self.assertEqual(result['candidates'][0]['url'], 'https://alpha.test/app')
        self.assertEqual(result['candidates'][0]['discovery']['provider'], 'wikimedia_product_catalog')
    def test_cli_returns_partial_status_when_discovery_has_no_candidate_page(self):
        brief = self.brief(); brief['website'] = None
        report = run_research(brief, None, discoverer=lambda _: {'status':'unavailable_or_no_candidates', 'candidates':[], 'attempts':[], 'queries':[]})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'brief.json'; path.write_text(json.dumps(brief), encoding='utf-8')
            with patch('research.run_research', return_value=report), contextlib.redirect_stdout(io.StringIO()):
                code = main(['--brief', str(path), '--out', str(Path(tmp)/'report')])
            self.assertEqual(code, 2)
            self.assertTrue((Path(tmp)/'report/report.json').exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
