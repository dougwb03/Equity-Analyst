import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("relative_value", Path(__file__).parents[1] / "Relative Value Test" / "relative_value.py")
rv = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rv)


def company(ticker, price=10, revenue=100, ebitda=20, net_income=10):
    return {"ticker": ticker, "price": price, "shares": 10, "debt": 20, "cash": 10,
            "revenue": revenue, "ebitda": ebitda, "net_income": net_income}


class RelativeValueTests(unittest.TestCase):
    def test_equal_peer_and_method_weights(self):
        target = company("T", price=5)
        peers = [company(str(i), price=p) for i, p in enumerate((10, 20, 30, 40))]
        result = rv.calculate(target, peers)
        self.assertAlmostEqual(result["peer_average"]["pe"], 25)
        self.assertAlmostEqual(result["peer_average"]["ev_ebitda"], 13)
        self.assertAlmostEqual(result["peer_average"]["ev_revenue"], 2.6)
        self.assertAlmostEqual(result["relative_price"], 25)
        self.assertEqual(result["view"], "undervalued")

    def test_requires_four_distinct_valid_peers(self):
        target = company("T")
        with self.assertRaises(ValueError):
            rv.calculate(target, [company("A")] * 4)
        with self.assertRaises(ValueError):
            rv.calculate(target, [company("A"), company("B"), company("C"), company("D", net_income=0)])
        with self.assertRaises(ValueError):
            rv.calculate(target, [company("A")])

    def test_equal_price_is_fair_value_and_missing_data_refused(self):
        rows = [company(t) for t in "ABCD"]
        self.assertEqual(rv.calculate(company("T"), rows)["view"], "fairly valued")
        rows[0]["cash"] = None
        with self.assertRaises(ValueError):
            rv.calculate(company("T"), rows)


if __name__ == "__main__":
    unittest.main()
