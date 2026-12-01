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

    def test_render_marks_credibility_not_established_without_a_safe_matched_pair(self):
        result = {
            "current_accession": "0000000000-00-000001",
            "current_guidance_excerpts": [],
            "history": [],
            "errors": ["history unavailable"],
        }
        report = guidance.render(result)
        self.assertIn("Credibility conclusion: not established", report)
        self.assertIn("history unavailable", report)


if __name__ == "__main__":
    unittest.main()
