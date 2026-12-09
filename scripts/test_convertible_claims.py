import unittest
from scripts.convertible_claims import converted_note, settlement_case


class ConvertibleClaimsTests(unittest.TestCase):
    def test_capped_call_pays_only_between_strike_and_cap(self):
        args = dict(principal=1000, shares_per_thousand=10, capped_call_shares=10,
                    capped_call_strike=100, capped_call_cap=150)
        self.assertEqual(converted_note(**args, reference_price=90)['capped_call_payoff'], 0)
        mid = converted_note(**args, reference_price=120)
        self.assertEqual(mid['gross_conversion_value'], 1200)
        self.assertEqual(mid['capped_call_payoff'], 200)
        self.assertEqual(mid['cash_settlement_net_of_call'], 1000)
        self.assertAlmostEqual(mid['share_settlement_net_shares'] * 120, 1000)
        high = converted_note(**args, reference_price=200)
        self.assertEqual(high['capped_call_payoff'], 500)
        self.assertEqual(high['cash_settlement_net_of_call'], 1500)

    def test_invalid_cap_is_refused(self):
        with self.assertRaises(ValueError):
            converted_note(principal=1000, shares_per_thousand=10, reference_price=120,
                           capped_call_shares=11, capped_call_strike=100, capped_call_cap=90)

    def test_calls_can_outlive_partial_note_repurchase(self):
        result = converted_note(principal=500, shares_per_thousand=10, reference_price=120,
                                capped_call_shares=10, capped_call_strike=100, capped_call_cap=150)
        self.assertEqual(result['gross_conversion_shares'], 5)
        self.assertEqual(result['capped_call_payoff'], 200)

    def test_cash_and_share_settlement_do_not_count_the_note_twice(self):
        terms = dict(principal=1000, shares_per_thousand=10, reference_price=120,
                     capped_call_shares=10, capped_call_strike=100, capped_call_cap=150)
        base = dict(enterprise_value=12_000, nonoperating_assets=0, ordinary_claims=0,
                    outstanding_awards_value=0, basic_shares=100)
        cash = settlement_case(**base, notes=[{'mode': 'cash_conversion', **terms}])
        shares = settlement_case(**base, notes=[{'mode': 'share_conversion', **terms}])
        self.assertEqual(cash['equity_numerator'], 11_000)
        self.assertEqual(cash['shares'], 100)
        self.assertEqual(shares['equity_numerator'], 12_000)
        self.assertAlmostEqual(shares['shares'], 100 + 10 - 200 / 120)
        maturity = settlement_case(**base, notes=[{'mode': 'principal_maturity', 'principal': 1000}])
        self.assertEqual(maturity['equity_numerator'], 11_000)


if __name__ == '__main__':
    unittest.main()
