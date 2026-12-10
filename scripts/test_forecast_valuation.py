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

class OwnerEarningsTests(unittest.TestCase):
    def test_favorable_stress_is_not_reported_when_less_than_bull(self):
        from scripts.forecast_valuation import owner_earnings_forecast
        facts = {'fiscal_year_end':'2025-12-31','prior_fiscal_year_end':'2024-12-31','concepts':{}}
        for key,current,prior in [('total_revenue',170,100),('cash_from_operations',70,40),('capex',5,4),('stock_compensation',5,4),('net_income',40,20)]:
            facts['concepts'][key] = {'current':{'val':current,'start':'2025-01-01','end':'2025-12-31'},
                                      'prior':{'val':prior,'start':'2024-01-01','end':'2024-12-31'}}
        config = {'terminal_growth':.025,'discount_rate':.1,'discount_spread':.02,'forecast_years':10,'normalize_capex':True}
        result = owner_earnings_forecast(facts,10,config)
        self.assertEqual(result['status'], 'computed')
        self.assertNotIn('reinvestment_stress', result)

    def test_quarterly_guidance_is_converted_to_annual_dollar_run_rate(self):
        from scripts.forecast_valuation import owner_earnings_forecast
        facts={'fiscal_year_end':'2025-12-31','prior_fiscal_year_end':'2024-12-31','concepts':{}}
        for key,current,prior in [('total_revenue',100,70),('cash_from_operations',40,30),('capex',5,4),('stock_compensation',2,2),('net_income',25,20)]:
            facts['concepts'][key]={'current':{'val':current,'start':'2025-01-01','end':'2025-12-31'},'prior':{'val':prior,'start':'2024-01-01','end':'2024-12-31'}}
        interim={'total_revenue':[90,60],'cash_from_operations':[36,24],'capex':[4,3],'stock_compensation':[2,1]}
        config={'terminal_growth':.025,'discount_rate':.1,'discount_spread':.02,'forecast_years':10,'normalize_capex':True,'quarterly_run_rate':True}
        result=owner_earnings_forecast(facts,10,config,guidance_growth=.5,interim=interim,guidance_kind='quarterly_yoy')
        self.assertEqual(result['status'],'computed')
        self.assertAlmostEqual(result['guidance_annual_proxy'],4*40*.5/130)
        self.assertAlmostEqual(result['initial_growth'],(4*40*.5/130+.3)/2)
        self.assertNotAlmostEqual(result['initial_growth'],.5)

    def test_continuing_value_preserves_incremental_cash_conversion(self):
        from scripts.forecast_valuation import owner_earnings_forecast
        facts = {'fiscal_year_end':'2025-12-31','prior_fiscal_year_end':'2024-12-31','concepts':{}}
        for key,current,prior in [('total_revenue',120,100),('cash_from_operations',50,40),('capex',15,10),('stock_compensation',5,4),('net_income',25,20)]:
            facts['concepts'][key]={'current':{'val':current,'start':'2025-01-01','end':'2025-12-31'},'prior':{'val':prior,'start':'2024-01-01','end':'2024-12-31'}}
        config={'terminal_growth':.025,'discount_rate':.1,'discount_spread':.02,'forecast_years':10,'normalize_capex':True,'terminal_growth_consistency':True}
        result=owner_earnings_forecast(facts,10,config)
        self.assertEqual(result['status'],'computed')
        case=result['scenarios']['base']; revenue=120
        for row in case['rows']: revenue*=1+row['growth']
        margin=result['cash_conversion']['targets']['base']
        target=result['capex_normalization']['targets']['base']
        expected=((45-120*margin)/.1+revenue*1.025*(margin-target)/(.1-.025))/(1.1**10)
        self.assertAlmostEqual(case['terminal_present_value'],expected)

    def test_capex_normalization_uses_observed_rates_and_retains_first_year_spending(self):
        from scripts.forecast_valuation import owner_earnings_forecast
        facts = {'fiscal_year_end': '2025-12-31', 'prior_fiscal_year_end': '2024-12-31', 'concepts': {}}
        for key, current, prior in [('total_revenue', 120, 100), ('cash_from_operations', 50, 40), ('capex', 30, 10), ('stock_compensation', 5, 4), ('net_income', 25, 20)]:
            facts['concepts'][key] = {'current': {'val': current, 'start': '2025-01-01', 'end': '2025-12-31'}, 'prior': {'val': prior, 'start': '2024-01-01', 'end': '2024-12-31'}}
        config = {'terminal_growth': .025, 'discount_rate': .1, 'discount_spread': .02, 'forecast_years': 10, 'growth_cap': .4, 'normalize_capex': True}
        result = owner_earnings_forecast(facts, 10, config)
        self.assertEqual(result['status'], 'computed')
        self.assertAlmostEqual(result['capex_normalization']['targets']['base'], .175)
        # The latest spending rate applies to year-one revenue; only new
        # revenue earns the estimated incremental cash conversion.
        self.assertAlmostEqual(result['scenarios']['base']['rows'][0]['cash_flow'], 45 + 24 * .4125 - 144 * .25)
        self.assertLess(result['low'], result['mid'])
        self.assertLess(result['mid'], result['high'])
        reversed_case = owner_earnings_forecast(facts, 10, config, reference_price=result['mid'])
        self.assertAlmostEqual(reversed_case['implied_initial_cash_growth'], result['initial_growth'])

    def test_latest_cash_flow_anchor_does_not_average_away_growth(self):
        from scripts.forecast_valuation import owner_earnings_forecast
        facts = {'fiscal_year_end': '2025-12-31', 'prior_fiscal_year_end': '2024-12-31', 'concepts': {}}
        for key, current, prior in [('total_revenue', 120, 100), ('cash_from_operations', 50, 30), ('capex', 10, 10), ('stock_compensation', 5, 5), ('net_income', 25, 20)]:
            facts['concepts'][key] = {'current': {'val': current, 'start': '2025-01-01', 'end': '2025-12-31'},
                                      'prior': {'val': prior, 'start': '2024-01-01', 'end': '2024-12-31'}}
        result = owner_earnings_forecast(facts, 10, {'terminal_growth': .025, 'discount_rate': .1, 'discount_spread': .02, 'forecast_years': 5})
        self.assertEqual(result['status'], 'computed')
        self.assertEqual(result['anchor_method'], 'latest')
        self.assertEqual(result['base_cash'], 35)
        facts['concepts']['cash_from_operations']['prior']['val'] = 10
        recovered = owner_earnings_forecast(facts, 10, {'terminal_growth': .025, 'discount_rate': .1, 'discount_spread': .02, 'forecast_years': 5})
        self.assertEqual(recovered['status'], 'computed')
        self.assertEqual(recovered['base_cash'], 35)
        config = {'terminal_growth': .025, 'discount_rate': .1, 'discount_spread': .02, 'forecast_years': 5}
        reversed_case = owner_earnings_forecast(facts, 10, config, reference_price=result['mid'])
        self.assertAlmostEqual(reversed_case['implied_initial_cash_growth'], result['initial_growth'])
        self.assertNotIn('implied_initial_cash_growth', owner_earnings_forecast(facts, 10, config, reference_price=None))

    def test_reinvestment_stress_keeps_spending_and_stock_compensation(self):
        from scripts.forecast_valuation import owner_earnings_forecast
        facts = {'fiscal_year_end': '2025-12-31', 'prior_fiscal_year_end': '2024-12-31', 'concepts': {}}
        for key, current, prior in [('total_revenue', 120, 100), ('cash_from_operations', 50, 40), ('capex', 30, 10), ('stock_compensation', 5, 4), ('net_income', 25, 20)]:
            facts['concepts'][key] = {'current': {'val': current, 'start': '2025-01-01', 'end': '2025-12-31'}, 'prior': {'val': prior, 'start': '2024-01-01', 'end': '2024-12-31'}}
        config = {'terminal_growth': .025, 'discount_rate': .1, 'discount_spread': .02, 'forecast_years': 5}
        result = owner_earnings_forecast(facts, 10, config)
        self.assertEqual(result['base_cash'], 15)
        self.assertEqual(result['reinvestment_stress']['capex_anchor'], 12)
        self.assertEqual(result['reinvestment_stress']['cash_anchor'], 33)
        self.assertEqual(result['reinvestment_stress']['years'], 10)
        self.assertGreater(result['reinvestment_stress']['per_share'], result['high'])

    def test_missing_prior_or_current_fact_is_not_treated_as_zero_or_python_error(self):
        from scripts.forecast_valuation import owner_earnings_forecast
        for period in ('current', 'prior'):
            facts = {'fiscal_year_end': '2025-12-31', 'prior_fiscal_year_end': '2024-12-31', 'concepts': {
                'total_revenue': {'current': {'val': 100, 'start': '2025-01-01', 'end': '2025-12-31'}, 'prior': {'val': 90, 'start': '2024-01-01', 'end': '2024-12-31'}}}}
            facts['concepts']['total_revenue'][period] = None
            result = owner_earnings_forecast(facts, 10, {})
            self.assertEqual(result['status'], 'not computed')
            self.assertIn('missing total revenue ' + period, result['reason'])
            self.assertNotIn('NoneType', result['reason'])

    def test_sensitivity_requires_discount_rate_above_terminal_growth(self):
        from scripts.forecast_valuation import owner_earnings_forecast
        def item(value, start, end): return {'val': value, 'start': start, 'end': end}
        facts = {'fiscal_year_end': '2025-12-31', 'prior_fiscal_year_end': '2024-12-31', 'concepts': {}}
        for key, current, prior in [('total_revenue', 100, 90), ('cash_from_operations', 50, 40), ('capex', 5, 4), ('stock_compensation', 3, 2), ('net_income', 30, 25)]:
            facts['concepts'][key] = {'current': item(current, '2025-01-01', '2025-12-31'), 'prior': item(prior, '2024-01-01', '2024-12-31')}
        result = owner_earnings_forecast(facts, 10, {'terminal_growth': .025, 'discount_rate': .03, 'discount_spread': .001, 'forecast_years': 5})
        self.assertEqual(result['status'], 'not computed')
        self.assertIn('assumptions are invalid', result['reason'])
        result = owner_earnings_forecast(facts, 10, {'terminal_growth': 'bad', 'discount_rate': .1, 'discount_spread': .02, 'forecast_years': 5})
        self.assertEqual(result['reason'], 'forecast assumptions are missing or invalid')

    def test_invalid_date_produces_plain_language_limit(self):
        from scripts.forecast_valuation import owner_earnings_forecast
        facts = {'fiscal_year_end': '2025-12-31', 'concepts': {'total_revenue': {'current': {'val': 100, 'start': 'bad', 'end': '2025-12-31'}}}}
        result = owner_earnings_forecast(facts, 10, {})
        self.assertEqual(result['status'], 'not computed')
        self.assertEqual(result['reason'], 'annual filing dates are missing or invalid')

