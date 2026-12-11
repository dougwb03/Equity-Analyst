import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from dashboard_view import dashboard_data, financial_statement, quarterly_income, money, price_rows, price_window, safe_error, scenario_cards, investment_snapshot

ROOT = Path(__file__).resolve().parents[1]


class DashboardDataTests(unittest.TestCase):
    def test_annual_release_profile_uses_reconciled_current_and_prior(self):
        from dashboard_view import latest_release_profile
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            concepts = {}
            for key, val in [('total_revenue', 100), ('net_income', 20), ('cash_from_operations', 30), ('capex', 5), ('stock_compensation', 2)]:
                concepts[key] = {'tag': key, 'current': {'start':'2024-01-01', 'end':'2024-12-31', 'val':val}}
            (run/'facts.json').write_text(json.dumps({'concepts':concepts}))
            annual = {'period_kind':'annual', 'period_end':'2025-12-31', 'prior_period_end':'2024-12-31',
                      'total_revenue':[120,100], 'net_income':[25,20], 'cash_from_operations':[35,30], 'capex':[6,5], 'stock_compensation':[3,2]}
            (run/'forecast_valuation.json').write_text(json.dumps({'status':'computed', 'interim_evidence':annual}))
            self.assertEqual(latest_release_profile(run)['revenue'], 120)
            self.assertEqual(latest_release_profile(run)['free_cash_flow_proxy'], 29)
            rows = financial_statement(run, 'Income Statement')
            self.assertEqual([r['Value'] for r in rows if r['Line item'] == 'Revenue'], [120, 100])
            annual['total_revenue'][1] = 99
            (run/'forecast_valuation.json').write_text(json.dumps({'status':'computed', 'interim_evidence':annual}))
            self.assertEqual(latest_release_profile(run), {})

    def test_scenario_cards_use_saved_conditions_and_only_matching_values(self):
        run=ROOT/'runs/LULU_2026-12-09_15-36-14_EST'
        data=dashboard_data(run,run/'final_desk_report.md')
        cards=scenario_cards(data,run)
        self.assertEqual([card['label'] for card in cards],['Bull','Base','Bear'])
        self.assertTrue(any('3.030 billion' in item for item in cards[0]['conditions']))
        self.assertTrue(all(card['value'] is None for card in cards))
        snapshot=investment_snapshot(data,run)
        self.assertTrue(any('decreased 9%' in risk for risk in snapshot['risks']))
        self.assertTrue(snapshot['monitors'])

    def test_scenario_values_require_the_selected_worksheet_range(self):
        data={'thesis':'| Revenue trend | baseline | Above baseline | Below baseline | source |',
              'annual':{},'forecast':{'status':'computed','model':'owner_earnings_scenarios','low':10.,'mid':20.,'high':30.},
              'worksheet':'- Owner-earnings forecast: evidence.\n- Low value per share: 10.0000; mid value per share: 20.0000; high value per share: 30.0000.'}
        with tempfile.TemporaryDirectory() as directory:
            cards=scenario_cards(data,Path(directory))
            self.assertEqual([card['value'] for card in cards],['$30.00','$20.00','$10.00'])
            data['thesis']=r'| Revenue trend | \$10 baseline | Above \$10 | Below \$10 | source |'
            self.assertIn('$10',scenario_cards(data,Path(directory))[0]['conditions'][0])
            self.assertNotIn('\\',scenario_cards(data,Path(directory))[0]['conditions'][0])
            data['worksheet']='unrelated worksheet'
            self.assertTrue(all(card['value'] is None for card in scenario_cards(data,Path(directory))))
            self.assertEqual(scenario_cards({'annual':{},'forecast':{},'thesis':''},Path(directory)),[])
            self.assertEqual(investment_snapshot({'annual':{},'forecast':{},'thesis':''},Path(directory)),
                             {'strengths':[],'risks':[],'monitors':[]})

    def test_statement_rows_reconcile_to_saved_xbrl_and_do_not_fill_missing(self):
        run = ROOT / 'runs/LULU_2026-12-09_13-36-03_EST'
        if not run.exists():
            self.skipTest('Saved LULU evidence is not present')
        rows = financial_statement(run, 'Income Statement')
        source = json.loads((run / 'facts.json').read_text())['concepts']['total_revenue']['current']
        row = next(r for r in rows if r['Line item'] == 'Revenue' and r['Period end'] == source['end'])
        self.assertEqual(row['Value'], source['val'])
        self.assertIn(source['accn'], row['Source'])
        balance = financial_statement(run, 'Balance Sheet')
        self.assertFalse(any(r['Line item'] == 'Cash and equivalents' for r in balance))
        self.assertTrue(quarterly_income(run))
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(financial_statement(Path(directory), 'Balance Sheet'), [])
            self.assertEqual(quarterly_income(Path(directory)), [])

    def test_saved_companies_use_worksheet_decision(self):
        for symbol in ('KO', 'LULU', 'SNOW'):
            with self.subTest(symbol=symbol):
                run = ROOT / 'runs' / f'{symbol}_2026-12-09_10-18-35_EST'
                if not run.exists():
                    self.skipTest('Saved company evidence is not present')
                result = dashboard_data(run)
                self.assertEqual(result['recommendation'], 'Hold')
                self.assertIn('valuation', result['rationale'].lower())
                self.assertTrue(price_rows(result['market']))
                if symbol == 'KO':
                    self.assertEqual(result['forecast']['status'], 'computed')
                else:
                    self.assertEqual(result['forecast']['status'], 'not computed')
                    self.assertTrue(result['forecast']['reason'])

    def test_missing_or_invalid_artifacts_and_prices(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            (run / 'market_data.json').write_text('{invalid')
            data = dashboard_data(run)
            self.assertIsNone(data['recommendation'])
            self.assertEqual(data['market'], {})
            self.assertEqual(price_rows({'rows': [{'date':'2026-01-01','close':float('nan')}, {'date':'bad','close':1}]}), [])
            self.assertEqual(money(None), 'Not available')
            self.assertIn('incomplete', safe_error('verification'))
            self.assertNotIn('Traceback', safe_error('verification'))

    def test_price_windows_use_saved_dates_and_filter_invalid_values(self):
        rows = price_rows({'rows': [{'date':'2026-02-01','close':12,'volume':100}, {'date':'2026-01-01','close':10,'volume':50}, {'date':'2026-01-15','close':-1}]})
        self.assertEqual(len(rows), 2)
        self.assertEqual(len(price_window(rows, 31)), 2)
        self.assertEqual(len(price_window(rows, 30)), 1)


class DashboardStreamlitTests(unittest.TestCase):
    def test_guidance_controls_render_saved_ranges_actuals_and_sources(self):
        try:
            from streamlit.testing.v1 import AppTest
        except ImportError:
            self.skipTest('Streamlit is not installed')
        app=AppTest.from_file(str(ROOT/'app.py'), default_timeout=40).run()
        for name in ('LULU_2026-12-09_17-46-00_EST', 'SNOW_2026-12-09_10-18-35_EST', 'NVDA_2026-12-10_13-47-51_EST'):
            run=ROOT/'runs'/name
            if not run.exists(): self.skipTest('Saved filing packet is unavailable')
            app.session_state['last_report']=str(run/'final_desk_report.md')
            with patch('subprocess.Popen', side_effect=AssertionError('Interactions must not rerun the desk')):
                app.run()
                self.assertFalse(app.exception)
                metric=next(x for x in app.selectbox if x.label=='Guidance metric')
                period=next(x for x in app.selectbox if x.label=='Forecast period and basis')
                self.assertTrue(metric.options)
                self.assertTrue(period.options)
                specs=[json.loads(chart.proto.spec) for chart in app.get('vega_lite_chart')]
                self.assertTrue(any(any(layer.get('mark',{}).get('type')=='rule' for layer in spec.get('layer',[])) for spec in specs))
                self.assertTrue(any(x.label=='Download selected guidance (CSV)' for x in app.get('download_button')))
                self.assertTrue(any(x.label=='Download source filing' for x in app.get('download_button')))
                if name.startswith('LULU'):
                    metric.select('net revenue').run()
                    period=next(x for x in app.selectbox if x.label=='Forecast period and basis')
                    option=next(x for x in period.options if x.startswith('third quarter of 2026'))
                    period.select(option).run()
                    self.assertFalse(app.exception)
                    specs=[json.loads(chart.proto.spec) for chart in app.get('vega_lite_chart')]
                    self.assertTrue(any(any(layer.get('mark',{}).get('shape')=='diamond' for layer in spec.get('layer',[])) for spec in specs))

    def test_startup_failure_is_readable_and_does_not_create_a_result(self):
        try:
            from streamlit.testing.v1 import AppTest
        except ImportError:
            self.skipTest('Streamlit is not installed')
        app = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=30).run()
        app.text_input[0].set_value('KO')
        with patch('subprocess.Popen', side_effect=OSError('private technical detail')):
            app.button(key='FormSubmitter:run_desk-Run desk').click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any('startup' in item.value and 'incomplete' in item.value for item in app.error))
        self.assertFalse(any('private technical detail' in item.value for item in app.error))
        self.assertFalse(any(item.label == 'Worksheet recommendation' for item in app.metric))

    def test_saved_runs_and_chart_interaction_preserve_selection(self):
        try:
            from streamlit.testing.v1 import AppTest
        except ImportError:
            self.skipTest('Streamlit is not installed')
        app = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertEqual([tab.label for tab in app.tabs], ['Dashboard', 'Report Summary', 'Final Desk Report', 'Client Brief', 'Unique Features', 'Financial Statements'])
        for run_name in ('KO_2026-12-09_10-18-35_EST', 'LULU_2026-12-09_13-36-03_EST', 'SNOW_2026-12-09_10-18-35_EST'):
            run = ROOT / 'runs' / run_name
            if not run.exists():
                self.skipTest('Saved company evidence is not present')
            report = str(run / 'final_desk_report.md')
            app.session_state['last_report'] = report
            with patch('subprocess.Popen', side_effect=AssertionError('Desk must not rerun on interaction')):
                app.run()
                self.assertFalse(app.exception)
                self.assertEqual(next(m.value for m in app.metric if m.label == 'Worksheet recommendation'), 'HOLD')
                app.radio[0].set_value('1M').run()
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state['last_report'], report)
                next(x for x in app.selectbox if x.label == 'Statement').select('Balance Sheet').run()
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state['last_report'], report)
                trends = [x for x in app.selectbox if x.label == 'Trend line item']
                if trends:
                    trends[0].select(trends[0].options[-1]).run()
                    self.assertFalse(app.exception)
                    self.assertEqual(app.session_state['last_report'], report)
                next(x for x in app.selectbox if x.label == 'Statement').select('Income Statement').run()
                next(x for x in app.radio if x.label == 'Reporting period').set_value('Quarterly').run()
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state['last_report'], report)
                self.assertTrue(any(x.label == 'Download Markdown report' for x in app.get('download_button')))
                self.assertTrue(any(x.label == 'Download client brief (HTML)' for x in app.get('download_button')))
                self.assertTrue(any(x.label == 'Download report summary (Markdown)' for x in app.get('download_button')))
                rendered = '\n'.join(str(x.value) for x in app.markdown)
                self.assertNotIn('## Identity', rendered)
                self.assertNotIn('### System:', rendered)


if __name__ == '__main__':
    unittest.main()
