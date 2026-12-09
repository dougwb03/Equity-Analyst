"""Conditional convertible settlement arithmetic for explicitly sourced terms."""
from __future__ import annotations

import math


def converted_note(*, principal: float, shares_per_thousand: float,
                   reference_price: float, capped_call_shares: float,
                   capped_call_strike: float, capped_call_cap: float) -> dict:
    """Compute stylized value and shares if a note converts at a given price.

    The cap-call result assumes a cash-equivalent payoff, no counterparty loss,
    and stated covered shares. It is conditional on conversion and settlement;
    it does not decide if conversion is legally permitted, predict the future
    share price, model make-whole adjustments, or establish note fair value.
    """
    vals = (principal, shares_per_thousand, reference_price, capped_call_shares,
            capped_call_strike, capped_call_cap)
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in vals):
        raise ValueError('finite, explicitly sourced note and capped-call terms are required')
    if principal < 0 or shares_per_thousand <= 0 or reference_price <= 0 or capped_call_shares < 0:
        raise ValueError('invalid principal, conversion rate, price, or call coverage')
    gross_shares = principal / 1000 * shares_per_thousand
    # Calls are separate contracts and can outlive a partial note repurchase.
    if capped_call_strike <= 0 or capped_call_cap < capped_call_strike:
        raise ValueError('invalid capped-call coverage, strike, or cap')
    conversion_value = gross_shares * reference_price
    call_payoff = capped_call_shares * max(0.0, min(reference_price, capped_call_cap) - capped_call_strike)
    # In the cash path, the holder receives the value of its converted shares.
    # The capped-call payoff reduces the issuer's net cost. The share path
    # expresses the same payoff as shares bought at the reference price.
    return {'gross_conversion_shares': gross_shares,
            'gross_conversion_value': conversion_value,
            'capped_call_payoff': call_payoff,
            'cash_settlement_net_of_call': conversion_value - call_payoff,
            'share_settlement_net_shares': gross_shares - call_payoff / reference_price,
            'cash_maturity_principal': principal}


def settlement_case(*, enterprise_value: float, nonoperating_assets: float,
                    ordinary_claims: float, outstanding_awards_value: float,
                    basic_shares: float, notes: list[dict]) -> dict:
    """Bridge common equity for explicit, conditional note settlement choices.

    Each note supplies ``mode`` (``cash_conversion``, ``share_conversion``,
    or ``principal_maturity``). Conversion requires the arguments for
    ``converted_note``; principal maturity requires only principal.
    Neither the converted principal nor conversion shares may be counted a
    second time in ordinary claims or basic shares. Principal maturity assumes
    no capped-call payoff; it is not an option value or a forecast of behavior.
    """
    vals = (enterprise_value, nonoperating_assets, ordinary_claims,
            outstanding_awards_value, basic_shares)
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in vals):
        raise ValueError('finite enterprise, bridge, and share inputs are required')
    if min(nonoperating_assets, ordinary_claims, outstanding_awards_value) < 0 or basic_shares <= 0:
        raise ValueError('invalid equity bridge')
    numerator = enterprise_value + nonoperating_assets - ordinary_claims - outstanding_awards_value
    denominator = basic_shares
    details = []
    for item in notes:
        if not isinstance(item, dict):
            raise ValueError('each note must state its settlement and sourced terms')
        mode = item.get('mode')
        terms = {k: v for k, v in item.items() if k != 'mode'}
        if mode == 'principal_maturity':
            principal = terms.get('principal')
            if isinstance(principal, bool) or not isinstance(principal, (int, float)) or not math.isfinite(principal) or principal < 0:
                raise ValueError('valid principal is required for maturity settlement')
            scenario = {'cash_maturity_principal': principal}
            numerator -= principal
        elif mode in ('cash_conversion', 'share_conversion'):
            scenario = converted_note(**terms)
        else:
            raise ValueError('unknown convertible settlement mode')
        if mode == 'cash_conversion':
            numerator -= scenario['cash_settlement_net_of_call']
        elif mode == 'share_conversion':
            denominator += scenario['share_settlement_net_shares']
        details.append({'mode': mode, 'terms': terms, **scenario})
    if denominator <= 0:
        raise ValueError('settlement results in a nonpositive share count')
    return {'equity_numerator': numerator, 'shares': denominator,
            'per_share': numerator / denominator, 'notes': details}
