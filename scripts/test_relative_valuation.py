import importlib.util
import unittest
from pathlib import Path


MODULE = Path(__file__).parents[1] / "scripts" / "relative_valuation.py"
SPEC = importlib.util.spec_from_file_location("relative_valuation", MODULE)
relative = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(relative)


class RelativeValuationTests(unittest.TestCase):
    def test_rejected_candidates_and_reasons_move_to_audit(self):
        target={'ticker':'TARGET','price':10,'p_e':10,'eps':1,'revenue_growth':.1,'operating_margin':.2}
        peer={**target,'ticker':'GOOD','business_suitability':'supported','business_screen_version':'specific-evidence-v2'}
        rejected={**target,'ticker':'REJECTED','business_suitability':'not established',
                  'business_suitability_reason':'principal products differ'}
        text=relative.render({'target':target,'peers':[rejected,peer],
                              'classification':'not established','reason':'fewer than two'})
        main,audit=text.split('## Peer suitability audit',1)
        self.assertIn('| GOOD |',main)
        self.assertNotIn('| REJECTED |',main)
        self.assertIn('REJECTED: principal products differ',audit)

    def test_quality_comparison_does_not_borrow_metrics_from_unpriced_peer(self):
        result = relative.classify_relative_value(target_pe=10, peer_pes=[15, 20, None],
                     target_growth=.2, peer_growth=[.1, None, .1],
                     target_margin=.3, peer_margins=[.2, None, .2])
        self.assertIn('discount', result['classification'])
        self.assertIsNone(result['peer_median_growth'])
        self.assertIsNone(result['peer_median_margin'])
    def test_premium_is_not_described_as_no_comparison(self):
        item = {'ticker': 'KO', 'price': 90, 'price_date': '2026-01-01', 'fiscal_year_end': '2025-12-31',
                'p_e': 30, 'revenue_growth': .02, 'operating_margin': .2, 'filing': 'filing'}
        peer = {**item, 'ticker': 'PEP', 'p_e': 20}
        text = relative.render({'target': item, 'peers': [peer],
             'classification': 'trades at a peer P/E premium; overvaluation is not established',
             'reason': 'the premium alone is not a conclusion'})
        self.assertIn('comparison shows a P/E premium or discount', text)
        self.assertNotIn('does not establish a relative valuation result', text)
        self.assertIn('Sources and selection', text)
    def test_discount_with_at_least_median_quality_is_potentially_undervalued(self):
        result = relative.classify_relative_value(
            target_pe=10, peer_pes=[15, 20], target_growth=0.20,
            peer_growth=[0.10, 0.15], target_margin=0.30, peer_margins=[0.20, 0.25],
        )
        self.assertEqual(result["classification"], "potentially undervalued versus the selected peer set")

    def test_premium_without_better_quality_is_potentially_overvalued(self):
        result = relative.classify_relative_value(
            target_pe=25, peer_pes=[15, 20], target_growth=0.05,
            peer_growth=[0.10, 0.15], target_margin=0.15, peer_margins=[0.20, 0.25],
        )
        self.assertEqual(result["classification"], "potentially overvalued versus the selected peer set")

    def test_missing_price_or_peer_multiple_is_not_estimated(self):
        result = relative.classify_relative_value(None, [], None, [], None, [])
        self.assertEqual(result["classification"], "not established")
        self.assertIn("not available", result["reason"])

    def test_catalog_selects_semiconductor_peer_from_saved_industry_terms(self):
        selected = relative.catalog_peer_selection(
            "Our semiconductor products serve data center and optical networking customers.", "MRVL"
        )
        self.assertTrue(selected)
        self.assertNotIn("MRVL", [item["ticker"] for item in selected])
        self.assertIn("industry anchors matched", selected[0]["basis"])

    def test_catalog_does_not_treat_data_center_as_a_semiconductor_anchor(self):
        selected = relative.catalog_peer_selection(
            "Our customer relationship management and enterprise applications are delivered through subscription services and data center capacity.", "CRM"
        )
        tickers = [item["ticker"] for item in selected]
        self.assertTrue(set(tickers) & {"ORCL", "MSFT", "NOW", "ADBE"})
        self.assertFalse(set(tickers) & {"AMD", "AVGO", "INTC", "NVDA"})

    def test_catalog_prefers_beverage_group_over_one_broad_retail_match(self):
        selected = relative.catalog_peer_selection(
            "Our beverage concentrate business works with bottling partners and sells soft drinks globally.", "KO"
        )
        self.assertEqual({item["ticker"] for item in selected}, {"PEP", "KDP", "MNST"})

    def test_catalog_prefers_athletic_apparel_over_broad_retail_match(self):
        selected = relative.catalog_peer_selection(
            "We design athletic apparel and yoga products and operate activewear stores.", "LULU"
        )
        self.assertEqual({item["ticker"] for item in selected}, {"NKE", "DECK", "UA"})


if __name__ == "__main__":
    unittest.main()
