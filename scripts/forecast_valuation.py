"""Explicit-input operating cash-flow forecast, independent of market price.

Inputs must be reviewed and sourced by the caller. In particular cash_margin
is an unlevered, after-tax, pre-incremental-reinvestment operating cash margin;
it is not a GAAP net-income margin or a reported adjusted free-cash-flow margin.
"""
from __future__ import annotations

import math


def forecast_value(*, revenue: float, cash_margin: float, growth_rates: list[float],
                   reinvestment_rate: float, discount_rate: float, terminal_growth: float,
                   net_cash: float, shares: float, annual_dilution: float) -> dict:
    values = [revenue, cash_margin, reinvestment_rate, discount_rate, terminal_growth,
              net_cash, shares, annual_dilution, *growth_rates]
    if not growth_rates or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
        raise ValueError('All forecast inputs must be finite numbers and growth rates must not be empty')
    if revenue <= 0 or shares <= 0 or discount_rate <= terminal_growth or discount_rate <= 0:
        raise ValueError('Positive revenue and shares and a discount rate above terminal growth are required')
    if reinvestment_rate < 0 or annual_dilution < 0 or terminal_growth <= -1 or any(g <= -1 for g in growth_rates):
        raise ValueError('Reinvestment, dilution and growth assumptions are outside the permitted range')
    rows = []
    previous = revenue
    per_share_pv = net_cash / shares
    for year, growth in enumerate(growth_rates, 1):
        current = previous * (1 + growth)
        reinvestment = max(0.0, current - previous) * reinvestment_rate
        cash_flow = current * cash_margin - reinvestment
        future_shares = shares * (1 + annual_dilution) ** year
        discounted_per_share = cash_flow / (1 + discount_rate) ** year / future_shares
        per_share_pv += discounted_per_share
        rows.append({'year': year, 'revenue': current, 'growth': growth,
                     'reinvestment': reinvestment, 'cash_flow': cash_flow,
                     'shares': future_shares, 'pv_per_share': discounted_per_share})
        previous = current
    terminal_revenue = previous * (1 + terminal_growth)
    terminal_cash = terminal_revenue * cash_margin - max(0.0, terminal_revenue - previous) * reinvestment_rate
    # Continuing dilution reduces each owner's claim on terminal cash flow.
    # (1 + discount) * (1 + dilution) converts the share-adjusted
    # discount rate to the same enterprise growth basis.
    terminal_discount = (1 + discount_rate) * (1 + annual_dilution) - 1
    terminal_value = terminal_cash / (terminal_discount - terminal_growth)
    terminal_pv_per_share = terminal_value / (1 + discount_rate) ** len(rows) / rows[-1]['shares']
    return {'equity_per_share': per_share_pv + terminal_pv_per_share,
            'terminal_pv_per_share': terminal_pv_per_share, 'rows': rows}
