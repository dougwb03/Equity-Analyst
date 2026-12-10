import json
import re
import unittest
import tempfile
import shutil
import desk
from unittest.mock import patch
from pathlib import Path

import agent_team
from scripts.company_position import replace_sections

ROOT = Path(__file__).resolve().parents[1]


class CompanyPositionTests(unittest.TestCase):
    def test_saved_business_segments_and_funding_context_use_filing_evidence(self):
        from scripts.company_position import build
        cases = [('NVDA_2026-12-10_11-16-07_EST', 'Compute & Networking segment'),
                 ('COST_2026-12-10_11-19-49_EST', 'membership warehouses')]
        for name, phrase in cases:
            run = ROOT / 'runs' / name
            if not run.exists():
                self.skipTest('Saved evidence unavailable')
            with self.subTest(name=name):
                overview, market = build(run)
                self.assertIn(phrase, overview)
                self.assertIn('**Annual demand context:** Revenue increased', market)
                self.assertIn('does not establish successful expansion', market)
                self.assertIn('does not establish a lasting competitive advantage', market)
                facts = json.loads((run / 'facts.json').read_text())
                report = agent_team.source_gate('## Overview\n' + overview + '\n## Market Positioning and Growth Outlook\n' + market, run, facts)
                self.assertFalse([row for row in agent_team.verification_rows(report, run, facts) if row['mark'] != 'correct'])
        self.assertEqual(build(ROOT / 'runs' / cases[0][0])[0].count('The Compute & Networking segment includes'), 1)

    def test_diversified_saved_business_and_split_sales_are_supported(self):
        from scripts.company_position import build
        run = ROOT / 'runs/AMZN_2026-12-09_21-17-27_EST'
        if not run.exists():
            self.skipTest('Saved filing evidence unavailable')
        overview, market = build(run)
        for phrase in ('seller programs', 'online and physical stores', 'developers and enterprises', 'advertising services'):
            self.assertIn(phrase, overview.lower())
        self.assertIn('It increased 12% to $201.9 billion', overview)
        self.assertIn('AWS segment sales increased 39%', overview)
        self.assertIn('compare segment operating income and investment needs', overview)
        self.assertIn('Demand momentum: 4/5', market)
        facts = json.loads((run / 'facts.json').read_text())
        report = agent_team.source_gate('## Overview\n' + overview + '\n## Market Positioning and Growth Outlook\n' + market, run, facts)
        self.assertFalse([row for row in agent_team.verification_rows(report, run, facts) if row['mark'] != 'correct'])

    def test_business_and_sales_channel_are_selected_from_cited_filing_lines(self):
        from scripts.company_position import build
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / '10-K.txt').write_text('The Company designs, manufactures and markets devices and sells related services.\nThe Company’s customers are businesses and consumers. The Company sells its products directly to customers through its stores and sales force.\n')
            (run / '8-K_exhibit_99_1.txt').write_text('No comparable results.\n')
            overview, _ = build(run)
            self.assertIn('designs, manufactures and markets devices', overview)
            self.assertIn('sells its products directly to customers through its stores', overview)
            self.assertIn('file=10-K.txt|line=1', overview)
            self.assertIn('file=10-K.txt|line=2', overview)

    def test_product_list_is_not_duplicated_and_comparable_sales_is_not_total_revenue(self):
        from scripts.company_position import build
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / '10-K.txt').write_text('Our products include durable tools, useful devices, and related equipment.\n')
            (run / '8-K_exhibit_99_1.txt').write_text('Comparable sales increased 12% compared with the prior year.\n')
            overview, _ = build(run)
            self.assertEqual(overview.count('Our products include durable tools'), 1)
            self.assertIn('does not by itself establish total revenue growth', overview)

    def test_recent_revenue_requires_a_comparable_period_and_keeps_direction(self):
        from scripts.company_position import build
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / '8-K_exhibit_99_1.txt').write_text('Revenue was $50.0 billion and increased 19%\n')
            overview, market = build(run)
            self.assertNotIn('Revenue growth supports', overview)
            self.assertIn('Demand momentum: not scored', market)
            (run / '8-K_exhibit_99_1.txt').write_text('today announced financial results for its fiscal 2026 fourth quarter ended September 26, 2026. The Company posted quarterly revenue of $50.0 billion, down 12 percent year over year.\n')
            overview, market = build(run)
            self.assertIn('revenue decline', overview.lower())
            self.assertIn('Demand momentum: 2/5', market)
            self.assertNotIn('Revenue growth supports', overview)

    def test_saved_business_overviews_are_cited_and_numbers_verify(self):
        from scripts.company_position import build
        cases = [('MSFT_2026-12-09_20-01-55_EST', 'generate revenue'), ('AAPL_2026-12-09_20-04-11_EST', 'designs, manufactures'), ('CAT_2026-12-09_19-54-29_EST', 'manufacturer of')]
        for name, phrase in cases:
            run = ROOT / 'runs' / name
            if not run.exists(): self.skipTest('Saved evidence unavailable')
            with self.subTest(name=name):
                overview, market = build(run)
                self.assertIn(phrase, overview.lower())
                report = '## Overview\n' + overview + '\n## Market Positioning and Growth Outlook\n' + market
                facts = json.loads((run / 'facts.json').read_text())
                self.assertFalse([row for row in agent_team.verification_rows(report, run, facts) if row['mark'] != 'correct'])

    def test_saved_software_company_overview_has_business_revenue_and_recent_results(self):
        from scripts.company_position import build
        run=ROOT/'runs/ADBE_2026-12-09_15-42-17_EST'
        facts=json.loads((run/'facts.json').read_text())
        overview,market=build(run)
        self.assertIn('Annual filing, business model:',overview)
        self.assertIn('subscription revenue',overview)
        self.assertIn('Adobe Photoshop',overview)
        self.assertIn('$6.76 billion',overview)
        self.assertIn('13% year-over-year growth',overview)
        report=agent_team.source_gate('## Overview\n'+overview+'\n## Market Positioning and Growth Outlook\n'+market,run,facts)
        self.assertFalse([row for row in agent_team.verification_rows(report,run,facts) if row['mark']!='correct'])

    def test_saved_evidence_is_source_gated_and_has_one_demand_score(self):
        runs = {'KO': 'KO_2026-12-09_10-18-35_EST', 'LULU': 'LULU_2026-12-09_13-52-23_EST',
                'SNOW': 'SNOW_2026-12-09_10-18-35_EST'}
        for ticker, name in runs.items():
            with self.subTest(ticker=ticker):
                run = ROOT / 'runs' / name
                if not run.exists():
                    self.skipTest('Saved evidence is unavailable')
                facts = json.loads((run / 'facts.json').read_text())
                source = (run / 'investment_report.md').read_text()
                report = agent_team.source_gate(replace_sections(source, run), run, facts)
                sections = report.split('## Overview', 1)[1].split('## Valuation Insights', 1)[0]
                self.assertEqual(len(re.findall(r'\*\*Demand momentum:\s*[1-5]/5\*\*', sections)), 1)
                self.assertNotIn('the saved evidence does not establish the model', sections.lower())
                marks = agent_team.verification_rows('## Overview\n' + sections, run, facts)
                self.assertFalse([m for m in marks if m['mark'] != 'correct'])
                for name, line in re.findall(r'\[source: line\|file=([^|]+)\|line=(\d+)\]', sections):
                    saved = (run / name).read_text().splitlines()
                    self.assertLessEqual(int(line), len(saved))
                if ticker == 'LULU':
                    self.assertIn('Demand momentum: 2/5', sections)
                    self.assertIn('comparable sales decreased 13%', sections.lower())
                    self.assertIn('decline of 14% to 17%', sections)
                    self.assertIn('file=10-K.txt|line=1378', sections)
                    self.assertNotIn('file=8-K_exhibit_99_1.txt|line=1439', sections)
                    self.assertNotIn('Demand momentum: 4/5', sections)
                if ticker == 'SNOW':
                    self.assertIn('product revenue', sections.lower())
                    self.assertIn('Demand momentum: 4/5', sections)

    def test_client_brief_uses_source_gated_score(self):
        source = ROOT / 'runs' / 'LULU_2026-12-09_10-18-35_EST'
        if not source.exists():
            self.skipTest('Saved evidence is unavailable')
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            for name in ('10-K.txt', '8-K_exhibit_99_1.txt', 'facts.json'):
                shutil.copy(source / name, run / name)
            facts = json.loads((run / 'facts.json').read_text())
            report = replace_sections((source / 'investment_report.md').read_text(), run)
            report = agent_team.source_gate(report, run, facts)
            (run / 'investment_report.md').write_text(report)
            brief = desk.write_client_brief(run, 'LULU', '- **Recommendation: Hold.** Evidence is limited.', '').read_text()
            self.assertIn('Demand momentum: 2/5', brief)
            self.assertIn('Source: 8-K_exhibit_99_1.txt, line 19', brief)
            self.assertIn('decline of 14% to 17%', brief)
            self.assertNotIn('Demand momentum: 4/5', brief)

    def test_latest_saved_guidance_and_scores_are_verified(self):
        cases = {'KO_2026-12-09_13-31-49_EST': ('3/5', 'not scored', '4/5'),
                 'LULU_2026-12-09_13-52-23_EST': ('2/5', '2/5', '2/5'),
                 'SNOW_2026-12-09_10-18-35_EST': ('4/5', '4/5', '2/5')}
        for name, expected in cases.items():
            run = ROOT / 'runs' / name
            if not run.exists():
                self.skipTest('Saved evidence is unavailable')
            with self.subTest(name=name):
                facts = json.loads((run / 'facts.json').read_text())
                report = agent_team.source_gate(replace_sections((run / 'investment_report.md').read_text(), run), run, facts)
                sections = report.split('## Overview', 1)[1].split('## Valuation Insights', 1)[0]
                for label, score in zip(('Demand momentum', 'Expansion capacity', 'Strategic durability'), expected):
                    self.assertEqual(len(re.findall(r'\*\*' + re.escape(label) + r':', sections)), 1)
                    self.assertIn(f'{label}: {score}', sections)
                failures = [m for m in agent_team.verification_rows('## Overview\n' + sections, run, facts) if m['mark'] != 'correct']
                self.assertEqual(failures, [])
                if name.startswith('LULU'):
                    self.assertIn('lowered its full-year net revenue outlook repeatedly', sections)
                    self.assertIn('recent comparable result exceeded the filed target', sections)
                    self.assertIn('file=guidance_history/0001397187-26-000126_99_1.txt|line=62', sections)
                    texts = agent_team.cited_filing_texts(sections, run)
                    self.assertIn('guidance_history/0001397187-26-000126_99_1.txt', texts)

    def test_all_scores_and_guidance_reused_in_brief(self):
        source = ROOT / 'runs' / 'LULU_2026-12-09_13-52-23_EST'
        if not source.exists():
            self.skipTest('Saved evidence is unavailable')
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            for name in ('10-K.txt', '8-K_exhibit_99_1.txt', 'facts.json', 'guidance_monitor.json'):
                shutil.copy(source / name, run / name)
            shutil.copytree(source / 'guidance_history', run / 'guidance_history')
            facts = json.loads((run / 'facts.json').read_text())
            report = agent_team.source_gate(replace_sections((source / 'investment_report.md').read_text(), run), run, facts)
            (run / 'investment_report.md').write_text(report)
            brief = desk.write_client_brief(run, 'LULU', '- **Recommendation: Hold.** Evidence is limited.', '').read_text()
            for label in ('Demand momentum: 2/5', 'Expansion capacity: 2/5', 'Strategic durability: 2/5'):
                self.assertEqual(brief.count(label), 1)
            self.assertIn('lowered its full-year net revenue outlook repeatedly', brief)
            self.assertIn('exceeded the filed target', brief)

    def test_dashboard_displays_the_verified_assessments(self):
        try:
            from streamlit.testing.v1 import AppTest
        except ImportError:
            self.skipTest('Streamlit is not installed')
        source = ROOT / 'runs' / 'LULU_2026-12-09_13-52-23_EST'
        if not source.exists():
            self.skipTest('Saved evidence is unavailable')
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            for name in ('10-K.txt', '8-K_exhibit_99_1.txt', 'facts.json', 'guidance_monitor.json'):
                shutil.copy(source / name, run / name)
            shutil.copytree(source / 'guidance_history', run / 'guidance_history')
            facts = json.loads((run / 'facts.json').read_text())
            report = agent_team.source_gate(replace_sections((source / 'investment_report.md').read_text(), run), run, facts)
            path = run / 'final_desk_report.md'
            path.write_text(report)
            app = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=30).run()
            app.session_state['last_report'] = str(path)
            app.run()
            self.assertFalse(app.exception)
            dashboard = '\n'.join(str(item.value) for item in app.markdown)
            for label in ('Demand momentum: 2/5', 'Expansion capacity: 2/5', 'Strategic durability: 2/5'):
                self.assertIn(label, dashboard)
            self.assertIn('lowered its full-year net revenue outlook repeatedly', dashboard)

    def test_missing_or_mismatched_guidance_sources_are_not_used(self):
        from scripts.company_position import guidance_context
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            data = {'current_accession': 'current', 'guidance_revisions': [{'metric': 'net revenue', 'period': '2026', 'change': 'cut',
                    'prior': {'source_file': '../secret', 'line': '1', 'target': '$1'},
                    'current': {'source_file': '8-K_exhibit_99_1.txt', 'line': '1', 'target': '$2', 'accession': 'current'}}]}
            (run / 'guidance_monitor.json').write_text(json.dumps(data))
            (run / '8-K_exhibit_99_1.txt').write_text('target $2')
            self.assertEqual(guidance_context(run), '')

    def test_guidance_monitor_runs_once_before_compile(self):
        with tempfile.TemporaryDirectory() as directory:
            state = {'run_dir': directory, 'peers': []}
            with patch('checkpoint_1.equity_desk.EdgarClient'), patch('scripts.guidance_monitor.build') as monitor:
                agent_team.step_7(state)
            monitor.assert_called_once_with(Path(directory))

    def test_release_comparisons_accept_multiple_common_formats(self):
        from scripts.company_position import build
        samples = [
            ('Net sales for the quarter increased 11.2 percent, to $93.9 billion, from $84.4 billion last year.', '11.2 percent'),
            ('Revenue of $115.8 billion, up 103% from a year ago', '103%'),
            ('Sales and revenues for the third quarter of 2026 were $20.7 billion, a 17% increase compared with $17.6 billion in the third quarter of 2025.', '17%'),
        ]
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            for text, expected in samples:
                with self.subTest(text=text):
                    (run / '8-K_exhibit_99_1.txt').write_text(text + '\n')
                    overview, market = build(run)
                    self.assertIn(expected, overview)
                    self.assertIn('Demand momentum: 4/5', market)

    def test_missing_files_withhold_all_scores(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            report = replace_sections('## Overview\nOld\n## Market Positioning and Growth Outlook\nOld\n## Valuation Insights\nKeep\n', Path(directory))
            self.assertEqual(report.count('not scored'), 3)
            self.assertIn('## Valuation Insights\nKeep', report)


if __name__ == '__main__':
    unittest.main()
