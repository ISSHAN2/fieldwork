"""Bounded zero-cost search adapters; no model-generated competitor names."""
import json
import re
import time
import urllib.parse
from html.parser import HTMLParser

from acquisition import public_url

DDG = 'https://html.duckduckgo.com/html/'
# Public instances observed in the SearXNG registry during development, not an SLA.
SEARX = ()  # Public-instance probes were unreliable; no random instance fan-out by default.
MWMBL = 'https://api.mwmbl.org/api/v2/search/'
EXCLUDED = {'duckduckgo.com', 'bing.com', 'google.com', 'youtube.com', 'facebook.com',
            'instagram.com', 'linkedin.com', 'reddit.com', 'wikipedia.org', 'g2.com',
            'capterra.com', 'getapp.com', 'trustpilot.com', 'quora.com', 'zapier.com',
            'github.com', 'gitlab.com', 'freepatentsonline.com', 'patents.google.com',
            'unsplash.com', 'seclists.org', 'stackoverflow.com', 'stackexchange.com', 'stackshare.io'}


def host(url):
    name = (urllib.parse.urlsplit(url).hostname or '').lower()
    return name[4:] if name.startswith('www.') else name


def related_host(a, b):
    return a == b or a.endswith('.'+b) or b.endswith('.'+a)


def candidate_url(url):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
        return None
    domain = host(url)
    if any(related_host(domain, excluded) for excluded in EXCLUDED):
        return None
    if re.search(r'/(?:blog|news|reviews?|articles?|guides|docs|speaks|talks|events)(?:/|$)|/best-|/top-\d', parsed.path, re.I):
        return None
    return urllib.parse.urlunsplit(('https', parsed.netloc, parsed.path or '/', '', ''))