class FilingForecastTests(unittest.TestCase):
    def test_missing_separate_stock_compensation_does_not_block_gaap_operating_forecast(self):
        from scripts.forecast_valuation import filing_forecast
        values = {'total_revenue': (1000, 900), 'operating_income': (200, None),
                  'depreciation': (30, None), 'capex': (40, None),
                  'cash_and_equivalents': (100, None), 'marketable_securities': (50, None),
                  'long_term_debt': (30, None), 'current_debt': (10, None), 'short_term_debt': (0, None)}
        concepts = {k: {'current': {'val': v}, 'prior': {'val': p} if p is not None else None}
                    for k, (v, p) in values.items()}
        config = {'discount_rate': .1, 'terminal_growth': .02, 'tax_rate': .21,
                  'reinvestment_rate': .5, 'growth_cap': .4, 'forecast_years': 5}
        result = filing_forecast({'concepts': concepts}, 100, config)
        self.assertEqual(result['status'], 'computed')
        self.assertIsNone(result['inputs']['stock_compensation'])

    def test_equity_method_investments_are_not_silently_omitted(self):
        from scripts.forecast_valuation import filing_forecast
        vals = {'total_revenue': (1000, 800), 'operating_income': (200, None),
                'depreciation': (30, None), 'capex': (40, None), 'stock_compensation': (20, None),
                'cash_and_equivalents': (100, None), 'marketable_securities': (50, None),
                'long_term_debt': (30, None), 'current_debt': (10, None), 'short_term_debt': (0, None),
                'equity_method_investments': (500, None)}
        facts = {'concepts': {k: {'current': {'val': v[0]}, 'prior': {'val': v[1]} if v[1] is not None else None} for k, v in vals.items()}}
        cfg = {'discount_rate': .1, 'terminal_growth': .02, 'tax_rate': .21, 'reinvestment_rate': .5, 'growth_cap': .4, 'forecast_years': 5}
        result = filing_forecast(facts, 100, cfg)
        self.assertEqual(result['status'], 'not computed')
        self.assertIn('equity-method', result['reason'])

    def test_equity_method_limitation_survives_other_missing_inputs(self):
        from scripts.forecast_valuation import filing_forecast
        facts = {'concepts': {'equity_method_investments': {'current': {'val': 500}}}}
        result = filing_forecast(facts, 100, {'tax_rate': .21})
        self.assertIn('missing', result['reason'])
        self.assertIn('equity-method', result['reason'])

    def test_missing_balance_sheet_is_not_assumed_zero(self):
        from scripts.forecast_valuation import filing_forecast
        facts = {'concepts': {}}
        result = filing_forecast(facts, 100, {'discount_rate': .1, 'terminal_growth': .02, 'tax_rate': .21, 'dilution_rate': .02, 'reinvestment_rate': .5, 'growth_cap': .4, 'forecast_years': 5})
        self.assertEqual(result['status'], 'not computed')
        self.assertIn('cash', result['reason'])

    def test_loss_limitation_is_not_hidden_by_missing_debt(self):
        from scripts.forecast_valuation import filing_forecast
        facts = {'concepts': {k: {'current': {'val': v}} for k, v in
                             {'operating_income': -100, 'depreciation': 10, 'capex': 20}.items()}}
        result = filing_forecast(facts, 100, {'tax_rate': .21})
        self.assertIn('missing', result['reason'])
        self.assertIn('recovery model', result['reason'])

    def test_future_equity_compensation_is_expensed_not_diluted_again(self):
        from scripts.forecast_valuation import filing_forecast
        vals = {'total_revenue': (1000,800), 'operating_income': (200,None), 'depreciation': (30,None), 'capex': (40,None), 'stock_compensation': (20,None), 'cash_and_equivalents': (100,None), 'marketable_securities': (50,None), 'long_term_debt': (30,None), 'current_debt': (10,None), 'short_term_debt': (0,None), 'weighted_average_shares': (105,100)}
        facts = {'concepts': {k:{'current':{'val':v[0]},'prior':{'val':v[1]} if v[1] is not None else None} for k,v in vals.items()}}
        cfg = {'discount_rate': .1, 'terminal_growth': .02, 'tax_rate': .21, 'dilution_rate': .02, 'reinvestment_rate': .5, 'growth_cap': .4, 'forecast_years': 5}
        result = filing_forecast(facts,100,cfg)
        self.assertEqual(result['dilution_rate'], 0)
        self.assertEqual(result['cash_margin_basis'], 'net_capex_allocation_v1')
        self.assertAlmostEqual(result['cash_margin'], 200 * .79 / 1000)

    def test_growth_reinvestment_is_not_added_again_to_all_historical_net_capex(self):
        from scripts.forecast_valuation import filing_forecast
        vals = {'total_revenue': (1100, 1000), 'operating_income': (200, None), 'depreciation': (20, None), 'capex': (100, None), 'cash_and_equivalents': (100, None), 'marketable_securities': (50, None), 'long_term_debt': (30, None), 'current_debt': (10, None), 'short_term_debt': (0, None)}
        facts = {'concepts': {k: {'current': {'val': v}, 'prior': {'val': p} if p is not None else None} for k, (v, p) in vals.items()}}
        cfg = {'discount_rate': .1, 'terminal_growth': .02, 'tax_rate': .21, 'reinvestment_rate': .5, 'growth_cap': .4, 'forecast_years': 5}
        result = filing_forecast(facts, 100, cfg)
        self.assertEqual(result['status'], 'computed')
        self.assertEqual(result['residual_net_capex'], 30)
        self.assertAlmostEqual(result['cash_margin'], (200 * .79 - 30) / 1100)

    def test_positive_profit_with_high_growth_spending_can_use_explicit_reinvestment_scenario(self):
        from scripts.forecast_valuation import filing_forecast
        vals = {'total_revenue': (1000, 500), 'operating_income': (100, None), 'depreciation': (10, None), 'capex': (150, None), 'cash_and_equivalents': (100, None), 'marketable_securities': (50, None), 'long_term_debt': (30, None), 'current_debt': (10, None), 'short_term_debt': (0, None)}
        facts = {'concepts': {k: {'current': {'val': v}, 'prior': {'val': p} if p is not None else None} for k, (v, p) in vals.items()}}
        cfg = {'discount_rate': .1, 'terminal_growth': .02, 'tax_rate': .21, 'reinvestment_rate': .5, 'growth_cap': .4, 'forecast_years': 5}
        result = filing_forecast(facts, 100, cfg)
        self.assertEqual(result['status'], 'computed')
        self.assertEqual(result['residual_net_capex'], 0)
        self.assertGreater(result['scenarios']['base']['rows'][0]['reinvestment'], 0)

    def test_misaligned_balance_sheet_dates_are_not_combined(self):
        from scripts.forecast_valuation import filing_forecast
        vals = {'total_revenue': (1000,800), 'operating_income': (200,None), 'depreciation': (30,None), 'capex': (40,None), 'stock_compensation': (20,None), 'cash_and_equivalents': (100,None), 'marketable_securities': (50,None), 'long_term_debt': (30,None), 'current_debt': (10,None), 'short_term_debt': (0,None)}
        facts = {'fiscal_year_end':'2025-12-31','concepts': {k:{'current':{'val':v[0], 'end':'2025-12-31'},'prior':{'val':v[1]} if v[1] is not None else None} for k,v in vals.items()}}
        facts['concepts']['current_debt']['current']['end'] = '2026-09-30'
        cfg = {'discount_rate': .1, 'terminal_growth': .02, 'tax_rate': .21, 'reinvestment_rate': .5, 'growth_cap': .4, 'forecast_years': 5}
        result = filing_forecast(facts,100,cfg)
        self.assertEqual(result['status'],'not computed')
        self.assertIn('period',result['reason'])

    def test_misaligned_operating_periods_are_not_combined(self):
        from scripts.forecast_valuation import filing_forecast
        vals = {'total_revenue': (1000,800), 'operating_income': (200,None), 'depreciation': (30,None), 'capex': (40,None), 'stock_compensation': (20,None), 'cash_and_equivalents': (100,None), 'marketable_securities': (50,None), 'long_term_debt': (30,None), 'current_debt': (10,None), 'short_term_debt': (0,None)}
        facts = {'fiscal_year_end': '2025-12-31', 'concepts': {k: {'current': {'val': v[0], 'start': '2025-01-01', 'end': '2025-12-31'}, 'prior': {'val': v[1], 'start': '2024-01-01', 'end': '2024-12-31'} if v[1] is not None else None} for k, v in vals.items()}}
        facts['concepts']['capex']['current']['start'] = '2025-10-01'
        cfg = {'discount_rate': .1, 'terminal_growth': .02, 'tax_rate': .21, 'reinvestment_rate': .5, 'growth_cap': .4, 'forecast_years': 5}
        result = filing_forecast(facts, 100, cfg)
        self.assertEqual(result['status'], 'not computed')
        self.assertIn('annual fiscal period', result['reason'])

    def test_aggregate_investment_tag_is_not_assumed_separate_from_cash(self):
        from scripts.forecast_valuation import filing_forecast
        vals = {'total_revenue': (1000,800), 'operating_income': (200,None), 'depreciation': (30,None), 'capex': (40,None), 'stock_compensation': (20,None), 'cash_and_equivalents': (100,None), 'marketable_securities': (50,None), 'long_term_debt': (30,None), 'current_debt': (10,None), 'short_term_debt': (0,None)}
        facts = {'concepts': {k:{'current':{'val':v[0]},'prior':{'val':v[1]} if v[1] is not None else None} for k,v in vals.items()}}
        facts['concepts']['marketable_securities']['tag'] = 'us-gaap:AvailableForSaleSecuritiesDebtSecurities'
        cfg = {'discount_rate': .1, 'terminal_growth': .02, 'tax_rate': .21, 'reinvestment_rate': .5, 'growth_cap': .4, 'forecast_years': 5}
        result = filing_forecast(facts,100,cfg)
        self.assertEqual(result['status'],'not computed')
        self.assertIn('overlap',result['reason'])

    def test_reverse_margin_reproduces_reference_price_without_changing_value(self):
        from scripts.forecast_valuation import filing_forecast, forecast_value
        vals = {'total_revenue': (1000,800), 'operating_income': (200,None), 'depreciation': (30,None), 'capex': (40,None), 'stock_compensation': (20,None), 'cash_and_equivalents': (100,None), 'marketable_securities': (50,None), 'long_term_debt': (30,None), 'current_debt': (10,None), 'short_term_debt': (0,None)}
        facts = {'concepts': {k:{'current':{'val':v[0]},'prior':{'val':v[1]} if v[1] is not None else None} for k,v in vals.items()}}
        cfg = {'discount_rate': .1, 'terminal_growth': .02, 'tax_rate': .21, 'reinvestment_rate': .5, 'growth_cap': .4, 'forecast_years': 5}
        base = filing_forecast(facts,100,cfg)
        reverse = filing_forecast(facts,100,cfg,reference_price=40)
        self.assertEqual(base['mid'], reverse['mid'])
        rates = [row['growth'] for row in reverse['scenarios']['base']['rows']]
        reproduced = forecast_value(revenue=1000,cash_margin=reverse['implied_cash_margin'],growth_rates=rates,reinvestment_rate=.5,discount_rate=.1,terminal_growth=.02,net_cash=110,shares=100,annual_dilution=0)
        self.assertAlmostEqual(reproduced['equity_per_share'],40)

    def test_permanent_negative_operating_proxy_requires_recovery_assumptions(self):
        from scripts.forecast_valuation import filing_forecast
        vals = {'total_revenue': (1000,800), 'operating_income': (-500,None), 'depreciation': (30,None), 'capex': (40,None), 'stock_compensation': (20,None), 'cash_and_equivalents': (100,None), 'marketable_securities': (50,None), 'long_term_debt': (30,None), 'current_debt': (10,None), 'short_term_debt': (0,None)}
        facts = {'concepts': {k:{'current':{'val':v[0]},'prior':{'val':v[1]} if v[1] is not None else None} for k,v in vals.items()}}
        cfg = {'discount_rate': .1, 'terminal_growth': .02, 'tax_rate': .21, 'dilution_rate': .02, 'reinvestment_rate': .5, 'growth_cap': .4, 'forecast_years': 5}
        self.assertEqual(filing_forecast(facts,100,cfg)['status'], 'not computed')

    def test_declining_revenue_scenarios_keep_growth_labels_ordered(self):
        from scripts.forecast_valuation import filing_forecast
        vals = {'total_revenue': (900,1000), 'operating_income': (200,None), 'depreciation': (30,None), 'capex': (40,None), 'stock_compensation': (20,None), 'cash_and_equivalents': (100,None), 'marketable_securities': (50,None), 'long_term_debt': (30,None), 'current_debt': (10,None), 'short_term_debt': (0,None)}
        facts = {'concepts': {k: {'current': {'val': v[0]}, 'prior': {'val': v[1]} if v[1] is not None else None} for k, v in vals.items()}}
        cfg = {'discount_rate': .1, 'terminal_growth': .02, 'tax_rate': .21, 'reinvestment_rate': .5, 'growth_cap': .4, 'forecast_years': 5}
        scenarios = filing_forecast(facts, 100, cfg)['scenarios']
        self.assertLess(scenarios['growth_downside']['rows'][0]['growth'], scenarios['base']['rows'][0]['growth'])
        self.assertGreater(scenarios['growth_upside']['rows'][0]['growth'], scenarios['base']['rows'][0]['growth'])

    def test_forward_scenarios_use_filing_inputs_and_increase_with_growth(self):
        from scripts.forecast_valuation import filing_forecast
        vals = {'total_revenue': (1000,800), 'operating_income': (200,None), 'depreciation': (30,None), 'capex': (40,None), 'stock_compensation': (20,None), 'cash_and_equivalents': (100,None), 'marketable_securities': (50,None), 'long_term_debt': (30,None), 'current_debt': (10,None), 'short_term_debt': (0,None)}
        facts = {'concepts': {k:{'current':{'val':v[0]},'prior':{'val':v[1]} if v[1] is not None else None} for k,v in vals.items()}}
        cfg = {'discount_rate': .1, 'terminal_growth': .02, 'tax_rate': .21, 'dilution_rate': .02, 'reinvestment_rate': .5, 'growth_cap': .4, 'forecast_years': 5}
        r = filing_forecast(facts,100,cfg)
        self.assertEqual(r['status'],'computed')
        self.assertLess(r['low'],r['mid'])
        self.assertLess(r['mid'],r['high'])
        self.assertEqual(r['net_cash'],110)
        widened = filing_forecast(facts,100,{**cfg, 'discount_spread': .02})
        self.assertLess(widened['low'], r['low'])
        self.assertGreater(widened['high'], r['high'])

class ConvertibleBridgeTests(unittest.TestCase):
    def test_cash_and_share_settlement_are_distinct_without_double_count(self):
        from scripts.forecast_valuation import convertible_settlement_scenarios
        result = convertible_settlement_scenarios(equity_before_convertible=1200, shares=100,
                                                 principal=200, conversion_shares=25,
                                                 capped_call_shares=5)
        self.assertAlmostEqual(result['cash_settled'], 10)
        self.assertAlmostEqual(result['share_settled'], 10)

    def test_missing_or_invalid_convertible_inputs_refuse(self):
        from scripts.forecast_valuation import convertible_settlement_scenarios
        with self.assertRaises(ValueError):
            convertible_settlement_scenarios(equity_before_convertible=1200, shares=100,
                                             principal=None, conversion_shares=25,
                                             capped_call_shares=5)
        with self.assertRaises(ValueError):
            convertible_settlement_scenarios(equity_before_convertible=1200, shares=100,
                                             principal=200, conversion_shares=25,
                                             capped_call_shares=26)
