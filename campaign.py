"""Research → competitor comparison → reviewable post and local media briefs.

No hosted AI, new dependencies or publishing. Cached research is explicitly dated.
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from acquisition import Collector
from discovery import Discovery
from engine import run_research, save_report, validate_brief
from decision_engine import read_json, safe, text


def validate_campaign(value):
    if not isinstance(value, dict):
        raise ValueError('Campaign brief must be an object')
    validate_brief(value.get('research'))
    for key in ('brand', 'goal', 'audience', 'customer_problem', 'cta', 'visual_brief'):
        value[key] = text(value.get(key), key, 3000)
    if value.get('data_classification') not in ('hypothetical', 'real_authorized'):
        raise ValueError('Explicit hypothetical/real_authorized classification required')
    claims = value.get('approved_claims')
    if not isinstance(claims, list) or not 1 <= len(claims) <= 8:
        raise ValueError('Supply 1–8 owner-approved claims; competitors are not proof of your capabilities')
    value['approved_claims'] = [text(c, 'approved claim', 500) for c in claims]
    if 'caption_draft' in value:
        value['caption_draft'] = text(value['caption_draft'], 'caption draft', 3000)
    claim_sources = value.get('claim_sources', [])
    if claim_sources and (not isinstance(claim_sources, list) or len(claim_sources) != len(claims) or any(not isinstance(s, str) or not s.startswith('https://') for s in claim_sources)):
        raise ValueError('claim_sources must contain one HTTPS source per allowed claim')
    return value


def validate_cache(report, brief):
    if not isinstance(report, dict) or not isinstance(report.get('sources'), list):
        raise ValueError('Invalid research cache')
    old = report.get('brief', {})
    for key in ('category', 'country', 'target_customer', 'keywords', 'questions'):
        if old.get(key, []) != brief.get(key, []):
            raise ValueError('Cached research differs on '+key+'; use matching research or run fresh collection')
    return report


def package(brief, report, origin):
    sources = report['sources']
    ledger = {e['id']: {'source_id': s['id'], 'text': e['text'], 'url': e.get('page_url', s.get('final_url', s['url'])), 'observed_at': s.get('observed_at'), 'kind': 'vendor_claim_not_independently_verified'}
              for s in sources if s['status'] == 'collected' for e in s.get('evidence', [])}
    # Content does not turn a competitor observation into a client product promise.
    claims = [{'id': 'C'+str(i+1), 'text': claim, 'kind': 'vendor_published_not_independently_verified' if brief.get('claim_sources') else 'owner_approved_not_independently_verified',
               'source': brief['claim_sources'][i] if brief.get('claim_sources') else None} for i, claim in enumerate(brief['approved_claims'])]
    posts = []
    for i, claim in enumerate(claims[:3]):
        caption = f'{brief["customer_problem"]}\n\n{brief["brand"]}: {claim["text"]}\n\n{brief["cta"]}'
        if i == 0 and brief.get('caption_draft'):
            caption = brief['caption_draft']
        posts.append({'id': 'post-'+str(i+1), 'status': 'draft_needs_review', 'generation': 'deterministic_draft_from_owner_inputs_not_llm',
                      'caption': caption, 'claim_ids': [claim['id']], 'research_evidence_ids': [], 'copy_note': 'Supplied editorial draft; no LLM called' if i == 0 and brief.get('caption_draft') else 'Template from supplied inputs',
                      'image_prompt': brief['visual_brief']+' Natural commercial photography. No captions, logos, invented interface text or watermarks. Do not depict unverified product capabilities.',
                      'video_prompt': 'Use the supplied image as the exact opening frame. '+brief['visual_brief']+' Gentle natural subject movement and a subtle camera push-in. Preserve objects and identity. One continuous shot; no new people, no captions, no logos or invented UI.',
                      'review': ['Confirm the caption is true for this business.', 'Research informs the brief; no competitor assertion is used as a client claim.', 'Check generated anatomy, continuity, brand fit and usage rights before use.']})
    return {'schema_version': 1, 'created_at': datetime.now(timezone.utc).isoformat(), 'brief': brief,
            'research_origin': origin, 'research_created_at': report.get('created_at'), 'evidence': ledger,
            'claims': claims, 'sources': sources, 'questions': report.get('decision_brief', {}).get('custom_questions', []),
            'posts': posts, 'publishing': 'out_of_scope', 'trends': 'No live social listening or market growth data supplied; no trend/traffic graph invented.'}


def report_markdown(packet):
    lines = ['# '+safe(packet['brief']['brand'])+' — research and creative pack', '',
             '**Data:** '+packet['brief']['data_classification'], '', '**Goal:** '+safe(packet['brief']['goal']), '',
             'Research: '+safe(packet['research_origin'])+' | Collected snapshot: '+safe(packet['research_created_at']), '',
             'Vendor statements are not verified capabilities. Missing evidence does not prove absence. Pricing may have changed.', '',
             '## Competitor comparison', '', '| Source | Collection | Fit / review status | Pricing evidence |', '|---|---|---|---|']
    for source in packet['sources']:
        dossier = source.get('dossier', {})
        lines.append('| '+safe(source['name'])+' | '+safe(source['status'])+' | '+safe(dossier.get('bucket', 'unverified'))+' | '+safe(dossier.get('pricing_status', 'unknown'))+' |')
    for question in packet['questions']:
        lines += ['', '## '+safe(question['question']), '', safe(question['note'])]
        for match in question['matches']:
            source = next(s for s in packet['sources'] if s['id'] == match['source_id'])
            lines += ['', '**'+safe(source['name'])+'**']
            for eid in match['evidence_ids']:
                evidence = packet['evidence'][eid]
                lines += ['- '+eid+': '+safe(evidence['text'])+' — '+safe(evidence['url'])]
            offers = source.get('dossier', {}).get('structured_offers', [])
            for index in match.get('structured_offer_indices', []):
                offer = offers[index]
                lines += ['- Published structured offer: '+safe(offer.get('amount'))+' '+safe(offer.get('currency') or 'currency unknown')+'; billing: '+safe(offer.get('billing_period') or 'unknown')+'; source: '+safe(offer['page_url'])]
        if not question['matches']:
            lines += ['No supporting passage collected.']
    lines += ['', '## Content drafts', '', 'Drafts use supplied inputs and allowed claims; an editorial draft may be supplied explicitly. These are not automatic AI strategy or original research conclusions. No automatic publishing.']
    for post in packet['posts']:
        lines += ['', '### '+post['id'], '', safe(post['caption']), '', 'Allowed claim references: '+', '.join(post['claim_ids']), '', '**Image brief:** '+safe(post['image_prompt']), '', '**Video brief:** '+safe(post['video_prompt'])]
    lines += ['', '## Research gaps', '', packet['trends'], '', 'Country fit, legal identity, complete pricing terms, feature equivalence and differentiation require review. This is not a proprietary competitor/social dataset.']
    return '\n'.join(lines)+'\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--brief', required=True)
    parser.add_argument('--cached-research', help='Reuse matching local report.json; makes zero network or LLM calls')
    parser.add_argument('--out', required=True, help='New directory; existing work preserved')
    args = parser.parse_args(argv)
    try:
        target = Path(args.out)
        if target.exists():
            raise ValueError('Output already exists; choose a new campaign directory')
        brief = validate_campaign(read_json(args.brief))
        if args.cached_research:
            research = validate_cache(read_json(args.cached_research), brief['research'])
            origin = 'saved cache; not refreshed: '+str(Path(args.cached_research).resolve())
        else:
            collector = Collector(follow_supporting=True)
            research = run_research(brief['research'], collector, discoverer=Discovery(collector, 5))
            origin = 'live public research; search terms sent to configured providers'
        packet = package(brief, research, origin)
        target.mkdir(parents=True)
        save_report(research, target/'research')
        (target/'campaign.json').write_text(json.dumps(packet, indent=2, ensure_ascii=False), encoding='utf-8')
        (target/'report.md').write_text(report_markdown(packet), encoding='utf-8')
        print('Campaign saved: '+str(target.resolve()))
        print(f'{len(packet["evidence"])} evidence passages; {len(packet["posts"])} draft posts; no paid or LLM calls')
        return 0 if packet['evidence'] else 2
    except (OSError, ValueError, TypeError, KeyError) as error:
        print('Campaign error: '+str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
