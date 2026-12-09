import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checkpoint_1 import equity_desk as sec


class Client:
    def get(self, _url):
        class Response:
            content = b"<html><body>Item 2.02 Results of Operations</body></html>"
        return Response()


class FilingSelectionTests(unittest.TestCase):
    def test_statement_selection_uses_latest_filing_accepted_by_release(self):
        late = sec.Filing('10-Q', 'late', '2026-12-04', 'q.htm', '2026-10-31')
        earlier = sec.Filing('10-Q', 'earlier', '2026-09-04', 'q.htm', '2026-07-31')
        release = sec.Filing('8-K', 'release', '2026-12-02', 'release.htm', '2026-12-02')
        times = {'release': '2026-12-02 16:06:39', 'earlier': '2026-09-04 16:00:00', 'late': '2026-12-04 16:00:00'}
        with patch.object(sec, 'accepted_time', side_effect=lambda client, cik, filing: times[filing.accession]):
            picked = sec.choose_filings(Client(), '0000000001', [late, release, earlier])
        self.assertEqual(picked['10-Q'].accession, 'earlier')

    def test_same_day_statement_after_release_is_excluded(self):
        late = sec.Filing('10-Q', 'late', '2026-12-02', 'q.htm', '2026-10-31')
        earlier = sec.Filing('10-Q', 'earlier', '2026-09-04', 'q.htm', '2026-07-31')
        release = sec.Filing('8-K', 'release', '2026-12-02', 'release.htm', '2026-12-02')
        times = {'release': '2026-12-02 16:06:39', 'earlier': '2026-09-04 16:00:00', 'late': '2026-12-02 16:07:00'}
        with patch.object(sec, 'accepted_time', side_effect=lambda client, cik, filing: times[filing.accession]):
            picked = sec.choose_filings(Client(), '0000000001', [late, release, earlier])
        self.assertEqual(picked['10-Q'].accession, 'earlier')

    def test_statement_mapping_ignores_later_restatement(self):
        tag = 'RevenueFromContractWithCustomerExcludingAssessedTax'
        row = {'tag': 'us-gaap:' + tag, 'label': 'Revenue', 'start': '2025-01-01', 'end': '2025-12-31'}
        facts = {'us-gaap': {tag: {'units': {'USD': [
            {'form': '10-K', 'fy': 2025, 'start': '2025-01-01', 'end': '2025-12-31', 'accn': 'selected', 'filed': '2026-02-01', 'val': 100},
            {'form': '10-K', 'fy': 2025, 'start': '2025-01-01', 'end': '2025-12-31', 'accn': 'later', 'filed': '2027-02-01', 'val': 120},
        ]}}}}
        _, values, current = sec._fact_for_statement_row(facts, row, [tag], ['USD'], accession='selected')
        self.assertEqual(current['val'], 100)
        self.assertEqual(len(values), 1)

    def test_investments_must_be_separate_balance_sheet_line(self):
        rows = [{'label':'Short-term investments','tag':'us-gaap:OtherShortTermInvestments','end':'2025-12-31','instant':True}]
        self.assertTrue(sec.separate_short_term_investments(rows,'OtherShortTermInvestments','2025-12-31'))
        self.assertFalse(sec.separate_short_term_investments(rows,'AvailableForSaleSecuritiesDebtSecurities','2025-12-31'))
        self.assertFalse(sec.separate_short_term_investments(rows,'OtherShortTermInvestments','2026-03-31'))

    def test_new_registrant_can_use_a_first_10_q_when_no_10_k_exists(self):
        quarterly = sec.Filing("10-Q", "0000000000-00-000001", "2026-11-01", "quarter.htm", "2026-09-30")
        release = sec.Filing("8-K", "0000000000-00-000002", "2026-11-02", "release.htm", "2026-11-02")
        with patch.object(sec, "accepted_time", return_value="2026-11-02 16:00:00"):
            selected = sec.choose_filings(Client(), "0000000001", [quarterly, release])
        self.assertNotIn("10-K", selected)
        self.assertEqual(selected["10-Q"].accession, quarterly.accession)
        self.assertEqual(selected["8-K"].accession, release.accession)

    def test_unmapped_interim_taxonomy_returns_blank_facts_not_estimates(self):
        facts = sec.unavailable_facts("2026-09-30", "interim statement line could not be mapped")
        self.assertIsNone(facts["concepts"]["total_revenue"]["current"])
        self.assertIn("could not be mapped", facts["concepts"]["total_revenue"]["unavailable_note"])

    def test_total_net_revenue_is_a_consolidated_revenue_line(self):
        row = {
            "label": "Total net revenue",
            "tag": "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
            "val": 100.0,
            "start": "2025-02-01",
            "end": "2026-01-30",
            "instant": False,
        }
        selected, definition = sec.select_total_revenue_row([row], "2026-01-30")
        self.assertEqual(selected, row)
        self.assertIn("Consolidated total revenue", definition)

    def test_net_revenue_is_a_consolidated_revenue_line(self):
        row = {
            "label": "Net revenue",
            "tag": "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
            "val": 100.0,
            "start": "2025-02-02",
            "end": "2026-01-31",
            "instant": False,
        }
        selected, definition = sec.select_total_revenue_row([row], "2026-01-31")
        self.assertEqual(selected, row)
        self.assertIn("Net revenue", definition)

    def test_net_operating_revenues_is_a_consolidated_revenue_line(self):
        row = {
            "label": "Net Operating Revenues",
            "tag": "us-gaap:Revenues",
            "val": 100.0,
            "start": "2025-01-01",
            "end": "2025-12-31",
            "instant": False,
        }
        selected, definition = sec.select_total_revenue_row([row], "2025-12-31")
        self.assertEqual(selected, row)
        self.assertIn("Net operating revenues", definition)

    def test_revenue_net_label_is_a_consolidated_revenue_line(self):
        row = {
            "label": "Revenue, net",
            "tag": "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
            "val": 100.0,
            "start": "2025-02-02",
            "end": "2026-01-31",
            "instant": False,
        }
        selected, definition = sec.select_total_revenue_row([row], "2026-01-31")
        self.assertEqual(selected, row)
        self.assertIn("Revenue, net", definition)

    def test_unmapped_annual_revenue_becomes_unavailable_instead_of_stopping_the_run(self):
        annual = sec.Filing("10-K", "0000000000-00-000001", "2026-02-01", "annual.htm", "2026-01-31")

        class AnnualClient:
            def get_json(self, _url):
                return {"facts": {}}

        with patch.object(sec, "submissions", return_value=[annual]), \
             patch.object(sec, "filing_statement_rows", return_value=[]):
            facts = sec.collect_facts(AnnualClient(), "0000000001")
        self.assertIsNone(facts["concepts"]["total_revenue"]["current"])
        self.assertIn("could not map", facts["concepts"]["total_revenue"]["unavailable_note"].lower())

    def test_non_earnings_exhibit_has_no_quarterly_evidence_instead_of_a_guess(self):
        with tempfile.NamedTemporaryFile(suffix=".html") as handle:
            handle.write(b"<html><body>Other event only.</body></html>")
            handle.flush()
            self.assertEqual(sec.earnings_evidence(Path(handle.name)), [])


if __name__ == "__main__":
    unittest.main()
