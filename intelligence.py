"""Evidence-led company dossiers and decisions; no generated market facts."""
import re
import urllib.parse

STOP = {'a','an','and','are','as','at','be','by','can','do','does','for','from','how','i','in','is','it','its',
        'of','on','or','our','the','their','them','they','this','to','us','we','what','when','where','which','who',
        'why','with','would','you','your','offer','offers','support','provide','mentioned','features'}


def pricing_label(status):
    return {'vendor_structured_offer_observed':'Published price data found; verify plan and billing',
            'unassociated_price_strings':'Price text found; plan association unverified',
            'not_extracted':'Not recovered from collected pages'}.get(status,status)


def terms(text):
    result = set()
    for word in re.findall(r'[a-z0-9]+', text.lower()):
        if word in STOP or len(word) < 3: continue
        if word == 'invoicing': word = 'invoice'
        elif word.endswith('ies'): word = word[:-3]+'y'
        elif word.endswith('s') and not word.endswith('ss'): word = word[:-1]
        result.add(word)
    return result


def evidence_passages(source, brief):
    blocks = source.pop('blocks', [])
    urls = source.pop('block_urls', [])
    questions = [terms(q) for q in brief.get('questions', [])]
    keywords = terms(' '.join(brief['keywords']))
    ranked = []
    seen = set()
    for index, block in enumerate(blocks):
        if block.strip().endswith('?'):
            # FAQ prompts are not answers or product capability claims.
            continue
        if re.search(r'^(?:My |I |\u201c|\u201d)|cookie|all rights reserved|privacy policy|terms of service', block, re.I):
            continue
        if len(re.findall(r'\b(?:features|pricing|login|sign in|menu|product|contact|resources)\b', block, re.I)) >= 5:
            continue
        page_url = urls[index] if index < len(urls) else (source.get('final_url') or source.get('url',''))
        # A small context window keeps short price displays and billing qualifiers together.
        if re.search(r'[$₹€£]|\b(?:billed|per month|per year)\b', block, re.I) and len(block.split()) < 10:
            neighbors = blocks[max(0,index-1):index+3]
            if not urls or all(u == page_url for u in urls[max(0,index-1):index+3]):
                block = ' '.join(neighbors)
        for sentence in re.split(r'(?<=[.!?])\s+', block):
            sentence = sentence.strip()
            if not sentence or sentence.lower() in seen: continue
            seen.add(sentence.lower())
            ts = terms(sentence)
            context_terms = terms(blocks[index-1]) if index and blocks[index-1].strip().endswith('?') else set()
            matches = ts & keywords
            question_hits = sum(len((ts | context_terms) & q) for q in questions)
            pricing = bool(re.search(r'[$₹€£]|\b(?:billed|recurring|clients|users|invoices per year)\b', sentence, re.I))
            if not matches and not pricing and not question_hits: continue
            score = len(matches)*3 + question_hits*5 + int(pricing)*3
            if len(sentence.split()) > 60: score -= 3
            ranked.append((score, index, sentence, page_url, sorted(context_terms)))
    ranked.sort(key=lambda r: (-r[0], r[1]))
    evidence = []
    remaining = 24
    for _, index, sentence, page_url, context_terms in ranked:
        if remaining < 4 or len(evidence) >= 3: break
        words = sentence.split()
        # Prefer complete, informative sentences over three arbitrary eight-word cuts.
        count = min(len(words), remaining)
        if count < 3: continue
        text = ' '.join(words[:count])
        if any(text.lower() in e['text'].lower() or e['text'].lower() in text.lower() for e in evidence): continue
        remaining -= count
        evidence.append({'id':source['id']+'E'+str(len(evidence)+1), 'source_id':source['id'],
                         'text':text, 'block_index':index, 'page_url':page_url,
                         'preceding_question_terms':context_terms,
                         'truncated':count < len(words), 'kind':'vendor_statement_not_independently_verified'})
    return evidence


