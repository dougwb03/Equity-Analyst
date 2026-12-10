import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


SPEC = importlib.util.spec_from_file_location("relative_value", Path(__file__).parents[1] / "Relative Value Test" / "relative_value.py")
rv = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rv)


def issuer(ticker, price=10.0, eps=1.0, pe=10.0):
    eps = price / pe
    return {"ticker": ticker, "price": price, "price_date": "2026-12-01", "eps": eps,
            "p_e": pe, "revenue_growth": 0.10, "operating_margin": 0.20,
            "filing": "0000000000-00-000001", "selection": "saved SEC selection", "business_suitability": "supported", "business_screen_version": "specific-evidence-v2"}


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

    def test_financial_validation_alone_cannot_establish_business_suitability(self):
        target=issuer('T')
        peers=[{**issuer('A'),'business_suitability':'not established'},
               {**issuer('B'),'business_suitability':'not established'}]
        self.assertEqual(rv.calculate(target,peers)['status'],'not computed')
        peers[0]['business_suitability']='supported'
        self.assertEqual(rv.calculate(target,peers)['status'],'not computed')

    def test_inconsistent_peer_multiple_is_excluded(self):
        peers=[issuer('A',pe=10),issuer('B',pe=20)]
        peers[1]['p_e']=40
        self.assertEqual(rv.calculate(issuer('T'),peers)['status'],'not computed')

    def test_build_uses_saved_peer_packet_when_it_is_sufficient(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            packet = {"target": issuer("T", price=10, eps=2, pe=5),
                      "peers": [issuer("A", pe=8), issuer("B", pe=12)]}
            (run / "peer_relative_valuation.json").write_text(json.dumps(packet), encoding="utf-8")
            saved, path = rv.build(run)
            self.assertEqual(saved["source_packet"], "peer_relative_valuation.json")
            text = path.read_text(encoding="utf-8")
            self.assertIn("Peer-relative valuation", text)
            self.assertIn("not intrinsic value or a validated price target", text)
            self.assertEqual(saved["peer_discovery"]["source"], "saved filing-named or catalog peer selection")

    def test_yahoo_candidates_are_not_used_until_sec_and_lseg_validate_them(self):
        existing = [issuer("A", pe=8)]
        candidates = [
            {"ticker": "B", "basis": "Yahoo Finance industry discovery only"},
            {"ticker": "C", "basis": "Yahoo Finance industry discovery only"},
            {"ticker": "D", "basis": "Yahoo Finance industry discovery only"},
        ]
        candidates[0]["yahoo_fallback"] = {
            **issuer("B", price=11, eps=1, pe=11),
            "validation_status": "Yahoo Finance fallback; SEC/LSEG validation unavailable",
        }
        calls = []

        def fetcher(selection):
            calls.append(selection["ticker"])
            if selection["ticker"] == "B":
                return None, "SEC annual diluted EPS was unavailable"
            return issuer(selection["ticker"], pe=12 if selection["ticker"] == "C" else 14), None

        peers, excluded = rv.supplement_with_candidates(existing, candidates, "T", fetcher)
        self.assertEqual(calls, ["B", "C", "D"])
        self.assertEqual([item["ticker"] for item in peers], ["A", "B", "C", "D"])
        self.assertEqual(peers[1]["validation_status"], "Yahoo Finance fallback; excluded from peer medians")
        self.assertEqual(excluded, [{"ticker": "B", "reason": "SEC annual diluted EPS was unavailable"}])
        self.assertEqual(rv.calculate(issuer("T", price=10, eps=2), peers)["status"], "computed")


if __name__ == "__main__":
    unittest.main()
