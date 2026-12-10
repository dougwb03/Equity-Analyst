import json
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.peer_interpretation import analysis, interpretation, recent_context, result_supported

ROOT = Path(__file__).resolve().parents[1]


class SavedPeerEvidenceTests(unittest.TestCase):
    def test_old_screen_version_cannot_support_a_relative_price(self):
        peers=[{'ticker':'A','price':10,'eps':1,'p_e':10,'business_suitability':'supported'},
               {'ticker':'B','price':10,'eps':.5,'p_e':20,'business_suitability':'supported'}]
        self.assertFalse(result_supported(peers,{'status':'computed','peer_median_p_e':15}, {'price':10,'eps':2,'implied_price':30}))
        self.assertIn('not established',interpretation({'price':10,'eps':2},peers,{'status':'computed','peer_median_p_e':15}))

    def test_stale_or_incorrect_saved_median_is_not_reused(self):
        peers=[{'ticker':'A','price':10,'eps':1,'p_e':10,'business_suitability':'supported','business_screen_version':'specific-evidence-v2'},
               {'ticker':'B','price':10,'eps':.5,'p_e':20,'business_suitability':'supported','business_screen_version':'specific-evidence-v2'}]
        target={'price':10,'eps':2,'p_e':5}
        result={'status':'computed','peer_median_p_e':15,'implied_price':30,'difference_pct':200}
        self.assertTrue(result_supported(peers,result,target))
        self.assertIn('discount',interpretation(target,peers,result))
        result['peer_median_p_e']=25
        self.assertFalse(result_supported(peers,result,target))
        self.assertIn('not established',interpretation(target,peers,result))

    def test_saved_companies_use_the_same_population(self):
        for ticker in ('KO', 'LULU', 'SNOW'):
            with self.subTest(ticker=ticker):
                run = ROOT / 'runs' / f'{ticker}_2026-12-09_10-18-35_EST'
                if not run.exists():
                    self.skipTest('Saved evidence unavailable')
                packet = json.loads((run / 'relative_value.json').read_text())
                lines = analysis(packet['target'], packet['peers'])
                result = interpretation(packet['target'], packet['peers'], packet['result'])
                self.assertIn('not established', result)
                self.assertIn('none', lines[0])
                if ticker == 'LULU':
                    self.assertTrue(any('decreased 9%' in x for x in recent_context(run)))
                    self.assertTrue(any('decline of 14% to 17%' in x for x in recent_context(run)))

    def test_saved_packets_rebuild_consistent_report_sections(self):
        spec = importlib.util.spec_from_file_location('relative_value_replay', ROOT / 'Relative Value Test/relative_value.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for ticker in ('KO', 'LULU', 'SNOW'):
            source = ROOT / 'runs' / f'{ticker}_2026-12-09_10-18-35_EST'
            if not source.exists():
                self.skipTest('Saved evidence unavailable')
            with self.subTest(ticker=ticker), tempfile.TemporaryDirectory() as directory:
                run = Path(directory)
                for name in ('peer_relative_valuation.json', 'guidance_monitor.json', '8-K_exhibit_99_1.txt'):
                    shutil.copy(source / name, run / name)
                packet, output = module.build(run)
                technical = (run / 'peer_relative_valuation.md').read_text()
                discussion = output.read_text()
                self.assertIn('## Peer-relative valuation', technical)
                self.assertIn('## Relative value analysis', discussion)
                if packet['result']['status'] == 'computed':
                    median = packet['result']['peer_median_p_e']
                    self.assertIn(f'{median:.2f}x', discussion)
                self.assertEqual(packet['result']['status'], 'not computed')
                self.assertIn('not established', discussion)
                self.assertNotIn('Implied relative price:', discussion)

    def test_fallback_and_missing_metrics_are_not_medians(self):
        target = {'p_e': 10, 'revenue_growth': .1, 'operating_margin': .2}
        peers = [{'ticker': 'A', 'price': 10, 'eps':1, 'p_e': 10, 'revenue_growth': .1, 'business_suitability':'supported','business_screen_version':'specific-evidence-v2'},
                 {'ticker': 'B', 'price': 10, 'eps':.5, 'p_e': 20, 'revenue_growth': .2, 'business_suitability':'supported','business_screen_version':'specific-evidence-v2'},
                 {'ticker': 'C', 'price': 10, 'p_e': 2, 'revenue_growth': 0,
                  'operating_margin': 0, 'validation_status': 'Yahoo Finance fallback; SEC/LSEG validation unavailable'}]
        lines = analysis(target, peers)
        self.assertIn('A, B', lines[0])
        self.assertIn('15.0%', lines[1])
        self.assertIn('not established', lines[2])
        self.assertNotIn('C', lines[2])


if __name__ == '__main__':
    unittest.main()