def page_region(source, brief):
    path = urllib.parse.urlsplit(source.get('final_url', source['url'])).path.lower()
    cues = {'in':'India','us':'United States','ca':'Canada','uk':'United Kingdom','au':'Australia'}
    parts = [p for p in path.split('/') if p]
    cue = next((cues[p] for p in parts[:2] if p in cues), None)
    aliases = {'usa':'United States','us':'United States','uk':'United Kingdom'}
    wanted = aliases.get(brief['country'].lower(), brief['country'])
    return {'target_country':brief['country'], 'url_region_cue':cue,
            'status':'possible_mismatch' if cue and cue.lower() != wanted.lower() else 'eligibility_unverified',
            'note':'A regional URL is a page-context cue, not proof of service availability or company headquarters.'}


def company_dossier(source, brief):
    region = page_region(source, brief)
    evidence_ids = [e['id'] for e in source['evidence']]
    if source['status'] != 'collected' or not evidence_ids:
        bucket, reason = 'insufficient_evidence', 'No usable collected evidence; do not treat this as a validated competitor.'
    elif re.search(r'\b(?:methodology|challenge|forum|tutorial|conference)\b', source.get('page_title',''), re.I):
        bucket, reason = 'reference_only', 'Page title suggests a reference or discussion rather than a comparable offering.'
    elif source['relevance'] == 'adjacent_platform':
        bucket, reason = 'adjacent_alternative', source.get('relevance_note', 'Platform differs from the brief.')
    elif region['status'] == 'possible_mismatch':
        bucket, reason = 'verify_market', 'The observed URL region differs from the brief; verify availability before comparison.'
    elif source['relevance'] == 'potential_overlap':
        bucket, reason = 'review_first', 'Collected source language overlaps the research category. Direct competitive fit still requires review.'
    else:
        bucket, reason = 'needs_review', 'The evidence does not yet establish a useful category match.'
    offers = source.get('structured_offers', [])
    return {'candidate_label':source['name'], 'observed_site_name':source.get('metadata',{}).get('og:site_name') or None,
            'observed_page_title':source.get('page_title'), 'bucket':bucket, 'reason':reason,
            'evidence_ids':evidence_ids, 'market_context':region,
            'pricing_status':'vendor_structured_offer_observed' if offers else ('unassociated_price_strings' if source['fields'].get('price_candidates') else 'not_extracted'),
            'structured_offers':offers,
            'buyer_intent':None, 'revenue':None, 'employees':None,
            'identity_verification':'Domain/page observations only; legal identity is unverified.'}


