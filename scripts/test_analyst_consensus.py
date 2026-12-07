import importlib.util
import unittest
from pathlib import Path


MODULE = Path(__file__).with_name("analyst_consensus.py")
SPEC = importlib.util.spec_from_file_location("analyst_consensus", MODULE)
analyst_consensus = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(analyst_consensus)


class AnalystConsensusTests(unittest.TestCase):
    def test_buy_and_positive_provider_category_align(self):
        state, _ = analyst_consensus.alignment("Buy", "strong_buy")
        self.assertEqual(state, "broadly aligned")

    def test_sell_and_positive_provider_category_remain_a_difference(self):
        state, reason = analyst_consensus.alignment("Sell", "buy")
        self.assertEqual(state, "different")
        self.assertIn("differs", reason)

    def test_unknown_provider_category_is_not_forced_into_a_rating(self):
        state, _ = analyst_consensus.alignment("Hold", "")
        self.assertEqual(state, "not established")


if __name__ == "__main__":
    unittest.main()
