"""Local decision workflow CLI; use --help. No network calls."""
import argparse
import json
import sys
from pathlib import Path
from decision_engine import DecisionModel, build_packet, decide, import_research, progress, read_json, review, revise, save, validate_brief


def main(argv=None):
    parser = argparse.ArgumentParser(description='Local founder decision → team work → outcome review. No installation or cloud API.')
    subs = parser.add_subparsers(dest='command', required=True)
    build = subs.add_parser('build', help='Create founder/tech/design/sales work packets from a local brief')
    build.add_argument('--brief', required=True)
    build.add_argument('--research-report', help='Optional existing local research report.json; imports up to 8 public evidence excerpts')
    build.add_argument('--llama')
    build.add_argument('--model')
    build.add_argument('--model-timeout', type=int, default=180, choices=range(10, 301), metavar='10..300')
    build.add_argument('--gpu-layers', type=int, default=0, choices=range(0, 34), metavar='0..33', help='Default 0: CPU with KV and operation offload disabled; GPU mode is opt-in')
    revision = subs.add_parser('revise', help='Rebuild from changed context as a new draft requiring approval')
    revision.add_argument('--packet', required=True)
    revision.add_argument('--brief', required=True)
    for name in ('decide', 'progress', 'review'):
        sub = subs.add_parser(name)
        sub.add_argument('--packet', required=True, help='Previous snapshot packet.json')
        sub.add_argument('--owner', required=True)
        if name == 'decide':
            sub.add_argument('--option', required=True)
            sub.add_argument('--rationale', required=True)
            sub.add_argument('--review-date', required=True)
        elif name == 'progress':
            sub.add_argument('--task', required=True)
            sub.add_argument('--state', required=True, choices=('in_progress', 'blocked', 'done'))
            sub.add_argument('--note', required=True)
        else:
            sub.add_argument('--metric', required=True)
            sub.add_argument('--observed', required=True)
            sub.add_argument('--source', required=True)
            sub.add_argument('--interpretation', required=True)
    for sub in subs.choices.values():
        sub.add_argument('--out', required=True, help='New snapshot directory; existing directories are preserved')
    args = parser.parse_args(argv)
    try:
        if Path(args.out).exists():
            raise ValueError('Output already exists; choose a new snapshot directory')
        if args.command == 'build':
            if bool(args.llama) != bool(args.model):
                raise ValueError('--llama and --model must be supplied together')
            path = Path(args.brief).resolve()
            raw = read_json(path)
            if args.research_report:
                raw = import_research(raw, read_json(args.research_report))
            brief = validate_brief(raw, path.parent)
            model = DecisionModel(args.llama, args.model, args.model_timeout, args.gpu_layers) if args.model else None
            packet = build_packet(brief, model, lambda role, status: print(f'{role}: {status}', flush=True))
        elif args.command == 'revise':
            path = Path(args.brief).resolve()
            packet = revise(read_json(args.packet), validate_brief(read_json(path), path.parent))
        else:
            previous = read_json(args.packet)
            if args.command == 'decide':
                packet = decide(previous, args.option, args.owner, args.rationale, args.review_date)
            elif args.command == 'progress':
                packet = progress(previous, args.task, args.state, args.owner, args.note)
            else:
                packet = review(previous, args.metric, args.observed, args.source, args.owner, args.interpretation)
        target = save(packet, args.out)
        print('Saved local snapshot: '+str(target.resolve()))
        print('Data: '+packet['brief']['data_classification']+'; decision status: '+packet['status'])
        for role, part in packet['roles'].items():
            print(f'{role}: {len(part["evidence"])} evidence items; inference: {part["inference"]["status"]}')
        return 3 if any(p['inference']['status'] not in ('not_requested', 'accepted_unreviewed') for p in packet['roles'].values()) else 0
    except (OSError, ValueError, TypeError, KeyError) as error:
        print('Decision workflow error: '+str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
