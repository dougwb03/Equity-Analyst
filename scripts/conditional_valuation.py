"""Combine an explicit unlevered forecast and conditional convertible bridge."""
from __future__ import annotations

from scripts.component_dcf import component_dcf
from scripts.convertible_claims import settlement_case


def conditional_valuation(*, annual_forecasts: list[dict], discount_rate: float,
                          terminal_growth: float, terminal_return_on_capital: float,
                          nonoperating_assets: float, ordinary_claims: float,
                          outstanding_awards_value: float, basic_shares: float,
                          notes: list[dict]) -> dict:
    """Compute one conditional case, with no implicit defaults or rating.

    Ordinary claims must exclude the convertible claims listed in notes, and
    the share count must exclude their conversion shares. The caller must
    source inputs and review compensation, maturity, settlement timing, tax,
    operating-cash needs, and whether call proceeds belong to each case.
    """
    operating = component_dcf(annual_forecasts=annual_forecasts, discount_rate=discount_rate,
                              terminal_growth=terminal_growth, terminal_return_on_capital=terminal_return_on_capital,
                              nonoperating_assets=nonoperating_assets, debt_and_other_claims=ordinary_claims,
                              outstanding_awards_value=outstanding_awards_value, shares=basic_shares)
    bridge = settlement_case(enterprise_value=operating['enterprise_value'], nonoperating_assets=nonoperating_assets,
                             ordinary_claims=ordinary_claims, outstanding_awards_value=outstanding_awards_value,
                             basic_shares=basic_shares, notes=notes)
    return {'status': 'conditional', 'operating_forecast': operating, 'settlement_bridge': bridge,
            'limitations': ['assumptions and source dates require independent review',
                            'settlement is conditional and may differ from actual note terms']}
