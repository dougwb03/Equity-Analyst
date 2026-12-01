import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path


SPEC = importlib.util.spec_from_file_location("equity_desk", Path(__file__).parents[1] / "equity_desk.py")
equity_desk = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = equity_desk
SPEC.loader.exec_module(equity_desk)


class EquityDeskExtractionTests(unittest.TestCase):
    def test_section_reader_handles_em_dash_business_heading_and_skips_toc(self):
        with tempfile.TemporaryDirectory() as tmp:
            filing = Path(tmp) / "10-K.txt"
            filing.write_text(
                "Item 1. Business 3\nItem 1A. Risk Factors 5\n"
                "ITEM 1 — BUSINESS\nSubstantive business evidence.\n"
                "Item 1A — Risk Factors\n"
            )
            section = equity_desk.section_with_lines(filing, r"item\s+1\.?\s+business", r"item\s+1a\.?")
            self.assertIn("Substantive business evidence.", section)
            self.assertNotIn("Item 1. Business 3", section)

    def test_bounded_evidence_keeps_material_middle_lines(self):
        text = "\n".join([
            "10-K.txt:L1: first context",
            "10-K.txt:L2: second context",
            "10-K.txt:L3: Realized price was 3900 per metric ton.",
            "10-K.txt:L4: Debt matures in December 2029.",
            "10-K.txt:L5: last context",
        ])
        bounded = equity_desk.bounded_evidence(text, 180)
        self.assertIn("Realized price", bounded)
        self.assertIn("December 2029", bounded)

    def test_earnings_evidence_accepts_net_sales_and_diluted_loss_per_common_share(self):
        with tempfile.TemporaryDirectory() as tmp:
            release = Path(tmp) / "release.html"
            release.write_text("""
                <table>
                  <tr><td>Net sales</td><td>140,163</td><td>130,000</td></tr>
                  <tr><td>Diluted loss per common share</td><td>(1.76)</td><td>(0.25)</td></tr>
                </table>
            """)
            evidence = equity_desk.earnings_evidence(release)
            self.assertTrue(any(line.startswith("Total revenue quarterly values: 140,163") for line in evidence))
            self.assertTrue(any(line.startswith("Diluted EPS quarterly values: (1.76)") for line in evidence))


if __name__ == "__main__":
    unittest.main()
