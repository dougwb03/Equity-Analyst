import importlib.util
import unittest
from pathlib import Path


MODULE = Path(__file__).parents[1] / "scripts" / "relative_valuation.py"
SPEC = importlib.util.spec_from_file_location("relative_valuation", MODULE)
relative = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(relative)


class RelativeValuationTests(unittest.TestCase):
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
