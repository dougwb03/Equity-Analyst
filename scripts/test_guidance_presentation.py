import json
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.guidance_presentation import (chart_groups, display_range, guidance_presentation,
                                            management_commentary, summary_guidance)
from dashboard_view import investment_factsheet, report_summary

ROOT = Path(__file__).resolve().parents[1]


class GuidancePresentationTests(unittest.TestCase):
    def test_saved_revisions_actuals_and_quotes_are_source_checked(self):
        source = ROOT/'runs/LULU_2026-12-09_17-46-00_EST'
        if not source.exists():
            self.skipTest('saved filing packet is unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            run=Path(tmp)
            for name in ('10-K.txt','02_step_2_output.json','guidance_monitor.json','8-K_exhibit_99_1.txt'):
                shutil.copy2(source/name,run/name)
            shutil.copytree(source/'guidance_history',run/'guidance_history')
            data=guidance_presentation(run)
            summary=summary_guidance(data)
            self.assertTrue(any(x['Metric'].lower()=='net revenue' and x['Revision']=='Lowered' for x in summary))
            self.assertTrue(data['delivery'])
            self.assertTrue(any(group['actuals'] for group in chart_groups(data).values()))
            summary_text=report_summary(run)
            self.assertIn('| Metric | Forecast period | Previous guidance | Latest guidance | Revision |',summary_text)
            self.assertIn('🔴 Lowered',summary_text)
            self.assertIn('## Management commentary',summary_text)
            self.assertNotIn('| Metric | Forecast period |',investment_factsheet(run))
            quotes=management_commentary(data)
            self.assertGreaterEqual(len(quotes),2)
            for quote in quotes:
                text=' '.join((run/quote['source_file']).read_text().split())
                self.assertIn(quote['quote'],text)
                self.assertIn(quote['speaker'],text)
            # A changed source can no longer support the saved target or quote.
            release=run/'8-K_exhibit_99_1.txt'
            release.write_text(release.read_text().replace('$10.260 billion to $10.360 billion','$10.260 billion to $10.361 billion').replace('Meghan Frank, Chief Financial Officer','An unverified person'))
            changed=guidance_presentation(run)
            self.assertFalse(any(x['Latest guidance']=='$10.260 billion to $10.360 billion' for x in summary_guidance(changed)))
            self.assertFalse(any(q['source_file']=='8-K_exhibit_99_1.txt' and 'Meghan Frank' in q['speaker'] for q in management_commentary(changed)))

    def test_chart_displays_symmetric_tolerance_without_counting_it_as_accuracy(self):
        row={'target':'$130.0 billion, plus or minus 3%','units':'$ billion'}
        low,high=display_range(row)
        self.assertEqual(float(low),126.1e9)
        self.assertEqual(float(high),133.9e9)
        self.assertIsNone(display_range({**row,'units':'percent'}))
        self.assertIsNone(display_range({**row,'target':'approximately $130 billion'}))

    def test_mismatched_bases_and_conflicting_same_day_targets_are_not_combined(self):
        def row(target,basis='GAAP'):
            return {'metric':'Revenue','period':'2026','units':'$ billion','basis':basis,'target':target,'filed':'2026-08-01','accession':'a','source_file':'source.txt','line':'1'}
        data={'rows':[row('$10 billion'),row('$11 billion'),row('$12 billion','non-GAAP')], 'revisions':[], 'delivery':[]}
        groups=chart_groups(data)
        self.assertEqual(len(groups),1)
        self.assertEqual(next(iter(groups.values()))['basis'],'non-GAAP')

    def test_unsupported_or_missing_source_is_not_shown(self):
        with tempfile.TemporaryDirectory() as tmp:
            run=Path(tmp)
            (run/'guidance_monitor.json').write_text(json.dumps({'guidance_rows':[{'target':'$100 billion','source_file':'../../secret'}]}))
            data=guidance_presentation(run)
            self.assertEqual(data['rows'],[])
            self.assertEqual(management_commentary(data),[])


if __name__ == '__main__':
    unittest.main()
