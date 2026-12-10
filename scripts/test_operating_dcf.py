import unittest
import importlib.util
from pathlib import Path

from scripts.operating_dcf import forecast_operating_dcf, weighted_average_cost_of_capital


class OperatingDCFTests(unittest.TestCase):
    def test_wacc_weights_equity_and_after_tax_debt(self):
        result = weighted_average_cost_of_capital(equity_market_value=800, debt_market_value=200,
            cost_of_equity=.1, pretax_cost_of_debt=.05, marginal_tax_rate=.2)
        self.assertAlmostEqual(result['wacc'], .088)
        self.assertAlmostEqual(result['equity_weight'], .8)

    def test_missing_debt_is_not_zero(self):
        with self.assertRaises(ValueError):
            weighted_average_cost_of_capital(equity_market_value=800, debt_market_value=None,
                cost_of_equity=.1, pretax_cost_of_debt=.05, marginal_tax_rate=.2)

    def test_operating_components_and_enterprise_bridge(self):
        year = {'growth': .1, 'operating_margin': .2, 'tax_rate': .25,
                'depreciation_margin': .05, 'capex_margin': .08,
                'working_capital_per_incremental_revenue': .1}
        result = forecast_operating_dcf(starting_revenue=100, annual_assumptions=[year] * 5,
            discount_rate=.1, terminal_growth=.02, terminal_return_on_capital=.1,
            nonoperating_assets=20, debt_and_other_claims=12,
            outstanding_awards_value=3, shares=10)
        row = result['rows'][0]
        self.assertAlmostEqual(row['revenue'], 110)
        self.assertAlmostEqual(row['fcff'], 110*.2*.75+110*.05-110*.08-1)
        self.assertAlmostEqual(result['terminal_reinvestment'], result['terminal_nopat']*.2)
        self.assertAlmostEqual(result['equity_value'], result['enterprise_value']+20-12-3)
        path = Path(__file__).resolve().parents[1] / '.codex/hooks/verify_component_dcf.py'
        spec = importlib.util.spec_from_file_location('independent_component_checker', path)
        checker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checker)
        self.assertEqual(checker.verify_component_dcf(result), [])
        result['rows'][0]['fcff'] += 1
        self.assertTrue(checker.verify_component_dcf(result))

    def test_missing_annual_input_is_rejected(self):
        with self.assertRaises(ValueError):
            forecast_operating_dcf(starting_revenue=100, annual_assumptions=[{}]*5,
                discount_rate=.1, terminal_growth=.02, terminal_return_on_capital=.1,
                nonoperating_assets=20, debt_and_other_claims=12,
                outstanding_awards_value=3, shares=10)
