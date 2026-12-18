"""Evidence selection and report generation; no hardcoded brands or answer keys."""
import json
import re
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from discovery import host, related_host
from intelligence import evidence_passages, decision_brief, decision_markdown, terms, pricing_label


def validate_brief(brief):
    if not isinstance(brief, dict):
        raise ValueError('Brief must be a JSON object')
    for key in ('name', 'category', 'country', 'target_customer'):
        if not isinstance(brief.get(key), str) or not brief[key].strip():
            raise ValueError('Brief requires nonempty '+key)
    keywords = brief.get('keywords')
    if not isinstance(keywords, list) or not 1 <= len(keywords) <= 12 or any(not isinstance(k, str) or not k.strip() for k in keywords):
        raise ValueError('Supply 1–12 nonempty research keywords')
    candidates = brief.get('competitors', [])
    if not isinstance(candidates, list) or not 0 <= len(candidates) <= 8:
        raise ValueError('Optional competitor hints must be a list of at most 8 names and URLs')
    for item in candidates:
        if not isinstance(item, dict) or any(not isinstance(item.get(k), str) or not item[k].strip() for k in ('name', 'url')):
            raise ValueError('Each competitor needs a name and URL')
    website = brief.get('website')
    if website is not None and (not isinstance(website, str) or not website.strip()):
        raise ValueError('website must be a URL or null')
    urls = ([website] if website else []) + [c['url'] for c in candidates]
    for url in urls:
        p = urllib.parse.urlsplit(url)
        if p.scheme not in ('http', 'https') or not p.hostname or p.username or p.password:
            raise ValueError('URLs must use HTTP(S) without embedded credentials')
    if len(set(urls)) != len(urls):
        raise ValueError('Duplicate URLs must be removed from the brief')
    if 'goal' in brief and (not isinstance(brief['goal'], str) or not 1 <= len(brief['goal'].strip()) <= 500):
        raise ValueError('Optional goal must contain 1–500 characters')
    questions = brief.get('questions', [])
    if not isinstance(questions, list) or len(questions) > 5 or any(not isinstance(q,str) or not 1 <= len(q.strip()) <= 300 for q in questions):
        raise ValueError('Optional questions must contain at most five nonempty questions, each at most 300 characters')
    return brief


def words_match(text, terms):
    return [term for term in terms if re.search(r'(?<!\w)'+re.escape(term)+r'(?!\w)', text, re.I)]


def select_evidence(source, brief):
    if source['status'] != 'collected':
        source.pop('blocks', None)
        source.pop('block_urls', None)
        source.update(relevance='insufficient_evidence', matched_keywords=[], geographic_eligibility='unverified')
        return source
    evidence = evidence_passages(source, brief)
    source['evidence'] = evidence
    matched = sorted(set(term for e in evidence for term in (terms(e['text']) & terms(' '.join(brief['keywords'])))))
    source.update(matched_keywords=matched, relevance='potential_overlap' if matched else 'insufficient_evidence',
                  geographic_eligibility='unverified')
    if re.search(r'\bweb\b', brief['category'], re.I) and any(
            re.search(r'\b(?:for Mac|native desktop|exclusively for Mac)\b', e['text'], re.I) for e in evidence):
        source.update(relevance='adjacent_platform',
                      relevance_note='Evidence mentions Mac/desktop while the brief specifies web; direct platform overlap is not verified.')
    # Prices are candidates only: context may not establish a plan or billing relationship.
    prices = []
    for e in evidence:
        for match in re.finditer(r'([$₹€£])\s*(\d+(?:,\d{3})*(?:\.\d+)?)', e['text']):
            prices.append({'symbol': match.group(1), 'amount_text': match.group(2),
                           'evidence_id': e['id'], 'currency': None, 'plan': None,
                           'billing_period': None, 'verification': 'unverified_candidate'})
    source['fields'] = {'price_candidates': prices}
    return source


