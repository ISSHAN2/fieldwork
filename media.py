"""Adapt installed image/video workflows without editing their projects.

Prepare graphs locally, then explicitly render through a local-only ComfyUI service.
Submitted IDs are persisted before polling. Resume never resubmits a render.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import sys
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from decision_engine import read_json

ARCHIVE = Path(__file__).resolve().parent/'graphs'
IMAGE_TEMPLATE = Path(os.getenv("FIELDWORK_IMAGE_TEMPLATE", str(ARCHIVE/'image.json')))
VIDEO_SOURCE = Path(os.environ["FIELDWORK_VIDEO_SOURCE"]) if os.getenv("FIELDWORK_VIDEO_SOURCE") else None
VIDEO_TEMPLATE = Path(os.getenv("FIELDWORK_VIDEO_TEMPLATE",str(ARCHIVE/'video.json')))


def image_graph(prompt, seed, prefix):
    graph = read_json(IMAGE_TEMPLATE)
    # Do not carry over a private character identity or realism adapter.
    graph.pop('4',None); graph.pop('11',None)
    graph['8']['inputs']['model'] = ['1', 0]
    graph['5']['inputs']['text'] = prompt
    graph['2']['inputs']['clip_name'] = 'qwen3vl_4b_fp8_scaled.safetensors'
    graph['7']['inputs'].update(width=768, height=768, batch_size=1)
    graph['8']['inputs'].update(seed=seed, steps=8, cfg=1)
    graph['10']['inputs']['filename_prefix'] = prefix
    return graph


def video_graph(prompt, image, seed, prefix, width=512, height=320):
    if VIDEO_SOURCE:
        spec = importlib.util.spec_from_file_location('campaign_existing_ltx', VIDEO_SOURCE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.build(image, width, height, 73, seed, prefix, prompt)
    graph=read_json(VIDEO_TEMPLATE)
    graph['6']['inputs']['image']=image
    graph['9']['inputs']['text']=prompt
    graph['12']['inputs'].update(width=width//2,height=height//2,length=73)
    graph['17']['inputs']['noise_seed']=seed
    graph['25']['inputs']['noise_seed']=seed
    graph['31']['inputs']['filename_prefix']=prefix
    return graph


def api(base, path, value=None):
    request = urllib.request.Request(base+path, data=json.dumps(value).encode() if value is not None else None,
                                     headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.load(response)


def output_records(history):
    records = []
    for output in history.get('outputs', {}).values():
        for kind in ('images', 'videos', 'gifs'):
            records += [r for r in output.get(kind, []) if isinstance(r, dict) and r.get('type') == 'output' and isinstance(r.get('filename'), str)]
    return records


def validate_graph(graph, schema):
    for identifier, node in graph.items():
        kind = node['class_type']
        if kind not in schema:
            raise ValueError('Missing installed node class: '+kind)
        for name, definition in schema[kind].get('input', {}).get('required', {}).items():
            if name not in node['inputs']:
                raise ValueError(f'Node {identifier} missing required input {name}')
            value = node['inputs'][name]
            if definition and isinstance(definition[0], list) and not isinstance(value, list) and value not in definition[0]:
                raise ValueError(f'Node {identifier} uses unavailable {name}: {value}')


def upload_image(base, path):
    path = Path(path)
    if path.suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp') or path.stat().st_size > 20_000_000:
        raise ValueError('First frame must be PNG/JPEG/WebP, at most 20 MB')
    filename = uuid.uuid4().hex+path.suffix.lower()
    boundary = uuid.uuid4().hex
    body = ('--'+boundary+'\r\nContent-Disposition: form-data; name="image"; filename="'+filename+'"\r\nContent-Type: application/octet-stream\r\n\r\n').encode()+path.read_bytes()+('\r\n--'+boundary+'--\r\n').encode()
    request = urllib.request.Request(base+'/upload/image', data=body, headers={'Content-Type': 'multipart/form-data; boundary='+boundary})
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get('subfolder') or Path(result['name']).name != result['name']:
        raise ValueError('Unexpected uploaded image destination')
    return result['name']


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign', required=True, help='campaign.json produced by campaign.py')
    parser.add_argument('--post', default='post-1')
    parser.add_argument('--kind', choices=('image', 'video'), required=True)
    parser.add_argument('--image', help='Existing ComfyUI input image filename for image-to-video')
    parser.add_argument('--image-file', help='Local first-frame image to upload to the local renderer for video')
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--width', type=int, default=512, choices=(512, 768, 1024))
    parser.add_argument('--height', type=int, default=320, choices=(320, 512, 768, 1024))
    parser.add_argument('--port', type=int, default=8204)
    parser.add_argument('--out', required=True, help='New directory for this media job')
    parser.add_argument('--render', action='store_true', help='Explicitly submit to the installed local renderer')
    parser.add_argument('--resume', action='store_true', help='Monitor saved prompt ID; never submit again')
    parser.add_argument('--wait', type=int, default=600, help='Maximum monitoring seconds; unconfirmed jobs are not resubmitted')
    args = parser.parse_args(argv)
    try:
        if not 1024 <= args.port <= 65535 or not 10 <= args.wait <= 1800 or not 0 <= args.seed < 2**53:
            raise ValueError('Invalid port, wait (10–1800) or seed')
        target = Path(args.out)
        base = 'http://127.0.0.1:'+str(args.port)
        if args.resume:
            job = read_json(target/'job.json')
            if job['port'] != args.port:
                raise ValueError('Resume must use original renderer port')
        else:
            if target.exists():
                raise ValueError('Destination exists; use --resume for an existing submitted job')
            if args.render:
                api(base, '/system_stats')  # Fail before creating a destination if startup is incomplete.
            campaign = read_json(args.campaign)
            post = next((p for p in campaign['posts'] if p['id'] == args.post), None)
            if not post:
                raise ValueError('Unknown post ID')
            prefix = 'marketing-campaign/'+uuid.uuid4().hex
            if args.image and args.image_file:
                raise ValueError('Choose --image or --image-file, not both')
            image = args.image
            if args.kind == 'video' and args.image_file:
                image = upload_image(base, args.image_file) if args.render else Path(args.image_file).name
            if args.kind == 'video' and (not image or Path(image).name != image):
                raise ValueError('Video needs an existing renderer input filename (--image); upload a reviewed first frame first')
            graph = image_graph(post['image_prompt'], args.seed, prefix) if args.kind == 'image' else video_graph(post['video_prompt'], image, args.seed, prefix, args.width, args.height)
            target.mkdir(parents=True)
            (target/'workflow.json').write_text(json.dumps(graph, indent=2), encoding='utf-8')
            if not args.render:
                print('Prepared workflow only, not rendered: '+str(target.resolve()))
                return 0
            queue = api(base, '/queue')
            if queue.get('queue_running') or queue.get('queue_pending'):
                raise ValueError('Renderer has existing work; no job submitted. Wait for it to finish.')
            schema = api(base, '/object_info')
            validate_graph(graph, schema)
            response = api(base, '/prompt', {'prompt': graph, 'client_id': 'local-marketing-campaign'})
            job = {'prompt_id': response['prompt_id'], 'port': args.port, 'kind': args.kind, 'post_id': args.post, 'status': 'submitted', 'campaign_path': str(Path(args.campaign).resolve()), 'campaign_sha256': hashlib.sha256(Path(args.campaign).read_bytes()).hexdigest()}
            (target/'job.json').write_text(json.dumps(job, indent=2), encoding='utf-8')
            if response.get('node_errors'):
                (target/'validation-errors.json').write_text(json.dumps(response['node_errors'], indent=2), encoding='utf-8')
                raise ValueError('Renderer rejected part of the workflow; inspect validation-errors.json and the saved job ID before retrying')
            print('Submitted local job: '+job['prompt_id'], flush=True)
        started = time.monotonic()
        last_report = -30
        while time.monotonic()-started < args.wait:
            history = api(base, '/history/'+job['prompt_id']).get(job['prompt_id'])
            if history:
                (target/'history.json').write_text(json.dumps(history, indent=2), encoding='utf-8')
                if history.get('status', {}).get('status_str') != 'success':
                    raise ValueError('Renderer reported failure; inspect preserved history.json')
                records = output_records(history)
                if not records:
                    raise ValueError('No output files returned; render not verified')
                for index, record in enumerate(records):
                    suffix = Path(record['filename']).suffix.lower()
                    if suffix not in ('.png', '.jpg', '.webp', '.mp4', '.webm'):
                        raise ValueError('Unsupported output file type')
                    with urllib.request.urlopen(base+'/view?'+urllib.parse.urlencode(record), timeout=30) as response:
                        data = response.read(100_000_001)
                    if not data or len(data) > 100_000_000:
                        raise ValueError('Output empty or exceeds 100 MB')
                    (target/(f'asset-{index+1}'+suffix)).write_bytes(data)
                job.update(status='rendered_needs_visual_review', outputs=records)
                (target/'job.json').write_text(json.dumps(job, indent=2), encoding='utf-8')
                print('Rendered and saved locally: '+str(target.resolve()))
                return 0
            if time.monotonic()-started-last_report >= 30:
                last_report = time.monotonic()-started
                print('Rendering locally: '+str(round(last_report))+' seconds', flush=True)
            time.sleep(5)
        print('Render unconfirmed; saved job ID. Use --resume; do not submit a duplicate.', file=sys.stderr)
        return 3
    except (OSError, ValueError, TypeError, KeyError) as error:
        print('Media error: '+str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())

