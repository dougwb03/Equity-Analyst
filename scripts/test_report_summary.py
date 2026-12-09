import json
import tempfile
import unittest
from pathlib import Path

from dashboard_view import dashboard_data, investment_factsheet, quarterly_income, report_summary, verification_rows_for_display, valuation_description

ROOT = Path(__file__).resolve().parents[1]


class ReportSummaryTests(unittest.TestCase):
    def test_valuation_description_requires_selected_worksheet_and_explains_method(self):
        forecast={'status':'computed','model':'owner_earnings_scenarios','low':10.,'mid':20.,'high':30.,
                  'discount_sensitivity':{'lower_rate':{'discount_rate':.09,'per_share':23.},'higher_rate':{'discount_rate':.11,'per_share':18.}}}
        worksheet=('- Owner-earnings forecast: test.\n- Low value per share: 10.0000; mid value per share: 20.0000; high value per share: 30.0000.\n'
                   '- Discount-rate sensitivity: 9.00% gives 23.0000 per share; 11.00% gives 18.0000 per share.\n')
        result=valuation_description({'forecast':forecast,'worksheet':worksheet})
        self.assertIn('not conventional free cash flow to equity',result)
        self.assertIn('no net new borrowing',result)
        self.assertIn('$23.00 and $18.00',result)
        self.assertEqual(valuation_description({'forecast':forecast,'worksheet':'other report'}),'')
        forecast['status']='not computed'
        self.assertEqual(valuation_description({'forecast':forecast,'worksheet':worksheet}),'')

    def test_saved_companies_keep_worksheet_decision_and_supported_sources(self):
        for name in ('KO_2026-12-09_10-18-35_EST', 'LULU_2026-12-09_13-52-23_EST', 'SNOW_2026-12-09_10-18-35_EST'):
            run = ROOT / 'runs' / name
            if not run.exists():
                self.skipTest('Saved run is unavailable')
            with self.subTest(run=name):
                data = dashboard_data(run)
                summary = report_summary(run)
                brief = investment_factsheet(run)
                self.assertIn('## Investment decision', summary)
                self.assertIn(data['recommendation'].upper(), summary)
                self.assertIn(data['rationale'], summary)
                self.assertIn(data['recommendation'].upper(), brief)
                self.assertIn('Annual financial profile', summary)
                self.assertIn('not intrinsic value or a validated price target', summary.lower())
                self.assertTrue(verification_rows_for_display(run))
                self.assertNotIn('## Identity', summary)
                if name.startswith('LULU'):
                    self.assertIn('lowered its full-year net revenue outlook', summary)
                    self.assertIn('Evidence in conflict', summary)
                    self.assertIn('Net revenue decreased 9%', summary)
                    self.assertIn('[8-K_exhibit_99_1.txt:L13]', brief)
                if name.startswith('SNOW'):
                    self.assertIn('Product revenue of $1.68', summary)
                    self.assertIn('-$1.33B', summary)

    def test_selected_report_uses_its_embedded_worksheet(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            (run / 'worksheet_2099.md').write_text('- **Recommendation: Sell.** Later worksheet.\n')
            report = run / 'final_desk_report.md'
            report.write_text('## Worksheet — sole authoritative client view\n\n- **Recommendation: Hold.** Saved decision.\n')
            self.assertEqual(dashboard_data(run, report)['recommendation'], 'Hold')
            self.assertIn('Saved decision.', report_summary(run, report))
            self.assertIn('HOLD', investment_factsheet(run, report))
            report.write_text('## Overview\nOld report without an embedded decision.\n')
            self.assertIsNone(dashboard_data(run, report)['recommendation'])
            self.assertNotIn('SELL', investment_factsheet(run, report))

    def test_missing_artifacts_do_not_invent_a_decision_or_zero_metrics(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            summary = report_summary(run)
            brief = investment_factsheet(run)
            self.assertIn('does not establish a recommendation', summary)
            self.assertIn('NOT ESTABLISHED', brief)
            self.assertNotIn('Annual financial profile', brief)
            self.assertNotIn('$0.00', brief)
            self.assertEqual(verification_rows_for_display(run), [])

    def test_null_quarterly_data_and_untrusted_name_are_safe(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            (run / 'guidance_monitor.json').write_text(json.dumps({'guidance_delivery': None}))
            (run / 'run_manifest.json').write_text(json.dumps({'company': '<script>alert(1)</script>'}))
            self.assertEqual(quarterly_income(run), [])
            brief = investment_factsheet(run)
            self.assertNotIn('<script>', brief)
            self.assertIn('&lt;script&gt;', brief)


if __name__ == '__main__':
    unittest.main()