def run_research(brief, collector, model_selector=None, discoverer=None):
    validate_brief(brief)
    discovery = discoverer(brief) if discoverer else {'status': 'disabled', 'candidates': [], 'attempts': [], 'queries': []}
    supplied = []
    if brief.get('website'):
        supplied.append({'id': 'S0', 'name': brief['name'], 'url': brief['website'], 'role': 'client'})
    candidates = [dict(c, origin='user_hint') for c in brief.get('competitors', [])] + discovery['candidates']
    supplied += [dict(c, id='S'+str(i+1), role='candidate') for i, c in enumerate(candidates)]
    sources = []
    for supplied_source in supplied:
        fetched = collector.collect(supplied_source)
        if supplied_source.get('origin') == 'discovered' and brief.get('website') and fetched.get('final_url') and related_host(host(fetched['final_url']), host(brief['website'])):
            fetched.update(status='excluded_self_redirect', error='Discovered URL resolves to the client website; excluded from competitor evidence', evidence=[])
        sources.append(select_evidence(fetched, brief))
    report = {'schema_version': 1, 'created_at': datetime.now(timezone.utc).isoformat(),
              'brief': brief, 'sources': sources, 'discovery': discovery,
              'interpretation': {'status': 'deterministic_only'},
              'hypotheses': [
                  {'question': f"Do {brief['target_customer']} in {brief['country']} value a clearer explanation of pricing and usage limits?",
                   'kind': 'research_question_not_finding', 'validation_needed': 'Interview target customers; do not infer demand from this report.'}],
              'unknowns': ['Country-specific eligibility and competitive intensity are unverified.',
                           'Traffic, revenue, market share, follower counts and engagement are unknown.',
                           'Discovered domains and optional user hints are provisional candidates, not verified direct competitors.',
                           'Short evidence excerpts can omit critical pricing conditions. No price recommendation is made.']}
    if not brief.get('website'):
        report['unknowns'].append('No client website supplied. No online presence, customers, sales or reviews are inferred.')
    if model_selector:
        report['interpretation'] = model_selector(sources)
    report['decision_brief'] = decision_brief(report)
    validate_report(report)
    return report


def validate_report(report):
    if report.get('schema_version') != 1:
        raise ValueError('Unsupported report schema')
    ids = set()
    for source in report['sources']:
        if source['id'] in ids:
            raise ValueError('Duplicate source ID')
        ids.add(source['id'])
        if source['status'] != 'collected' and source['evidence']:
            raise ValueError('Unavailable source cannot have evidence')
        evidence_ids = set()
        for evidence in source['evidence']:
            if evidence['source_id'] != source['id'] or evidence['id'] in evidence_ids:
                raise ValueError('Invalid evidence reference')
            evidence_ids.add(evidence['id'])
        if source['follower_count'] is not None or source['engagement_rate'] is not None:
            raise ValueError('Social metrics are unsupported by this collector')
        for price in source['fields'].get('price_candidates', []):
            if price['evidence_id'] not in evidence_ids:
                raise ValueError('Price candidate has no evidence')
    known = {s['id']:{e['id'] for e in s['evidence']} for s in report['sources']}
    decision = report.get('decision_brief', {})
    references = decision.get('shortlist', []) + decision.get('next_actions', [])
    for answer in decision.get('custom_questions', []): references += answer.get('matches', [])
    for reference in references:
        sid = reference.get('source_id')
        if sid is None and not reference.get('evidence_ids'): continue
        if sid not in known or any(eid not in known[sid] for eid in reference.get('evidence_ids', [])):
            raise ValueError('Decision brief contains an invalid evidence reference')
        if reference.get('structured_offer_indices'):
            source = next(s for s in report['sources'] if s['id']==sid)
            count = len(source['dossier']['structured_offers'])
            if any(type(i) is not int or not 0 <= i < count for i in reference['structured_offer_indices']):
                raise ValueError('Decision brief contains an invalid structured price reference')


def safe(text):
    # Render untrusted source/brief text as text; never as HTML, links, or directives.
    text = str(text).replace('\n', ' ').replace('\r', ' ')
    return re.sub(r'([\\`*_{}\[\]<>()!|#])', r'\\\1', text)


def source_link(source):
    url = source.get('final_url', source['url'])
    encoded = urllib.parse.quote(url, safe=':/?=&%+@,;~.-_')
    return '['+safe(source['id'])+']('+encoded+')'


