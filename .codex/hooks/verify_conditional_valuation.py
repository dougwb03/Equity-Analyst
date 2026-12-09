"""Recompute conditional convertible bridge; arithmetic only, not sources."""
from __future__ import annotations

import math


def verify_conditional_bridge(packet: dict) -> list[str]:
    def close(a, b):
        return isinstance(a, (int, float)) and not isinstance(a, bool) and math.isfinite(a) and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-6)
    try:
        forecast, bridge = packet['operating_forecast'], packet['settlement_bridge']
        inputs = forecast['inputs']
        numerator = float(forecast['enterprise_value']) + float(inputs['nonoperating_assets']) - float(inputs['debt_and_other_claims']) - float(inputs['outstanding_awards_value'])
        denominator = float(inputs['shares'])
        for note in bridge['notes']:
            mode, terms = note['mode'], note['terms']
            if not isinstance(terms.get('principal'), (int, float)) or isinstance(terms.get('principal'), bool):
                raise ValueError('invalid principal type')
            principal = float(terms['principal'])
            if not math.isfinite(principal) or principal < 0:
                raise ValueError('invalid principal')
            if mode == 'principal_maturity':
                if not close(note['cash_maturity_principal'], principal):
                    return ['maturity principal does not recompute']
                numerator -= principal
                continue
            if any(not isinstance(terms.get(k), (int, float)) or isinstance(terms.get(k), bool)
                   for k in ('shares_per_thousand', 'reference_price', 'capped_call_shares', 'capped_call_strike', 'capped_call_cap')):
                raise ValueError('invalid term type')
            rate, price, covered, strike, cap = (float(terms[k]) for k in ('shares_per_thousand', 'reference_price', 'capped_call_shares', 'capped_call_strike', 'capped_call_cap'))
            if not all(math.isfinite(v) for v in (rate, price, covered, strike, cap)) or rate <= 0 or price <= 0 or covered < 0 or strike <= 0 or cap < strike:
                raise ValueError('invalid terms')
            shares = principal * rate / 1000
            call = covered * max(0.0, min(price, cap) - strike)
            cash = shares * price - call
            share_equivalent = shares - call / price
            expected = {'gross_conversion_shares': shares, 'gross_conversion_value': shares * price,
                        'capped_call_payoff': call, 'cash_settlement_net_of_call': cash,
                        'share_settlement_net_shares': share_equivalent, 'cash_maturity_principal': principal}
            if not all(close(note.get(k), v) for k, v in expected.items()):
                return ['convertible settlement does not recompute']
            if mode == 'cash_conversion':
                numerator -= cash
            elif mode == 'share_conversion':
                denominator += share_equivalent
            else:
                raise ValueError('invalid mode')
        if denominator <= 0 or not close(bridge['equity_numerator'], numerator) or not close(bridge['shares'], denominator) or not close(bridge['per_share'], numerator / denominator):
            return ['equity bridge does not recompute']
        return []
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
        return ['invalid conditional bridge packet']
