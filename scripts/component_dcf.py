"""Unlevered cash-flow scenario using explicit annual operating assumptions.

The caller must establish the source and economic suitability of each input.
This calculator is not a filing extractor or a recommendation engine.
"""
from __future__ import annotations

import math


def component_dcf(*, annual_forecasts: list[dict], discount_rate: float,
                  terminal_growth: float, terminal_return_on_capital: float,
                  nonoperating_assets: float, debt_and_other_claims: float,
                  outstanding_awards_value: float, shares: float) -> dict:
    """Discount FCFF, then bridge enterprise value to current common equity.

    Each annual row has revenue, EBIT, tax_rate, depreciation, capex, and
    working_capital_investment. A negative working-capital investment releases
    cash. The caller must reconcile forecast equity-compensation expense with
    the separate value of outstanding awards so the same awards are not
    counted twice. GAAP expense can include vesting of previously granted
    awards; simply using unadjusted GAAP expense and subtracting all those
    awards again can double count. Tax losses do not create an assumed tax
    benefit. Terminal reinvestment is growth divided by incremental return on
    capital times terminal NOPAT. It is net reinvestment after depreciation,
    not gross capital expenditure; terminal maintenance must be sustainable.
    """
    def finite(x):
        return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

    parameters = [discount_rate, terminal_growth, terminal_return_on_capital,
                  nonoperating_assets, debt_and_other_claims, outstanding_awards_value, shares]
    if not annual_forecasts or not all(finite(x) for x in parameters):
        raise ValueError('finite explicit forecast and bridge inputs are required')
    if not (0 <= terminal_growth < discount_rate and terminal_return_on_capital > terminal_growth and shares > 0):
        raise ValueError('terminal growth, discount rate, return on capital, or shares are invalid')
    if min(nonoperating_assets, debt_and_other_claims, outstanding_awards_value) < 0:
        raise ValueError('asset and claim values must not be negative')
    result_rows = []
    enterprise_value = 0.0
    for year, row in enumerate(annual_forecasts, 1):
        fields = ('revenue', 'ebit', 'tax_rate', 'depreciation', 'capex', 'working_capital_investment')
        if not isinstance(row, dict) or not all(finite(row.get(k)) for k in fields):
            raise ValueError('each forecast row requires all finite components')
        revenue, ebit, tax, depreciation, capex, wc = (row[k] for k in fields)
        if revenue <= 0 or not 0 <= tax <= 1 or depreciation < 0 or capex < 0:
            raise ValueError('forecast revenue, tax, depreciation, or capex is invalid')
        cash_tax = max(ebit, 0) * tax
        fcff = ebit - cash_tax + depreciation - capex - wc
        present_value = fcff / (1 + discount_rate) ** year
        enterprise_value += present_value
        result_rows.append({**row, 'year': year, 'cash_tax': cash_tax, 'fcff': fcff, 'present_value': present_value})
    last = result_rows[-1]
    terminal_nopat = last['ebit'] * (1 + terminal_growth) * (1 - last['tax_rate'])
    if terminal_nopat <= 0:
        raise ValueError('terminal operating profit must be positive; specify a recovery scenario')
    terminal_reinvestment = terminal_nopat * terminal_growth / terminal_return_on_capital
    terminal_fcff = terminal_nopat - terminal_reinvestment
    terminal_value = terminal_fcff / (discount_rate - terminal_growth)
    terminal_pv = terminal_value / (1 + discount_rate) ** len(result_rows)
    enterprise_value += terminal_pv
    equity_value = enterprise_value + nonoperating_assets - debt_and_other_claims - outstanding_awards_value
    return {'inputs': {'discount_rate': discount_rate, 'terminal_growth': terminal_growth,
                       'terminal_return_on_capital': terminal_return_on_capital,
                       'nonoperating_assets': nonoperating_assets, 'debt_and_other_claims': debt_and_other_claims,
                       'outstanding_awards_value': outstanding_awards_value, 'shares': shares},
            'rows': result_rows, 'terminal_nopat': terminal_nopat,
            'terminal_reinvestment': terminal_reinvestment, 'terminal_fcff': terminal_fcff,
            'terminal_value': terminal_value, 'terminal_present_value': terminal_pv,
            'enterprise_value': enterprise_value, 'equity_value': equity_value,
            'per_share': equity_value / shares,
            'equity_value_limit': ('negative residual is a model diagnostic, not a negative traded share price'
                                   if equity_value < 0 else None)}