def markdown(report):
    b = report['brief']
    lines = ['# Local competitor research', '', f"Brief: {safe(b['name'])}", '',
             f"Category: {safe(b['category'])} · Country: {safe(b['country'])}", '',
             'Candidates come from the recorded search results or optional user hints. Product overlap is an inference; geography and eligibility require review.', '']
    lines += decision_markdown(report, safe, source_link)
    lines += ['## Competitor discovery', '', 'Status: '+safe(report.get('discovery', {}).get('status', 'disabled')), '']
    for attempt in report.get('discovery', {}).get('attempts', []):
        lines += ['- '+safe(attempt['provider'])+': '+safe(attempt['query'])+' — '+safe(attempt['status'])+('. '+safe(attempt['error']) if attempt.get('error') else '')]
    if not report['sources']:
        lines += ['', 'No candidate sources found or supplied. Discovery failure is not evidence that there are no competitors.']
    lines += ['',
             '## Candidate comparison', '',
             '| Candidate | Collection | Inferred overlap | Country eligibility | Source |',
             '|---|---|---|---|---|']
    for source in report['sources']:
        if source['role'] == 'candidate':
            lines.append('| '+safe(source['name'])+' | '+safe(source['status'])+' | '+safe(source['relevance'])+' | unverified | '+source_link(source)+' |')
    lines += ['', '## Source evidence', '']
    for source in report['sources']:
        lines += ['### '+safe(source['name']), '',
                  'Source '+source_link(source)+' · status: '+safe(source['status'])+' · role: '+safe(source['role']), '',
                  'Observed: '+source['observed_at'], '']
        if source.get('origin'):
            lines += ['Candidate origin: '+safe(source['origin']), '']
        if source.get('discovery'):
            origin = source['discovery']
            encoded = urllib.parse.quote(origin['search_url'], safe=':/?=&%+@,;~.-_')
            lines += ['Discovery query: '+safe(origin['query'])+' · [search provenance]('+encoded+'). Identity remains unverified.', '']
        if source.get('error'):
            lines += ['Collection issue: '+safe(source['error']), '']
        if source.get('dossier'):
            dossier = source['dossier']
            if dossier['observed_site_name']:
                lines += ['Vendor-published site label: '+safe(dossier['observed_site_name'])+'. Legal identity is unverified.', '']
            lines += ['Review bucket: '+safe(dossier['bucket'].replace('_',' '))+'. '+safe(dossier['reason']), '']
            region = dossier['market_context']
            if region['url_region_cue']:
                lines += ['Observed URL-region cue: '+safe(region['url_region_cue'])+'. '+safe(region['note']), '']
            lines += ['Pricing evidence: '+safe(pricing_label(dossier['pricing_status']))+'. “Not extracted” does not mean no pricing exists.', '']
            for offer in dossier['structured_offers']:
                link = urllib.parse.quote(offer['page_url'], safe=':/?=&%+@,;~.-_')
                lines += ['- Vendor-published price field: '+safe(offer['amount'])+' '+safe(offer['currency'] or 'currency unknown')+
                          '; plan: '+safe(offer['plan'] or 'unverified')+'; billing period: unverified. [Source]('+link+'). Not independently verified.']
            if dossier['structured_offers']: lines.append('')
        for page in source.get('pages', [])[1:]:
            link = urllib.parse.quote(page.get('final_url', page['url']), safe=':/?=&%+@,;~.-_')
            lines += ['Supporting page: [pricing/source page]('+link+') · '+safe(page['status']), '']
        if source.get('final_url') and source['final_url'] != source['url']:
            lines += ['Redirect recorded; inspect final URL and regional context.', '']
        for evidence in source['evidence']:
            page_url = evidence.get('page_url') or source.get('final_url', source['url'])
            link = urllib.parse.quote(page_url, safe=':/?=&%+@,;~.-_')
            lines += ['- ['+safe(evidence['id'])+']('+link+'): '+safe(evidence['text'])+(' … [excerpt truncated]' if evidence['truncated'] else '')]
        if not source['evidence']:
            lines += ['No supporting excerpt available.']
        lines += ['', 'Inferred relevance: '+safe(source['relevance'])+'. Country-specific eligibility: unverified.', '']
        if source.get('relevance_note'):
            lines += [safe(source['relevance_note']), '']
        if source['fields'].get('price_candidates'):
            lines += ['Price-like strings were found, but currency, plan and billing association remain unverified. See JSON; do not treat them as a quoted plan price.', '']
    interpretation = report['interpretation']
    lines += ['## Local model review', '', 'Status: '+safe(interpretation['status']), '']
    if interpretation.get('error'):
        lines += ['Model output was rejected or unavailable: '+safe(interpretation['error']), '']
    for item in interpretation.get('assessments', []):
        lines += ['- '+safe(item['source_id'])+': '+safe(item['relevance'])+'; selected evidence: '+safe(', '.join(item['evidence_ids']))]
    lines += ['', 'Model selections are unreviewed inferences, not additional factual observations.', '', '## Research questions', '']
    lines += ['- '+safe(h['question'])+' '+safe(h['validation_needed']) for h in report['hypotheses']]
    lines += ['', '## Unknowns and limits', '']
    lines += ['- '+safe(u) for u in report['unknowns']]
    lines += ['', 'HTML text parsing is not a browser-rendered view. Short excerpts may include navigation or incomplete context. Robots checks are honored; no login or rate-limit bypass is attempted.', '']
    return '\n'.join(lines)


def save_report(report, directory):
    target = Path(directory)
    if target.exists() and any(target.iterdir()):
        raise ValueError('Output directory must be new or empty; existing reports are preserved')
    target.mkdir(parents=True, exist_ok=True)
    validate_report(report)
    (target/'report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    (target/'report.md').write_text(markdown(report), encoding='utf-8')
    return target