class Results(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.current = None
        self.items = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a' and 'result__a' in attrs.get('class', '').split():
            self.current = {'href': attrs.get('href', ''), 'title': ''}
    def handle_data(self, text):
        if self.current is not None:
            self.current['title'] += text
    def handle_endtag(self, tag):
        if tag == 'a' and self.current is not None:
            self.items.append(self.current)
            self.current = None


def ddg_results(body):
    text = body.decode('utf-8', errors='replace')
    if 'challenge-form' in text or 'anomaly.js' in text or 'Unfortunately, bots use DuckDuckGo too' in text:
        raise ValueError('Search challenge encountered; no bypass attempted')
    parser = Results(); parser.feed(text)
    results = []
    for item in parser.items:
        href = urllib.parse.urljoin(DDG, item['href'])
        parsed = urllib.parse.urlsplit(href)
        if related_host(host(href), 'duckduckgo.com'):
            href = urllib.parse.parse_qs(parsed.query).get('uddg', [''])[0]
        if href:
            results.append({'url': href, 'title': re.sub(r'\s+', ' ', item['title']).strip()[:160]})
    return results


class Discovery:
    def __init__(self, collector, limit=5, searx_instances=SEARX):
        self.collector, self.limit = collector, limit
        self.searx_instances = searx_instances
        self.disabled = set()
        self.last_api_request = 0

    def search(self, query, attempts):
        if MWMBL not in self.disabled:
            url = MWMBL+'?'+urllib.parse.urlencode({'q': query})
            attempt = {'provider': 'mwmbl_anonymous_api', 'query': query, 'search_url': url}
            try:
                delay = 1.1-(time.monotonic()-self.last_api_request)
                if delay > 0:
                    time.sleep(delay)
                self.last_api_request = time.monotonic()
                body, _, _ = self.collector.read(url, 1_000_000)
                payload = json.loads(body)
                if not isinstance(payload, dict) or not isinstance(payload.get('results'), list):
                    raise ValueError('Unexpected search API response')
                found = [{'url': r['url'], 'title': str(r.get('title', ''))[:160]} for r in payload['results'][:20] if isinstance(r, dict) and isinstance(r.get('url'), str)]
                attempt.update(status='results' if found else 'empty', result_count=len(found),
                               monthly_usage=payload.get('monthly_usage'), monthly_limit=payload.get('monthly_limit'))
                attempts.append(attempt)
                # A valid empty regional query should broaden on the next query, not
                # spray other services. Authentication/payment is never attempted.
                return found, attempt
            except (OSError, ValueError, TypeError) as error:
                attempt.update(status='unavailable', error=str(error)); attempts.append(attempt)
                self.disabled.add(MWMBL)
        url = DDG+'?'+urllib.parse.urlencode({'q': query})
        if DDG not in self.disabled:
            attempt = {'provider': 'duckduckgo_html', 'query': query, 'search_url': url}
            try:
                if self.collector.allowed(url) is not True:
                    raise ValueError('Search host robots policy unavailable or disallows this path')
                body, final, _ = self.collector.read(url, 1_000_000)
                if self.collector.allowed(final) is not True:
                    raise ValueError('Final search path is not permitted by its robots policy')
                found = ddg_results(body)
                attempt.update(status='results' if found else 'empty', result_count=len(found))
                attempts.append(attempt)
                if found:
                    return found, attempt
            except (OSError, ValueError) as error:
                attempt.update(status='unavailable', error=str(error)); attempts.append(attempt)
                self.disabled.add(DDG)
        for instance in self.searx_instances:
            if instance in self.disabled:
                continue
            # This is SearXNG's documented JSON API. A disabled format returns 403;
            # do not try to bypass it, switch formats, log in, or solve challenges.
            url = urllib.parse.urljoin(instance, 'search')+'?'+urllib.parse.urlencode({'q': query, 'format': 'json', 'categories': 'general'})
            attempt = {'provider': 'searxng_json', 'query': query, 'search_url': url}
            try:
                body, _, _ = self.collector.read(url, 1_000_000)
                payload = json.loads(body)
                found = [{'url': r['url'], 'title': str(r.get('title', ''))[:160]} for r in payload.get('results', [])[:20] if isinstance(r, dict) and isinstance(r.get('url'), str)]
                attempt.update(status='results' if found else 'empty', result_count=len(found)); attempts.append(attempt)
                if found:
                    return found, attempt
            except (OSError, ValueError, TypeError) as error:
                attempt.update(status='unavailable', error=str(error)); attempts.append(attempt)
                self.disabled.add(instance)
        return [], None

    def catalog(self, category, attempts):
        """Limited fallback: product articles -> Wikidata official-website claims.

        This is not a general/local-business web index. Names/URLs come from
        recorded catalog responses, never model memory or a built-in brand list.
        """
        api = 'https://en.wikipedia.org/w/api.php?'
        query_url = api+urllib.parse.urlencode({'action':'query', 'list':'search', 'srsearch':category, 'srlimit':8, 'format':'json'})
        attempt = {'provider':'wikimedia_product_catalog', 'query':category, 'search_url':query_url}
        try:
            body, _, _ = self.collector.read(query_url, 1_000_000)
            hits = json.loads(body).get('query', {}).get('search', [])
            page_ids = [str(h['pageid']) for h in hits if 'pageid' in h and not re.match(r'(?:List of|History of|Comparison of)', h.get('title',''))]
            if not page_ids:
                attempt.update(status='empty', result_count=0); attempts.append(attempt); return [], attempt
            metadata_url = api+urllib.parse.urlencode({'action':'query', 'prop':'pageprops|extracts', 'exintro':1, 'explaintext':1, 'exchars':500, 'pageids':'|'.join(page_ids), 'format':'json'})
            body, _, _ = self.collector.read(metadata_url, 1_000_000)
            pages = json.loads(body).get('query', {}).get('pages', {})
            products = {}
            for page in pages.values():
                intro = page.get('extract', '')
                entity = page.get('pageprops', {}).get('wikibase_item')
                if entity and re.search(r'\b(?:software|application|platform)\b', intro, re.I) and not re.search(r'\b(?:closed in|ceased operations|discontinued in)\b', intro, re.I):
                    products[entity] = page.get('title', entity)
            if not products:
                attempt.update(status='empty', result_count=0); attempts.append(attempt); return [], attempt
            entity_url = 'https://www.wikidata.org/w/api.php?'+urllib.parse.urlencode({'action':'wbgetentities', 'ids':'|'.join(products), 'props':'claims', 'format':'json'})
            body, _, _ = self.collector.read(entity_url, 2_000_000)
            entities = json.loads(body).get('entities', {})
            found = []
            for entity, info in entities.items():
                for claim in info.get('claims', {}).get('P856', [])[:1]:
                    url = claim.get('mainsnak', {}).get('datavalue', {}).get('value')
                    if isinstance(url, str):
                        found.append({'url':url, 'title':products[entity], 'catalog_entity':'https://www.wikidata.org/wiki/'+entity})
            attempt.update(status='results' if found else 'empty', result_count=len(found), metadata_url=metadata_url, entity_url=entity_url)
            attempts.append(attempt); return found, attempt
        except (OSError, ValueError, TypeError, KeyError) as error:
            attempt.update(status='unavailable', error=str(error)); attempts.append(attempt); return [], attempt

    def __call__(self, brief):
        category, country = brief['category'].strip(), brief['country'].strip()
        broad = re.sub(r'\b(?:web|online|platform)\b', '', category, flags=re.I)
        broad = re.sub(r'\s+', ' ', broad).strip() or category
        queries = list(dict.fromkeys([f'{category} {country}', broad]))
        attempts, candidates, rejected = [], [], []
        needed = max(0, min(self.limit, 8)-len(brief.get('competitors', [])))
        if not needed:
            return {'status': 'hint_limit_reached', 'queries': [], 'attempts': [], 'candidates': [], 'rejected': []}
        own = host(brief['website']) if brief.get('website') else ''
        used = {host(c['url']) for c in brief.get('competitors', [])}
        title_terms = [t.lower() for t in re.findall(r'[\w-]+', broad) if t.lower() not in ('software', 'service', 'services', 'tools', 'tool', 'business', 'the', 'for', 'and')]
        for query in queries:
            results, search = self.search(query, attempts)
            for rank, result in enumerate(results[:20], 1):
                url = candidate_url(result['url'])
                domain = host(url) if url else ''
                if not url or (own and related_host(domain, own)) or any(related_host(domain, h) for h in used):
                    rejected.append({'url': result['url'], 'reason': 'self, duplicate, excluded intermediary, article, or invalid URL'})
                    continue
                if title_terms and sum(bool(re.search(r'(?<!\w)'+re.escape(t)+r'(?!\w)', result['title'], re.I)) for t in title_terms) < min(2, len(title_terms)):
                    rejected.append({'url': result['url'], 'reason': 'Search title lacks sufficient category evidence; not filling shortlist with an ambiguous result'})
                    continue
                if 'software' in category.lower() and (not re.search(r'\b(?:software|platform|app|tools?|online|SaaS)\b', result['title'], re.I) or re.search(r'\b(?:methodology|challenge|workshop|tutorial|conference)\b', result['title'], re.I)):
                    rejected.append({'url':result['url'], 'reason':'No adequate product signal in search title; possible reference/discussion result'})
                    continue
                try:
                    public_url(url, getattr(self.collector, 'allow_local', False))
                except (OSError, ValueError) as error:
                    rejected.append({'url': url, 'reason': str(error)}); continue
                used.add(domain)
                candidates.append({'name': domain, 'url': url, 'origin': 'discovered',
                                   'discovery': {'query': query, 'search_url': search['search_url'], 'provider': search['provider'],
                                                 'rank': rank, 'search_title': result['title'],
                                                 'identity_status': 'search_result_domain_not_verified_brand'}})
                if len(candidates) >= needed:
                    break
            if len(candidates) >= needed or (not results and MWMBL in self.disabled and DDG in self.disabled and all(s in self.disabled for s in self.searx_instances)):
                break
        if len(candidates) < needed:
            results, search = self.catalog(broad, attempts)
            for rank, result in enumerate(results, 1):
                url = candidate_url(result['url']); domain = host(url) if url else ''
                if not url or (own and related_host(domain, own)) or any(related_host(domain, h) for h in used):
                    continue
                try:
                    public_url(url, getattr(self.collector, 'allow_local', False))
                except (OSError, ValueError):
                    continue
                used.add(domain)
                candidates.append({'name':domain, 'url':url, 'origin':'discovered',
                                   'discovery':{'query':broad, 'search_url':search['search_url'], 'provider':search['provider'],
                                                'rank':rank, 'search_title':result['title'], 'catalog_entity':result['catalog_entity'],
                                                'identity_status':'catalog_official_url_claim_requires_live_verification'}})
                if len(candidates) >= needed: break
        return {'status': 'candidates_found' if candidates else 'unavailable_or_no_candidates',
                'queries': queries, 'attempts': attempts, 'candidates': candidates, 'rejected': rejected,
                'limits': 'Domains are discovery candidates, not verified direct competitors. Their pages must be collected for evidence; geographic suitability remains unverified.'}
