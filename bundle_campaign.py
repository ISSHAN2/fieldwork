"""Make a portable, local review pack; does not approve or publish its content."""
import argparse
import hashlib
import html
import json
import shutil
from pathlib import Path
from urllib.parse import urlsplit
from decision_engine import read_json


def bundle(campaign_path, image_job, video_job, destination):
    campaign_path = Path(campaign_path).resolve()
    campaign = read_json(campaign_path)
    digest = hashlib.sha256(campaign_path.read_bytes()).hexdigest()
    sources = []
    for kind, folder in (('image', image_job), ('video', video_job)):
        folder = Path(folder).resolve()
        job = read_json(folder/'job.json')
        if job.get('status') != 'rendered_needs_visual_review' or job.get('kind') != kind:
            raise ValueError('A completed '+kind+' job is required')
        if job.get('campaign_sha256') != digest:
            raise ValueError('Media does not have verified provenance for this campaign snapshot')
        suffixes = ('.png', '.jpg', '.webp') if kind == 'image' else ('.mp4', '.webm')
        assets = [p for p in folder.glob('asset-*') if p.suffix.lower() in suffixes and p.is_file()]
        if len(assets) != 1:
            raise ValueError('Expected one '+kind+' output')
        sources.append((kind, assets[0], job))
    target = Path(destination)
    target.mkdir(parents=True, exist_ok=False)
    (target/'assets').mkdir()
    media = {}
    for kind, asset, job in sources:
        name = 'assets/'+kind+asset.suffix.lower()
        shutil.copyfile(asset, target/name)
        media[kind] = {'file': name, 'sha256': hashlib.sha256(asset.read_bytes()).hexdigest(), 'prompt_id': job['prompt_id']}
    (target/'campaign.json').write_text(json.dumps(campaign, indent=2, ensure_ascii=False), encoding='utf-8')
    strategy = campaign_path.parent/'strategy.md'
    if strategy.is_file() and strategy.stat().st_size < 1_000_000:
        shutil.copyfile(strategy, target/'strategy.md')
    (target/'bundle.json').write_text(json.dumps({'campaign_sha256':digest, 'media':media, 'status':'draft_for_review_not_published'}, indent=2), encoding='utf-8')
    escape = html.escape
    rows = []
    for source in campaign['sources']:
        url = source.get('final_url') or source['url']
        link = '<a href="'+escape(url, quote=True)+'">Source</a>' if urlsplit(url).scheme in ('http', 'https') else 'Source unavailable'
        rows.append('<tr><td>'+escape(source['name'])+'</td><td>'+escape(source['status'])+'</td><td>'+escape(source.get('dossier', {}).get('bucket', 'unverified'))+'</td><td>'+link+'</td></tr>')
    evidence = ''.join('<details><summary>'+escape(eid)+' — '+escape(item['source_id'])+'</summary><p>'+escape(item['text'])+'</p><p>'+escape(item['url'])+'</p></details>' for eid,item in campaign['evidence'].items())
    captions = ''.join('<article><h3>'+escape(post['id'])+'</h3><p class="caption">'+escape(post['caption'])+'</p><small>Independent draft; product claims require source and plan review.</small></article>' for post in campaign['posts'])
    relationship = '<p><strong>'+escape(campaign['brief'].get('campaign_relationship', 'Draft for review; not published.'))+'</strong></p>'
    content = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Campaign review pack</title>
<style>body{font:16px/1.6 system-ui,sans-serif;color:#172c29;background:#f3f5f0;max-width:1100px;margin:auto;padding:28px}h1{font-size:clamp(28px,5vw,44px);line-height:1.15}h2{margin-top:36px}.label{color:#49615b;font-size:14px}article,details{background:white;border:1px solid #d9e0d8;border-radius:12px;padding:20px;margin:12px 0}.media{display:grid;grid-template-columns:1fr 1fr;gap:20px}img,video{width:100%;border-radius:12px;background:#152a27}.caption{white-space:pre-wrap}table{width:100%;border-collapse:collapse;background:white}td,th{padding:12px;text-align:left;border-bottom:1px solid #d9e0d8}a{color:#17614d}.table{overflow:auto}@media(max-width:650px){.media{grid-template-columns:1fr}body{padding:16px}}</style>
<p class="label">LOCAL CAMPAIGN REVIEW · DRAFT · NOT PUBLISHED</p><h1>'''+escape(campaign['brief']['brand'])+'''</h1><p>'''+escape(campaign['brief']['goal'])+'''</p><p class="label">Data: '''+escape(campaign['brief']['data_classification'])+''' · Research snapshot: '''+escape(str(campaign['research_created_at']))+'''</p>
'''+relationship+'''<h2>Image and short video</h2><p>Generated locally using existing Krea and LTX workflows. Inspect text, hands, motion, continuity and usage rights before use.</p><div class="media"><img alt="Generated campaign image" src="'''+media['image']['file']+'''"><video controls playsinline preload="metadata" src="'''+media['video']['file']+'''"></video></div><h2>Post copy</h2>'''+captions+'''<h2>Competitor research</h2><p>Vendor claims and provisional alternatives; missing evidence does not mean a feature is absent.</p><div class="table"><table><thead><tr><th>Source</th><th>Collection</th><th>Review category</th><th>Evidence</th></tr></thead><tbody>'''+''.join(rows)+'''</tbody></table></div><h2>Source passages</h2>'''+evidence+'''<h2>Limits</h2><p>'''+escape(campaign['trends'])+'''</p><p>No automatic posting, scheduling or social-account access is included in this pack.</p></html>'''
    (target/'index.html').write_text(content, encoding='utf-8')
    if (target/'strategy.md').is_file():
        content = content.replace('<h2>Competitor research</h2>', '<h2>Competitor research</h2><p><a href="strategy.md">Read the source-backed research and creative rationale</a></p>')
        (target/'index.html').write_text(content, encoding='utf-8')
    return target


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('campaign','image-job','video-job','out'):
        parser.add_argument('--'+name, required=True)
    args = parser.parse_args()
    try:
        print(bundle(args.campaign, args.image_job, args.video_job, args.out).resolve())
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit('Bundle error: '+str(error))
