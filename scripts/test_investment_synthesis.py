import importlib.util
import unittest
from pathlib import Path


MODULE = Path(__file__).parents[1] / "scripts" / "investment_synthesis.py"
SPEC = importlib.util.spec_from_file_location("investment_synthesis", MODULE)
synthesis = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(synthesis)


class InvestmentSynthesisTests(unittest.TestCase):
    def test_hold_is_explicit_when_the_core_valuation_input_is_missing(self):
        result = synthesis.conviction_context(
            "Recommendation: Hold. Missing valuation input.",
            {}, {}, {"guidance_action": "raised or increased"},
        )
        self.assertIn("deliberate Hold", result)
        self.assertIn("limited supportive context", result)
        self.assertIn("do not fill a missing", result)

    def test_two_independent_signals_are_corroborated_but_do_not_replace_buy_sell(self):
        result = synthesis.conviction_context(
            "Recommendation: Buy. Supported value.",
            {"classification": "potentially undervalued versus the selected peer set"},
            {}, {"guidance_action": "raised or increased"},
        )
        self.assertIn("valuation action with add-on cross-check", result)
        self.assertIn("corroborated supportive context", result)


if __name__ == "__main__":
    unittest.main()
