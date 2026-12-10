import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

import agent_team
import desk
from dashboard_view import section, strategy_highlights
from scripts.company_position import replace_sections, strategy_section

ROOT = Path(__file__).resolve().parents[1]


class StrategySectionTests(unittest.TestCase):
    def test_compile_preserves_cited_specialist_research_for_source_gates(self):
        with tempfile.TemporaryDirectory() as folder:
            report = ('## Future Developments and Strategic Recommendations\n\n'
                      'A cited specialist assessment. <!-- [source: line|file=10-K.txt|line=1] -->\n\n'
                      '## Valuation Insights\n\nExisting valuation.\n')
            result = replace_sections(report, Path(folder), preserve_research=True)
            self.assertIn('A cited specialist assessment.', result)
            self.assertIn('Existing valuation.', result)

    def test_saved_reports_have_distinct_cited_actions_and_checked_numbers(self):
        cases = {
            'KO_2026-12-09_13-31-49_EST': ('refranchise', 'marketing investments'),
            'LULU_2026-12-09_13-52-23_EST': ('new retail locations', 'repurchased 2.6 million'),
            'SNOW_2026-12-09_10-18-35_EST': ('expanded collaboration with Microsoft', 'Postgres Data Mirroring'),
        }
        for name, expected in cases.items():
            run = ROOT / 'runs' / name
            if not run.exists():
                self.skipTest('Saved evidence is unavailable')
            with self.subTest(name=name):
                facts = json.loads((run / 'facts.json').read_text())
                original = (run / 'investment_report.md').read_text()
                report = replace_sections(original, run)
                report = agent_team.source_gate(report, run, facts)
                report = agent_team.validate_insight_sources(agent_team.guard_report_semantics(report, run, facts), run, facts)
                result = section(report, 'Future Developments and Strategic Recommendations')
                for value in expected:
                    self.assertIn(value.lower(), result.lower())
                self.assertNotIn('annual filing reports net income', result.lower())
                self.assertNotIn('Repurchases of common stock.', result)
                if name.startswith('LULU'):
                    self.assertNotIn('footwear', result.lower())
                if name.startswith('SNOW'):
                    self.assertIn('Product revenue of $1,719 million to $1,724 million', result)
                    self.assertIn('file=8-K_exhibit_99_1.txt|line=45', result)
                self.assertNotIn("the saved evidence does not establish the model", result.lower())
                for file, number in re.findall(r'\[source: line\|file=([^|]+)\|line=(\d+)\]', result):
                    self.assertTrue((run / file).exists())
                    self.assertLessEqual(int(number), len((run / file).read_text().splitlines()))
                marks = agent_team.verification_rows('## Future Developments and Strategic Recommendations\n' + result, run, facts)
                self.assertEqual([m for m in marks if m['mark'] != 'correct'], [])
                self.assertEqual(section(report, 'Valuation Insights'), section(original, 'Valuation Insights'))

    def test_dashboard_shows_strategy_without_rerunning_the_desk(self):
        try:
            from streamlit.testing.v1 import AppTest
        except ImportError:
            self.skipTest('Streamlit is not installed')
        source = ROOT / 'runs/LULU_2026-12-09_13-52-23_EST'
        if not source.exists():
            self.skipTest('Saved evidence is unavailable')
        with tempfile.TemporaryDirectory() as folder:
            run = Path(folder)
            for name in ('10-K.txt', '8-K_exhibit_99_1.txt', 'facts.json'):
                shutil.copy(source / name, run / name)
            facts = json.loads((run / 'facts.json').read_text())
            report = agent_team.source_gate(replace_sections((source / 'investment_report.md').read_text(), run), run, facts)
            path = run / 'final_desk_report.md'
            path.write_text(report)
            app = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=30).run()
            app.session_state['last_report'] = str(path)
            app.run()
            self.assertFalse(app.exception)
            output = '\n'.join(str(item.value) for item in app.markdown)
            self.assertIn('new retail locations', output)
            self.assertIn('repurchased 2.6 million shares', output)
            self.assertEqual([tab.label for tab in app.tabs], ['Dashboard', 'Report Summary', 'Final Desk Report', 'Client Brief', 'Unique Features', 'Financial Statements'])

    def test_empty_evidence_does_not_invent_a_plan(self):
        with tempfile.TemporaryDirectory() as folder:
            text = strategy_section(Path(folder))
            self.assertIn('do not contain', text)
            self.assertNotIn('**Investment implication:**', text)

    def test_brief_reuses_first_two_strategy_highlights(self):
        source = ROOT / 'runs/LULU_2026-12-09_13-52-23_EST'
        if not source.exists():
            self.skipTest('Saved evidence is unavailable')
        with tempfile.TemporaryDirectory() as folder:
            run = Path(folder)
            for name in ('10-K.txt', '8-K_exhibit_99_1.txt', 'facts.json'):
                shutil.copy(source / name, run / name)
            facts = json.loads((run / 'facts.json').read_text())
            team = agent_team.source_gate(replace_sections((source / 'investment_report.md').read_text(), run), run, facts)
            (run / 'investment_report.md').write_text(team)
            report = desk.write_client_brief(run, 'LULU', '- **Recommendation: Hold.** Evidence is limited.', '').read_text()
            self.assertIn('new retail locations', report)
            self.assertIn('repurchased 2.6 million shares', report)
            self.assertIn('Source: 10-K.txt, line 1471', report)
            self.assertEqual(strategy_highlights(section(team, 'Future Developments and Strategic Recommendations')).count('**Investment implication:**'), 2)


if __name__ == '__main__':
    unittest.main()
