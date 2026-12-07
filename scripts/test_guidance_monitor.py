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

    def test_classifies_revised_outlook_with_a_stated_decline(self):
        text = "The company provided its revised full-year outlook. It now expects revenue to decline in the fiscal year."
        action, signal = guidance.guidance_signal(text)
        self.assertEqual(action, "revised outlook with stated decline")
        self.assertIn("stated decline", signal)


if __name__ == "__main__":
    unittest.main()
