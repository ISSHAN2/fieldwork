"""Bounded public-page reads with redirect and robots checks. Standard library only."""
import hashlib
import ipaddress
import json
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from datetime import datetime, timezone
from html.parser import HTMLParser

USER_AGENT = 'LocalResearchPilot/0.2'


def public_url(url, allow_local=False):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname:
        raise ValueError('Expected an absolute HTTP(S) URL')
    if parsed.username or parsed.password:
        raise ValueError('URLs containing credentials are not accepted')
    if allow_local:
        return url
    addresses = socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == 'https' else 80), type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError('Only public internet addresses are accepted')
    return url


class Redirects(urllib.request.HTTPRedirectHandler):
    max_redirections = 3
    def __init__(self, allow_local):
        self.allow_local = allow_local
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        public_url(newurl, self.allow_local)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class TextBlocks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = 0
        self.current = []
        self.blocks = []
        self.in_title = False
        self.title = ''
        self.metadata = {}
        self.links = []
        self.json_text = None
        self.structured = []
    def flush(self):
        text = re.sub(r'\s+', ' ', ' '.join(self.current)).strip()
        if text:
            self.blocks.append(text)
        self.current = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'script' and attrs.get('type', '').lower() == 'application/ld+json':
            self.json_text = ''
        if tag == 'meta':
            name = attrs.get('name', attrs.get('property', '')).lower()
            if name in ('description', 'og:site_name'):
                self.metadata[name] = attrs.get('content', '')[:800]
        if tag == 'a' and attrs.get('href'):
            self.links.append(attrs['href'])
        if tag in ('script', 'style', 'noscript', 'svg', 'nav', 'footer'):
            self.hidden += 1
        if tag == 'title':
            self.in_title = True
        if tag in ('p', 'li', 'h1', 'h2', 'h3', 'h4', 'div', 'tr', 'section', 'br'):
            self.flush()
    def handle_endtag(self, tag):
        if tag == 'script' and self.json_text is not None:
            try:
                self.structured.append(json.loads(self.json_text))
            except (ValueError, RecursionError):
                pass
            self.json_text = None
        if tag in ('script', 'style', 'noscript', 'svg', 'nav', 'footer'):
            self.hidden = max(0, self.hidden-1)
        if tag == 'title':
            self.in_title = False
        if tag in ('p', 'li', 'h1', 'h2', 'h3', 'h4', 'div', 'tr', 'section'):
            self.flush()
    def handle_data(self, text):
        if self.json_text is not None and len(self.json_text) < 200_000:
            self.json_text += text[:200_000-len(self.json_text)]
        if self.in_title:
            self.title += text
        elif not self.hidden:
            self.current.append(text)


def structured_offers(nodes, page_url):
    offers = []
    def visit(value, depth=0):
        if depth > 6 or len(offers) >= 12:
            return
        if isinstance(value, list):
            for item in value[:50]: visit(item, depth+1)
        elif isinstance(value, dict):
            kind = value.get('@type', '')
            kinds = kind if isinstance(kind, list) else [kind]
            if 'Offer' in kinds and value.get('price') is not None:
                amount = value['price']
                if isinstance(amount, (str, int, float)) and not isinstance(amount, bool):
                    currency = value.get('priceCurrency')
                    offers.append({'amount':str(amount)[:40], 'currency':currency if isinstance(currency, str) and re.fullmatch(r'[A-Z]{3}',currency) else None,
                                   'plan':value.get('name')[:100] if isinstance(value.get('name'), str) else None,
                                   'billing_period':None, 'page_url':page_url,
                                   'kind':'vendor_structured_offer', 'independent_verification':False})
            for child in value.values():
                if isinstance(child, (dict, list)): visit(child, depth+1)
    visit(nodes)
    return offers


