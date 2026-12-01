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


if __name__ == "__main__":
    unittest.main()
