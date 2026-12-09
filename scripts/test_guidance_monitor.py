import importlib.util
import unittest
from pathlib import Path


MODULE = Path(__file__).parents[1] / "scripts" / "guidance_monitor.py"
SPEC = importlib.util.spec_from_file_location("guidance_monitor", MODULE)
guidance = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guidance)


class GuidanceMonitorTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
