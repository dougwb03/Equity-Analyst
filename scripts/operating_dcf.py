"""Explicit-assumption FCFF projections and a market-weighted WACC calculator.

This calculator does not extract or verify filing facts. Callers must establish
point-in-time provenance, the completeness of the equity bridge and the
financial suitability of each assumption before publishing a valuation.
"""
from __future__ import annotations

import math
from scripts.component_dcf import component_dcf


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'{label} must be a finite number')
    return float(value)


def weighted_average_cost_of_capital(*, equity_market_value, debt_market_value,
                                     cost_of_equity, pretax_cost_of_debt, marginal_tax_rate):
    """Calculate WACC with explicit, nonnegative equity/debt and tax inputs.

    Debt book value is not necessarily debt market value; if used as a proxy it
    must be identified by the caller. Do not assume unknown debt is zero.
    """
    equity = _number(equity_market_value, 'equity market value')
    debt = _number(debt_market_value, 'debt market value')
    ke = _number(cost_of_equity, 'cost of equity')
    kd = _number(pretax_cost_of_debt, 'pretax cost of debt')
    tax = _number(marginal_tax_rate, 'marginal tax rate')
    if equity <= 0 or debt < 0 or ke <= 0 or kd < 0 or not 0 <= tax <= 1:
        raise ValueError('invalid WACC inputs')
    total = equity + debt
    rate = equity / total * ke + debt / total * kd * (1 - tax)
    return {'equity_weight': equity / total, 'debt_weight': debt / total,
            'cost_of_equity': ke, 'pretax_cost_of_debt': kd,
            'marginal_tax_rate': tax, 'wacc': rate}


def forecast_operating_dcf(*, starting_revenue, annual_assumptions, discount_rate,
                           terminal_growth, terminal_return_on_capital,
                           nonoperating_assets, debt_and_other_claims,
                           outstanding_awards_value, shares):
    """Forecast FCFF from explicit annual assumptions and bridge EV to equity.

    Each year needs revenue growth, operating margin, tax rate, depreciation
    and capital-spending margins, and working capital per incremental revenue.
    No value is inferred for a missing input. Terminal net reinvestment is
    growth/return-on-capital times NOPAT, in the component calculator.
    """
    previous = _number(starting_revenue, 'starting revenue')
    if previous <= 0 or not isinstance(annual_assumptions, list) or not 5 <= len(annual_assumptions) <= 10:
        raise ValueError('positive revenue and five to ten annual assumptions are required')
    rows = []
    fields = ('growth', 'operating_margin', 'tax_rate', 'depreciation_margin',
              'capex_margin', 'working_capital_per_incremental_revenue')
    for assumptions in annual_assumptions:
        if not isinstance(assumptions, dict) or any(k not in assumptions for k in fields):
            raise ValueError('all annual operating assumptions are required')
        values = {key: _number(assumptions[key], key) for key in fields}
        if values['growth'] <= -1 or not 0 <= values['tax_rate'] <= 1 or min(values['depreciation_margin'], values['capex_margin']) < 0:
            raise ValueError('invalid operating assumptions')
        revenue = previous * (1 + values['growth'])
        rows.append({'revenue': revenue, 'ebit': revenue * values['operating_margin'],
                     'tax_rate': values['tax_rate'],
                     'depreciation': revenue * values['depreciation_margin'],
                     'capex': revenue * values['capex_margin'],
                     'working_capital_investment': (revenue - previous) * values['working_capital_per_incremental_revenue']})
        previous = revenue
    return component_dcf(annual_forecasts=rows, discount_rate=discount_rate,
                         terminal_growth=terminal_growth, terminal_return_on_capital=terminal_return_on_capital,
                         nonoperating_assets=nonoperating_assets, debt_and_other_claims=debt_and_other_claims,
                         outstanding_awards_value=outstanding_awards_value, shares=shares)
