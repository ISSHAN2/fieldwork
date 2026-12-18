"""Run with Python 3.10+; no installation required."""
import argparse
import json
import sys
from pathlib import Path

from acquisition import Collector
from engine import run_research, save_report, validate_brief
from local_model import LocalModel
from discovery import Discovery


def main(argv=None):
    parser = argparse.ArgumentParser(description='Local research prototype: business brief to automatic competitor discovery and evidence-linked reports.')
    parser.add_argument('--brief', required=True, help='JSON business brief; competitor URLs are optional hints')
    parser.add_argument('--no-discovery', action='store_true', help='Explicitly disable online discovery and use only supplied URLs')
    parser.add_argument('--single-page', action='store_true', help='Do not follow a same-domain pricing link; default is at most two pages per source')
    parser.add_argument('--max-candidates', type=int, default=5, choices=range(1, 9), metavar='1..8')
    parser.add_argument('--out', required=True, help='New or empty report directory')
    parser.add_argument('--timeout', type=int, default=10, choices=range(3, 31), metavar='3..30', help='Per-socket page timeout')
    parser.add_argument('--llama', help='Existing llama-completion executable; optional')
    parser.add_argument('--model', help='Existing Qwen3.5 GGUF file; optional; no download')
    parser.add_argument('--gpu-layers', type=int, default=20, choices=range(0, 34), metavar='0..33')
    parser.add_argument('--model-timeout', type=int, default=90, choices=range(10, 181), metavar='10..180')
    args = parser.parse_args(argv)
    try:
        if bool(args.llama) != bool(args.model):
            raise ValueError('--llama and --model must be supplied together')
        if Path(args.out).exists() and any(Path(args.out).iterdir()):
            raise ValueError('Output directory is not empty; choose a new destination')
        path = Path(args.brief)
        if path.stat().st_size > 100_000:
            raise ValueError('Brief exceeds 100 KB cap')
        brief = validate_brief(json.loads(path.read_text(encoding='utf-8-sig')))
        selector = LocalModel(args.llama, args.model, brief['category'], brief['target_customer'],
                              args.model_timeout, args.gpu_layers) if args.model else None
        collector = Collector(timeout=args.timeout, follow_supporting=not args.single_page)
        discoverer = None if args.no_discovery else Discovery(collector, args.max_candidates)
        report = run_research(brief, collector, selector, discoverer)
        target = save_report(report, args.out)
        available = sum(s['status'] == 'collected' for s in report['sources'])
        print(f'Report saved: {target.resolve()}')
        print(f'Sources collected: {available}/{len(report["sources"])}; local model: {report["interpretation"]["status"]}')
        candidates = [s for s in report['sources'] if s['role'] == 'candidate']
        print(f'Discovery: {report["discovery"]["status"]}; candidate pages collected: {sum(s["status"] == "collected" for s in candidates)}/{len(candidates)}')
        if report['interpretation']['status'] in ('rejected', 'timeout'):
            return 3  # Reports preserve the rejection and deterministic evidence.
        if not args.no_discovery and not any(s['status'] == 'collected' for s in candidates):
            return 2  # Collecting only the client's page does not satisfy discovery.
        return 0 if available else 2  # Empty/blocked runs are explicit partial outcomes.
    except (OSError, ValueError, TypeError) as error:
        print('Input/report error: '+str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
