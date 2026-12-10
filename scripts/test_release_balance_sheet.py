import tempfile
import importlib.util
import unittest
from pathlib import Path
from scripts.release_balance_sheet import extract_annual_balance, extract_release_balance


class ReleaseBalanceTests(unittest.TestCase):
    def test_saved_abbreviated_month_balance_is_independently_checked(self):
        root = Path(__file__).resolve().parents[1]
        run = root / 'runs/NVDA_2026-12-10_11-16-07_EST'
        if not run.exists():
            self.skipTest('Saved filing evidence unavailable')
        evidence = extract_annual_balance((run / '10-K.txt').read_text(), '2026-01-25')
        self.assertEqual(evidence['marketable_securities']['value'], 51_951_000_000)
        spec = importlib.util.spec_from_file_location('balance_hook', root / '.codex/hooks/verify_worksheet.py')
        checker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checker)
        self.assertIn(51_951_000_000, checker.checked_annual_balance(run, {'annual_balance_evidence': evidence}))
        evidence['marketable_securities']['value'] += 1
        with self.assertRaises(ValueError):
            checker.checked_annual_balance(run, {'annual_balance_evidence': evidence})

    def test_annual_ascending_columns_select_latest_marketables(self):
        text = ('CONSOLIDATED BALANCE SHEETS\n(in millions, except per share data)\nDecember 31,\n2024\n2025\n'
                'Cash and cash equivalents\n1\n2\nMarketable securities\n3\n4\nCommitments and contingencies (Note 7)\n')
        result = extract_annual_balance(text, '2025-12-31')
        self.assertEqual(result['cash']['value'], 2_000_000)
        self.assertEqual(result['marketable_securities']['value'], 4_000_000)
        self.assertEqual(extract_annual_balance(text, '2024-12-31'), {})

    def test_explicit_debt_lines_are_separate_and_absence_is_not_zero(self):
        html = '''<p>Condensed Consolidated Balance Sheets</p><p>(in millions)</p><table>
        <tr><td>October 31, 2026</td><td>January 31, 2026</td></tr>
        <tr><td>Cash and cash equivalents</td><td>50</td><td>40</td></tr>
        <tr><td>Short-term borrowings</td><td>3</td><td>2</td></tr>
        <tr><td>Current maturities of long-term debt</td><td>4</td><td>5</td></tr>
        <tr><td>Long-term debt, net of current maturities</td><td>20</td><td>21</td></tr></table>'''
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'release.html'; path.write_text(html)
            packet = extract_release_balance(path)
        self.assertEqual(packet['amounts']['short_term_borrowings']['value'], 3_000_000)
        self.assertEqual(packet['amounts']['current_long_term_debt']['value'], 4_000_000)
        self.assertEqual(packet['amounts']['noncurrent_long_term_debt']['value'], 20_000_000)
        self.assertNotIn('short_term_investments', packet['amounts'])

    def test_unaudited_expressed_units_and_three_comparative_columns(self):
        html = '''<p>Condensed Consolidated Balance Sheets</p>
        <p>Unaudited; Expressed in thousands</p><table>
        <tr><td>November 1, 2026</td><td>February 1, 2026</td><td>November 2, 2025</td></tr>
        <tr><td>Cash and cash equivalents</td><td>$</td><td>1,159,872</td><td>$</td><td>1,807,202</td><td>$</td><td>1,035,862</td></tr></table>'''
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'release.html'; path.write_text(html)
            packet = extract_release_balance(path)
        self.assertEqual(packet['period_end'], '2026-11-01')
        self.assertEqual(packet['amounts']['cash_and_equivalents']['value'], 1_159_872_000)
        self.assertNotIn('short_term_investments', packet['amounts'])

    def test_columns_and_units_are_preserved_without_inventing_zero(self):
        html = '''<p>Condensed Consolidated Balance Sheets</p><p>(in thousands)</p>
        <table><tr><td>October 31, 2026</td><td>January 31, 2026</td></tr>
        <tr><td>Cash and cash equivalents</td><td>4,850,102</td><td>2,828,163</td></tr>
        <tr><td>Short-term investments</td><td>—</td><td>1,201,523</td></tr>
        <tr><td>Convertible senior notes, net, current</td><td>884,756</td><td>—</td></tr></table>'''
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'release.html'; path.write_text(html)
            packet = extract_release_balance(path)
        self.assertEqual(packet['period_end'], '2026-10-31')
        self.assertEqual(packet['amounts']['cash_and_equivalents']['value'], 4_850_102_000)
        self.assertEqual(packet['amounts']['convertible_current']['value'], 884_756_000)
        self.assertNotIn('short_term_investments', packet['amounts'])

    def test_reversed_or_ambiguous_dates_are_rejected(self):
        html = '''<p>Condensed Consolidated Balance Sheets</p><p>(in thousands)</p><table>
        <tr><td>January 31, 2026</td><td>October 31, 2026</td></tr>
        <tr><td>Cash and cash equivalents</td><td>10</td><td>20</td></tr></table>'''
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'release.html'; path.write_text(html)
            self.assertEqual(extract_release_balance(path)['status'], 'not extracted')


if __name__ == '__main__':
    unittest.main()
