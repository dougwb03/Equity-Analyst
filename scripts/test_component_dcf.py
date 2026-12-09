import unittest
import importlib.util
from pathlib import Path
from scripts.component_dcf import component_dcf


class ComponentDcfTests(unittest.TestCase):
    def test_perpetuity_bridge_and_award_claim(self):
        row = {'revenue': 100, 'ebit': 20, 'tax_rate': 0, 'depreciation': 5,
               'capex': 5, 'working_capital_investment': 0}
        result = component_dcf(annual_forecasts=[row, row], discount_rate=.1,
                               terminal_growth=0, terminal_return_on_capital=.2,
                               nonoperating_assets=50, debt_and_other_claims=20,
                               outstanding_awards_value=10, shares=10)
        self.assertAlmostEqual(result['enterprise_value'], 200)
        self.assertAlmostEqual(result['per_share'], 22)

    def test_loss_recovery_and_working_capital_release(self):
        rows = [{'revenue': 100, 'ebit': -10, 'tax_rate': .2, 'depreciation': 2,
                 'capex': 3, 'working_capital_investment': -4},
                {'revenue': 120, 'ebit': 20, 'tax_rate': .2, 'depreciation': 2,
                 'capex': 3, 'working_capital_investment': 1}]
        result = component_dcf(annual_forecasts=rows, discount_rate=.1,
                               terminal_growth=.02, terminal_return_on_capital=.2,
                               nonoperating_assets=0, debt_and_other_claims=0,
                               outstanding_awards_value=0, shares=10)
        self.assertEqual(result['rows'][0]['cash_tax'], 0)
        self.assertEqual(result['rows'][0]['fcff'], -7)
        self.assertAlmostEqual(result['terminal_reinvestment'], 1.632)

    def test_invalid_terminal_or_missing_component_is_rejected(self):
        row = {'revenue': 100, 'ebit': 20, 'tax_rate': .2, 'depreciation': 2,
               'capex': 3, 'working_capital_investment': 1}
        args = dict(annual_forecasts=[row], discount_rate=.1, terminal_growth=.02,
                    terminal_return_on_capital=.2, nonoperating_assets=0,
                    debt_and_other_claims=0, outstanding_awards_value=0, shares=10)
        with self.assertRaises(ValueError):
            component_dcf(**{**args, 'terminal_growth': .1})
        with self.assertRaises(ValueError):
            component_dcf(**{**args, 'annual_forecasts': [{k: v for k, v in row.items() if k != 'capex'}]})
        with self.assertRaises(ValueError):
            component_dcf(**{**args, 'annual_forecasts': [{**row, 'ebit': -1}]})
        with self.assertRaises(ValueError):
            component_dcf(**{**args, 'shares': float('nan')})

    def test_independent_checker_detects_changed_cash_flow_and_claim(self):
        path = Path(__file__).resolve().parents[1] / '.codex/hooks/verify_component_dcf.py'
        spec = importlib.util.spec_from_file_location('component_check', path)
        checker = importlib.util.module_from_spec(spec); spec.loader.exec_module(checker)
        row = {'revenue': 100, 'ebit': 20, 'tax_rate': .2, 'depreciation': 2,
               'capex': 3, 'working_capital_investment': 1}
        packet = component_dcf(annual_forecasts=[row], discount_rate=.1, terminal_growth=.02,
                               terminal_return_on_capital=.2, nonoperating_assets=10,
                               debt_and_other_claims=5, outstanding_awards_value=2, shares=10)
        self.assertEqual(checker.verify_component_dcf(packet), [])
        packet['rows'][0]['fcff'] += 1
        self.assertTrue(checker.verify_component_dcf(packet))
        packet['rows'][0]['fcff'] -= 1
        packet['inputs']['debt_and_other_claims'] += 1
        self.assertTrue(checker.verify_component_dcf(packet))

    def test_forecast_and_maturity_claim_are_bridged_once(self):
        from scripts.conditional_valuation import conditional_valuation
        row = {'revenue': 100, 'ebit': 20, 'tax_rate': 0, 'depreciation': 5,
               'capex': 5, 'working_capital_investment': 0}
        result = conditional_valuation(annual_forecasts=[row, row], discount_rate=.1,
                    terminal_growth=0, terminal_return_on_capital=.2, nonoperating_assets=10,
                    ordinary_claims=5, outstanding_awards_value=2, basic_shares=10,
                    notes=[{'mode': 'principal_maturity', 'principal': 30}])
        self.assertEqual(result['status'], 'conditional')
        self.assertAlmostEqual(result['settlement_bridge']['per_share'], 17.3)
        path = Path(__file__).resolve().parents[1] / '.codex/hooks/verify_conditional_valuation.py'
        spec = importlib.util.spec_from_file_location('bridge_check', path)
        checker = importlib.util.module_from_spec(spec); spec.loader.exec_module(checker)
        self.assertEqual(checker.verify_conditional_bridge(result), [])
        result['settlement_bridge']['notes'][0]['terms']['principal'] = 40
        self.assertTrue(checker.verify_conditional_bridge(result))

    def test_independent_bridge_check_detects_altered_capped_call(self):
        from scripts.conditional_valuation import conditional_valuation
        row = {'revenue': 100, 'ebit': 20, 'tax_rate': 0, 'depreciation': 5,
               'capex': 5, 'working_capital_investment': 0}
        note = {'mode': 'share_conversion', 'principal': 1000, 'shares_per_thousand': 10,
                'reference_price': 120, 'capped_call_shares': 10, 'capped_call_strike': 100, 'capped_call_cap': 150}
        result = conditional_valuation(annual_forecasts=[row], discount_rate=.1, terminal_growth=0,
                 terminal_return_on_capital=.2, nonoperating_assets=0, ordinary_claims=0,
                 outstanding_awards_value=0, basic_shares=10, notes=[note])
        path = Path(__file__).resolve().parents[1] / '.codex/hooks/verify_conditional_valuation.py'
        spec = importlib.util.spec_from_file_location('bridge_check_caps', path)
        checker = importlib.util.module_from_spec(spec); spec.loader.exec_module(checker)
        self.assertEqual(checker.verify_conditional_bridge(result), [])
        result['settlement_bridge']['notes'][0]['capped_call_payoff'] += 1
        self.assertTrue(checker.verify_conditional_bridge(result))


if __name__ == '__main__':
    unittest.main()
