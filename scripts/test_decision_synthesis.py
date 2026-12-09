import importlib.util
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts import investment_synthesis

ROOT = Path(__file__).resolve().parents[1]

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

worksheet = module('stage3_worksheet', ROOT / 'skills/filing-valuation-worksheet/scripts/worksheet.py')
hook = module('stage3_hook', ROOT / '.codex/hooks/verify_worksheet.py')
thesis = module('stage3_thesis', ROOT / 'Thesis Matrix/thesis_matrix.py')


class DecisionSynthesisTests(unittest.TestCase):
    def test_saved_runs_rebuild_checked_judgment_and_scenarios(self):
        settings_path = ROOT / 'worksheet_settings.json'
        settings = json.loads(settings_path.read_text())
        cases = {'KO': 'KO_2026-12-09_10-18-35_EST', 'LULU': 'LULU_2026-12-09_13-52-23_EST', 'SNOW': 'SNOW_2026-12-09_10-18-35_EST'}
        for ticker, name in cases.items():
            with self.subTest(ticker=ticker), tempfile.TemporaryDirectory() as directory:
                source, run = ROOT / 'runs' / name, Path(directory)
                if not source.exists():
                    self.skipTest('Saved evidence is unavailable')
                for path in source.iterdir():
                    if path.is_file() and (path.suffix in ('.json', '.txt') or path.name == '8-K_exhibit_99_1.html'):
                        shutil.copy(path, run / path.name)
                if (source / 'guidance_history').exists():
                    shutil.copytree(source / 'guidance_history', run / 'guidance_history')
                result = worksheet.build_worksheet(run, settings, None, run / 'market_data.json', {}, ROOT / 'worksheet_persona.md', 'unused', 'Unsupported 123.')
                text = result.read_text()
                self.assertIn('**Recommendation: Hold.**', text)
                self.assertNotIn('Judgment not computed', text)
                self.assertFalse(hook.verify(result, settings_path, run / 'market_data.json'))
                packet, path = thesis.build(run)
                matrix = path.read_text()
                self.assertIn('not predictions', matrix)
                self.assertIn('above and below', matrix)
                if ticker == 'LULU':
                    self.assertIn('lower consolidated revenue', text)
                    self.assertIn('$3.030 billion to $3.130 billion', matrix)
                    self.assertEqual(packet['guidance_scenario']['line'], '60')
                if ticker == 'SNOW':
                    self.assertIn('operating loss', text)
                    self.assertIn('$1,719 million to $1,724 million', matrix)
                    self.assertEqual(packet['guidance_scenario']['line'], '45')
                summary = investment_synthesis.render(run)
                self.assertIn('Authoritative worksheet decision', summary)
                self.assertIn('Recommendation: Hold', summary)
                if ticker == 'LULU':
                    self.assertIn('Evidence in conflict', summary)
                    self.assertIn('lowered its full-year net revenue outlook repeatedly', summary)
                    self.assertNotIn('This Hold reflects a valuation or evidence limit', summary)
                if ticker == 'SNOW':
                    self.assertIn('Evidence in conflict', summary)

    def test_fallback_never_invents_missing_facts(self):
        result = worksheet.filing_bounded_judgment({'confirmed': [], 'weaknesses': []}, '')
        self.assertIn('do not establish sufficient', result)
        self.assertIsNone(worksheet.JUDGMENT_NUMBER.search(result))

    def test_unvalidated_forecast_stays_hold_and_hook_is_unchanged(self):
        cfg = {'valuation': {'method': 'forecast_dcf'}}
        action, reason = worksheet.recommendation(10, 100, {'confirmed': ['a','b','c'], 'weaknesses': []}, cfg)
        self.assertEqual(action, 'Hold')
        self.assertIn('valuation-method limit', reason)

    def test_zero_values_and_sell_evidence_are_not_misclassified(self):
        policy = dict(worksheet.DEFAULT_DECISION_POLICY)
        strength = worksheet.financial_strength(0, 0, 0, 0, None, policy)
        self.assertNotIn('operating loss', strength['weaknesses'])
        self.assertNotIn('net loss', strength['weaknesses'])
        self.assertNotIn('negative cash-flow proxy', strength['weaknesses'])
        cfg = {'valuation': {'method': 'owner_cash_flow_multiple'}}
        self.assertEqual(worksheet.recommendation(0, 10, strength, cfg)[0], 'Hold')
        losses = {'confirmed': [], 'weaknesses': ['operating loss', 'net loss'], 'cautions': []}
        self.assertEqual(worksheet.recommendation(100, 10, losses, cfg)[0], 'Hold')
        losses['weaknesses'].append('negative cash-flow proxy')
        self.assertEqual(worksheet.recommendation(100, 10, losses, cfg)[0], 'Sell')

    def test_brief_reuses_conflict_without_changing_worksheet_action(self):
        import desk
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            (run / 'investment_synthesis.md').write_text('## Cross-feature investment synthesis\n\n**Evidence in conflict:** Strong annual margin coexists with declining revenue.\n')
            content = '- **Recommendation: Hold.** The valuation method is not validated.'
            brief = desk.write_client_brief(run, 'TEST', content, '').read_text()
            self.assertIn('Strong annual margin coexists with declining revenue.', brief)
            self.assertIn('The valuation method is not validated.', brief)
            self.assertIn('<div class="action">Hold</div>', brief)

    def test_guidance_requires_valid_saved_period_and_source(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            (run / '8-K_exhibit_99_1.txt').write_text('Unrelated release.')
            (run / 'guidance_monitor.json').write_text(json.dumps({'guidance_rows': [{'period': 'fourth quarter of 2026', 'metric': 'net revenue', 'target': '$1 million to $2 million'}]}))
            self.assertIsNone(thesis.guidance_scenario(run))


if __name__ == '__main__':
    unittest.main()
