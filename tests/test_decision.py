import copy
import json
import sys
import tempfile
import unittest
import subprocess
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from decision_engine import DecisionModel, build_packet, decide, import_research, progress, render, review, review_flags, revise, save, validate_analysis, validate_brief
from decision import main

ROOT = Path(__file__).resolve().parents[1]


class DecisionWorkflowTests(unittest.TestCase):
    def brief(self):
        raw = json.loads((ROOT / 'examples/founder-decision.json').read_text(encoding='utf-8'))
        return validate_brief(raw, ROOT / 'examples')

    def test_complete_lifecycle_preserves_original(self):
        draft = build_packet(self.brief())
        with self.assertRaises(ValueError):
            progress(draft, 'tech-1', 'done', 'Owner', 'Completed')
        approved = decide(draft, 'onboarding', 'Founder', 'Test the reported problem first', '2026-11-22')
        active = progress(approved, 'tech-1', 'done', 'Engineer', 'Reviewed constraints; estimate still pending')
        measured = review(active, 'first-use', 'Baseline unavailable', 'Pilot observation log', 'Founder', 'No benefit claim possible yet')
        self.assertEqual(draft['status'], 'draft')
        self.assertIsNone(draft['decision'])
        self.assertEqual(measured['roles']['tech']['tasks'][0]['state'], 'done')
        self.assertEqual(len(measured['outcomes']), 1)
        self.assertEqual(len(measured['history']), 3)

    def test_roles_exclude_private_evidence_and_rationale(self):
        packet = decide(build_packet(self.brief()), 'onboarding', 'Founder', 'ROLE_ONLY_RATIONALE_TEST', '2026-11-22')
        for role in ('tech', 'design', 'sales'):
            output = render(packet, role)
            self.assertNotIn('ROLE_ONLY_TEST_TOKEN', output)
            self.assertNotIn('ROLE_ONLY_RATIONALE_TEST', output)
            self.assertNotIn('E6', output)
        self.assertIn('ROLE_ONLY_TEST_TOKEN', render(packet, 'founder'))

    def test_hypothesis_does_not_fill_observation_gap(self):
        packet = build_packet(self.brief())
        self.assertIn('performance', packet['roles']['founder']['missing_domains'])

    def test_context_revision_requires_new_approval_and_resets_delivery(self):
        original = decide(build_packet(self.brief()), 'onboarding', 'Founder', 'Original direction', '2026-11-22')
        changed = self.brief()
        changed['evidence'][5]['text'] = 'ROLE_ONLY_REVISION: synthetic fixture'
        changed = validate_brief(changed, ROOT / 'examples')
        revised = revise(original, changed)
        self.assertEqual(revised['status'], 'draft')
        self.assertIsNone(revised['decision'])
        self.assertEqual(original['status'], 'approved')
        self.assertEqual(revised['context_revision']['changes']['changed'], ['E6'])
        self.assertNotIn('E6', render(revised, 'sales'))
        self.assertNotIn('ROLE_ONLY_REVISION', render(revised, 'sales'))
        with self.assertRaises(ValueError):
            progress(revised, 'tech-1', 'done', 'Owner', 'Must approve first')
        with self.assertRaises(ValueError):
            revise(original, original['brief'])

    def test_research_import_only_collected_passages_and_preserves_sources(self):
        report = {'sources': [{'status': 'robots_denied', 'evidence': [{'text': 'Must not import'}]},
                             {'status': 'collected', 'name': 'Vendor', 'observed_at': '2026-11-11T12:00:00Z', 'url': 'https://example.com', 'evidence': [{'text': 'Published statement', 'page_url': 'https://example.com/pricing'}]}]}
        raw = import_research(self.brief(), report)
        brief = validate_brief(raw, ROOT / 'examples')
        self.assertEqual(brief['evidence'][-1]['source'], 'https://example.com/pricing')
        self.assertEqual(brief['evidence'][-1]['kind'], 'vendor_claim')
        self.assertEqual(len(brief['evidence']), 8)

    def test_model_receives_role_request_and_invalid_citations_rejected(self):
        brief = self.brief()
        analysis = {'options': [{'option_id': o['id'], 'assessment': 'Test before committing.', 'evidence_ids': ['E6']} for o in brief['options']], 'actions': [{'task': 'Verify', 'acceptance': 'Evidence reviewed', 'evidence_ids': []}], 'questions': []}
        self.assertEqual(validate_analysis(analysis, brief, 'founder'), analysis)
        with self.assertRaises(ValueError):
            validate_analysis(analysis, brief, 'sales')
        analysis['options'][0]['evidence_ids'] = ['MADE_UP']
        with self.assertRaises(ValueError):
            validate_analysis(analysis, brief, 'founder')

    def test_local_model_prompt_filters_evidence_and_never_calls_shell(self):
        brief = self.brief()
        analysis = {'options': [{'option_id': o['id'], 'assessment': 'Needs review.', 'evidence_ids': ['E2']} for o in brief['options']], 'actions': [{'task': 'Verify customer problem', 'acceptance': 'Review linked feedback', 'evidence_ids': ['E2']}], 'questions': []}
        with tempfile.TemporaryDirectory() as tmp:
            binary, model = Path(tmp) / 'completion.exe', Path(tmp) / 'local.gguf'
            binary.touch(); model.touch()
            result = subprocess.CompletedProcess([], 0, json.dumps(analysis).encode(), b'fixture runtime')
            with patch('decision_engine.subprocess.run', return_value=result) as invoke:
                value = DecisionModel(binary, model)(brief, 'sales')
                self.assertEqual(value['status'], 'accepted_unreviewed')
                args = invoke.call_args.args[0]
                prompt = args[args.index('-p')+1]
                self.assertNotIn('ROLE_ONLY_TEST_TOKEN', prompt)
                self.assertNotIn('Account creation is logged', prompt)
                self.assertIn('One interview participant', prompt)
                self.assertIn('--offline', args)
                self.assertFalse(invoke.call_args.kwargs.get('shell', False))
            with patch('decision_engine.subprocess.run', return_value=result) as invoke:
                DecisionModel(binary, model, layers=0)(brief, 'sales')
                args = invoke.call_args.args[0]
                self.assertIn('--no-kv-offload', args)
                self.assertIn('--no-op-offload', args)
            with patch('decision_engine.subprocess.run', side_effect=subprocess.TimeoutExpired('fixture', 1)):
                value = DecisionModel(binary, model)(brief, 'sales')
                self.assertEqual(value['status'], 'timeout')
                self.assertIsNone(value['analysis'])

    def test_failed_inference_preserves_evidence_and_review_tasks(self):
        packet = build_packet(self.brief(), lambda brief, role: {'status': 'rejected', 'analysis': None, 'error': 'Fixture invalid references'})
        self.assertEqual(len(packet['roles']['founder']['evidence']), 7)
        self.assertEqual(packet['roles']['tech']['tasks'][0]['state'], 'proposed')
        self.assertIn('Fixture invalid references', render(packet, 'founder'))

    def test_review_flags_expose_new_parameters_biased_checks_and_wrong_owner(self):
        analysis = {'actions': [{'task': 'Instrument a 2-week test', 'acceptance': 'Test shows lift in activation', 'evidence_ids': ['E4']}]}
        flags = review_flags(analysis, self.brief(), 'sales')
        self.assertEqual({f['kind'] for f in flags}, {'unverified_parameter', 'biased_success_check', 'ownership_check'})

    def test_context_file_traversal_and_invalid_briefs_rejected(self):
        raw = self.brief()
        raw['evidence'][0].pop('text')
        raw['evidence'][0]['file'] = '../outside.txt'
        with self.assertRaises(ValueError):
            validate_brief(raw, ROOT / 'examples')
        raw = self.brief()
        raw['options'][1]['id'] = raw['options'][0]['id']
        with self.assertRaises(ValueError):
            validate_brief(raw, ROOT / 'examples')
        raw = self.brief()
        raw['evidence'][0]['date'] = 'not-a-date'
        with self.assertRaises(ValueError):
            validate_brief(raw, ROOT / 'examples')

    def test_snapshot_preservation_and_markdown_escaping(self):
        brief = self.brief()
        brief['question'] = '<script>alert(1)</script> [click](https://bad.test)'
        packet = build_packet(brief)
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / 'snapshot'
            save(packet, destination)
            original = (destination / 'packet.json').read_bytes()
            with self.assertRaises(FileExistsError):
                save(packet, destination)
            self.assertEqual(original, (destination / 'packet.json').read_bytes())
            self.assertNotIn('<script>', (destination / 'founder.md').read_text(encoding='utf-8'))

    def test_cli_end_to_end_and_bad_transition(self):
        with tempfile.TemporaryDirectory() as tmp:
            draft, approved, outcome = [str(Path(tmp) / name) for name in ('draft', 'approved', 'outcome')]
            self.assertEqual(main(['build', '--brief', str(ROOT / 'examples/founder-decision.json'), '--out', draft]), 0)
            self.assertEqual(main(['decide', '--packet', draft+'/packet.json', '--option', 'onboarding', '--owner', 'Founder', '--rationale', 'Bounded test', '--review-date', '2026-11-22', '--out', approved]), 0)
            self.assertEqual(main(['review', '--packet', approved+'/packet.json', '--metric', 'first-use', '--observed', 'Unknown', '--source', 'Test log', '--owner', 'Founder', '--interpretation', 'No measured benefit', '--out', outcome]), 0)
            self.assertEqual(main(['build', '--brief', str(ROOT / 'examples/founder-decision.json'), '--out', draft]), 1)


if __name__ == '__main__':
    unittest.main()
