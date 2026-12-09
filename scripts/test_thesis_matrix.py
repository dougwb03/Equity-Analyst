import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


SPEC = importlib.util.spec_from_file_location(
    "thesis_matrix", Path(__file__).parents[1] / "Thesis Matrix" / "thesis_matrix.py"
)
tm = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tm)


def saved_facts(revenue=120.0, prior_revenue=100.0, operating=24.0, prior_operating=18.0,
                net_income=20.0, cfo=26.0, capex=6.0, debt=40.0):
    def item(current, prior, accession="0000000000-00-000001"):
        return {"current": {"val": current, "accn": accession}, "prior": {"val": prior, "accn": accession}}
    return {"concepts": {
        "total_revenue": item(revenue, prior_revenue),
        "operating_income": item(operating, prior_operating),
        "net_income": item(net_income, 15.0),
        "cash_from_operations": item(cfo, 22.0),
        "capex": item(capex, 5.0),
        "long_term_debt": item(debt, 35.0),
        "current_debt": item(0.0, 0.0),
        "short_term_debt": item(0.0, 0.0),
    }}


class ThesisMatrixTests(unittest.TestCase):
    def test_saved_full_year_guidance_drives_lulu_investment_cases(self):
        run=Path(__file__).parents[1]/'runs/LULU_2026-12-09_15-36-14_EST'
        packet=tm.build_packet(run,json.loads(tm.SETTINGS_PATH.read_text()))
        self.assertEqual(packet['annual_guidance_scenario']['target'],'$10.260 billion to $10.360 billion')
        self.assertEqual(packet['annual_guidance_scenario']['line'],'61')
        text=tm.render(packet)
        self.assertIn('Investment cases — net revenue, 2026',text)
        self.assertIn('the next annual operating margin',text)
        self.assertIn('conditions, not predictions',text)

    def test_loss_and_incomplete_debt_do_not_create_misleading_ratios(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            facts = saved_facts(net_income=-20.0)
            facts['concepts']['short_term_debt']['current'] = None
            (run / 'facts.json').write_text(json.dumps(facts))
            packet, report = tm.build(run)
            self.assertIsNone(packet['derived']['cash_conversion'])
            self.assertIsNone(packet['derived']['total_debt'])
            text = report.read_text()
            self.assertIn('net income is not positive', text)
            self.assertIn('Total debt not established', text)
    def test_margin_change_and_sources_are_clear(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "facts.json").write_text(json.dumps(saved_facts()))
            _, report = tm.build(run)
            text = report.read_text()
            self.assertIn("change 2.0 percentage points", text)
            self.assertNotIn("0000000000-00-000001; 10-K 0000000000-00-000001", text)

    def test_missing_net_income_does_not_assume_a_loss(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            facts = saved_facts()
            facts["concepts"]["net_income"]["current"] = None
            (run / "facts.json").write_text(json.dumps(facts))
            _, report = tm.build(run)
            self.assertIn("Not established: net income missing", report.read_text())

    def test_derives_only_recomputable_metrics_from_saved_facts(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "facts.json").write_text(json.dumps(saved_facts()))
            metrics = tm.metrics_from_run(run)
            self.assertAlmostEqual(metrics["derived"]["revenue_growth"], 0.20)
            self.assertAlmostEqual(metrics["derived"]["operating_margin"], 0.20)
            self.assertAlmostEqual(metrics["derived"]["cash_conversion"], 1.30)
            self.assertAlmostEqual(metrics["derived"]["free_cash_flow_proxy"], 20.0)
            self.assertAlmostEqual(metrics["derived"]["debt_to_free_cash_flow"], 2.0)

    def test_writes_matrix_and_preserves_worksheet_decision(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "facts.json").write_text(json.dumps(saved_facts()))
            (run / "worksheet_2026-01-01.md").write_text(
                "## Recommendation\n- **Recommendation: Hold.** Required valuation input is not available.\n"
            )
            (run / "guidance_monitor.json").write_text(json.dumps({"result_vs_guidance": []}))
            packet, report = tm.build(run)
            text = report.read_text()
            self.assertIn("## Filing-bounded Bull / Base / Bear thesis matrix", text)
            self.assertIn("**Recommendation: Hold.**", text)
            self.assertIn("not predictions", text)
            self.assertEqual(packet["worksheet_recommendation"], "**Recommendation: Hold.** Required valuation input is not available.")
            self.assertTrue((run / "bull_bear_thesis.json").exists())

    def test_missing_inputs_are_not_estimated(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            facts = saved_facts()
            facts["concepts"]["capex"]["current"] = None
            (run / "facts.json").write_text(json.dumps(facts))
            (run / "worksheet_2026-01-01.md").write_text("- **Recommendation: Buy.** Supported.\n")
            packet, report = tm.build(run)
            self.assertIsNone(packet["derived"]["free_cash_flow_proxy"])
            self.assertIn("FCF proxy not established", report.read_text())


if __name__ == "__main__":
    unittest.main()
