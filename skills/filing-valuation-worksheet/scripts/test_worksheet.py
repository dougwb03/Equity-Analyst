import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


MODULE = Path(__file__).with_name("worksheet.py")
SPEC = importlib.util.spec_from_file_location("worksheet", MODULE)
worksheet = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(worksheet)


SETTINGS = {
    "client_purchase_size": 1000,
    "valuation": {"method": "owner_cash_flow_multiple", "low_rate": 4, "mid_rate": 6},
    "decision_policy": {
        "buy_min_margin_of_safety": 0.15,
        "sell_min_overvaluation": 0.20,
        "buy_min_financial_strength_signals": 3,
        "sell_requires_financial_weakness": True,
        "cash_conversion_floor": 0.90,
        "debt_to_free_cash_flow_warning": 4.00,
    },
    "conviction": {"high_if_all_of": ["owner_cash_flow", "low_value_per_share", "price", "liquidity"]},
}


class WorksheetTests(unittest.TestCase):
    def test_depreciation_recovery_uses_dated_annual_cash_flow_columns(self):
        root = Path(__file__).resolve().parents[3]
        for name, expected in [('WMT_2026-12-10_18-28-20_EST', 14_203_000_000), ('V_2026-12-10_18-34-31_EST', 1_220_000_000)]:
            run = root / 'runs' / name
            if not run.exists(): self.skipTest('Saved filing evidence unavailable')
            facts = json.loads((run/'facts.json').read_text())
            accession = facts['concepts']['total_revenue']['current']['accn']
            recovered = worksheet.recover_annual_depreciation(facts, (run/'10-K.txt').read_text(), accession)
            self.assertEqual(recovered['concepts']['depreciation']['current']['val'], expected)
            self.assertIsNone(worksheet.recover_annual_depreciation(facts, (run/'10-K.txt').read_text(), 'wrong')['concepts']['depreciation']['current'])

    def test_as_converted_shares_and_twelve_month_release_reconcile(self):
        root = Path(__file__).resolve().parents[3]
        run = root / 'runs/V_2026-12-10_18-34-31_EST'
        if not run.exists(): self.skipTest('Saved filing evidence unavailable')
        facts = json.loads((run/'facts.json').read_text())
        selection = json.loads((run/'02_step_2_output.json').read_text())
        texts = {name:(run/name).read_text() for name in ('10-Q.txt', '10-K.txt')}
        shares, source = worksheet.extract_shares(texts, selection)
        self.assertEqual(shares, 1_880_000_000)
        self.assertIn('rounded', source['section'])
        changed = dict(selection); changed['10-Q'] = dict(selection['10-Q'], report_period='2026-03-31')
        self.assertNotEqual(worksheet.extract_shares(texts, changed)[0], shares)
        release = (run/'8-K_exhibit_99_1.txt').read_text()
        parsed = worksheet.release_twelve_month_cashflows(release, facts, selection['8-K']['accepted'])
        self.assertEqual(parsed['period_end'], '2026-09-30')
        self.assertEqual(parsed['total_revenue'], [45_903_000_000, 40_000_000_000])
        self.assertIsNone(worksheet.release_twelve_month_cashflows(release.replace('40,000', '39,999'), facts, selection['8-K']['accepted']))

    def test_share_compensation_note_requires_matching_years(self):
        root = Path(__file__).resolve().parents[3]
        run = root / 'runs/WMT_2026-12-10_18-28-20_EST'
        if not run.exists(): self.skipTest('Saved filing evidence unavailable')
        facts = json.loads((run/'facts.json').read_text())
        text = (run/'10-K.txt').read_text()
        accession = facts['concepts']['total_revenue']['current']['accn']
        recovered = worksheet.recover_cashflow_compensation(facts, text, accession)
        self.assertEqual(recovered['concepts']['stock_compensation']['current']['val'], 3_603_000_000)
        self.assertIsNone(worksheet.recover_cashflow_compensation(facts, text, 'wrong')['concepts']['stock_compensation']['current'])

    def test_five_column_annual_release_reconciles_and_rejects_changes(self):
        root = Path(__file__).resolve().parents[3]
        run = root / 'runs/AVGO_2026-12-10_14-43-19_EST'
        if not run.exists():
            self.skipTest('Saved release evidence unavailable')
        facts = json.loads((run / 'facts.json').read_text())
        selected = json.loads((run / '02_step_2_output.json').read_text())
        text = (run / '8-K_exhibit_99_1.txt').read_text()
        parse = worksheet.release_five_column_annual_cashflows
        result = parse(text, facts, selected['8-K']['accepted'])
        self.assertEqual(result['total_revenue'], [106531000000, 63887000000])
        self.assertEqual(result['cash_from_operations'], [47239000000, 27537000000])
        self.assertIsNone(parse(text.replace('63,887', '63,886'), facts, selected['8-K']['accepted']))
        self.assertIsNone(parse(text, facts, '2026-09-01T00:00:00'))

    def test_quarter_guidance_requires_matching_fiscal_year_and_saved_release(self):
        import shutil
        root = Path(__file__).resolve().parents[3]
        source = root/'runs/NVDA_2026-12-10_13-47-51_EST'
        if not source.exists(): self.skipTest('Saved release evidence unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            run=Path(tmp)
            for name in ('facts.json','02_step_2_output.json','guidance_monitor.json','8-K_exhibit_99_1.txt'):
                shutil.copy2(source/name,run/name)
            facts=json.loads((run/'facts.json').read_text()); selected=json.loads((run/'02_step_2_output.json').read_text())
            text=(run/'8-K_exhibit_99_1.txt').read_text()
            interim=worksheet.release_trailing_cashflows(text,facts['fiscal_year_end'],selected['8-K']['accepted'])
            self.assertGreater(worksheet.fourth_quarter_revenue_guidance(run,selected,facts,interim),0)
            guidance=json.loads((run/'guidance_monitor.json').read_text())
            for row in guidance['guidance_rows']: row['period']='fourth quarter of fiscal 2030'
            (run/'guidance_monitor.json').write_text(json.dumps(guidance))
            self.assertIsNone(worksheet.fourth_quarter_revenue_guidance(run,selected,facts,interim))

    def test_standard_first_quarter_release_uses_comparable_dated_columns(self):
        text = ('INCOME STATEMENTS\n(In millions) (Unaudited)\nThree Months Ended\nSeptember 30,\n2026\n2025\n'
                'Total revenue\n120\n100\nCOMPREHENSIVE INCOME STATEMENTS\n'
                'CASH FLOWS STATEMENTS\n(In millions) (Unaudited)\nThree Months Ended\nSeptember 30,\n2026\n2025\n'
                'Net income\n30\n25\nStock-based compensation expense\n4\n3\nNet cash from operations\n50\n40\n'
                'Additions to property and equipment\n(20)\n(10)\n')
        facts = {'fiscal_year_end':'2026-06-30'}
        result = worksheet.release_standard_cashflows(text, facts, '2026-10-30 16:00:00')
        self.assertEqual(result['period_kind'], 'three_month')
        self.assertEqual(result['capex'], [20_000_000,10_000_000])
        self.assertIsNone(worksheet.release_standard_cashflows(text, facts, '2026-09-01 16:00:00'))
        self.assertIsNone(worksheet.release_standard_cashflows(text.replace('2025\nNet income','2024\nNet income'), facts, '2026-10-30 16:00:00'))

    def test_ascending_release_cash_flows_reconcile_to_annual_filing(self):
        root = Path(__file__).resolve().parents[3]
        run = root / 'runs/AMZN_2026-12-09_21-17-27_EST'
        if not run.exists():
            self.skipTest('Saved release evidence unavailable')
        facts = json.loads((run / 'facts.json').read_text())
        selected = json.loads((run / '02_step_2_output.json').read_text())
        text = (run / '8-K_exhibit_99_1.txt').read_text()
        evidence = worksheet.release_ascending_trailing_cashflows(text, facts, selected['8-K']['accepted'])
        self.assertEqual(evidence['period_end'], '2026-09-30')
        self.assertEqual(evidence['capex'], [175670000000, 92297000000])
        self.assertIsNone(worksheet.release_ascending_trailing_cashflows(text.replace('215,192', '215,191'), facts, selected['8-K']['accepted']))
        self.assertIsNone(worksheet.release_ascending_trailing_cashflows(text, facts, '2026-09-01T00:00:00'))

    def test_annual_release_requires_full_statement_and_reconciled_prior_year(self):
        root = Path(__file__).resolve().parents[3]
        run = root / 'runs/AAPL_2026-12-09_20-57-38_EST'
        if not run.exists():
            self.skipTest('Saved release evidence unavailable')
        facts = json.loads((run / 'facts.json').read_text())
        selection = json.loads((run / '02_step_2_output.json').read_text())
        text = (run / '8-K_exhibit_99_1.txt').read_text()
        result = worksheet.release_annual_cashflows(text, facts, selection['8-K']['accepted'])
        self.assertEqual(result['period_end'], '2026-09-26')
        self.assertEqual(result['cash_from_operations'], [145097000000, 111482000000])
        self.assertIsNone(worksheet.release_annual_cashflows(text.replace('111,482', '111,481'), facts, selection['8-K']['accepted']))
        self.assertIsNone(worksheet.release_annual_cashflows(text, facts, '2026-09-01T00:00:00'))
        loss = worksheet.release_annual_cashflows(text.replace('132,175', '(132,175)'), facts, selection['8-K']['accepted'])
        self.assertLess(loss['net_income'][0], 0)
        from scripts.forecast_valuation import owner_earnings_forecast
        result = owner_earnings_forecast(facts, 100, {'terminal_growth': .025, 'discount_rate': .1, 'discount_spread': .02, 'forecast_years': 5}, interim=loss)
        self.assertEqual(result['status'], 'not computed')
        self.assertIn('latest annual losses', result['reason'])

    def test_count_first_dated_cover_uses_common_outstanding_shares(self):
        text = '123,456,789\nshares of common stock, par value $0.01 per share, outstanding as of July 22, 2026\n'
        self.assertEqual(worksheet.extract_shares({'10-Q.txt': text})[0], 123456789)
        self.assertIsNone(worksheet.extract_shares({'10-Q.txt': text.replace('July 22', 'February 30')})[0])
        self.assertIsNone(worksheet.extract_shares({'10-Q.txt': text.replace('common stock', 'preferred stock')})[0])
        selection = {'10-Q': {'accepted': '2026-08-05 08:00:00'}, '8-K': {'accepted': '2026-10-29 08:00:00'}}
        self.assertIsNone(worksheet.extract_shares({'10-Q.txt': text.replace('July 22', 'October 30')}, selection)[0])

    def test_judgment_rejects_cash_spending_claim_that_conflicts_with_facts(self):
        strength = {'confirmed': ['positive operating income', 'positive cash-flow proxy'], 'weaknesses': []}
        result = worksheet.checked_judgment("The company's capital spending exceeds its cash generation.", strength, '')
        self.assertIn('operating cash flow exceeded capital spending', result)
        self.assertNotIn('spending exceeds', result)
        valid = 'The company has positive operating income.'
        self.assertEqual(worksheet.checked_judgment(valid, strength, ''), valid)

    def test_direct_production_subprocess_resolves_project_imports(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            run, market, persona = self.make_run(root)
            settings = root / 'settings.json'
            settings.write_text((MODULE.resolve().parents[3] / 'worksheet_settings.json').read_text())
            env_file = root / 'env'
            env_file.write_text('')
            environment = dict(os.environ)
            environment.pop('PYTHONPATH', None)
            result = subprocess.run(
                [sys.executable, str(MODULE.resolve()), '--run-dir', str(run),
                 '--settings', str(settings), '--persona', str(persona),
                 '--market-data', str(market), '--env-file', str(env_file),
                 '--test-judgment', 'The saved evidence supports a cautious assessment.'],
                cwd=root, env=environment, text=True, capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue(list(run.glob('worksheet_*.md')))
            self.assertTrue((run / 'forecast_valuation.json').exists())

    def test_forecast_directional_decisions_require_strength_or_two_weaknesses(self):
        config={'valuation':{'method':'forecast_dcf'}, 'decision_policy':SETTINGS['decision_policy']}
        case={'status':'computed','model':'owner_earnings_scenarios','historical_growth':.05,
              'guidance_growth':.03,'inputs':{'net_income_current':100,'net_income_prior':100}}
        strength={'confirmed':['operating','net income','cash flow'],'weaknesses':[],'cautions':[]}
        self.assertEqual(worksheet.recommendation(50,70,strength,config,90,case)[0],'Buy')
        case.update(historical_growth=-.1,guidance_growth=-.12,inputs={'net_income_current':70,'net_income_prior':100})
        self.assertEqual(worksheet.recommendation(150,60,strength,config,90,case)[0],'Sell')
        case['inputs']['net_income_current']=90
        self.assertEqual(worksheet.recommendation(150,60,strength,config,90,case)[0],'Hold')
        case['inputs']['net_income_current']=70
        self.assertEqual(worksheet.recommendation(100,60,strength,config,90,case)[0],'Hold')

    def test_extreme_gap_to_reinvestment_stress_can_support_sell_without_decline(self):
        config = {'valuation': {'method': 'forecast_dcf'}, 'decision_policy': {**SETTINGS['decision_policy'], 'sell_stress_min_overvaluation': .5}}
        case = {'status': 'computed', 'model': 'owner_earnings_scenarios', 'historical_growth': .10,
                'guidance_growth': None, 'inputs': {'net_income_current': 110, 'net_income_prior': 100},
                'reinvestment_stress': {'per_share': 100}}
        self.assertEqual(worksheet.recommendation(250, 60, {}, config, 90, case)[0], 'Sell')
        self.assertEqual(worksheet.recommendation(150, 60, {}, config, 90, case)[0], 'Hold')
        del case['reinvestment_stress']
        self.assertEqual(worksheet.recommendation(250, 60, {}, config, 90, case)[0], 'Hold')
    def make_run(self, root: Path, close_available=True):
        run = root / "saved_run"
        run.mkdir()
        (run / "run_manifest.json").write_text(json.dumps({"ticker": "TEST", "company": "Sample issuer", "cik": "0000000001"}))
        concepts = {
            "operating_income": {"label": "Operating income", "current": {"val": 100, "accn": "0000000000-00-000001"}},
            "net_income": {"label": "Net income", "current": {"val": 100, "accn": "0000000000-00-000001"}},
            "cash_from_operations": {"label": "Cash from operations", "current": {"val": 120, "accn": "0000000000-00-000001"}},
            "depreciation": {"label": "Depreciation", "current": {"val": 20, "accn": "0000000000-00-000001"}},
            "capex": {"label": "Capital spending", "current": {"val": 30, "accn": "0000000000-00-000001"}},
        }
        (run / "facts.json").write_text(json.dumps({"concepts": concepts}))
        (run / "10-K.txt").write_text("CONSOLIDATED STATEMENTS\nNet income 100\nDepreciation 20\nCapital spending 30\n1,000 shares of common stock outstanding")
        (run / "4-sample.txt").write_text("<nonDerivativeTransaction><transactionCode>P</transactionCode><transactionShares><value>25</value></transactionShares></nonDerivativeTransaction>")
        market = root / "market.json"
        market.write_text(json.dumps({"close": "not available"} if not close_available else {"source": "test reader", "rows": [
            {"date": "2026-01-02", "close": 0.20, "volume": 10000}, {"date": "2026-01-03", "close": 0.25, "volume": 20000}
        ]}))
        persona = root / "persona.md"
        persona.write_text("Use evidence.")
        return run, market, persona

    def test_owner_cash_flow_value_liquidity_and_code_purchases(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            run, market, persona = self.make_run(root)
            output = worksheet.build_worksheet(run, SETTINGS, None, market, {}, persona, "unused", "Judgment only.")
            text = output.read_text()
            self.assertIn("100 + 20 - 30 = 90", text)
            self.assertIn("Low value per share: 0.3600", text)
            self.assertIn("Open-market insider purchases (Form 4, code P only): 25", text)
            self.assertIn("Revenue: not known", text)
            self.assertIn("Median daily dollar volume: 3500.00", text)
            self.assertIn("View: more than the price", text)
            self.assertIn("**Recommendation: Buy.**", text)
            self.assertIn("Conviction: high", text)
            self.assertIn("Parent: not applicable", text)
            self.assertIn("## Filing scope", text)
            self.assertIn("## Distribution mechanics", text)
            self.assertIn("## What the parent pushed into it", text)
            self.assertIn("## Price, value, and liquidity", text)
            self.assertIn("## Insiders and catalysts", text)
            self.assertIn("## Evidence limits", text)

    def test_no_close_makes_price_and_view_not_computed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            run, market, persona = self.make_run(root, close_available=False)
            output = worksheet.build_worksheet(run, SETTINGS, None, market, {}, persona, "unused", "Judgment only.")
            text = output.read_text()
            self.assertIn("Price and price against low value: not computed; close is not available.", text)
            self.assertIn("- not computed; close or low value is not available.", text)
            self.assertIn("**Recommendation: Hold.**", text)
            self.assertIn("Conviction: low", text)

    def test_forecast_does_not_sell_if_price_is_inside_scenario_range(self):
        weak = {"confirmed": [], "weaknesses": ["operating loss"], "cautions": []}
        cfg = {"valuation": {"method": "forecast_dcf"}, "decision_policy": {"sell_min_overvaluation": .2}}
        action, reason = worksheet.recommendation(100, 40, weak, cfg, high_value=150)
        self.assertEqual(action, "Hold")
        self.assertIn("upper", reason)

    def test_unvalidated_forecast_never_drives_directional_decision(self):
        cfg = {"valuation": {"method": "forecast_dcf"}}
        strong = {"confirmed": ["a", "b", "c", "d"], "weaknesses": [], "cautions": []}
        weak = {"confirmed": [], "weaknesses": ["operating loss"], "cautions": []}
        for price, low, strength in [(10, 100, strong), (100, 10, weak)]:
            action, reason = worksheet.recommendation(price, low, strength, cfg, high_value=20)
            self.assertEqual(action, "Hold")
            self.assertIn("valuation-method limit", reason)

    def test_forecast_annual_facts_must_match_selected_filing(self):
        facts = {'concepts': {'total_revenue': {'current': {'accn':'0000000000-00-000002', 'val':100}}}}
        selection = {'10-K': {'accession':'0000000000-00-000001'}}
        self.assertFalse(worksheet.annual_facts_match_selection(facts, selection))
        facts['concepts']['total_revenue']['current']['accn'] = '0000000000-00-000001'
        self.assertTrue(worksheet.annual_facts_match_selection(facts, selection))
        facts['concepts']['equity_method_investments'] = {'current': {'accn': '0000000000-00-000002', 'val': 50}}
        self.assertFalse(worksheet.annual_facts_match_selection(facts, selection))

    def test_extracts_number_of_shares_outstanding_of_registrant_common_stock(self):
        text = "The number of shares outstanding of the Registrant’s Common Stock as of February 18, 2026 was\n4,300,723,069\n."
        shares, source = worksheet.extract_shares({'10-K.txt':text})
        self.assertEqual(shares,4300723069)
        self.assertEqual(source['filing'],'10-K.txt')

    def test_share_count_excludes_quarterly_filing_after_release(self):
        texts = {'10-K.txt': 'older', '10-Q.txt': 'later', '8-K.txt': 'release'}
        selected = {'8-K': {'accepted': '2026-12-02 16:06:39'}, '10-K': {'accepted': '2026-03-20 16:12:39'}, '10-Q': {'accepted': '2026-12-04 16:03:58'}}
        eligible, excluded = worksheet.valuation_filing_texts(texts, selected)
        self.assertIn('10-K.txt', eligible)
        self.assertNotIn('10-Q.txt', eligible)
        self.assertIn('10-Q', excluded)

    def test_partial_debt_is_not_treated_as_total_debt(self):
        self.assertIsNone(worksheet.complete_debt(100, None))
        self.assertIsNone(worksheet.complete_debt(None, 0))
        self.assertEqual(worksheet.complete_debt(100, 20), 120)

    def test_recommendation_requires_strength_for_buy_and_weakness_for_sell(self):
        strong = {"confirmed": ["positive operating income", "positive net income", "positive cash-flow proxy"], "weaknesses": []}
        weak = {"confirmed": [], "weaknesses": ["operating loss"]}
        conversion_caution = {"confirmed": ["positive operating income", "positive net income", "positive cash-flow proxy"],
                              "weaknesses": [],
                              "cautions": ["cash conversion below 0.90x; requires normalization before it can support Sell"]}
        self.assertEqual(worksheet.recommendation(0.25, 0.36, strong, SETTINGS)[0], "Buy")
        self.assertEqual(worksheet.recommendation(0.36, 0.25, strong, SETTINGS)[0], "Hold")
        self.assertEqual(worksheet.recommendation(0.36, 0.25, weak, SETTINGS)[0], "Hold")
        independent_weakness = {"confirmed": [], "weaknesses": ["operating loss", "negative cash-flow proxy"]}
        self.assertEqual(worksheet.recommendation(0.36, 0.25, independent_weakness, SETTINGS)[0], "Sell")
        related_losses = {"confirmed": [], "weaknesses": ["operating loss", "net loss"]}
        self.assertEqual(worksheet.recommendation(0.36, 0.25, related_losses, SETTINGS)[0], "Hold")
        action, rationale = worksheet.recommendation(0.36, 0.25, conversion_caution, SETTINGS)
        self.assertEqual(action, "Hold")
        self.assertIn("single-period cash-flow caution", rationale)
        action, rationale = worksheet.recommendation(None, 0.36, strong, SETTINGS)
        self.assertEqual(action, "Hold")
        self.assertIn("explicit Hold decision", rationale)
        self.assertIn("filing-time regular-way price", rationale)
        self.assertNotIn("owner-cash-flow value", rationale)

    def test_conservative_cash_flow_selects_lower_positive_anchor(self):
        value, reason = worksheet.conservative_cash_flow(150, 90)
        self.assertEqual(value, 90)
        self.assertIn("lower", reason)
        value, reason = worksheet.conservative_cash_flow(-10, 90)
        self.assertEqual(value, 90)
        self.assertIn("only positive", reason)

    def test_extracts_standard_cover_page_shares_stated_in_millions(self):
        shares, source = worksheet.extract_shares({
            "10-Q.txt": "The number of shares of common stock of the registrant outstanding as of November 24, 2026 was\n878.2\nmillion."
        })
        self.assertEqual(shares, 878_200_000)
        self.assertEqual(source["section"], "Cover page")

    def test_extracts_cover_page_shares_with_par_value_clause(self):
        shares, source = worksheet.extract_shares({
            "10-K.txt": "The number of shares of the registrant's common stock, par value $0.01 per share, outstanding as of March 23, 2026 was\n43,736,630\nshares."
        })
        self.assertEqual(shares, 43_736_630)
        self.assertEqual(source["section"], "Cover page")

    def test_extracts_multiline_approximate_cover_page_shares(self):
        shares, source = worksheet.extract_shares({
            "10-Q.txt": "As of November\n27, 2026, there were approximately\n796\nmillion shares of the Registrant’s Common Stock outstanding."
        })
        self.assertEqual(shares, 796_000_000)
        self.assertEqual(source["section"], "Cover page")

    def test_extracts_table_style_cover_page_shares(self):
        shares, source = worksheet.extract_shares({
            "10-Q.txt": "Indicate the number of shares outstanding of each of the issuer’s classes of common stock as of the latest practicable date.\nClass of Common Stock\nShares Outstanding as of October 26, 2026\n$0.25 Par Value\n4,301,902,335\nTHE SAMPLE COMPANY"
        })
        self.assertEqual(shares, 4_301_902_335)
        self.assertEqual(source["section"], "Cover page")

    def test_extracts_dual_class_cover_page_shares(self):
        shares, source = worksheet.extract_shares({
            "10-Q.txt": "As of September 28, 2026, the number of shares of the Registrant's Common Stock outstanding were:\nClass A\n281,387,752\nClass B\n1,203,921,077"
        })
        self.assertEqual(shares, 1_485_308_829)
        self.assertEqual(source["section"], "Cover page")

    def test_extracts_par_value_cover_page_shares_stated_in_millions(self):
        shares, source = worksheet.extract_shares({
            "10-Q.txt": "As of September 18, 2026,\n389.2\nmillion shares of the registrant’s common stock, $0.0001 par value per share, were issued and outstanding."
        })
        self.assertEqual(shares, 389_200_000)
        self.assertEqual(source["section"], "Cover page")

    def test_extracts_common_cover_page_shares_without_registrant_wording(self):
        shares, source = worksheet.extract_shares({
            "10-Q.txt": "The number of shares of common stock, $0.001 par value, outstanding as of August 21, 2026, was\n24.1\nbillion."
        })
        self.assertEqual(shares, 24_100_000_000)
        self.assertEqual(source["section"], "Cover page")

    def test_judgment_with_a_numeric_claim_is_replaced_by_the_evidence_bounded_version(self):
        unsafe = "Revenue will exceed $500 million next quarter."
        safe = worksheet.evidence_bounded_judgment(unsafe)
        self.assertNotIn("500", safe)
        self.assertIn("did not establish", safe)

    def test_judgment_without_a_numeric_claim_is_preserved(self):
        judgment = "The filing does not establish forced selling. The next filing should report cash flow."
        self.assertEqual(worksheet.evidence_bounded_judgment(judgment), judgment)

    def test_uses_filing_time_selected_price_not_the_latest_series_row(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            run, market, _ = self.make_run(root)
            market.write_text(json.dumps({
                "source": "test reader", "rows": [
                    {"date": "2026-01-02", "close": 0.20, "volume": 10000},
                    {"date": "2026-01-03", "close": 0.25, "volume": 20000},
                ],
                "valuation_price": {"date": "2026-01-02", "close": 0.20,
                                    "selection": "last daily regular-session close available before EDGAR Accepted time"},
            }))
            price, _, _ = worksheet.market_inputs(market)
            self.assertEqual(price["value"], 0.20)
            self.assertEqual(price["date"], "2026-01-02")

    def test_filing_cutoff_is_recomputed_from_rows_not_cached_selection(self):
        with tempfile.TemporaryDirectory() as temporary:
            market = Path(temporary) / 'market.json'
            market.write_text(json.dumps({'rows': [
                {'date': '2026-01-02', 'close': 10, 'volume': 100},
                {'date': '2026-01-05', 'close': 15, 'volume': 100}],
                'valuation_price': {'date': '2026-01-05', 'close': 15}}))
            before, _, _ = worksheet.market_inputs(market, '2026-01-05 08:00:00', require_filing_time=True)
            after, _, _ = worksheet.market_inputs(market, '2026-01-05 17:00:00', require_filing_time=True)
            unknown, _, _ = worksheet.market_inputs(market, None, require_filing_time=True)
            self.assertEqual((before['date'], before['value']), ('2026-01-02', 10))
            self.assertEqual((after['date'], after['value']), ('2026-01-05', 15))
            self.assertIsNone(unknown)

    def test_period_context_labels_the_annual_valuation_and_saved_current_filings(self):
        with tempfile.TemporaryDirectory() as temporary:
            run = Path(temporary)
            (run / "02_step_2_output.json").write_text(json.dumps({
                "10-K": {"accession": "annual", "report_period": "2025-12-31"},
                "10-Q": {"accession": "quarter", "report_period": "2026-09-30"},
                "8-K": {"accession": "release", "report_period": "2026-11-20"},
            }))
            lines = worksheet.period_context(run, {"fiscal_year_end": "2025-12-31"})
            text = "\n".join(lines)
            self.assertIn("annual", text)
            self.assertIn("quarter", text)
            self.assertIn("release", text)
            self.assertIn("does not mix", text)

    def test_form4_does_not_count_other_transaction_codes(self):
        texts = {"4-sample.txt": "<nonDerivativeTransaction><transactionCode>S</transactionCode><transactionShares><value>99</value></transactionShares></nonDerivativeTransaction>"}
        self.assertEqual(worksheet.form4_purchases(texts), (None, None))

    def test_registry_spinoff_facts_are_cited_and_missing_details_stay_unknown(self):
        row = {
            "registration": {"accession": "0000000000-00-000001"},
            "parent_company": {"value": "Parent", "source": {"filing": "form10", "section": "Cover"}},
            "distribution_ratio": {"value": "one share", "source": {"filing": "form10", "section": "Cover"}},
            "record_date": {"value": "2026-01-01", "source": {"filing": "form10", "section": "Cover"}},
            "distribution_date": {"value": "2026-01-02", "source": {"filing": "form10", "section": "Cover"}},
        }
        lines, missing = worksheet.spinoff_facts(row, {"spinoff_sample.txt": "INFORMATION STATEMENT\nNo debt amount is stated."})
        self.assertIn("Parent: Parent; form10, Cover", "\n".join(lines))
        self.assertIn("debt raised", missing)
        self.assertIn("restrictions left by parent", missing)

    def test_spinoff_detail_does_not_treat_a_section_number_as_a_money_amount(self):
        value, source = worksheet.spinoff_detail(
            {"spinoff_sample.txt": "The company will incur debt as described in Section 6."}, {}, "Debt raised",
            (r"(?:will |expect to )?(?:incur|raise|borrow)[^.]{0,300}?(?:debt|indebtedness|borrowings)",),
        )
        self.assertIsNone(value)
        self.assertIsNone(source)

    def test_depreciation_can_come_from_a_saved_statement_table(self):
        value, source = worksheet.text_fact({"10-K.txt": "CASH FLOWS\nDepreciation and amortization\n2,454\n863"}, ("depreciation and amortization",))
        self.assertEqual(value, 2454000000)
        self.assertEqual(source["filing"], "10-K.txt")

    def test_depreciation_table_allows_currency_marker_and_extended_label(self):
        value, source = worksheet.text_fact(
            {"10-K.txt": "CASH FLOWS\nDepreciation, amortization, and other\n$\n38,534\n29,433"},
            ("depreciation, amortization, and other",),
        )
        self.assertEqual(value, 38534000000)
        self.assertEqual(source["filing"], "10-K.txt")

    def test_depreciation_narrative_reads_a_decimal_with_an_explicit_unit(self):
        value, source = worksheet.text_fact(
            {"10-K.txt": "CASH FLOWS\nCash flow included $3.6 billion of depreciation and amortization and $3.5 billion of stock compensation."},
            ("depreciation and amortization",),
        )
        self.assertEqual(value, 3_600_000_000)
        self.assertEqual(source["filing"], "10-K.txt")

    def test_nearby_section_recognizes_liquidity_and_capital_resources(self):
        text = "FORWARD-LOOKING INFORMATION\nLiquidity and Capital Resources\nCash flow included $3.6 billion of depreciation and amortization."
        self.assertEqual(worksheet.nearby_section(text, text.index("$3.6")), "Liquidity and Capital Resources")

    def test_nearby_section_uses_item_title_without_numeric_identifier(self):
        text = "ITEM 6.\n[RESERVED]\nITEM 7. MANAGEMENT DISCUSSION AND ANALYSIS\nCash from operations"
        self.assertEqual(worksheet.nearby_section(text, text.index("Cash from operations")), "MANAGEMENT DISCUSSION AND ANALYSIS")
        self.assertEqual(worksheet.nearby_section("ITEM 6.\nCash flow", len("ITEM 6.\nCash flow")), "section not identified in saved text")
        self.assertEqual(worksheet.nearby_section("12. Segment information\nCash flow", len("12. Segment information\nCash flow")), "Segment information")

    def test_market_crosschecks_skip_late_filings_and_missing_facts(self):
        selection = {'10-K': {'accepted': '2026-03-02 08:00:00', 'accession': 'annual'}, '8-K': {'accepted': '2026-03-01 16:00:00'}}
        facts = {'fiscal_year_end': '2025-12-31', 'concepts': {'net_income': {'current': None}, 'cash_from_operations': {'current': None}}}
        forecast = {'shares': 100}
        self.assertEqual(worksheet.market_multiple_crosschecks(facts, selection, forecast, 100, {'value': 10}), [])
        selection['10-K']['accepted'] = '2026-02-28 08:00:00'
        self.assertEqual(worksheet.market_multiple_crosschecks(facts, selection, forecast, 100, {'value': 10}), [])

    def test_share_count_adds_disclosed_common_share_classes(self):
        text = "As of January 1, 2026, Sample Issuer had outstanding 100 shares of Class A common stock, 40 shares of Class B common stock, and 0 shares of Class C common stock."
        shares, source = worksheet.extract_shares({"10-Q.txt": text})
        self.assertEqual(shares, 140)
        self.assertEqual(source["filing"], "10-Q.txt")

    def test_share_count_prefers_the_saved_quarterly_filing(self):
        older = "As of January 1, 2025, Sample Issuer had outstanding 10 shares of Class A common stock, 10 shares of Class B common stock."
        newer = "As of January 1, 2026, Sample Issuer had outstanding 100 shares of Class A common stock, 40 shares of Class B common stock."
        shares, source = worksheet.extract_shares({"10-K.txt": older, "10-Q.txt": newer})
        self.assertEqual(shares, 140)
        self.assertEqual(source["filing"], "10-Q.txt")

    def test_share_count_does_not_use_a_parent_share_count_in_an_information_statement(self):
        shares, source = worksheet.extract_shares({"spinoff_form10.txt": "4,529,517 shares of Parent Class B common stock outstanding."})
        self.assertIsNone(shares)
        self.assertIsNone(source)

    def test_negative_owner_cash_flow_has_no_multiple_based_value(self):
        result = worksheet.valuation(-10, 100, SETTINGS)
        self.assertIsNone(result["low"])
        self.assertIn("not positive", result["reason"])


if __name__ == "__main__":
    unittest.main()