class Collector:
    def __init__(self, timeout=10, allow_local=False, max_bytes=2_000_000, follow_supporting=False):
        self.timeout = timeout
        self.allow_local = allow_local  # Only test fixtures enable this; CLI never does.
        self.max_bytes = max_bytes
        self.follow_supporting = follow_supporting
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), Redirects(allow_local))
        self.policies = {}

    def read(self, url, limit):
        public_url(url, self.allow_local)
        request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT, 'Accept': 'text/html,text/plain;q=0.9'})
        with self.opener.open(request, timeout=self.timeout) as response:
            body = response.read(limit+1)
            if len(body) > limit:
                raise ValueError('Response exceeded byte cap')
            return body, response.url, response.headers

    def allowed(self, url):
        p = urllib.parse.urlsplit(url)
        origin = p.scheme+'://'+p.netloc
        if origin not in self.policies:
            robots_url = origin+'/robots.txt'
            try:
                body, _, _ = self.read(robots_url, 200_000)
                parser = urllib.robotparser.RobotFileParser()
                parser.parse(body.decode('utf-8', errors='replace').splitlines())
                self.policies[origin] = parser
            except urllib.error.HTTPError as error:
                if error.code in (404, 410):
                    self.policies[origin] = True
                else:
                    self.policies[origin] = False
            except (OSError, ValueError):
                self.policies[origin] = None
        policy = self.policies[origin]
        if policy is None:
            return None
        return policy if isinstance(policy, bool) else policy.can_fetch(USER_AGENT, url)

    def _collect(self, source):
        result = dict(source, observed_at=datetime.now(timezone.utc).isoformat(), evidence=[], fields={},
                      follower_count=None, engagement_rate=None)
        try:
            public_url(source['url'], self.allow_local)
            allowed = self.allowed(source['url'])
            if allowed is not True:
                result.update(status='robots_denied' if allowed is False else 'robots_unknown',
                              error='Collection not performed because robots permission was denied or unavailable')
                return result
            body, final, headers = self.read(source['url'], self.max_bytes)
            # A redirect can change the origin/path and therefore the applicable policy.
            if final != source['url'] and self.allowed(final) is not True:
                result.update(status='redirect_policy_unverified', final_url=final,
                              error='Redirected page not parsed because final robots policy is not approved')
                return result
            content_type = headers.get_content_type()
            if content_type not in ('text/html', 'application/xhtml+xml', 'text/plain'):
                result.update(status='unsupported_content', content_type=content_type)
                return result
            parser = TextBlocks()
            parser.feed(body.decode(headers.get_content_charset() or 'utf-8', errors='replace'))
            parser.flush()
            result.update(status='collected', final_url=final, bytes=len(body),
                          content_sha256=hashlib.sha256(body).hexdigest(),
                          page_title=parser.title.strip()[:160],
                          blocks=list(dict.fromkeys(parser.blocks)),
                          metadata=parser.metadata, links=parser.links,
                          structured_offers=structured_offers(parser.structured, final),
                          content_type=content_type,
                          region_hint='/in/' if '/in/' in urllib.parse.urlsplit(final).path else 'unverified')
        except urllib.error.HTTPError as error:
            result.update(status='http_error', http_status=error.code, error=str(error))
        except (OSError, ValueError) as error:
            result.update(status='unavailable', error=type(error).__name__+': '+str(error))
        return result

    def collect(self, source):
        result = self._collect(source)
        blocks = result.get('blocks', [])
        result['block_urls'] = [result.get('final_url', source['url'])]*len(blocks)
        result['pages'] = [{k:v for k,v in result.items() if k in ('url','final_url','status','observed_at','content_sha256','bytes','error')}]
        links = result.pop('links', [])
        final = result.get('final_url', source['url'])
        if self.follow_supporting and result['status'] == 'collected' and not re.search(r'pricing|plans', urllib.parse.urlsplit(final).path, re.I):
            options = []
            for href in links:
                url = urllib.parse.urljoin(final, href)
                parsed = urllib.parse.urlsplit(url)
                if parsed.scheme in ('http','https') and parsed.netloc == urllib.parse.urlsplit(final).netloc and re.search(r'(?:pricing|plans)', parsed.path, re.I):
                    clean = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, '', ''))
                    if clean != final and clean not in options: options.append(clean)
            if options:
                secondary = self._collect(dict(source, url=options[0]))
                result['pages'].append({k:v for k,v in secondary.items() if k in ('url','final_url','status','observed_at','content_sha256','bytes','error')})
                if secondary['status'] == 'collected':
                    extra = secondary.get('blocks', [])
                    result['blocks'].extend(extra)
                    result['block_urls'].extend([secondary['final_url']]*len(extra))
                    result['structured_offers'].extend(secondary.get('structured_offers', []))
        return result
