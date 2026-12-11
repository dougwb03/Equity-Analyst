import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


MODULE = Path(__file__).parents[1] / "scripts" / "guidance_monitor.py"
SPEC = importlib.util.spec_from_file_location("guidance_monitor", MODULE)
guidance = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guidance)


class GuidanceMonitorTests(unittest.TestCase):
    def test_narrative_fiscal_year_growth_requires_matching_full_year_heading(self):
        line = 'Net sales for FY27 are expected to grow 4.9% to 5.2%, all in constant currency.'
        rows = guidance.structured_guidance(line + '\nFiscal year 2027\n', 'saved')
        self.assertEqual([(r['period'], r['metric'], r['target'], r['basis']) for r in rows],
                         [('Fiscal year 2027', 'Net sales growth', '4.9% to 5.2%', 'constant currency')])
        self.assertEqual(guidance.structured_guidance(line + '\nFiscal year 2026\n', 'saved'), [])

    def test_business_outlook_preserves_quarter_and_accounting_basis(self):
        text = ('First Quarter Fiscal Year 2027 Business Outlook\n'
                '•\nFirst quarter revenue guidance of approximately $38.7 billion;\n'
                '•\nFirst quarter non-GAAP operating income guidance of approximately 66 percent of projected revenue.\n'
                'Quarterly Dividends\nDividend of $1 per share.\n')
        rows = guidance.structured_guidance(text, 'saved')
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]['period'], 'First Quarter Fiscal Year 2027')
        self.assertEqual(rows[0]['target'], 'approximately $38.7 billion')
        self.assertEqual(rows[1]['basis'], 'non-GAAP')

    def test_quarter_outlook_retains_percentage_tolerance_and_period(self):
        text = ("Outlook\nThe company's outlook for the fourth quarter of fiscal 2027, which includes an additional week, is as follows:\n"
                "Revenue is expected to be $130.0 billion, plus or minus 3%.\n")
        rows = guidance.structured_guidance(text, 'saved')
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row['period'], 'fourth quarter of fiscal 2027')
        self.assertEqual(row['target'], '$130.0 billion, plus or minus 3%')
        self.assertEqual(row['units'], '$ billion')
        self.assertIsNone(guidance._range(row))  # Never treat 3% as an absolute revenue bound.

    def test_saved_quarter_outlook_preserves_revenue_tolerance(self):
        run = Path(__file__).parents[1] / 'runs/NVDA_2026-12-10_11-16-07_EST'
        if not run.exists():
            self.skipTest('Saved filing evidence unavailable')
        rows = guidance.structured_guidance((run / '8-K_exhibit_99_1.txt').read_text(), 'saved')
        row = next(row for row in rows if row['metric'].lower() == 'revenue')
        self.assertEqual(row['period'], 'fourth quarter of fiscal 2027')
        self.assertEqual(row['target'], '$130.0 billion, plus or minus 3%')
        self.assertEqual(row['line'], '136')

    def test_saved_guidance_distinguishes_sales_range_and_annual_capex(self):
        run = Path(__file__).parents[1] / 'runs/AMZN_2026-12-09_21-17-27_EST'
        if not run.exists():
            self.skipTest('Saved release evidence unavailable')
        rows = guidance.structured_guidance((run / '8-K_exhibit_99_1.txt').read_text(), 'saved')
        sales = next(row for row in rows if row['metric'].lower() == 'net sales')
        self.assertEqual(sales['target'], 'between $240.0 billion and $247.0 billion')
        self.assertEqual(sales['period'], 'Fourth Quarter 2026')
        capex = next(row for row in rows if row['metric'].lower() == 'capital expenditures')
        self.assertEqual(capex['period'], 'Full year 2026')
        self.assertEqual(capex['target'], 'approximately $220 billion')
        self.assertFalse(any(row['target'] == '12%' for row in rows))

    def test_saved_tax_revision_is_not_a_negative_operating_signal(self):
        run=Path(__file__).parents[1]/'runs/KO_2026-12-09_19-15-34_EST'
        if not run.exists(): self.skipTest('Saved KO evidence unavailable')
        data=json.loads((run/'guidance_monitor.json').read_text())
        action,signal=guidance.matched_guidance_summary(data)
        self.assertEqual(action,'financial assumption revised')
        self.assertIn('tax rate',signal.lower())
        self.assertIn('not a demand or operating outlook revision',signal)
        self.assertEqual(guidance.format_guidance_actual({'value':'1681700000.0','units':'USD'}),'$1.68 billion')
        self.assertEqual(guidance.format_guidance_actual({'value':'1.74','units':'USD per diluted share'}),'$1.74 per diluted share')

    def test_current_matched_guidance_overrides_neutral_text_signal(self):
        run = Path(__file__).parents[1] / 'runs/LULU_2026-12-09_17-46-00_EST'
        if not run.exists():
            self.skipTest('Saved LULU evidence is unavailable')
        data = json.loads((run / 'guidance_monitor.json').read_text())
        action, signal = guidance.matched_guidance_summary(data)
        self.assertEqual(action, 'lowered, reduced, or withdrawn')
        self.assertIn('2026', signal)
        self.assertIn('cut', signal)
        self.assertIn('exceeded', signal)
        self.assertNotIn('neutral disclosure context', guidance.render(data))

    def test_detects_filing_disclosed_guidance_without_treating_it_as_a_result(self):
        text = "Management expects revenue to grow next quarter. Other discussion follows."
        excerpts = guidance.guidance_excerpts(text)
        self.assertEqual(len(excerpts), 1)
        self.assertIn("expects revenue", excerpts[0])

    def test_no_guidance_disclosure_stays_blank_and_does_not_fail(self):
        self.assertEqual(guidance.guidance_excerpts("This release reports historical results."), [])

    def test_extracts_only_an_explicit_result_against_guidance_midpoint(self):
        text = "Net revenue was $20 million above the mid-point of the Company's guidance provided last quarter."
        excerpts = guidance.result_vs_guidance_excerpts(text)
        self.assertEqual(len(excerpts), 1)
        self.assertIn("above the mid-point", excerpts[0])

    def test_render_marks_credibility_not_established_without_a_safe_matched_pair(self):
        result = {
            "current_accession": "0000000000-00-000001",
            "current_guidance_excerpts": [],
            "result_vs_guidance": [],
            "history": [],
            "errors": ["history unavailable"],
        }
        report = guidance.render(result)
        self.assertIn("Credibility conclusion: not established", report)
        self.assertIn("history unavailable", report)

    def test_classifies_guidance_when_the_outlook_precedes_the_action(self):
        action, signal = guidance.guidance_signal("Fiscal 2027 outlook was raised following strong demand.")
        self.assertEqual(action, "raised or increased")
        self.assertIn("explicitly raised", signal)

    def test_outlook_preserves_guidance_and_stops_before_reconciliation(self):
        text = "Financial Outlook:\nFor the next year:\nNon-GAAP margin 15%.\nA reconciliation of GAAP guidance is unavailable.\nOther text."
        block = guidance.outlook_block(text)
        self.assertIn("Non-GAAP margin 15%", block)
        self.assertNotIn("Other text", block)

    def test_explicit_up_from_previous_guidance(self):
        action, _ = guidance.guidance_signal("Revenue is $6232 million, up from previous guidance of $6070 million.")
        self.assertEqual(action, "raised or increased")

    def test_mixed_guidance_is_not_classified_as_only_raised(self):
        action, _ = guidance.guidance_signal("The company raised revenue guidance and lowered margin guidance.")
        self.assertEqual(action, "mixed changes")

    def test_updated_guidance_is_not_automatically_a_raise(self):
        action, _ = guidance.guidance_signal("The company updated its guidance for the year.")
        self.assertEqual(action, "disclosed without a safely classified change")

    def test_below_guidance_is_cautionary(self):
        report = guidance.render({"result_vs_guidance": ["Revenue was below the midpoint of guidance"], "history": []})
        self.assertIn("cautionary operating context", report)

    def test_classifies_revised_outlook_with_a_stated_decline(self):
        text = "The company provided its revised full-year outlook. It now expects revenue to decline in the fiscal year."
        action, signal = guidance.guidance_signal(text)
        self.assertEqual(action, "revised outlook with stated decline")
        self.assertIn("stated decline", signal)


