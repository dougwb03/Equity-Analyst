import unittest
from scripts.forecast_valuation import forecast_value


class ForecastValuationTests(unittest.TestCase):
    def test_zero_growth_and_no_dilution_reconciles_to_perpetuity(self):
        result = forecast_value(revenue=100, cash_margin=0.2, growth_rates=[0, 0],
                                reinvestment_rate=0, discount_rate=0.1, terminal_growth=0,
                                net_cash=50, shares=10, annual_dilution=0)
        self.assertAlmostEqual(result['equity_per_share'], 25.0)

    def test_reinvestment_and_dilution_reduce_value(self):
        args = dict(revenue=100, cash_margin=0.2, growth_rates=[0.1, 0.05],
                    discount_rate=0.1, terminal_growth=0.02, net_cash=0, shares=10)
        base = forecast_value(**args, reinvestment_rate=0, annual_dilution=0)
        conservative = forecast_value(**args, reinvestment_rate=0.5, annual_dilution=0.03)
        self.assertLess(conservative['equity_per_share'], base['equity_per_share'])

    def test_net_debt_and_terminal_dilution_reduce_value(self):
        args = dict(revenue=100, cash_margin=0.2, growth_rates=[0, 0],
                    reinvestment_rate=0, discount_rate=0.1, terminal_growth=0, shares=10)
        base = forecast_value(**args, net_cash=0, annual_dilution=0)
        debt = forecast_value(**args, net_cash=-50, annual_dilution=0)
        diluted = forecast_value(**args, net_cash=0, annual_dilution=0.02)
        self.assertAlmostEqual(base['equity_per_share'] - debt['equity_per_share'], 5.0)
        self.assertLess(diluted['equity_per_share'], base['equity_per_share'])

    def test_refuses_invalid_terminal_spread_and_missing_balance_sheet(self):
        args = dict(revenue=100, cash_margin=0.2, growth_rates=[0.1], reinvestment_rate=0.5,
                    discount_rate=0.1, terminal_growth=0.1, net_cash=0, shares=10, annual_dilution=0)
        with self.assertRaises(ValueError):
            forecast_value(**args)
        args.update(terminal_growth=0.02, net_cash=None)
        with self.assertRaises(ValueError):
            forecast_value(**args)
