import unittest
from unittest.mock import patch
from scripts.scenario_dcf import equity_method_sum_of_parts, scenario_dcf


class ScenarioDcfTests(unittest.TestCase):
    def test_public_holdings_and_residual_do_not_overlap(self):
        result = equity_method_sum_of_parts(total_carrying_value=20235,
            public_carrying_value=13999, public_fair_value=34286,
            residual_book_multiple=1, public_gain_tax_rate=.2)
        self.assertEqual(result['residual_carrying_value'], 6236)
        self.assertAlmostEqual(result['value'], 34286 - (34286 - 13999) * .2 + 6236)
        with self.assertRaises(ValueError):
            equity_method_sum_of_parts(total_carrying_value=10, public_carrying_value=11,
                public_fair_value=20, residual_book_multiple=1, public_gain_tax_rate=.2)

    def args(self):
        return dict(revenue=100, operating_margin=.2, depreciation_margin=.05,
                    capex_margin=.05, growth_rates=[0, 0],
                    working_capital_per_incremental_revenue=.1, tax_rate=0,
                    discount_rate=.1, terminal_growth=0, terminal_return_on_capital=.2,
                    cash_and_investments=50, required_operating_cash=10, ordinary_claims=20,
                    equity_method_earnings=5, equity_method_multiple=10,
                    equity_method_other_value=0, outstanding_awards_value=0, shares=10)

    def test_separately_valued_investee_and_operating_cash(self):
        r = scenario_dcf(**self.args())
        self.assertAlmostEqual(r['enterprise_value'], 200)
        self.assertAlmostEqual(r['per_share'], 27)
        self.assertEqual(r['bridge_detail']['equity_method_value'], 50)

    def test_five_year_scenario_uses_operating_fcff_calculator(self):
        from scripts.operating_dcf import forecast_operating_dcf
        with patch('scripts.operating_dcf.forecast_operating_dcf', wraps=forecast_operating_dcf) as calculator:
            result = scenario_dcf(**{**self.args(), 'growth_rates': [.1, .08, .06, .04, .02]})
        calculator.assert_called_once()
        self.assertEqual(len(result['rows']), 5)
        self.assertAlmostEqual(result['rows'][0]['fcff'], 21)

    def test_working_capital_release_and_asset_sensitivity(self):
        args = self.args()
        declining = scenario_dcf(**{**args, 'growth_rates': [-.1, 0]})
        self.assertAlmostEqual(declining['rows'][0]['working_capital_investment'], -1)
        reduced = scenario_dcf(**{**args, 'equity_method_multiple': 8})
        self.assertAlmostEqual(scenario_dcf(**args)['per_share'] - reduced['per_share'], 1)

    def test_rejects_incomplete_or_invalid_bridge(self):
        args = self.args()
        with self.assertRaises(ValueError):
            scenario_dcf(**{**args, 'ordinary_claims': None})
        with self.assertRaises(ValueError):
            scenario_dcf(**{**args, 'required_operating_cash': 51})

if __name__ == '__main__':
    unittest.main()
