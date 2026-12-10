import datetime as dt
import unittest

from scripts.cost_of_equity import estimate


class CostOfEquityTests(unittest.TestCase):
    def fixture(self):
        start = dt.date(2026, 1, 1)
        stock, benchmark = [], []
        s = b = 100.
        date = start
        for i in range(80):
            while date.weekday() >= 5:
                date += dt.timedelta(days=1)
            day = date.isoformat()
            if i:
                move = .01 if i % 2 else -.008
                b *= 1 + move
                s *= 1 + 2 * move
            stock.append({'date': day, 'close': s})
            benchmark.append({'date': day, 'close': b})
            date += dt.timedelta(days=1)
        previous = dt.date.fromisoformat(day) - dt.timedelta(days=1)
        while previous.weekday() >= 5:
            previous -= dt.timedelta(days=1)
        evidence = {'status': 'available', 'benchmark': {'symbol': 'SPY', 'source': 'LSEG Data Library', 'rows': benchmark},
                    'treasury': {'series': 'DGS10', 'source': 'Federal Reserve via ALFRED', 'vintage_date': (dt.date.fromisoformat(day)-dt.timedelta(days=1)).isoformat(), 'observations': [{'date': previous.isoformat(), 'yield_percent': 4.0}]}}
        return {'source': 'LSEG Data Library', 'rows': stock}, evidence, day

    def test_beta_and_cost_use_aligned_dated_prices(self):
        stock, evidence, day = self.fixture()
        result = estimate(stock, evidence, .05, day, day + ' 16:30:00')
        self.assertAlmostEqual(result['beta'], 2.)
        self.assertAlmostEqual(result['cost_of_equity'], .14)
        self.assertEqual(result['observations'], 79)

    def test_missing_stale_or_duplicate_evidence_does_not_create_rate(self):
        stock, evidence, day = self.fixture()
        evidence['treasury']['observations'][0]['date'] = '2025-01-01'
        self.assertIsNone(estimate(stock, evidence, .05, day, day + ' 16:30:00'))
        evidence['treasury']['observations'][0]['date'] = (dt.date.fromisoformat(day) - dt.timedelta(days=1)).isoformat()
        evidence['benchmark']['rows'].append(evidence['benchmark']['rows'][-1])
        self.assertIsNone(estimate(stock, evidence, .05, day, day + ' 16:30:00'))

    def test_treasury_observation_is_not_used_before_its_next_business_day_release(self):
        stock, evidence, day = self.fixture()
        later = estimate(stock, evidence, .05, day, day + ' 16:30:00')
        self.assertIsNotNone(later)
        self.assertIsNone(estimate(stock, evidence, .05, day, day + ' 16:04:00'))
        evidence['treasury']['vintage_date'] = day
        self.assertIsNone(estimate(stock, evidence, .05, day, day + ' 16:30:00'))


if __name__ == '__main__':
    unittest.main()
