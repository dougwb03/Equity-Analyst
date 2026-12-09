"""Independently recompute a component DCF packet; does not verify sources."""
from __future__ import annotations

import math


def verify_component_dcf(packet: dict) -> list[str]:
    def close(actual, expected):
        return (isinstance(actual, (int, float)) and not isinstance(actual, bool)
                and math.isfinite(actual) and math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-6))
    try:
        inp = packet['inputs']; rows = packet['rows']
        required = ('discount_rate', 'terminal_growth', 'terminal_return_on_capital', 'shares',
                    'nonoperating_assets', 'debt_and_other_claims', 'outstanding_awards_value')
        if any(not isinstance(inp.get(k), (int, float)) or isinstance(inp.get(k), bool)
               or not math.isfinite(inp[k]) for k in required):
            raise ValueError('invalid input type')
        rate, growth, roic, shares = (float(inp[k]) for k in ('discount_rate', 'terminal_growth', 'terminal_return_on_capital', 'shares'))
        assets, debt, awards = (float(inp[k]) for k in ('nonoperating_assets', 'debt_and_other_claims', 'outstanding_awards_value'))
        if not rows or not 0 <= growth < rate or roic <= growth or shares <= 0 or min(assets, debt, awards) < 0:
            raise ValueError('invalid inputs')
        pv = 0.0
        for i, row in enumerate(rows, 1):
            if any(not isinstance(row.get(k), (int, float)) or isinstance(row.get(k), bool)
                   for k in ('revenue', 'ebit', 'tax_rate', 'depreciation', 'capex', 'working_capital_investment')):
                raise ValueError('invalid row type')
            rev, ebit, tax, da, capex, wc = (float(row[k]) for k in ('revenue', 'ebit', 'tax_rate', 'depreciation', 'capex', 'working_capital_investment'))
            if not all(math.isfinite(x) for x in (rev, ebit, tax, da, capex, wc)) or rev <= 0 or not 0 <= tax <= 1 or da < 0 or capex < 0:
                raise ValueError('invalid row')
            tax_amount = max(0, ebit) * tax
            cash = ebit - tax_amount + da - capex - wc
            discounted = cash / (1 + rate) ** i
            if row.get('year') != i or not all((close(row.get('cash_tax'), tax_amount), close(row.get('fcff'), cash), close(row.get('present_value'), discounted))):
                return ['forecast row does not recompute']
            pv += discounted
        nopat = ebit * (1 + growth) * (1 - tax)
        if nopat <= 0:
            raise ValueError('negative terminal operating profit')
        reinvest = nopat * growth / roic
        terminal_cash = nopat - reinvest
        terminal_value = terminal_cash / (rate - growth)
        terminal_pv = terminal_value / (1 + rate) ** len(rows)
        enterprise = pv + terminal_pv
        equity = enterprise + assets - debt - awards
        expected = {'terminal_nopat': nopat, 'terminal_reinvestment': reinvest,
                    'terminal_fcff': terminal_cash, 'terminal_value': terminal_value,
                    'terminal_present_value': terminal_pv, 'enterprise_value': enterprise,
                    'equity_value': equity, 'per_share': equity / shares}
        if not all(close(packet.get(key), value) for key, value in expected.items()):
            return ['terminal or equity bridge does not recompute']
        return []
    except (TypeError, KeyError, ValueError, OverflowError, ZeroDivisionError):
        return ['invalid component DCF packet']