class StructuredGuidanceTests(unittest.TestCase):
    def test_saved_current_releases_keep_metric_period_range_and_basis(self):
        root = Path(__file__).resolve().parents[1] / 'runs'
        cases = {
            'LULU': [('fourth quarter of 2026', 'net revenue', '$3.030 billion to $3.130 billion', '$ billion', 'not explicitly stated'),
                     ('2026', 'Diluted earnings per share', '$9.34 to $9.59', '$ per diluted share', 'not explicitly stated')],
            'KO': [('Full Year 2026', 'Organic revenues (non-GAAP)', 'At least 5% growth', 'percent', 'non-GAAP'),
                   ('Full Year 2026', 'Underlying effective tax rate (non-GAAP)', '19.7%', 'percent', 'non-GAAP')],
            'SNOW': [('fourth quarter of fiscal 2027', 'Product revenue', '$1,719 million to $1,724 million', '$ million', 'not explicitly stated'),
                     ('full-year of fiscal 2027', 'Non-GAAP operating margin', '15.0%', 'percent', 'non-GAAP')],
        }
        for ticker, expected in cases.items():
            path = root / f'{ticker}_2026-12-09_10-18-35_EST' / '8-K_exhibit_99_1.txt'
            rows = guidance.structured_guidance(path.read_text(), 'test-accession')
            actual = [(r['period'], r['metric'], r['target'], r['units'], r['basis']) for r in rows]
            for item in expected:
                self.assertIn(item, actual, ticker)
            self.assertTrue(all(r['accession'] == 'test-accession' and int(r['line']) > 0 for r in rows))
            if ticker == 'LULU':
                self.assertTrue(any(r['period'] == '2026' and r['target'] == '$9.56 to $9.78' and r['basis'] == 'adjusted (exclusion stated)' for r in rows))
            if ticker == 'KO':
                monitors = guidance.investor_monitors(rows)
                self.assertTrue(any('Organic revenues' in m and 'At least 5% growth' in m for m in monitors))
                self.assertTrue(any('Free cash flow' in m and '$13.0 billion' in m for m in monitors))

    def test_saved_history_is_extracted_without_comparing_periods(self):
        root = Path(__file__).resolve().parents[1] / 'runs'
        snow = root/'SNOW_2026-12-09_10-18-35_EST/guidance_history/0001640147-26-000033_99_1.txt'
        rows = guidance.structured_guidance(snow.read_text(), '0001640147-26-000033', 'guidance_history/'+snow.name)
        self.assertTrue(any(r['period'] == 'full-year of fiscal 2027' and r['metric'] == 'Non-GAAP operating margin' and r['target'] == '14.5%' for r in rows))
        self.assertTrue(all(r['source_file'].startswith('guidance_history/') for r in rows))
        lulu = root/'LULU_2026-12-09_10-18-35_EST/guidance_history/0001397187-26-000126_99_1.txt'
        previous = guidance.structured_guidance(lulu.read_text(), '0001397187-26-000126')
        self.assertTrue(any(r['period'] == '2026' and r['target'] == '$10.350 billion to $10.500 billion' for r in previous))
        ko = root/'KO_2026-12-09_10-18-35_EST/guidance_history/0001628280-25-045577_99_1.txt'
        ko_rows = guidance.structured_guidance(ko.read_text(), '0001628280-25-045577')
        self.assertTrue(any(r['metric'] == 'underlying effective tax rate (non-GAAP)' and r['target'] == '20.7%' for r in ko_rows))
        self.assertFalse(any(r['metric'].lower() == 'revenue' and r['target'] == '20.8%' for r in ko_rows))
        ambiguous = root/'SNOW_2026-12-09_10-18-35_EST/guidance_history/0001640147-25-000207_99_1.txt'
        self.assertEqual(guidance.structured_guidance(ambiguous.read_text(), ambiguous.stem), [])

    def test_production_build_renders_current_and_historical_rows(self):
        source = Path(__file__).resolve().parents[1]/'runs/LULU_2026-12-09_10-18-35_EST'
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            for name in ('8-K_exhibit_99_1.txt','02_step_2_output.json','run_manifest.json'):
                shutil.copy2(source/name, run/name)
            history_file = source/'guidance_history/0001397187-26-000126_99_1.txt'
            accession = '0001397187-26-000126'
            historical = [{'accession':accession,'guidance_excerpts':['saved'],
                           'guidance_rows':guidance.structured_guidance(history_file.read_text(), accession, 'guidance_history/'+history_file.name)}]
            with patch.object(guidance.sec, 'EdgarClient'), patch.object(guidance, 'historic_earnings_releases', return_value=(historical, [])):
                result, report = guidance.build(run)
            self.assertTrue(any(r['target'] == '$10.260 billion to $10.360 billion' for r in result['guidance_rows']))
            self.assertIn('| Current | 2026 | net revenue | $10.260 billion to $10.360 billion |', report.read_text())
            self.assertIn('| Historical | third quarter of 2026 | net revenue | $2.290 billion to $2.320 billion |', report.read_text())
            self.assertIn('Current and historical disclosures are listed separately', report.read_text())
            self.assertEqual(json.loads((run/'guidance_monitor.json').read_text())['guidance_rows'], result['guidance_rows'])

    def test_actual_results_and_analyst_estimates_are_not_targets(self):
        text = ('2026 Outlook\nFor 2026, the company expects net revenue of $10 billion.\n'
                'Analysts expect revenue of $99 billion.\nReported revenue was $88 billion.\nConference Call\n')
        rows = guidance.structured_guidance(text, 'x')
        self.assertEqual([(r['metric'],r['target']) for r in rows], [('net revenue','$10 billion')])

    def test_dashed_range_is_kept_intact(self):
        text = 'Financial Outlook:\nFor the first quarter of fiscal 2027, the company expects:\n•\nProduct revenue of $1,262 - $1,267 million\nConference Call\n'
        rows = guidance.structured_guidance(text, 'x')
        self.assertEqual(rows[0]['target'], '$1,262 - $1,267 million')
        self.assertEqual(rows[0]['units'], '$ million')

    def test_history_excludes_filings_on_or_after_release_day(self):
        filings = [guidance.sec.Filing('8-K', 'earlier', '2026-09-01', 'a.htm', '2026-09-01'),
                   guidance.sec.Filing('8-K', 'same_day', '2026-12-08', 'b.htm', '2026-12-08'),
                   guidance.sec.Filing('8-K', 'later', '2026-12-09', 'c.htm', '2026-12-09')]
        class Client:
            def get(self, url):
                return type('Response', (), {'content': b'<html>Item 2.02</html>'})()
        with tempfile.TemporaryDirectory() as tmp, patch.object(guidance.sec, 'submissions', return_value=filings), \
             patch.object(guidance.sec, 'filing_url', return_value='filing'), \
             patch.object(guidance.sec, 'exhibit_99_1_url', return_value='exhibit'), \
             patch.object(guidance.time, 'sleep'):
            history, errors = guidance.historic_earnings_releases(Client(), '1', 'current', Path(tmp), cutoff_date='2026-12-08')
        self.assertEqual([item['accession'] for item in history], ['earlier'])
        self.assertEqual(errors, [])

    def test_table_keeps_period_basis_and_previous_target(self):
        text = ('Financial Outlook:\nFor the full-year of fiscal 2027, the company expects:\n•\n'
                'Product revenue of $6,232 million, up from previous guidance of $6,070 million\n•\n'
                'Non-GAAP operating margin\n(2)\nof 15.0%, up from previous guidance of 14.5%\n'
                'A reconciliation of GAAP guidance is unavailable.')
        rows = guidance.guidance_rows(text)
        self.assertEqual(len(rows), 2)
        self.assertIn('full-year', rows[0]['period'])
        self.assertIn('$6,232 million', rows[0]['disclosure'])
        self.assertIn('Non-GAAP', rows[1]['disclosure'])
        self.assertIn('14.5%', rows[1]['disclosure'])

    def test_period_heading_and_middle_dot_bullets(self):
        text = "Fourth Quarter of Fiscal 2027 Financial Outlook\n·\nNet revenue is expected to be $3.9 billion.\nConference Call\nOther text."
        rows = guidance.guidance_rows(text)
        self.assertEqual(len(rows), 1)
        self.assertIn("Fourth Quarter", rows[0]["period"])
        self.assertIn("$3.9 billion", rows[0]["disclosure"])

    def test_guidance_bullets_can_carry_own_period(self):
        text = "Guidance\n•\nRaises full year FY27 revenue guidance to $46 billion.\nConference Call\n"
        rows = guidance.guidance_rows(text)
        self.assertEqual(len(rows), 1)
        self.assertIn("FY27", rows[0]["disclosure"])

    def test_previous_target_is_used_only_when_explicitly_linked(self):
        current, prior, change = guidance.target_comparison("Revenue of $6,232 million, up from previous guidance of $6,070 million, or 36% growth")
        self.assertIn("$6,232 million", current)
        self.assertEqual(prior, "$6,070 million")
        self.assertEqual(change, "raised")
        self.assertEqual(guidance.target_comparison("Revenue of $100 million")[1], "not stated")

    def test_monitor_selects_disclosed_metrics_not_generic_thresholds(self):
        rows = [{"period": "FY27", "disclosure": "Product revenue $6 billion"},
                {"period": "FY27", "disclosure": "Non-GAAP operating margin 15%"}]
        monitors = guidance.investor_monitors(rows)
        self.assertTrue(any("revenue" in item.lower() for item in monitors))
        self.assertTrue(any("margin" in item.lower() for item in monitors))
        self.assertTrue(all("FY27" in item for item in monitors))

    def test_quote_requires_attribution_and_exact_saved_text(self):
        text = '“We are expanding capacity,” said Jane Smith, Chief Executive Officer.\n“Our demand rose.”'
        quotes = guidance.management_quotes(text)
        self.assertEqual(len(quotes), 1)
        self.assertEqual(quotes[0]['quote'], 'We are expanding capacity,')
        self.assertIn('Jane Smith', quotes[0]['speaker'])