def decision_brief(report):
    brief = report['brief']
    candidates = [s for s in report['sources'] if s['role'] == 'candidate']
    for source in report['sources']:
        source['dossier'] = company_dossier(source, brief)
    order = {'review_first':0,'verify_market':1,'adjacent_alternative':2,'needs_review':3,'reference_only':4,'insufficient_evidence':5}
    ranked = sorted(candidates, key=lambda s: (order[s['dossier']['bucket']], -len(s['evidence']), s['id']))
    shortlist = [{'source_id':s['id'], 'bucket':s['dossier']['bucket'], 'reason':s['dossier']['reason'], 'evidence_ids':s['dossier']['evidence_ids']} for s in ranked]
    answers = []
    for question in brief.get('questions', []):
        qt = terms(question)
        matches = []
        for s in candidates:
            hits = [e['id'] for e in s['evidence'] if qt and len((terms(e['text']) | set(e.get('preceding_question_terms', []))) & qt) >= min(2,len(qt))]
            if hits: matches.append({'source_id':s['id'], 'evidence_ids':hits})
        price_question = bool(qt & {'price','pricing','cost','billing'})
        if price_question:
            for s in candidates:
                indices = list(range(len(s['dossier']['structured_offers'])))
                if indices:
                    matches.append({'source_id':s['id'], 'evidence_ids':[], 'structured_offer_indices':indices})
        answers.append({'question':question, 'status':('partial_pricing_evidence_found' if price_question and matches else 'relevant_vendor_passages_found') if matches else 'not_answered_by_collected_evidence',
                        'matches':matches, 'note':'Passage relevance is not a verified yes/no answer. Preserve negation and pricing conditions when reviewing.'})
    actions = []
    for s in ranked[:5]:
        dossier = s['dossier']; bucket = dossier['bucket']
        if bucket == 'insufficient_evidence':
            task = 'Find another accessible primary product page or exclude this candidate; do not infer facts from its search listing.'
        elif bucket in ('reference_only','adjacent_alternative'):
            task = 'Decide whether this belongs in an adjacent-alternatives appendix rather than the direct competitor shortlist.'
        elif bucket == 'verify_market':
            task = 'Check target-country availability on an official regional/support page before comparing plans.'
        else:
            task = 'Review the cited offering against the target customer and category, then confirm country availability and pricing terms.'
        actions.append({'priority':'high' if bucket in ('review_first','verify_market') else 'medium',
                        'source_id':s['id'], 'task':task, 'why':dossier['reason'], 'evidence_ids':dossier['evidence_ids'], 'type':'recommended_review_not_executed'})
    for answer in answers:
        if not answer['matches']:
            actions.append({'priority':'high','source_id':None, 'task':'Research the unanswered question: '+answer['question'],
                            'why':'Current evidence does not answer a user-specified decision criterion.', 'evidence_ids':[], 'type':'research_gap_not_negative_product_claim'})
    return {'goal':brief.get('goal') or 'Identify useful alternatives and decide what evidence to review next.',
            'candidate_count':len(candidates), 'collected_candidates':sum(s['status']=='collected' for s in candidates),
            'first_review_count':sum(s['dossier']['bucket']=='review_first' for s in candidates),
            'shortlist':shortlist, 'custom_questions':answers, 'next_actions':actions,
            'recommendation_status':'Supervised research aid; not a final vendor, outreach or buying recommendation.',
            'missing_capabilities':['Proprietary buyer-intent data','Verified firmographic enrichment','CRM history or outreach activity']}


def decision_markdown(report, safe, source_link):
    decision = report.get('decision_brief')
    if not decision: return []
    sources = {s['id']:s for s in report['sources']}
    lines = ['## Decision brief', '', 'Research goal: '+safe(decision['goal']), '',
             f"Candidates: {decision['candidate_count']} · Collected: {decision['collected_candidates']} · First-review group: {decision['first_review_count']}.", '',
             '“Review first” is a research priority, not a verified direct-competitor or buying recommendation.', '',
             '| Review order | Candidate | Decision | Why | Pricing evidence |', '|---|---|---|---|---|']
    for index, item in enumerate(decision['shortlist'],1):
        source = sources[item['source_id']]
        lines.append('| '+str(index)+' | '+safe(source['name'])+' '+source_link(source)+' | '+safe(item['bucket'].replace('_',' '))+' | '+safe(item['reason'])+' | '+safe(pricing_label(source['dossier']['pricing_status']))+' |')
    if not decision['shortlist']:
        lines += ['No shortlist can be supported by the collected evidence.']
    lines += ['', '## Recommended next steps', '']
    for action in decision['next_actions']:
        citation = ' '+source_link(sources[action['source_id']]) if action['source_id'] in sources else ''
        lines += ['- **'+safe(action['priority'].capitalize())+':** '+safe(action['task'])+citation+' Reason: '+safe(action['why'])]
    if not decision['next_actions']:
        lines += ['Refine the category/market or retry an available source. No strategic conclusion is supported yet.']
    if decision['custom_questions']:
        lines += ['', '## Your research questions', '']
        for answer in decision['custom_questions']:
            lines += ['### '+safe(answer['question']), '']
            if not answer['matches']:
                lines += ['Not answered by collected evidence. This does not mean a candidate lacks the feature.', '']
            for match in answer['matches']:
                source = sources[match['source_id']]
                if match.get('structured_offer_indices'):
                    lines += ['- Vendor-published price fields were found '+source_link(source)+'. See this company’s price observations below; plan, billing conditions and eligibility still require review.']
                else:
                    lines += ['- Relevant vendor passages: '+safe(', '.join(match['evidence_ids']))+' '+source_link(source)+'. Review the source wording; no verified yes/no answer is inferred.']
            lines.append('')
    return lines
