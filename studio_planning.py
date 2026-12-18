"""Evidence-first editorial planning. No external publishing or inferred demand."""
from datetime import date
from collections import defaultdict

CHANNELS=('Unassigned','Instagram','LinkedIn','YouTube','Facebook','X','TikTok','Other')

def editorial_fields(value):
    channel=value.get('channel','Unassigned')
    if channel not in CHANNELS:raise ValueError('Unsupported editorial channel')
    planned=value.get('planned_date','')
    if not isinstance(planned,str):raise ValueError('Invalid planned date')
    if planned:
        if date.fromisoformat(planned).isoformat()!=planned:raise ValueError('Expected YYYY-MM-DD')
    return {'channel':channel,'planned_date':planned}

def opportunities(report):
    """Select distinct question-shaped observed posts, favoring cross-brand support.
    This ranks editorial investigation candidates, not opportunity size or demand.
    """
    groups=defaultdict(list)
    by_url={p['url']:p for p in report['posts']}
    for q in report['questions']:
        key=' '.join(q['question'].lower().split()).rstrip('?!.')
        if q['url'] in by_url:groups[key].append(by_url[q['url']])
    result=[]
    for rows in groups.values():
        brands=sorted({p['brand'] for p in rows})
        posts=sorted(rows,key=lambda p:p['published_at'],reverse=True)
        p=posts[0]
        result.append({'topic':p['title'],'post_id':p['id'],'source_url':p['url'],'brand':p['brand'],'published_at':p['published_at'],
          'observations':len(rows),'brands':brands,'sources':[{'id':x['id'],'url':x['url'],'brand':x['brand'],'title':x['title']} for x in posts[:8]],
          'basis':'Repeated question-shaped brand content' if len(rows)>1 else 'One observed brand-content question',
          'next_step':'Check actual audience questions and confirm the product supports the answer before drafting.'})
    return sorted(result,key=lambda r:(-len(r['brands']),-r['observations'],r['topic'].casefold()))[:12]

def business_topics(report,seeds):
    """Match configured business terms to observed titles/body, with literal evidence.
    No fixed industry taxonomy or search volume estimation.
    """
    results=[]
    for term in dict.fromkeys(t.strip() for t in seeds if isinstance(t,str) and t.strip()):
        matches=[p for p in report['posts'] if term.casefold() in (p['title']+' '+p['text']).casefold()]
        results.append({'term':term,'posts':len(matches),'brands':len({p['brand'] for p in matches}),'examples':[{'id':p['id'],'title':p['title'],'url':p['url'],'brand':p['brand']} for p in matches[:5]]})
    return sorted(results,key=lambda x:(-x['posts'],x['term'].casefold()))[:15]