class GuidanceComparisonTests(unittest.TestCase):
    def guidance(self):
        return {'period':'third quarter of 2026','metric':'net revenue','target':'$2.290 billion to $2.320 billion',
                'units':'$ billion','basis':'not explicitly stated','filed':'2026-09-03',
                'source_file':'guidance_history/prior.txt','accession':'prior','line':'1'}

    def actual(self):
        return {'metric':'net revenue','year':2026,'quarter':3,'value':'2343394000','rounding':'500',
                'units':'USD','basis':'unadjusted; guidance basis not explicitly labelled','filed':'2026-12-08',
                'source_file':'8-K_exhibit_99_1.txt','accession':'actual','line':'1'}

    def test_delivery_range_and_essential_match_dimensions(self):
        row, actual = self.guidance(), self.actual()
        for value, expected in [('2343394000','exceeded'), ('2300000000','met'), ('2200000000','missed')]:
            self.assertEqual(guidance.compare_delivery([row],[{**actual,'value':value}],100,'2026-03-17')[0]['outcome'], expected)
        for changed in ({'quarter':2}, {'year':2025}, {'metric':'product revenue'}, {'units':'CAD'},
                        {'basis':'non-GAAP'}, {'filed':'2026-09-03'}, {'value':'2320000100'}):
            self.assertEqual(guidance.compare_delivery([row],[{**actual,**changed}],100,'2026-03-17'), [])
        boundary = guidance.compare_delivery([row],[{**actual,'value':'2320000000'}],100,'2026-03-17')[0]
        self.assertEqual(boundary['outcome'], 'met')
        self.assertTrue(boundary['rounding_boundary'])
        self.assertEqual(guidance.compare_delivery([row],[actual],None,'2026-03-17'), [])
        self.assertEqual(guidance.compare_delivery([row],[actual],100,'2026-10-01'), [])
        duplicate = {**row,'accession':'other'}
        self.assertEqual(guidance.compare_delivery([row,duplicate],[actual],100,'2026-03-17'), [])

    def test_revisions_require_like_for_like_and_dated_sources(self):
        first = self.guidance()
        later = {**first,'filed':'2026-10-01','accession':'later','target':'$2.300 billion to $2.330 billion'}
        self.assertEqual(guidance.guidance_revisions([first,later],1,'2026-03-17')[0]['change'], 'raised')
        self.assertEqual(guidance.guidance_revisions([first,{**later,'target':first['target']}],1,'2026-03-17')[0]['change'], 'reaffirmed')
        self.assertEqual(guidance.guidance_revisions([first,{**later,'target':'$2.200 billion to $2.300 billion'}],1,'2026-03-17')[0]['change'], 'cut')
        for changed in ({'period':'fourth quarter of 2026'}, {'basis':'non-GAAP'}, {'units':'$ million'},
                        {'target':'approximately $2.3 billion'}, {'filed':'2026-09-03'}):
            self.assertEqual(guidance.guidance_revisions([first,{**later,**changed}],1,'2026-03-17'), [])

    def test_saved_releases_run_through_production_build_offline(self):
        root = Path(__file__).resolve().parents[1] / 'runs'
        for ticker, delivery_count, revision_count in [('KO',1,8),('LULU',6,6),('SNOW',4,9)]:
            source = root / f'{ticker}_2026-12-09_10-18-35_EST'
            saved = json.loads((source/'guidance_monitor.json').read_text())
            with tempfile.TemporaryDirectory() as tmp:
                run = Path(tmp); (run/'guidance_history').mkdir()
                for name in ('8-K_exhibit_99_1.txt','02_step_2_output.json','run_manifest.json','10-K.txt'):
                    shutil.copy2(source/name,run/name)
                history = []
                for item in saved['history']:
                    path = source/'guidance_history'/item['path']
                    if not path.is_file(): continue
                    shutil.copy2(path,run/'guidance_history'/path.name)
                    entry = dict(item)
                    entry['guidance_rows'] = guidance.structured_guidance(path.read_text(), entry['accession'], 'guidance_history/'+path.name)
                    history.append(entry)
                with patch.object(guidance.sec,'EdgarClient'), patch.object(guidance,'historic_earnings_releases', return_value=(history,[])):
                    result, report = guidance.build(run)
                self.assertEqual(len(result['guidance_delivery']),delivery_count,ticker)
                self.assertEqual(len(result['guidance_revisions']),revision_count,ticker)
                if ticker == 'KO':
                    self.assertTrue(result['guidance_delivery'][0]['rounding_boundary'])
                    self.assertIn('underlying unrounded result could fall on either side',report.read_text())
                if ticker == 'LULU':
                    self.assertTrue(any('tariff refunds' in row['actual'].get('note','') for row in result['guidance_delivery']))
                if delivery_count:
                    self.assertIn('Comparable observations:',report.read_text())
                self.assertIn('Comparable guidance revisions',report.read_text())


if __name__ == "__main__":
    unittest.main()
