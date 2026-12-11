import importlib.util
import json
import shutil
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path


MODULE = Path(__file__).with_name("verify_worksheet.py")
SPEC = importlib.util.spec_from_file_location("verify_worksheet", MODULE)
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)


class WorksheetHookTests(unittest.TestCase):
    def test_final_report_rejects_tampered_opening_and_filing_inventory(self):
        import desk
        repo = Path(__file__).resolve().parents[2]
        source = repo / 'runs/WMT_2026-12-10_19-00-00_EST_acceptance'
        if not source.exists(): self.skipTest('Saved acceptance evidence unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'run'; shutil.copytree(source, run)
            sheet = sorted(run.glob('worksheet_*.md'))[-1]
            report = desk.final_report(run, 'WMT', {})
            settings, market = repo/'worksheet_settings.json', run/'market_data.json'
            self.assertEqual(checker.verify_final_report(report, sheet, settings, market), [])
            original = report.read_text()
            report.write_text(original.replace('**Recommendation: Hold.**', '**Recommendation: Buy.**', 1))
            self.assertIn('opening recommendation', ' '.join(checker.verify_final_report(report, sheet, settings, market)))
            report.write_text(original.replace('Filings read: ', 'Filings removed: '))
            self.assertIn('filing inventory', ' '.join(checker.verify_final_report(report, sheet, settings, market)))

    def test_adjusted_beta_is_checked_against_saved_prices_and_setting(self):
        repo = Path(__file__).resolve().parents[2]
        source = repo / 'runs/AVGO_2026-12-10_14-43-19_EST'
        if not source.exists():
            self.skipTest('Saved filing evidence unavailable')
        spec = importlib.util.spec_from_file_location('beta_worksheet', repo / 'skills/filing-valuation-worksheet/scripts/worksheet.py')
        worksheet = importlib.util.module_from_spec(spec); spec.loader.exec_module(worksheet)
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'run'; shutil.copytree(source, run)
            settings = repo / 'worksheet_settings.json'; market = run / 'market_data.json'
            sheet = worksheet.build_worksheet(run, json.loads(settings.read_text()), None, market, {}, repo / 'worksheet_persona.md', 'test', 'Evidence is limited.')
            packet = json.loads((run / 'forecast_valuation.json').read_text())
            discount = packet['discount_evidence']
            self.assertAlmostEqual(discount['adjusted_beta'], 2 * discount['beta'] / 3 + 1 / 3)
            self.assertEqual(checker.verify(sheet, settings, market), [])
            discount['adjusted_beta'] += .1
            (run / 'forecast_valuation.json').write_text(json.dumps(packet))
            self.assertTrue(checker.verify(sheet, settings, market))

    def test_source_line_number_does_not_hide_equal_unsupported_claim(self):
        self.assertEqual(checker.relevant_numbers('- Amount: 987654321; 10-K.txt, line 987654321.'), ['987654321'])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'facts.json').write_text('{}')
            (root / 'settings.json').write_text('{}')
            (root / 'market.json').write_text('{}')
            sheet = root / 'worksheet.md'; sheet.write_text('- Amount: 987654321; 10-K.txt, line 987654321.\n')
            self.assertTrue(any('987654321' in error for error in checker.verify(sheet, root / 'settings.json', root / 'market.json')))

    def test_explicit_depreciation_amounts_are_independently_supported(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / 'facts.json').write_text('{}')
            (run / '10-K.txt').write_text('Depreciation and amortization of $348.6 million. Cash included $3.6 billion of depreciation and amortization.\nDepreciation and amortization\n348.6\n')
            values = checker.supported_values(run, {}, {})
            self.assertIn(348_600_000, values)
            self.assertIn(3_600_000_000, values)
            self.assertNotIn(348_600_001, values)
            self.assertNotIn(348_000_000, values)

    def test_filing_heading_identifiers_do_not_reject_supported_fact(self):
        repo = Path(__file__).resolve().parents[2]
        source = repo / 'runs/AVGO_2026-12-10_14-43-19_EST'
        if not source.exists():
            self.skipTest('Saved filing evidence unavailable')
        spec = importlib.util.spec_from_file_location('heading_worksheet', repo / 'skills/filing-valuation-worksheet/scripts/worksheet.py')
        worksheet = importlib.util.module_from_spec(spec); spec.loader.exec_module(worksheet)
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'run'; shutil.copytree(source, run)
            settings = repo / 'worksheet_settings.json'; market = run / 'market_data.json'
            sheet = worksheet.build_worksheet(run, json.loads(settings.read_text()), None, market, {}, repo / 'worksheet_persona.md', 'unused', 'Review the saved evidence.')
            original = sheet.read_text()
            cash_line = next(line for line in original.splitlines() if line.startswith('- Cash from operations:'))
            self.assertNotIn('ITEM 6.', cash_line)
            self.assertEqual(checker.verify(sheet, settings, market), [])
            value = cash_line.split(': ', 1)[1].split(';', 1)[0]
            altered = str(int(value) + 1234567)
            sheet.write_text(original.replace(cash_line, cash_line.replace(value, altered, 1)))
            self.assertTrue(any(altered in error for error in checker.verify(sheet, settings, market)))

    def test_owner_forecast_rejects_changed_discount_input(self):
        repo = Path(__file__).resolve().parents[2]
        source = repo / 'runs/MSFT_2026-12-09_20-50-20_EST'
        if not source.exists(): self.skipTest('Saved filing evidence unavailable')
        spec = importlib.util.spec_from_file_location('discount_worksheet', repo / 'skills/filing-valuation-worksheet/scripts/worksheet.py')
        worksheet = importlib.util.module_from_spec(spec); spec.loader.exec_module(worksheet)
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'run'; shutil.copytree(source, run)
            market = run / 'market_data.json'; data = json.loads(market.read_text())
            evidence = {'status': 'available', 'benchmark': {'symbol': 'SPY', 'source': 'LSEG Data Library', 'rows': data['rows']},
                        'treasury': {'series': 'DGS10', 'source': 'Federal Reserve via ALFRED', 'vintage_date': '2026-10-27',
                                     'observations': [{'date': '2026-10-26', 'yield_percent': 5.0}]}}
            (run / 'discount_inputs.json').write_text(json.dumps(evidence))
            settings = repo / 'worksheet_settings.json'
            sheet = worksheet.build_worksheet(run, json.loads(settings.read_text()), None, market, {}, repo / 'roles/investment_advisor.md', 'test', 'The saved evidence supports the worksheet decision.')
            packet = json.loads((run / 'forecast_valuation.json').read_text())
            self.assertIn('discount_evidence', packet)
            self.assertEqual(checker.verify(sheet, settings, market), [])
            evidence['treasury']['observations'][0]['yield_percent'] = 6.0
            (run / 'discount_inputs.json').write_text(json.dumps(evidence))
            self.assertTrue(checker.verify(sheet, settings, market))

    def test_discount_rate_is_independently_recomputed_from_dated_sources(self):
        from scripts.test_cost_of_equity import CostOfEquityTests
        from scripts.cost_of_equity import estimate
        market, evidence, day = CostOfEquityTests().fixture()
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / '02_step_2_output.json').write_text(json.dumps({'8-K': {'accepted': day + ' 16:30:00'}}))
            (run / 'discount_inputs.json').write_text(json.dumps(evidence))
            self.assertAlmostEqual(checker.checked_cost_of_equity(run, market, .05)['cost_of_equity'], estimate(market, evidence, .05, day, day + ' 16:30:00')['cost_of_equity'])
            evidence['treasury']['observations'][0]['date'] = '2027-01-01'
            (run / 'discount_inputs.json').write_text(json.dumps(evidence))
            with self.assertRaises(ValueError):
                checker.checked_cost_of_equity(run, market, .05)

    def test_invalid_favorable_stress_cannot_support_valuation_only_sell(self):
        repo = Path(__file__).resolve().parents[2]
        source = repo / 'runs/AAPL_2026-12-09_20-57-38_EST'
        if not source.exists(): self.skipTest('Saved filing evidence unavailable')
        spec = importlib.util.spec_from_file_location('stress_worksheet', repo / 'skills/filing-valuation-worksheet/scripts/worksheet.py')
        worksheet = importlib.util.module_from_spec(spec); spec.loader.exec_module(worksheet)
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'run'; shutil.copytree(source, run)
            market = run / 'market_data.json'; data = json.loads(market.read_text())
            day = data['valuation_price']['date']; data['valuation_price']['close'] = 1000.0
            for row in data['rows']:
                if row['date'] == day: row['close'] = 1000.0
            market.write_text(json.dumps(data))
            settings = repo / 'worksheet_settings.json'
            sheet = worksheet.build_worksheet(run, json.loads(settings.read_text()), None, market, {}, repo / 'roles/investment_advisor.md', 'test', 'The saved evidence supports the worksheet decision.')
            packet = json.loads((run / 'forecast_valuation.json').read_text())
            self.assertGreater(packet['historical_growth'], 0)
            self.assertGreater(packet['interim_evidence']['net_income'][0], packet['interim_evidence']['net_income'][1])
            self.assertNotIn('reinvestment_stress', packet)
            self.assertIn('Recommendation: Hold', sheet.read_text())
            self.assertEqual(checker.verify(sheet, settings, market), [])
            sheet.write_text(sheet.read_text().replace('Recommendation: Hold', 'Recommendation: Sell'))
            self.assertTrue(any('recommendation' in failure for failure in checker.verify(sheet, settings, market)))

    def test_trailing_cash_flow_evidence_and_arithmetic_are_checked(self):
        repo = Path(__file__).resolve().parents[2]
        source = repo / 'runs/AMZN_2026-12-09_21-17-27_EST'
        if not source.exists():
            self.skipTest('Saved release evidence unavailable')
        spec = importlib.util.spec_from_file_location('trailing_worksheet', repo / 'skills/filing-valuation-worksheet/scripts/worksheet.py')
        worksheet = importlib.util.module_from_spec(spec); spec.loader.exec_module(worksheet)
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'run'; shutil.copytree(source, run)
            settings = repo / 'worksheet_settings.json'; market = run / 'market_data.json'
            sheet = worksheet.build_worksheet(run, json.loads(settings.read_text()), None, market, {}, repo / 'roles/investment_advisor.md', 'test', 'The saved evidence supports the worksheet decision.')
            self.assertEqual(checker.verify(sheet, settings, market), [])
            self.assertIn('after both deductions -$66.77 billion', sheet.read_text())
            original = sheet.read_text()
            sheet.write_text(original.replace('-$66.77 billion', '-$65.77 billion'))
            self.assertTrue(checker.verify(sheet, settings, market))
            sheet.write_text(original.replace('operating cash flow $168.30 billion; purchases of property and equipment $215.19 billion', 'operating cash flow $215.19 billion; purchases of property and equipment $168.30 billion'))
            self.assertTrue(checker.verify(sheet, settings, market))
            sheet.write_text(original)
            release = run / '8-K_exhibit_99_1.txt'
            release.write_text(release.read_text().replace('215,192', '215,191'))
            self.assertTrue(checker.verify(sheet, settings, market))

    def test_annual_balance_checks_latest_of_ascending_columns(self):
        from scripts.release_balance_sheet import extract_annual_balance
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            text = ('CONSOLIDATED BALANCE SHEETS\n(in millions, except per share data)\nDecember 31,\n2024\n2025\n'
                    'Cash and cash equivalents\n1\n2\nMarketable securities\n3\n4\nCommitments and contingencies (Note 7)\n')
            (run / '10-K.txt').write_text(text)
            (run / 'facts.json').write_text(json.dumps({'fiscal_year_end': '2025-12-31'}))
            packet = {'annual_balance_evidence': extract_annual_balance(text, '2025-12-31')}
            with patch.object(checker, 'as_of_filing_forms', return_value={'10-K'}):
                self.assertIn(4_000_000, checker.checked_annual_balance(run, packet))
                packet['annual_balance_evidence']['marketable_securities']['value'] = 3_000_000
                with self.assertRaises(ValueError):
                    checker.checked_annual_balance(run, packet)

    def test_annual_release_reconciliation_and_tampering_are_checked(self):
        repo = Path(__file__).resolve().parents[2]
        source = repo / 'runs/AAPL_2026-12-09_20-57-38_EST'
        if not source.exists():
            self.skipTest('Saved release evidence unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'run'; shutil.copytree(source, run)
            facts = json.loads((run / 'facts.json').read_text())
            selection = json.loads((run / '02_step_2_output.json').read_text())
            evidence = checker.checked_release_annual_cashflows(run, facts, selection)
            self.assertEqual(evidence['total_revenue'], [478834000000, 416161000000])
            release = run / '8-K_exhibit_99_1.txt'
            release.write_text(release.read_text().replace('111,482', '111,481'))
            with self.assertRaises(ValueError):
                checker.checked_release_annual_cashflows(run, facts, selection)

    def test_annual_release_forecast_is_recomputed_and_tampering_is_rejected(self):
        repo = Path(__file__).resolve().parents[2]
        source = repo / 'runs/AAPL_2026-12-09_20-57-38_EST'
        if not source.exists():
            self.skipTest('Saved release evidence unavailable')
        spec = importlib.util.spec_from_file_location('annual_release_worksheet', repo / 'skills/filing-valuation-worksheet/scripts/worksheet.py')
        worksheet = importlib.util.module_from_spec(spec); spec.loader.exec_module(worksheet)
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'run'; shutil.copytree(source, run)
            settings = repo / 'worksheet_settings.json'; market = run / 'market_data.json'
            sheet = worksheet.build_worksheet(run, json.loads(settings.read_text()), None, market, {}, repo / 'roles/investment_advisor.md', 'test', 'The saved evidence supports the worksheet decision.')
            self.assertEqual(checker.verify(sheet, settings, market), [])
            content = sheet.read_text()
            self.assertIn('price to earnings 37.36x, using earnings release results', content)
            sheet.write_text(content.replace('price to earnings 37.36x', 'price to earnings 37.35x'))
            self.assertTrue(any('market multiple' in failure for failure in checker.verify(sheet, settings, market)))
            sheet.write_text(content)
            packet = json.loads((run / 'forecast_valuation.json').read_text())
            self.assertEqual(packet['interim_evidence']['period_kind'], 'annual')
            self.assertIn('implied_initial_cash_growth', packet)
            if 'reinvestment_stress' in packet:
                modified = dict(packet); modified['reinvestment_stress'] = dict(packet['reinvestment_stress']); modified['reinvestment_stress']['per_share'] += 1
                (run / 'forecast_valuation.json').write_text(json.dumps(modified))
                self.assertTrue(checker.verify(sheet, settings, market))
            modified = json.loads(json.dumps(packet))
            modified['cash_conversion']['targets']['base'] += .01
            (run / 'forecast_valuation.json').write_text(json.dumps(modified))
            self.assertTrue(checker.verify(sheet, settings, market))
            modified = json.loads(json.dumps(packet))
            modified['terminal_capex_basis']['ratio'] += .01
            (run / 'forecast_valuation.json').write_text(json.dumps(modified))
            self.assertTrue(checker.verify(sheet, settings, market))
            modified = dict(packet); modified['implied_initial_cash_growth'] += .01
            (run / 'forecast_valuation.json').write_text(json.dumps(modified))
            self.assertTrue(checker.verify(sheet, settings, market))
            (run / 'forecast_valuation.json').write_text(json.dumps(packet))
            release = run / '8-K_exhibit_99_1.txt'
            release.write_text(release.read_text().replace('145,097', '145,096'))
            self.assertTrue(checker.verify(sheet, settings, market))

    def test_count_first_cover_shares_require_valid_pre_filing_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / '10-Q.txt').write_text('123,456,789\nshares of common stock, par value $0.01 per share, outstanding as of July 22, 2026\n')
            (run / '02_step_2_output.json').write_text(json.dumps({'10-Q': {'accepted': '2026-08-05 08:00:00'}, '8-K': {'accepted': '2026-10-29 08:00:00'}}))
            self.assertIn(123456789, checker.filing_share_values(run, {'10-Q'}))
            (run / '10-Q.txt').write_text((run / '10-Q.txt').read_text().replace('July 22', 'October 30'))
            self.assertNotIn(123456789, checker.filing_share_values(run, {'10-Q'}))

    def test_dated_multiline_registrant_share_count_is_checked_from_filing(self):
        repo = Path(__file__).resolve().parents[2]
        source = repo / 'runs/CAT_2026-12-09_19-45-15_EST'
        if not source.exists():
            self.skipTest('Saved CAT evidence is unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'run'
            shutil.copytree(source, run)
            sheet = next(run.glob('worksheet_*.md'))
            self.assertIn(459674889, checker.filing_share_values(run, {'10-Q'}))
            self.assertNotIn(459674889, checker.filing_share_values(run, {'10-K'}))
            self.assertEqual(checker.verify(sheet, repo / 'worksheet_settings.json', run / 'market_data.json'), [])
            sheet.write_text(sheet.read_text().replace('459674889;', '459674888;', 1))
            self.assertTrue(any('459674888' in failure for failure in checker.verify(sheet, repo / 'worksheet_settings.json', run / 'market_data.json')))

    def test_dated_shares_require_registrant_common_stock_outstanding(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / '10-Q.txt').write_text(
                'At June 30, 2026,\n123,456,789\nshares of common stock of the registrant were outstanding.\n'
                'At June 30, 2026,\n222,222,222\nweighted-average shares of common stock of the registrant were outstanding.\n'
                'At June 30, 2026,\n333,333,333\nshares of preferred stock of the registrant were outstanding.\n'
                'At June 30, 2026,\n444,444,444\nshares of common stock of another company were outstanding.\n'
                'As of Sept. 30, 2026,\n555,555,555\nshares of common stock of the registrant were outstanding.\n'
                'At February 30, 2026,\n666,666,666\nshares of common stock of the registrant were outstanding.\n')
            values = checker.filing_share_values(run, {'10-Q'})
            self.assertIn(123456789, values)
            self.assertIn(555555555, values)
            self.assertTrue({222222222, 333333333, 444444444, 666666666}.isdisjoint(values))
            (run / '02_step_2_output.json').write_text(json.dumps({'10-Q': {'accepted': '2026-08-05 08:43:40'}, '8-K': {'accepted': '2026-10-29 06:33:40'}}))
            values = checker.filing_share_values(run, {'10-Q'})
            self.assertIn(123456789, values)
            self.assertNotIn(555555555, values)
            (run / '02_step_2_output.json').write_text(json.dumps({'10-Q': {'accepted': '2026-10-29 07:00:00'}, '8-K': {'accepted': '2026-10-29 06:33:40'}}))
            self.assertNotIn(123456789, checker.filing_share_values(run, {'10-Q'}))
            self.assertEqual(checker.filing_share_values(run, {'10-K'}), set())

    def test_dated_multiline_share_count_passes_both_hooks_in_isolated_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root); sheet = run / 'worksheet.md'
            (run / '10-Q.txt').write_text('At December 30, 2025,\n123,456,789\nshares of common stock of the registrant were outstanding.\n')
            sheet.write_text('Shares outstanding: 123456789\n')
            (run / 'verified_report.md').write_text('Filings read: 10-Q\n')
            (run / 'investment_report.md').write_text('Reported context.\n')
            report = run / 'final_desk_report.md'
            report.write_text('Filings read: 10-Q\n\nReported context.\n\n## Verification record\nChecked.\n\nShares outstanding: 123456789\n')
            self.assertEqual(checker.verify(sheet, root / 'settings.json', root / 'market.json'), [])
            self.assertEqual(checker.verify_final_report(report, sheet, root / 'settings.json', root / 'market.json'), [])

    def test_saved_pg_alternative_annual_labels_are_verified_without_relaxing_facts(self):
        repo=Path(__file__).resolve().parents[2]
        source=repo/'runs/PG_2026-12-09_19-16-44_EST'
        if not source.exists(): self.skipTest('Saved PG evidence unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            run=Path(tmp)/'run';shutil.copytree(source,run)
            sheet=next(run.glob('worksheet_*.md'));settings=Path(tmp)/'legacy_settings.json';market=run/'market_data.json'
            legacy=json.loads((repo/'worksheet_settings.json').read_text())
            legacy['valuation']['forecast']['forecast_years']=5
            legacy['valuation']['forecast'].pop('normalize_capex',None)
            legacy['valuation']['forecast'].pop('terminal_reinvestment',None)
            legacy['valuation']['forecast'].pop('quarterly_guidance',None)
            legacy['valuation']['forecast'].pop('terminal_growth_consistency',None)
            legacy['valuation']['forecast'].pop('quarterly_run_rate',None)
            legacy['decision_policy'].pop('use_base_case_buy',None)
            settings.write_text(json.dumps(legacy))
            self.assertEqual(checker.verify(sheet,settings,market),[])
            facts=json.loads((run/'facts.json').read_text());facts['concepts']['capex']['current']['val']+=1
            (run/'facts.json').write_text(json.dumps(facts))
            self.assertTrue(checker.verify(sheet,settings,market))

    def test_owner_source_rows_accept_common_labels_and_require_both_amounts(self):
        cases = [
            ('total_revenue', 'Net sales', 'Total net sales\n416,161\n391,035\n', 416161000000., 391035000000.),
            ('cash_from_operations', '', 'Net cash from operations\n182,935\n136,162\n', 182935000000., 136162000000.),
            ('cash_from_operations', '', 'Cash generated by operating activities\n111,482\n118,254\n', 111482000000., 118254000000.),
            ('capex', '', 'Additions to property and equipment\n(\n115,948\n)\n(\n64,551\n)\n', 115948000000., 64551000000.),
            ('capex', '', 'Payments for acquisition of property, plant and equipment\n(\n12,715\n)\n(\n9,447\n)\n', 12715000000., 9447000000.),
            ('cash_from_operations', '', 'Net cash from operations 182,935 136,162\n', 182935000000., 136162000000.),
            ('capex', '', 'Capital expenditures ($12,715) ($9,447)\n', 12715000000., 9447000000.),
        ]
        for key, label, row, current, prior in cases:
            with self.subTest(key=key, row=row):
                self.assertTrue(checker.owner_filing_row_supported(row, key, label, current, prior))
                self.assertFalse(checker.owner_filing_row_supported(row, key, label, current + 1_000_000, prior))
                self.assertFalse(checker.owner_filing_row_supported('Unrelated label\n' + row.partition('\n')[2], key, label, current, prior))
        self.assertFalse(checker.owner_filing_row_supported('Total net sales\n(\n416,161\n)\n391,035\n', 'total_revenue', 'Net sales', 416161000000., 391035000000.))

    def test_saved_owner_forecasts_source_checks_and_directional_rules(self):
        import sys
        repo=Path(__file__).resolve().parents[2]
        if str(repo) not in sys.path: sys.path.insert(0,str(repo))
        spec=importlib.util.spec_from_file_location('owner_worksheet',repo/'skills/filing-valuation-worksheet/scripts/worksheet.py')
        w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w)
        settings=json.loads((repo/'worksheet_settings.json').read_text())
        for ticker,name in (('LULU','LULU_2026-12-09_15-36-14_EST'),('ADBE','ADBE_2026-12-09_15-42-17_EST'),('NVDA','NVDA_2026-12-08_13-58-29_EST')):
            with self.subTest(ticker=ticker), tempfile.TemporaryDirectory() as tmp:
                run=Path(tmp)/'run';run.mkdir()
                for p in (repo/'runs'/name).iterdir():
                    if p.is_file():shutil.copy2(p,run/p.name)
                def build(): return w.build_worksheet(run,settings,None,run/'market_data.json',{},repo/'worksheet_persona.md','unused','Judgment only.')
                sheet=build();packet=json.loads((run/'forecast_valuation.json').read_text())
                self.assertEqual(packet['model'],'owner_earnings_scenarios')
                self.assertEqual(checker.verify(sheet,repo/'worksheet_settings.json',run/'market_data.json'),[])
                if ticker=='LULU':
                    self.assertLess(packet['guidance_growth'],0)
                    self.assertEqual(packet['annual_balance_evidence']['cash']['value'],1_807_202_000)
                    filing=run/'10-K.txt';original=filing.read_text();rows=original.splitlines();index=packet['annual_balance_evidence']['cash']['line']-1
                    rows[index+2]='1,807,203';filing.write_text('\n'.join(rows)+'\n')
                    self.assertTrue(checker.verify(sheet,repo/'worksheet_settings.json',run/'market_data.json'))
                    filing.write_text(original)
                    # Synthetic deterioration and price test the complete Sell path.
                    # These are not the company's reported figures or market price.
                    facts=json.loads((run/'facts.json').read_text());facts['concepts']['net_income']['prior']['val']=2_200_000_000
                    (run/'facts.json').write_text(json.dumps(facts))
                    filing.write_text(original.replace('1,814,616','2,200,000'))
                    market=json.loads((run/'market_data.json').read_text());checker.filing_time_close(run,market)['close']=200
                    (run/'market_data.json').write_text(json.dumps(market));sheet=build()
                    self.assertIn('Recommendation: Sell',sheet.read_text())
                    self.assertEqual(checker.verify(sheet,repo/'worksheet_settings.json',run/'market_data.json'),[])
                elif ticker=='ADBE':
                    self.assertEqual(packet['annual_balance_evidence']['aggregate_debt']['value'],6_210_000_000)
                    filing=run/'10-K.txt';original=filing.read_text();filing.write_text(original.replace('Debt\n6,210\n4,129','Debt\n6,211\n4,129',1))
                    self.assertTrue(checker.verify(sheet,repo/'worksheet_settings.json',run/'market_data.json'))
                    filing.write_text(original)
                    # A hypothetical lower filing-time close tests Buy; it is not a historical price.
                    market=json.loads((run/'market_data.json').read_text()); row=checker.filing_time_close(run,market); row['close']=150
                    (run/'market_data.json').write_text(json.dumps(market));sheet=build()
                    self.assertIn('Recommendation: Buy',sheet.read_text())
                    self.assertEqual(checker.verify(sheet,repo/'worksheet_settings.json',run/'market_data.json'),[])
                    original=sheet.read_text();sheet.write_text(original.replace('Recommendation: Buy','Recommendation: Sell'))
                    self.assertTrue(checker.verify(sheet,repo/'worksheet_settings.json',run/'market_data.json'))
                    sheet.write_text(original)
                else:
                    self.assertEqual(packet['input_sources']['stock_compensation']['current']['val'],6_386_000_000)
                    self.assertEqual(packet['interim_evidence']['cash_from_operations'][0],122_675_000_000)
                    release=run/'8-K_exhibit_99_1.txt';release_original=release.read_text()
                    release.write_text(release_original.replace('122,675\n66,530','122,676\n66,530',1))
                    self.assertTrue(checker.verify(sheet,repo/'worksheet_settings.json',run/'market_data.json'))
                    release.write_text(release_original)
                    filing=run/'10-K.txt';original=filing.read_text()
                    filing.write_text(original.replace('Stock-based compensation expense\n6,386\n4,737','Stock-based compensation expense\n6,387\n4,737',1))
                    self.assertTrue(checker.verify(sheet,repo/'worksheet_settings.json',run/'market_data.json'))
                    filing.write_text(original)
                packet=json.loads((run/'forecast_valuation.json').read_text())
                packet['scenarios']['base']['per_share']+=1
                (run/'forecast_valuation.json').write_text(json.dumps(packet))
                self.assertTrue(checker.verify(sheet,repo/'worksheet_settings.json',run/'market_data.json'))

    def test_unverifiable_forecast_is_withheld_and_worksheet_still_checked(self):
        import sys
        from unittest.mock import patch
        repo = Path(__file__).resolve().parents[2]
        if str(repo) not in sys.path: sys.path.insert(0, str(repo))
        from scripts import forecast_valuation
        source = repo / 'runs/MSFT_2026-12-09_20-01-55_EST'
        if not source.exists(): self.skipTest('Saved evidence unavailable')
        spec = importlib.util.spec_from_file_location('withheld_worksheet', repo / 'skills/filing-valuation-worksheet/scripts/worksheet.py')
        worksheet = importlib.util.module_from_spec(spec); spec.loader.exec_module(worksheet)
        settings = json.loads((repo / 'worksheet_settings.json').read_text())
        original = forecast_valuation.owner_earnings_forecast
        def corrupt(*args, **kwargs):
            packet = original(*args, **kwargs)
            if packet.get('status') == 'computed': packet['base_cash'] += 1_000_000
            return packet
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'run'; shutil.copytree(source, run)
            with patch.object(forecast_valuation, 'owner_earnings_forecast', side_effect=corrupt):
                sheet = worksheet.build_worksheet(run, settings, None, run / 'market_data.json', {}, repo / 'worksheet_persona.md', 'unused', 'Review the saved facts.')
            text = sheet.read_text(); packet = json.loads((run / 'forecast_valuation.json').read_text())
            self.assertEqual(packet['status'], 'not computed')
            self.assertNotIn('scenarios', packet)
            self.assertIn('valuation is withheld', text)
            self.assertIn('Recommendation: Hold', text)
            self.assertNotIn('Discount-rate sensitivity,', text)
            self.assertTrue((run / 'forecast_valuation_withheld.json').exists())
            self.assertEqual(checker.verify(sheet, repo / 'worksheet_settings.json', run / 'market_data.json'), [])
            import desk
            report = desk.final_report(run, 'MSFT', {})
            self.assertEqual(checker.verify_final_report(report, sheet, repo / 'worksheet_settings.json', run / 'market_data.json'), [])
            self.assertIn('Recommendation: Hold', report.read_text())

    def test_filing_time_close_uses_cutoff_not_cached_price(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / '02_step_2_output.json').write_text(json.dumps({'8-K': {'accepted': '2026-01-05 08:00:00'}}))
            market = {'rows': [{'date': '2026-01-02', 'close': 10}, {'date': '2026-01-05', 'close': 15}],
                      'valuation_price': {'date': '2026-01-05', 'close': 15}}
            self.assertEqual(checker.filing_time_close(run, market)['close'], 10)
            (run / '02_step_2_output.json').write_text(json.dumps({'8-K': {'accepted': '2026-01-05 17:00:00'}}))
            self.assertEqual(checker.filing_time_close(run, market)['close'], 15)

    def test_saved_ko_automatic_scenarios_and_filing_table_tampering(self):
        import sys
        repo = Path(__file__).resolve().parents[2]
        source = repo / 'runs/KO_2026-12-08_23-11-10_EST'
        if not source.exists():
            self.skipTest('saved KO evidence is not available')
        if str(repo) not in sys.path: sys.path.insert(0, str(repo))
        spec = importlib.util.spec_from_file_location('automatic_worksheet', repo/'skills/filing-valuation-worksheet/scripts/worksheet.py')
        w = importlib.util.module_from_spec(spec); spec.loader.exec_module(w)
        settings = json.loads((repo/'worksheet_settings.json').read_text())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = root/'run'; run.mkdir()
            for path in source.iterdir():
                if path.is_file(): shutil.copy2(path, run/path.name)
            sheet = w.build_worksheet(run, settings, None, run/'market_data.json', {}, repo/'worksheet_persona.md', 'unused', 'Judgment only.')
            packet = json.loads((run/'forecast_valuation.json').read_text())
            self.assertEqual(packet['scenario_basis'], 'automatic')
            self.assertLess(packet['low'], packet['mid'])
            self.assertLess(packet['mid'], packet['high'])
            self.assertEqual(packet['interim_operating_evidence']['revenue'], 39_232_000_000)
            self.assertEqual(checker.verify(sheet, repo/'worksheet_settings.json', run/'market_data.json'), [])
            packet['discount_sensitivity']['lower_rate']['per_share'] += 1
            (run/'forecast_valuation.json').write_text(json.dumps(packet))
            self.assertTrue(checker.verify(sheet, repo/'worksheet_settings.json', run/'market_data.json'))
            packet['discount_sensitivity']['lower_rate']['per_share'] -= 1
            packet['scenario_assumptions']['base']['discount_rate'] = .09
            (run/'forecast_valuation.json').write_text(json.dumps(packet))
            self.assertTrue(checker.verify(sheet, repo/'worksheet_settings.json', run/'market_data.json'))
            packet['scenario_assumptions']['base']['discount_rate'] = .1
            (run/'forecast_valuation.json').write_text(json.dumps(packet))
            release = run/'8-K_exhibit_99_1.txt'; release_original = release.read_text()
            release.write_text(release_original.replace('39,232\n$\n36,119', '39,233\n$\n36,119', 1))
            self.assertTrue(checker.verify(sheet, repo/'worksheet_settings.json', run/'market_data.json'))
            release.write_text(release_original)
            table = run/'10-K.txt'; original = table.read_text()
            table.write_text(original.replace('34,286\n$\n13,999\n$\n20,287', '34,287\n$\n13,999\n$\n20,287', 1))
            self.assertTrue(checker.verify(sheet, repo/'worksheet_settings.json', run/'market_data.json'))

    def fixture(self, root):
        run = root / "run"; run.mkdir()
        (run / "facts.json").write_text(json.dumps({"concepts": {"income": {"current": {"val": 100}}}}))
        (run / "02_step_2_output.json").write_text(json.dumps({"8-K":{"accepted":"2026-01-03 16:00:00"},"10-K":{"accepted":"2025-12-30 16:00:00","accession":"0000000000-00-000001"},"10-Q":{"accepted":"2026-01-01 16:00:00"}}))
        (root / "settings.json").write_text(json.dumps({"client_purchase_size": 1000, "valuation": {"method": "owner_cash_flow_multiple", "low_rate": 4, "mid_rate": 6}}))
        (root / "market.json").write_text(json.dumps({"rows": [{"date": "2026-01-02", "close": 10, "volume": 200}]}))
        return run

    def test_component_scenarios_run_in_worksheet_and_are_independently_verified(self):
        import sys
        repo = Path(__file__).resolve().parents[2]
        if str(repo) not in sys.path: sys.path.insert(0, str(repo))
        spec = importlib.util.spec_from_file_location('component_worksheet', repo / 'skills/filing-valuation-worksheet/scripts/worksheet.py')
        w = importlib.util.module_from_spec(spec); spec.loader.exec_module(w)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root)
            legacy = {'discount_rate': .1, 'terminal_growth': .02, 'tax_rate': .21, 'reinvestment_rate': .5, 'growth_cap': .4, 'forecast_years': 5}
            def case(rate, margin, multiple):
                return {'growth_rates': [.03, .02], 'operating_margin': margin, 'working_capital_per_incremental_revenue': .1, 'tax_rate': .21, 'discount_rate': rate, 'terminal_growth': .02, 'terminal_return_on_capital': .15, 'required_cash_fraction': .1, 'awards_fraction_revenue': .01, 'residual_book_multiple': multiple, 'public_gain_tax_rate': .2}
            scenarios = {'low': case(.12, .18, .8), 'base': case(.10, .2, 1), 'high': case(.08, .22, 1.2)}
            settings = {'client_purchase_size':1000, 'valuation':{'method':'forecast_dcf','forecast':legacy,'component_scenarios':scenarios}, 'decision_policy':{'buy_min_margin_of_safety':.15,'sell_min_overvaluation':.2,'cash_conversion_floor':.9,'debt_to_free_cash_flow_warning':4}, 'conviction':{'high_if_all_of':['owner_cash_flow','low_value_per_share','price','liquidity']}}
            (root/'settings.json').write_text(json.dumps(settings))
            vals = {'total_revenue':(1000,800),'operating_income':(200,None),'net_income':(150,None),'cash_from_operations':(250,None),'depreciation':(30,None),'capex':(40,None),'stock_compensation':(20,None),'cash_and_equivalents':(100,None),'marketable_securities':(50,None),'long_term_debt':(30,None),'current_debt':(10,None),'short_term_debt':(0,None),'equity_method_investments':(100,None),'public_equity_method_carrying_value':(60,None),'public_equity_method_fair_value':(90,None)}
            facts = {'concepts': {k:{'label':k,'current':{'val':v,'accn':'0000000000-00-000001'},'prior':{'val':p,'accn':'0000000000-00-000001'} if p is not None else None} for k,(v,p) in vals.items()}}
            facts['fiscal_year_end'] = '2025-12-31'
            for key, entry in facts['concepts'].items():
                entry['current']['end'] = '2025-12-31'
                if key in ('total_revenue','operating_income','depreciation','capex','stock_compensation'):
                    entry['current']['start'] = '2025-01-01'
            facts['concepts']['total_revenue']['prior'].update({'start':'2024-01-01','end':'2024-12-31'})
            (run/'facts.json').write_text(json.dumps(facts)); (run/'run_manifest.json').write_text(json.dumps({'ticker':'TEST','company':'Test','cik':'1'}))
            (run/'10-Q.txt').write_text('As of 2026-01-01, there were 100 shares of the registrant common stock outstanding.')
            (root/'market.json').write_text(json.dumps({'source':'test','rows':[{'date':'2026-01-02','close':10,'volume':200}]}))
            out = w.build_worksheet(run,settings,None,root/'market.json',{},root/'persona.md','unused','Judgment only.')
            packet = json.loads((run/'forecast_valuation.json').read_text())
            self.assertEqual(packet['model'], 'component_scenarios')
            self.assertIn('Low value per share: 14.8180; mid value per share: 19.8756; high value per share: 28.2264.', out.read_text())
            self.assertIn('low 48.18%; base 98.76%; high 182.26%', out.read_text())
            self.assertIn('Implied upside or downside', out.read_text())
            self.assertIn('Recommendation: Hold', out.read_text())
            self.assertEqual(checker.verify(out, root/'settings.json', root/'market.json'), [])
            packet['scenarios']['base']['sum_of_parts']['value'] += 1
            (run/'forecast_valuation.json').write_text(json.dumps(packet))
            self.assertTrue(checker.verify(out, root/'settings.json', root/'market.json'))
            packet['scenarios']['base']['sum_of_parts']['value'] -= 1
            packet['scenarios']['base']['rows'][0]['fcff'] += 1
            (run/'forecast_valuation.json').write_text(json.dumps(packet))
            self.assertTrue(checker.verify(out, root/'settings.json', root/'market.json'))

    def test_clean_supported_numbers_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root); sheet = run / "worksheet.md"
            sheet.write_text("Revenue: 100\nRate: 4x\nPrice: 10 on 2026-01-02\n100 + 100 - 100 = 100\n")
            self.assertEqual(checker.verify(sheet, root / "settings.json", root / "market.json"), [])

    def test_seeded_amount_fails_with_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root); sheet = run / "worksheet.md"
            sheet.write_text("Revenue: 101\n")
            self.assertEqual(checker.verify(sheet, root / "settings.json", root / "market.json"), ["refused: line 1, 101 has no filing, facts, settings, calculation, or reader support"])

    def test_total_common_share_count_and_printed_value_calculation_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root); sheet = run / "worksheet.md"
            (run / "10-Q.txt").write_text(
                "As of 2026-01-01, there were 50 shares of the registrant common stock outstanding."
            )
            sheet.write_text(
                "Shares outstanding: 50\n"
                "100 + 100 - 100 = 100\n"
                "Low value per share: 8.0000; mid value per share: 12.0000.\n"
                "Price: 10 on 2026-01-02; source: TRDPRC_1; low-value difference: -2.0000.\n"
            )
            self.assertEqual(checker.verify(sheet, root / "settings.json", root / "market.json"), [])

    def test_forecast_worksheet_and_hook_agree_for_complete_inputs(self):
        import sys
        repo = Path(__file__).resolve().parents[2]
        if str(repo) not in sys.path: sys.path.insert(0, str(repo))
        spec = importlib.util.spec_from_file_location('worksheet_forecast_test', repo / 'skills/filing-valuation-worksheet/scripts/worksheet.py')
        w = importlib.util.module_from_spec(spec); spec.loader.exec_module(w)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root)
            cfg = {"discount_rate": .1, "terminal_growth": .02, "tax_rate": .21, "dilution_rate": .02, "reinvestment_rate": .5, "growth_cap": .4, "forecast_years": 5}
            settings = {"client_purchase_size":1000,"valuation":{"method":"forecast_dcf","forecast":cfg},"decision_policy":{"buy_min_margin_of_safety":.15,"sell_min_overvaluation":.2,"cash_conversion_floor":.9,"debt_to_free_cash_flow_warning":4},"conviction":{"high_if_all_of":["owner_cash_flow","low_value_per_share","price","liquidity"]}}
            (root/'settings.json').write_text(json.dumps(settings))
            vals = {"total_revenue":(1000,800),"operating_income":(200,None),"net_income":(150,None),"cash_from_operations":(250,None),"depreciation":(30,None),"capex":(40,None),"stock_compensation":(20,None),"cash_and_equivalents":(100,None),"marketable_securities":(50,None),"long_term_debt":(30,None),"current_debt":(10,None),"short_term_debt":(0,None)}
            facts = {"concepts":{k:{"label":k,"current":{"val":v,"accn":"0000000000-00-000001"},"prior":{"val":prior,"accn":"0000000000-00-000001"} if prior is not None else None} for k,(v,prior) in vals.items()}}
            (run/'facts.json').write_text(json.dumps(facts)); (run/'run_manifest.json').write_text(json.dumps({"ticker":"TEST","company":"Test","cik":"1"}))
            (run/'10-Q.txt').write_text('As of 2026-01-01, there were 100 shares of the registrant common stock outstanding.')
            (root/'market.json').write_text(json.dumps({'source':'test','rows':[{'date':'2026-01-02','close':10,'volume':200}]}))
            out = w.build_worksheet(run,settings,None,root/'market.json',{},root/'persona.md','unused','Judgment only.')
            self.assertIn('Low value per share:',out.read_text())
            errors = checker.verify(out,root/'settings.json',root/'market.json')
            self.assertEqual(errors,[])

    def test_hook_extracts_registrant_share_count_from_cover(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run/'10-K.txt').write_text("The number of shares outstanding of the Registrant’s Common Stock as of February 18, 2026 was\n4,300,723,069\n.")
            self.assertIn(4300723069,checker.filing_share_values(run, {'10-K'}))

    def test_forecast_rejects_later_share_source(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root)
            selection = {"8-K":{"accepted":"2026-01-02 16:00:00"},"10-Q":{"accepted":"2026-01-03 16:00:00"}}
            (run/'02_step_2_output.json').write_text(json.dumps(selection))
            (run/'10-Q.txt').write_text('As of 2026-01-01, there were 100 shares of the registrant common stock outstanding.')
            self.assertEqual(checker.as_of_filing_forms(run), set())
            self.assertEqual(checker.filing_share_values(run, set()), set())

    def test_forecast_independent_check_detects_changed_result(self):
        import sys
        repo = str(Path(__file__).resolve().parents[2])
        if repo not in sys.path: sys.path.insert(0, repo)
        from scripts.forecast_valuation import filing_forecast
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root)
            cfg = {"discount_rate": .1, "terminal_growth": .02, "tax_rate": .21, "dilution_rate": .02, "reinvestment_rate": .5, "growth_cap": .4, "forecast_years": 5}
            vals = {"total_revenue":(1000,800),"operating_income":(200,None),"depreciation":(30,None),"capex":(40,None),"stock_compensation":(20,None),"cash_and_equivalents":(100,None),"marketable_securities":(50,None),"long_term_debt":(30,None),"current_debt":(10,None),"short_term_debt":(0,None)}
            facts = {"concepts": {k:{"current":{"val":v,"accn":"0000000000-00-000001"},"prior":{"val":prior,"accn":"0000000000-00-000001"} if prior is not None else None} for k,(v,prior) in vals.items()}}
            (run / 'facts.json').write_text(json.dumps(facts))
            (run / '10-Q.txt').write_text('As of 2026-01-01, there were 100 shares of the registrant common stock outstanding.')
            settings = {"valuation":{"method":"forecast_dcf", "forecast":cfg}}
            packet = filing_forecast(facts,100,cfg)
            (run / 'forecast_valuation.json').write_text(json.dumps(packet))
            allowed, errors = checker.independently_checked_forecast(run,settings)
            self.assertEqual(errors, [])
            self.assertTrue(allowed)
            packet['residual_net_capex'] += 1
            (run / 'forecast_valuation.json').write_text(json.dumps(packet))
            self.assertTrue(checker.independently_checked_forecast(run,settings)[1])
            packet['residual_net_capex'] -= 1
            packet['scenarios']['base']['rows'][0]['revenue'] += 1
            (run / 'forecast_valuation.json').write_text(json.dumps(packet))
            self.assertTrue(checker.independently_checked_forecast(run,settings)[1])
            packet['scenarios']['base']['rows'][0]['revenue'] -= 1
            packet['mid'] += 1
            (run / 'forecast_valuation.json').write_text(json.dumps(packet))
            self.assertTrue(checker.independently_checked_forecast(run,settings)[1])

    def test_short_term_convertible_is_not_accepted_as_ordinary_debt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root)
            cfg = {"discount_rate": .1, "terminal_growth": .02, "tax_rate": .21, "reinvestment_rate": .5, "growth_cap": .4, "forecast_years": 5}
            vals = {"total_revenue":(1000,800),"operating_income":(200,None),"depreciation":(30,None),"capex":(40,None),"stock_compensation":(20,None),"cash_and_equivalents":(100,None),"marketable_securities":(50,None),"long_term_debt":(30,None),"current_debt":(10,None),"short_term_debt":(5,None)}
            facts = {"concepts": {k:{"current":{"val":v,"accn":"0000000000-00-000001"},"prior":{"val":prior,"accn":"0000000000-00-000001"} if prior is not None else None} for k,(v,prior) in vals.items()}}
            facts['concepts']['short_term_debt']['tag'] = 'us-gaap:ConvertibleDebtCurrent'
            (run/'facts.json').write_text(json.dumps(facts));(run/'10-Q.txt').write_text('As of 2026-01-01, there were 100 shares of the registrant common stock outstanding.')
            (run/'forecast_valuation.json').write_text(json.dumps({'status':'computed','inputs':{'shares':100}}))
            _, errors = checker.independently_checked_forecast(run,{'valuation':{'method':'forecast_dcf','forecast':cfg}})
            self.assertTrue(any('unsupported or missing inputs' in error for error in errors))

    def test_computed_forecast_cannot_omit_equity_method_investments(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root)
            facts = {'concepts': {'equity_method_investments': {'current': {'val': 500}}}}
            (run / 'facts.json').write_text(json.dumps(facts))
            (run / 'forecast_valuation.json').write_text(json.dumps({'status': 'computed'}))
            _, errors = checker.independently_checked_forecast(run, {})
            self.assertTrue(any('equity-method' in error for error in errors))

    def test_unvalidated_forecast_cannot_issue_directional_recommendation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root)
            (root / 'settings.json').write_text(json.dumps({'valuation': {'method': 'forecast_dcf'}}))
            (run / 'forecast_valuation.json').write_text(json.dumps({'status': 'not computed'}))
            sheet = run / 'worksheet.md'
            sheet.write_text('- **Recommendation: Sell.**\n')
            errors = checker.verify(sheet, root / 'settings.json', root / 'market.json')
            self.assertTrue(any('directional recommendation' in error for error in errors))

    def test_forecast_rejects_forged_valuation_packet(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root); sheet = run / "worksheet.md"
            (root / "settings.json").write_text(json.dumps({"valuation": {"method": "forecast_dcf", "forecast": {"discount_rate": .1, "terminal_growth": .02, "tax_rate": .21, "dilution_rate": .02, "reinvestment_rate": .5, "growth_cap": .4, "forecast_years": 5}}}))
            (run / "forecast_valuation.json").write_text(json.dumps({"status":"computed", "low":999, "mid":999, "high":999}))
            sheet.write_text("- Low value per share: 999.0000; mid value per share: 999.0000.\n")
            errors = checker.verify(sheet, root / "settings.json", root / "market.json")
            self.assertTrue(any("forecast" in error for error in errors))

    def test_arithmetic_rejects_unsubstantiated_operands_even_when_sum_is_correct(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root); sheet = run / "worksheet.md"
            sheet.write_text("100 + 999 - 999 = 100\n")
            errors = checker.verify(sheet, root / "settings.json", root / "market.json")
            self.assertTrue(any("unsupported arithmetic input" in error for error in errors))

    def test_cash_flow_proxy_can_support_conservative_capitalization_value(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root); sheet = run / "worksheet.md"
            (root / "settings.json").write_text(json.dumps({
                "client_purchase_size": 1000,
                "valuation": {"method": "capitalization_rate", "low_rate": 0.10, "mid_rate": 0.08},
                "decision_policy": {"buy_min_margin_of_safety": 0.15, "sell_min_overvaluation": 0.20,
                                    "cash_conversion_floor": 0.90, "debt_to_free_cash_flow_warning": 4.00},
            }))
            (run / "10-Q.txt").write_text("As of 2026-01-01, there were 50 shares of the registrant common stock outstanding.")
            (run / "facts.json").write_text(json.dumps({"concepts": {"cfo": {"current": {"val": 100}}, "capex": {"current": {"val": 40}}}}))
            sheet.write_text(
                "Cash-flow proxy formula: cash from operations - capital spending.\n"
                "100 - 40 = 60.\n"
                "Low value per share: 12.0000; mid value per share: 15.0000.\n"
                "Price: 10 on 2026-01-02; source: TRDPRC_1; low-value difference: 2.0000.\n"
                "Decision standard requires 15% margin and 0.90x cash conversion.\n"
            )
            self.assertEqual(checker.verify(sheet, root / "settings.json", root / "market.json"), [])

    def test_issued_and_outstanding_common_share_count_supports_value_calculation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root); sheet = run / "worksheet.md"
            (run / "10-Q.txt").write_text("50 shares of common stock were issued and outstanding as of 2026-01-01.")
            sheet.write_text(
                "Shares outstanding: 50\n"
                "100 + 100 - 100 = 100\n"
                "Low value per share: 8.0000; mid value per share: 12.0000.\n"
                "Price: 10 on 2026-01-02; source: TRDPRC_1; low-value difference: -2.0000.\n"
            )
            self.assertEqual(checker.verify(sheet, root / "settings.json", root / "market.json"), [])

    def test_table_style_cover_page_share_count_supports_value_calculation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root); sheet = run / "worksheet.md"
            (run / "10-Q.txt").write_text(
                "Indicate the number of shares outstanding of each of the issuer’s classes of common stock as of the latest practicable date.\n"
                "Class of Common Stock\nShares Outstanding as of October 26, 2026\n$0.25 Par Value\n500\nTHE SAMPLE COMPANY"
            )
            sheet.write_text(
                "Shares outstanding: 500\n"
                "100 + 100 - 100 = 100\n"
                "Low value per share: 0.8000; mid value per share: 1.2000.\n"
                "Price: 10 on 2026-01-02; source: TRDPRC_1; low-value difference: -9.2000.\n"
            )
            self.assertEqual(checker.verify(sheet, root / "settings.json", root / "market.json"), [])

    def test_par_value_cover_page_share_count_supports_value_calculation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root); sheet = run / "worksheet.md"
            (run / "10-Q.txt").write_text(
                "As of September 18, 2026, 500 shares of the registrant’s common stock, $0.0001 par value per share, were issued and outstanding."
            )
            sheet.write_text(
                "Shares outstanding: 500\n"
                "100 + 100 - 100 = 100\n"
                "Low value per share: 0.8000; mid value per share: 1.2000.\n"
                "Price: 10 on 2026-01-02; source: TRDPRC_1; low-value difference: -9.2000.\n"
            )
            self.assertEqual(checker.verify(sheet, root / "settings.json", root / "market.json"), [])

    def test_common_cover_page_share_count_supports_value_calculation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root); sheet = run / "worksheet.md"
            (run / "10-Q.txt").write_text(
                "The number of shares of common stock, $0.001 par value, outstanding as of August 21, 2026, was 24.1 billion."
            )
            sheet.write_text(
                "Shares outstanding: 24100000000\n"
                "100 + 100 - 100 = 100\n"
                "Low value per share: 0.0000; mid value per share: 0.0000.\n"
                "Price: 10 on 2026-01-02; source: TRDPRC_1; low-value difference: -10.0000.\n"
            )
            self.assertEqual(checker.verify(sheet, root / "settings.json", root / "market.json"), [])

    def test_final_report_must_keep_the_checked_worksheet_and_filing_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root); sheet = run / "worksheet.md"
            sheet.write_text("Revenue: 100\n")
            verified = run / "verified_report.md"
            verified.write_text("Filings read: 8-K (0000000000-00-000000)\n\nReported amount: 100\n")
            (run / "investment_report.md").write_text("Reported amount: 100\n")
            report = run / "desk_report.md"
            report.write_text("Filings read: 8-K (0000000000-00-000000)\n\nReported amount: 100\n\n## Verification record\nChecked.\n\nRevenue: 100\n")
            self.assertEqual(
                checker.verify_final_report(report, sheet, root / "settings.json", root / "market.json"), []
            )
            report.write_text("Revenue: 100\n")
            self.assertEqual(
                checker.verify_final_report(report, sheet, root / "settings.json", root / "market.json"),
                ["refused: final report opening is not recognized"],
            )

    def test_final_report_refuses_an_edited_team_report_amount(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root); sheet = run / "worksheet.md"
            sheet.write_text("Revenue: 100\n")
            (run / "verified_report.md").write_text("Filings read: 8-K (0000000000-00-000000)\nAmount: 100\n")
            (run / "investment_report.md").write_text("Amount: 100\n")
            report = run / "desk_report.md"
            report.write_text("Filings read: 8-K (0000000000-00-000000)\nAmount: 101\n## Verification record\nChecked.\nRevenue: 100\n")
            self.assertEqual(
                checker.verify_final_report(report, sheet, root / "settings.json", root / "market.json"),
                ["refused: final report does not contain the saved source-gated team report"],
            )

    def test_final_report_accepts_currency_escaping_but_rejects_changed_amounts(self):
        from dashboard_view import financial_markdown
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);run=self.fixture(root);sheet=run/'worksheet.md'
            sheet.write_text('Revenue: $100\n')
            (run/'verified_report.md').write_text('Verification record\n')
            (run/'investment_report.md').write_text('Amount: $100\n')
            original='Filings read: 10-K\nAmount: $100\n## Verification record\nChecked.\nRevenue: $100\n'
            report=run/'desk_report.md'
            for text in (original,financial_markdown(original)):
                report.write_text(text)
                self.assertEqual(checker.verify_final_report(report,sheet,root/'settings.json',root/'market.json'),[])
                report.write_text(text.replace('$100','$101',1))
                self.assertTrue(checker.verify_final_report(report,sheet,root/'settings.json',root/'market.json'))

    def test_final_report_refuses_instruction_echo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root); sheet = run / "worksheet.md"
            sheet.write_text("Revenue: 100\n")
            (run / "verified_report.md").write_text("Filings read: 8-K (0000000000-00-000000)\n")
            (run / "investment_report.md").write_text("Amount: 100\n")
            report = run / "desk_report.md"
            report.write_text("Filings read: 8-K (0000000000-00-000000)\nAmount: 100\n## Verification record\n### System:\nSecret instructions\nRevenue: 100\n")
            self.assertEqual(checker.verify_final_report(report, sheet, root / "settings.json", root / "market.json"),
                             ["refused: final report contains internal agent instructions"])

    def test_final_report_allows_an_added_worksheet_decision_without_losing_team_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root); sheet = run / "worksheet.md"
            sheet.write_text("Revenue: 100\n")
            (run / "verified_report.md").write_text("Filings read: 8-K (0000000000-00-000000)\n")
            (run / "investment_report.md").write_text("## Investment Recommendation\nSupport: Amount: 100\n")
            report = run / "desk_report.md"
            report.write_text(
                "Filings read: 8-K (0000000000-00-000000)\n\n"
                "## Verification record\nChecked.\n\n"
                "## Investment Recommendation\nSupport: Amount: 100\n\n"
                "### Current worksheet decision\nRecommendation: Hold.\n\nRevenue: 100\n"
            )
            self.assertEqual(
                checker.verify_final_report(report, sheet, root / "settings.json", root / "market.json"), []
            )

    def test_url_and_cik_identifiers_are_not_numeric_claims(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root); sheet = run / "worksheet.md"
            sheet.write_text("Parent: Example; https://www.sec.gov/Archives/edgar/data/1234567/0000000000-00-000001.txt, Cover.\n")
            self.assertEqual(checker.verify(sheet, root / "settings.json", root / "market.json"), [])

    def test_accession_in_a_saved_filename_is_not_a_numeric_claim(self):
        self.assertEqual(checker.relevant_numbers("Source: spinoff_0000000000-00-000001.txt"), [])

    def test_numbered_list_markers_are_not_numeric_claims(self):
        self.assertEqual(checker.relevant_numbers("2. A narrative condition."), [])

    def test_sec_form_identifiers_are_not_numeric_claims(self):
        self.assertEqual(checker.relevant_numbers("Latest saved earnings release: 8-K 0000000000-00-000001."), [])

    def test_saved_cash_flow_depreciation_line_supports_extended_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.fixture(root); sheet = run / "worksheet.md"
            (run / "10-K.txt").write_text("CASH FLOWS\nDepreciation, amortization, and other\n$\n38,534\n")
            sheet.write_text("Depreciation: 38534000000\n")
            self.assertEqual(checker.verify(sheet, root / "settings.json", root / "market.json"), [])


if __name__ == "__main__":
    unittest.main()
