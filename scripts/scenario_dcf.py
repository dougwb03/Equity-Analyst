"""Explicit scenario construction for the existing component FCFF calculator.

All inputs are supplied by the caller.  This module does not extract facts,
choose assumptions, or certify an investment recommendation.
"""
from __future__ import annotations

import math
from scripts.component_dcf import component_dcf


def equity_method_sum_of_parts(*, total_carrying_value, public_carrying_value,
                               public_fair_value, residual_book_multiple,
                               public_gain_tax_rate):
    """Value disjoint public and residual holdings under explicit assumptions.

    Public values are historical at the filing date. The residual multiple and
    tax on the positive book-to-market gain are assumptions, not filing facts.
    A carrying amount is not a tax basis; the tax is only a scenario proxy. The
    caller must assess disposal restrictions, tax basis and valuation-date drift.
    Do not add an earnings multiple covering the same holdings to this result.
    """
    vals = (total_carrying_value, public_carrying_value, public_fair_value,
            residual_book_multiple, public_gain_tax_rate)
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in vals):
        raise ValueError('finite investment values and assumptions are required')
    if (min(total_carrying_value, public_carrying_value, public_fair_value, residual_book_multiple) < 0
            or public_carrying_value > total_carrying_value or not 0 <= public_gain_tax_rate <= 1):
        raise ValueError('invalid investment values or tax assumption')
    residual_book = total_carrying_value - public_carrying_value
    tax_proxy = max(0, public_fair_value - public_carrying_value) * public_gain_tax_rate
    residual_value = residual_book * residual_book_multiple
    return {'public_fair_value': public_fair_value, 'public_gain_tax_proxy': tax_proxy,
            'residual_carrying_value': residual_book, 'residual_value': residual_value,
            'value': public_fair_value - tax_proxy + residual_value}


def scenario_dcf(*, revenue, operating_margin, depreciation_margin, capex_margin,
                 growth_rates, working_capital_per_incremental_revenue, tax_rate,
                 discount_rate, terminal_growth, terminal_return_on_capital,
                 cash_and_investments, required_operating_cash, ordinary_claims,
                 equity_method_earnings, equity_method_multiple, equity_method_other_value,
                 outstanding_awards_value, shares):
    """Value operating FCFF and separately value equity-method holdings.

    The caller must ensure that cash and investments do not overlap, all bridge
    items share a date, claims exclude those of unconsolidated investees, and
    equity-method earnings are excluded from forecast EBIT. A multiple of
    attributable earnings is a scenario assumption, not a quoted fair value.
    Other investee value is permitted only for holdings excluded from earnings.
    Working capital is incremental, while capex is total capex; no second
    incremental-capex charge is added. Negative working-capital changes are
    permitted. Equity compensation stays in EBIT; outstanding awards require
    separate care to avoid charging the same grants twice.
    """
    vals = (revenue, operating_margin, depreciation_margin, capex_margin,
            working_capital_per_incremental_revenue, tax_rate, discount_rate,
            terminal_growth, terminal_return_on_capital, cash_and_investments,
            required_operating_cash, ordinary_claims, equity_method_earnings,
            equity_method_multiple, equity_method_other_value, outstanding_awards_value, shares)
    if not growth_rates or any(isinstance(v, bool) or not isinstance(v, (float, int)) or not math.isfinite(v) for v in (*vals, *growth_rates)):
        raise ValueError('finite explicit inputs and growth rates are required')
    if (revenue <= 0 or shares <= 0 or depreciation_margin < 0 or capex_margin < 0
            or any(g <= -1 for g in growth_rates) or min(cash_and_investments, required_operating_cash,
            ordinary_claims, equity_method_earnings, equity_method_multiple,
            equity_method_other_value, outstanding_awards_value) < 0
            or required_operating_cash > cash_and_investments):
        raise ValueError('invalid operating forecast or bridge input')
    rows = []
    previous = revenue
    for growth in growth_rates:
        current = previous * (1 + growth)
        rows.append({'revenue': current, 'ebit': current * operating_margin,
                     'tax_rate': tax_rate, 'depreciation': current * depreciation_margin,
                     'capex': current * capex_margin,
                     'working_capital_investment': (current - previous) * working_capital_per_incremental_revenue})
        previous = current
    equity_method_value = equity_method_earnings * equity_method_multiple + equity_method_other_value
    nonoperating_assets = cash_and_investments - required_operating_cash + equity_method_value
    if 5 <= len(growth_rates) <= 10:
        # The worksheet's operating scenarios use the FCFF projection engine.
        # Source eligibility and the equity bridge remain checked by the caller
        # and independently rechecked by the worksheet hook.
        from scripts.operating_dcf import forecast_operating_dcf
        assumptions = [{'growth': growth, 'operating_margin': operating_margin,
                        'tax_rate': tax_rate, 'depreciation_margin': depreciation_margin,
                        'capex_margin': capex_margin,
                        'working_capital_per_incremental_revenue': working_capital_per_incremental_revenue}
                       for growth in growth_rates]
        result = forecast_operating_dcf(starting_revenue=revenue, annual_assumptions=assumptions,
            discount_rate=discount_rate, terminal_growth=terminal_growth,
            terminal_return_on_capital=terminal_return_on_capital,
            nonoperating_assets=nonoperating_assets, debt_and_other_claims=ordinary_claims,
            outstanding_awards_value=outstanding_awards_value, shares=shares)
    else:
        # Preserve explicit legacy scenarios with other forecast lengths.
        result = component_dcf(annual_forecasts=rows, discount_rate=discount_rate,
            terminal_growth=terminal_growth, terminal_return_on_capital=terminal_return_on_capital,
            nonoperating_assets=nonoperating_assets, debt_and_other_claims=ordinary_claims,
            outstanding_awards_value=outstanding_awards_value, shares=shares)
    result['bridge_detail'] = {'cash_and_investments': cash_and_investments,
        'required_operating_cash': required_operating_cash, 'equity_method_earnings': equity_method_earnings,
        'equity_method_multiple': equity_method_multiple, 'equity_method_other_value': equity_method_other_value,
        'equity_method_value': equity_method_value}
    return result
