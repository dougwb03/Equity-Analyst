import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


SPEC = importlib.util.spec_from_file_location("relative_value", Path(__file__).parents[1] / "Relative Value Test" / "relative_value.py")
rv = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rv)


def issuer(ticker, price=10.0, eps=1.0, pe=10.0):
    return {"ticker": ticker, "price": price, "price_date": "2026-12-01", "eps": eps,
            "p_e": pe, "revenue_growth": 0.10, "operating_margin": 0.20,
            "filing": "0000000000-00-000001", "selection": "saved SEC selection"}


class RelativeValueTests(unittest.TestCase):
    def test_uses_median_sec_lseg_peer_pe_and_not_a_provider_snapshot(self):
        target = issuer("T", price=10, eps=2, pe=5)
        peers = [issuer("A", pe=8), issuer("B", pe=12), issuer("C", pe=20)]
        result = rv.calculate(target, peers)
        self.assertEqual(result["status"], "computed")
        self.assertEqual(result["eligible_peer_count"], 3)
        self.assertAlmostEqual(result["peer_median_p_e"], 12)
        self.assertAlmostEqual(result["implied_price"], 24)
        self.assertAlmostEqual(result["difference_pct"], 140)

    def test_refuses_one_peer_or_missing_target_input(self):
        target = issuer("T")
        self.assertEqual(rv.calculate(target, [issuer("A")])["status"], "not computed")
        target["eps"] = None
        self.assertEqual(rv.calculate(target, [issuer("A"), issuer("B")])["status"], "not computed")

    def test_build_reads_only_saved_peer_packet(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            packet = {"target": issuer("T", price=10, eps=2, pe=5),
                      "peers": [issuer("A", pe=8), issuer("B", pe=12)]}
            (run / "peer_relative_valuation.json").write_text(json.dumps(packet), encoding="utf-8")
            saved, path = rv.build(run)
            self.assertEqual(saved["source_packet"], "peer_relative_valuation.json")
            text = path.read_text(encoding="utf-8")
            self.assertIn("saved SEC EDGAR annual facts", text)
            self.assertNotIn("Yahoo", text)


if __name__ == "__main__":
    unittest.main()
