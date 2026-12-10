"""Explicit-input operating cash-flow forecast, independent of market price.

Inputs must be reviewed and sourced by the caller. In particular cash_margin
is an unlevered, after-tax, pre-incremental-reinvestment operating cash margin;
it is not a GAAP net-income margin or a reported adjusted free-cash-flow margin.
"""
from __future__ import annotations

import math
from datetime import date


def owner_earnings_forecast(facts: dict, shares: float | None, config: dict, guidance_growth: float | None = None, interim: dict | None = None, reference_price: float | None = None, discount_rate_override: float | None = None, guidance_kind: str | None = None) -> dict:
    """Value equity cash flows when an enterprise-value bridge is incomplete.

    CFO is after interest. Subtract capex and share compensation, assume debt
    is refinanced with no net new borrowing, and do not add cash a second time.
    This is a sensitivity, not a reconstruction of reported FCFE.
    """
    concepts = facts.get('concepts', {})
    keys = ('total_revenue', 'cash_from_operations', 'capex', 'stock_compensation', 'net_income')
    values = {}
    end = facts.get('fiscal_year_end')
    try:
        for key in keys:
            entry = concepts.get(key)
            if not isinstance(entry, dict):
                raise ValueError('missing ' + key.replace('_', ' '))
            for period in ('current', 'prior'):
                item = entry.get(period)
                if not isinstance(item, dict) or item.get('val') is None:
                    raise ValueError('missing ' + key.replace('_', ' ') + ' ' + period)
                v = item['val']
                if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                    raise ValueError('missing ' + key.replace('_', ' ') + ' ' + period)
                values[key + '_' + period] = float(v)
                try:
                    start, finish = date.fromisoformat(item['start']), date.fromisoformat(item['end'])
                except (TypeError, ValueError):
                    raise ValueError('annual filing dates are missing or invalid') from None
                if not 350 <= (finish-start).days+1 <= 380:
                    raise ValueError('annual periods are not comparable')
                if period == 'current' and item['end'] != end:
                    raise ValueError('current annual periods differ')
                if period == 'prior' and item['end'] != facts.get('prior_fiscal_year_end'):
                    raise ValueError('prior annual periods differ')
        if not isinstance(shares, (int, float)) or isinstance(shares, bool) or not math.isfinite(shares) or shares <= 0:
            raise ValueError('filing share count is missing')
        for key in ('total_revenue', 'capex', 'stock_compensation'):
            if min(values[key+'_current'], values[key+'_prior']) < 0:
                raise ValueError('invalid annual input')
        if min(values['total_revenue_current'], values['total_revenue_prior']) <= 0:
            raise ValueError('annual revenue is not positive')
        if min(values['net_income_current'], values['net_income_prior']) <= 0:
            raise ValueError('losses require a separately supported recovery forecast')
        current = values['cash_from_operations_current'] - values['capex_current'] - values['stock_compensation_current']
        prior = values['cash_from_operations_prior'] - values['capex_prior'] - values['stock_compensation_prior']
        historical_growth = values['total_revenue_current']/values['total_revenue_prior']-1
        if interim:
            if interim.get('period_kind') == 'annual' and min(interim['net_income']) <= 0:
                raise ValueError('latest annual losses require a separately supported recovery forecast')
            # Latest annual + current nine months - comparable prior nine months.
            ttm = {k:values[k+'_current']+interim[k][0]-interim[k][1]
                   for k in ('total_revenue','cash_from_operations','capex','stock_compensation')}
            if min(ttm.values()) <= 0: raise ValueError('trailing inputs require review')
            prior=current
            current=ttm['cash_from_operations']-ttm['capex']-ttm['stock_compensation']
            annual_growth = values['total_revenue_current']/values['total_revenue_prior']-1
            period_growth = interim['total_revenue'][0]/interim['total_revenue'][1]-1
            historical_growth = ((period_growth if interim.get('period_kind') == 'annual' else (annual_growth+period_growth)/2)
                                 if config.get('normalize_capex') else ttm['total_revenue']/values['total_revenue_current']-1)
        normalized = bool(config.get('normalize_capex', False))
        if current <= 0 and not normalized:
            raise ValueError('cash from operations less capital spending and stock compensation is nonpositive; a supported recovery forecast is needed')
        # Start with the latest complete period. Averaging only when cash flow
        # rises creates a persistent downward bias; scenarios show uncertainty.
        base_cash = current
        if guidance_growth is not None and (not math.isfinite(guidance_growth) or guidance_growth <= -1 or (guidance_kind != 'quarterly_yoy' and not -.5 <= guidance_growth <= .5)):
            raise ValueError('guidance growth is invalid')
        growth_cap = None if normalized else .25
        if guidance_growth is not None and guidance_kind == 'quarterly_yoy' and config.get('quarterly_run_rate'):
            # The quarter's year-over-year percentage is not an annual
            # forecast. Translate its dollar change into an illustrative
            # four-quarter change relative to current trailing revenue, and
            # balance that run-rate with the observed trailing change.
            previous_quarter = values['total_revenue_current']-interim['total_revenue'][1]
            if previous_quarter <= 0:
                raise ValueError('comparable guidance quarter is invalid')
            guidance_annual_proxy = 4*previous_quarter*guidance_growth/ttm['total_revenue']
            trailing_growth = ttm['total_revenue']/values['total_revenue_current']-1
            initial = (guidance_annual_proxy+trailing_growth)/2
            if initial <= -1:
                raise ValueError('guided annual growth requires a recovery forecast')
        elif guidance_growth is not None and guidance_kind == 'quarterly_yoy':
            initial = (guidance_growth+historical_growth)/2
        else:
            initial = guidance_growth if guidance_growth is not None else historical_growth
        if not normalized:
            initial = max(-.10, min(growth_cap, initial))
        try:
            terminal, rate, spread, years = float(config['terminal_growth']), float(config['discount_rate']), float(config['discount_spread']), int(config['forecast_years'])
            if discount_rate_override is not None:
                rate = float(discount_rate_override)
        except (KeyError, TypeError, ValueError, OverflowError):
            raise ValueError('forecast assumptions are missing or invalid') from None
        if not 2 <= years <= 20 or not 0 <= terminal < min(rate-spread, rate-.01) or spread < 0:
            raise ValueError('discount or growth assumptions are invalid')
        current_revenue = ttm['total_revenue'] if interim else values['total_revenue_current']
        current_cfo = ttm['cash_from_operations'] if interim else values['cash_from_operations_current']
        current_capex = ttm['capex'] if interim else values['capex_current']
        current_stock = ttm['stock_compensation'] if interim else values['stock_compensation_current']
        prior_revenue = values['total_revenue_current'] if interim else values['total_revenue_prior']
        prior_capex = values['capex_current'] if interim else values['capex_prior']
        current_ratio, prior_ratio = current_capex/current_revenue, prior_capex/prior_revenue
        earlier_ratio = values['capex_prior']/values['total_revenue_prior']
        previous_revenue = values['total_revenue_current'] if interim else values['total_revenue_prior']
        previous_cash = ((values['cash_from_operations_current']-values['stock_compensation_current']) if interim else
                         (values['cash_from_operations_prior']-values['stock_compensation_prior']))
        gross_margin = (current_cfo-current_stock)/current_revenue
        increment = current_revenue-previous_revenue
        incremental_margin = ((current_cfo-current_stock-previous_cash)/increment
                              if increment > 0 else gross_margin)
        # Incremental cash conversion is noisy and can exceed revenue when
        # working capital reverses. Limit the scenario to economically valid
        # margins and disclose it as an assumption, not management guidance.
        incremental_margin = max(0., min(1., incremental_margin))
        cash_targets = {'low':min(gross_margin,incremental_margin),
                        'base':(gross_margin+incremental_margin)/2,
                        'high':max(gross_margin,incremental_margin)}
        terminal_capex = None
        dep = concepts.get('depreciation') or {}
        dep_current, dep_prior = dep.get('current') or {}, dep.get('prior') or {}
        if normalized and config.get('terminal_reinvestment'):
            amount = dep_current.get('val')
            if (isinstance(amount, (int, float)) and not isinstance(amount, bool) and math.isfinite(amount) and amount >= 0
                    and isinstance(dep_prior.get('val'), (int,float)) and not isinstance(dep_prior.get('val'),bool) and math.isfinite(dep_prior['val']) and dep_prior['val'] >= 0
                    and dep_current.get('end') == facts.get('fiscal_year_end')
                    and dep_prior.get('end') == facts.get('prior_fiscal_year_end')
                    and dep_current.get('accn') == ((concepts.get('total_revenue') or {}).get('current') or {}).get('accn')
                    and dep_prior.get('accn') == dep_current.get('accn')):
                # A reported depreciation ratio is a proxy, not a disclosed
                # maintenance budget. Add explicit terminal growth investment.
                investment = float(config['reinvestment_rate'])
                if not math.isfinite(investment) or investment < 0:
                    raise ValueError('terminal reinvestment assumption is invalid')
                terminal_capex = amount/values['total_revenue_current'] + terminal*investment
        def calculate(growth, discount, capex_target=None, cash_target=None, allow_distress=False):
            flow = base_cash; pv = 0.; rows = []
            revenue = current_revenue
            for i in range(years):
                g = terminal+(growth-terminal)*(.5**(i/2)) if normalized else growth+(terminal-growth)*i/(years-1)
                if normalized:
                    revenue *= 1+g
                    # The transition is a scenario, not an issuer-disclosed
                    # split between maintenance and expansion spending.
                    ratio = current_ratio+(capex_target-current_ratio)*min(1., i/4)
                    if terminal_capex is not None and i >= 4:
                        ratio += (min(capex_target,terminal_capex)-capex_target)*min(1.,(i-4)/max(1,years-5))
                    # Apply the observed incremental conversion to revenue
                    # added after the base period, not to all existing sales.
                    gross_cash = current_cfo-current_stock+(revenue-current_revenue)*cash_target
                    flow = gross_cash-revenue*ratio
                else:
                    flow *= 1+g
                pv += flow/(1+discount)**(i+1)
                rows.append({'year':i+1, 'growth':g, 'cash_flow':flow})
            if normalized and flow <= 0 and allow_distress and not config.get('terminal_growth_consistency'):
                # A loss-making continuation cannot support this perpetuity.
                # Treat the bear equity claim as exhausted, rather than use a
                # negative perpetual value or imply an unsupported recovery.
                return {'per_share':0., 'terminal_present_value':0., 'rows':rows,
                        'discount_rate':discount, 'distress_zero':True}
            if normalized and flow <= 0 and not config.get('terminal_growth_consistency'):
                raise ValueError('the modeled sustainable cash flow is nonpositive; a supported recovery forecast is needed')
            if normalized and config.get('terminal_growth_consistency'):
                # Continue the same cash-conversion equation beyond the
                # explicit forecast. The base-period cash amount is fixed;
                # only the revenue-linked part grows in the perpetuity.
                fixed_cash = current_cfo-current_stock-current_revenue*cash_target
                revenue_cash = revenue*(1+terminal)*(cash_target-ratio)
                terminal_pv = (fixed_cash/discount + revenue_cash/(discount-terminal))/(1+discount)**years
                if (terminal_pv <= 0 or pv+terminal_pv <= 0) and allow_distress:
                    return {'per_share':0., 'terminal_present_value':0., 'rows':rows,
                            'discount_rate':discount, 'distress_zero':True}
                if terminal_pv <= 0 or pv+terminal_pv <= 0:
                    raise ValueError('continuing cash flow does not support a positive terminal value')
            else:
                terminal_pv = flow*(1+terminal)/(discount-terminal)/(1+discount)**years
            return {'per_share':(pv+terminal_pv)/shares, 'terminal_present_value':terminal_pv, 'rows':rows, 'discount_rate':discount}
        targets = {'low': current_ratio, 'base': (prior_ratio+earlier_ratio)/2, 'high': min(current_ratio, prior_ratio, earlier_ratio)} if interim else {'low': current_ratio, 'base': (current_ratio+prior_ratio)/2, 'high': min(current_ratio, prior_ratio)}
        # If spending fell, the bear case retains the higher prior intensity.
        targets['low'] = max(prior_ratio, (current_ratio+prior_ratio)/2) if config.get('terminal_reinvestment') else max(current_ratio, prior_ratio)
        cases = {name: calculate(max(-.99, initial+offset) if normalized else max(-.10, min(growth_cap, initial+offset)), rate+rate_offset, targets[name], cash_targets[name], allow_distress=name == 'low')
                 for name, offset, rate_offset in (('low',-.03,spread),('base',0,0),('high',.03,-spread))}
        sensitivity = {name: calculate(initial, rate+offset, targets['base'], cash_targets['base']) for name,offset in (('lower_rate',-.01),('higher_rate',.01))}
        result = [cases[x]['per_share'] for x in ('low','base','high')]
        if not result[0] <= result[1] <= result[2]: raise ValueError('scenario values are not ordered')
        output = {'status':'computed','model':'owner_earnings_scenarios','inputs':values,'shares':shares,
                'base_cash':base_cash,'anchor_method':'latest','historical_growth':historical_growth,'guidance_growth':guidance_growth,
                'initial_growth':initial,'interim_evidence':interim,'low':result[0],'mid':result[1],'high':result[2],
                'scenarios':cases,'discount_sensitivity':sensitivity}
        if guidance_kind == 'quarterly_yoy':
            output['guidance_kind'] = guidance_kind
            if config.get('quarterly_run_rate'):
                output['guidance_annual_proxy'] = guidance_annual_proxy
        # Favorable reinvestment stress, not a target: retain capital spending
        # at the lower of the latest or preceding annual share of revenue,
        # use stronger growth and a lower discount rate over a longer horizon.
        if normalized:
            output['capex_normalization'] = {'current_ratio': current_ratio, 'prior_ratio': prior_ratio, 'targets': targets}
            output['cash_conversion'] = {'current_margin':gross_margin, 'incremental_margin':incremental_margin, 'targets':cash_targets}
            if terminal_capex is not None:
                output['terminal_capex_basis'] = {'depreciation': amount, 'annual_revenue': values['total_revenue_current'],
                    'growth_reinvestment_per_revenue': investment, 'ratio': terminal_capex}
        stress_capex = min(current_capex, current_revenue * prior_capex / prior_revenue)
        stress_cash = current_cfo - stress_capex - current_stock
        stress_growth = max(.10, min(.25, historical_growth + .05))
        stress_years, stress_rate = max(10, years), rate - spread
        if stress_cash > 0 and stress_growth > initial:
            flow, pv = stress_cash, 0.
            for i in range(stress_years):
                g = stress_growth + (terminal - stress_growth) * i / (stress_years - 1)
                flow *= 1 + g
                pv += flow / (1 + stress_rate) ** (i + 1)
            tv = flow * (1 + terminal) / (stress_rate - terminal) / (1 + stress_rate) ** stress_years
            stress_value = (pv + tv) / shares
            # Different cash-flow equations can make this separate sensitivity
            # less favorable despite its input labels. Never use it as an
            # upside stress, or in a Sell rule, unless it exceeds the bull.
            if stress_value > result[2]:
                output['reinvestment_stress'] = {'cash_anchor': stress_cash, 'capex_anchor': stress_capex,
                    'growth': stress_growth, 'years': stress_years, 'discount_rate': stress_rate,
                    'per_share': stress_value}
        # This reverses the same cash-flow model; it is not a market forecast.
        if isinstance(reference_price, (int, float)) and not isinstance(reference_price, bool) and math.isfinite(reference_price) and reference_price > 0:
            upper = 2.0
            lower = -.9
            lower_value = None
            for candidate in (-.9, -.5, -.2, 0., .1):
                try:
                    lower_value = calculate(candidate, rate, targets['base'], cash_targets['base'])['per_share']
                    lower = candidate
                    break
                except ValueError:
                    continue
            try:
                upper_value = calculate(upper, rate, targets['base'], cash_targets['base'])['per_share']
            except ValueError:
                upper_value = None
            if lower_value is not None and upper_value is not None and lower_value <= reference_price <= upper_value:
                for _ in range(80):
                    mid = (lower + upper) / 2
                    if calculate(mid, rate, targets['base'], cash_targets['base'])['per_share'] < reference_price:
                        lower = mid
                    else:
                        upper = mid
                output['implied_initial_cash_growth'] = (lower + upper) / 2
        return output
    except KeyError as exc:
        return {'status':'not computed','reason':'missing or incomplete annual ' + str(exc.args[0]).replace('_', ' '),'inputs':values}
    except ValueError as exc:
        return {'status':'not computed','reason':str(exc),'inputs':values}
    except (TypeError, OverflowError, ZeroDivisionError):
        return {'status':'not computed','reason':'annual filing inputs or forecast assumptions are incomplete or invalid','inputs':values}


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


def filing_forecast(facts: dict, shares: float | None, config: dict, reference_price: float | None = None) -> dict:
    """Build an explicit, assumption-driven operating forecast from annual facts.

    Allocate reported net capital spending between an assumed growth component
    and a residual. Incremental reinvestment is an explicit fraction of
    additional revenue. This allocation is a scenario, not an issuer-reported
    maintenance/growth split. GAAP operating
    income retains employee equity compensation as an ongoing economic cost;
    future grants are not also modeled as perpetual share dilution. Outstanding
    awards and option proceeds require a separate equity-claims adjustment.
    Working capital and cash taxes are assumptions, not issuer guidance.
    """
    concepts = facts.get('concepts', {})
    def get(name, period='current'):
        item = (concepts.get(name) or {}).get(period) or {}
        value = item.get('val')
        return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None
    keys = ('total_revenue', 'operating_income', 'depreciation', 'capex', 'stock_compensation',
            'cash_and_equivalents', 'marketable_securities', 'long_term_debt', 'current_debt', 'short_term_debt')
    inputs = {key: get(key) for key in keys}
    inputs['prior_revenue'] = get('total_revenue', 'prior')
    inputs['shares'] = shares
    # GAAP operating income already includes share-based compensation. Its
    # separate reported amount is not an input to this calculation.
    missing = [key.replace('_', ' ') for key, value in inputs.items() if value is None and key != 'stock_compensation']
    convertible = any('convertible' in str((concepts.get(key) or {}).get('tag', '')).lower() and get(key) is not None for key in ('long_term_debt', 'current_debt', 'short_term_debt'))
    limits = (['missing ' + ', '.join(missing)] if missing else [])
    if convertible:
        limits.append('convertible debt requires a settlement and dilution model')
    if all(inputs[k] is not None for k in ('operating_income', 'depreciation', 'capex')):
        operating = inputs['operating_income']
        if operating <= 0:
            limits.append('operating income is nonpositive; a supported recovery model is needed')
    equity_method = get('equity_method_investments')
    if equity_method is not None and equity_method != 0:
        inputs['equity_method_investments'] = equity_method
        limits.append('equity-method investments require a separately sourced valuation; operating income excludes equity-method earnings and carrying value is not fair value')
    if limits:
        return {'status': 'not computed', 'reason': '; '.join(limits), 'inputs': inputs}
    investments_tag = str((concepts.get('marketable_securities') or {}).get('tag') or '').split(':')[-1]
    if investments_tag and investments_tag not in {'OtherShortTermInvestments', 'AvailableForSaleSecuritiesDebtSecuritiesCurrent', 'ShortTermInvestments'}:
        return {'status': 'not computed', 'reason': 'investment balance may overlap with cash equivalents', 'inputs': inputs}
    fiscal_end = facts.get('fiscal_year_end')
    if fiscal_end:
        balance_keys = ('cash_and_equivalents', 'marketable_securities', 'long_term_debt', 'current_debt', 'short_term_debt')
        if any(((concepts.get(key) or {}).get('current') or {}).get('end') != fiscal_end for key in balance_keys):
            return {'status': 'not computed', 'reason': 'balance-sheet components do not share the annual fiscal period', 'inputs': inputs}
        flow_keys = ('total_revenue', 'operating_income', 'depreciation', 'capex')
        periods = [((concepts.get(key) or {}).get('current') or {}) for key in flow_keys]
        start = periods[0].get('start')
        try:
            duration = (date.fromisoformat(fiscal_end) - date.fromisoformat(start)).days + 1
        except (TypeError, ValueError):
            duration = 0
        if not 350 <= duration <= 380 or any(item.get('start') != start or item.get('end') != fiscal_end for item in periods):
            return {'status': 'not computed', 'reason': 'operating inputs do not share a supported annual fiscal period', 'inputs': inputs}
        previous = ((concepts.get('total_revenue') or {}).get('prior') or {})
        try:
            previous_start, previous_end = date.fromisoformat(previous['start']), date.fromisoformat(previous['end'])
            previous_duration = (previous_end - previous_start).days + 1
            consecutive = (date.fromisoformat(start) - previous_end).days == 1
        except (KeyError, TypeError, ValueError):
            previous_duration, consecutive = 0, False
        if not 350 <= previous_duration <= 380 or not consecutive:
            return {'status': 'not computed', 'reason': 'prior revenue is not a comparable consecutive annual period', 'inputs': inputs}
    revenue, prior = inputs['total_revenue'], inputs['prior_revenue']
    if revenue <= 0 or prior <= 0 or shares <= 0:
        return {'status': 'not computed', 'reason': 'revenue, prior revenue, or shares are not positive', 'inputs': inputs}
    if any(inputs[k] < 0 for k in ('depreciation','capex','cash_and_equivalents','marketable_securities','long_term_debt','current_debt','short_term_debt')) or (inputs['stock_compensation'] is not None and inputs['stock_compensation'] < 0):
        return {'status': 'not computed', 'reason': 'negative asset, debt, or expense input requires manual review', 'inputs': inputs}
    tax_rate = float(config['tax_rate'])
    tax = max(0.0, inputs['operating_income']) * tax_rate
    # Last year's total capex can already include growth investment. Do not
    # treat all of it as maintenance and then charge the same growth again.
    # The assumed growth allocation is capped at reported net capex; it is
    # not a claim that the company disclosed a maintenance/growth split.
    historical_growth_investment = max(0., revenue - prior) * float(config['reinvestment_rate'])
    residual_net_capex = max(0., inputs['capex'] - inputs['depreciation'] - historical_growth_investment)
    pre_reinvestment = inputs['operating_income'] - tax - residual_net_capex
    if pre_reinvestment <= 0:
        return {'status': 'not computed', 'reason': 'operating income after assumed tax plus depreciation less capital spending is nonpositive; a supported recovery model is needed', 'inputs': inputs}
    margin = pre_reinvestment / revenue
    net_cash = inputs['cash_and_equivalents'] + inputs['marketable_securities'] - inputs['long_term_debt'] - inputs['current_debt'] - inputs['short_term_debt']
    growth = min(float(config['growth_cap']), max(-0.2, revenue / prior - 1))
    years = int(config['forecast_years']); terminal = float(config['terminal_growth'])
    if years < 2 or years > 20 or not 0 <= tax_rate <= 1:
        raise ValueError('forecast years or tax rate invalid')
    # Existing GAAP operating income already expensed equity grants. Retain that
    # expense as the cost of future grants; a second perpetual dilution charge
    # would charge those future grants twice. This does not value past awards.
    dilution = 0.0
    scenarios = {}
    scenario_growth = {'growth_downside': min(growth * .5, growth * 1.3),
                       'base': growth,
                       'growth_upside': max(growth * .5, growth * 1.3)}
    for label, scenario_initial in scenario_growth.items():
        initial = max(-0.2, min(float(config['growth_cap']), scenario_initial))
        rates = [initial + (terminal - initial) * (i / (years - 1)) for i in range(years)]
        spread = float(config.get('discount_spread', 0))
        discount = float(config['discount_rate']) + (spread if label == 'growth_downside' else -spread if label == 'growth_upside' else 0)
        scenarios[label] = forecast_value(revenue=revenue, cash_margin=margin, growth_rates=rates,
            reinvestment_rate=float(config['reinvestment_rate']), discount_rate=discount,
            terminal_growth=terminal, net_cash=net_cash, shares=shares, annual_dilution=dilution)
        scenarios[label]['discount_rate'] = discount
    if any(scenario['terminal_pv_per_share'] <= 0 for scenario in scenarios.values()):
        return {'status': 'not computed', 'reason': 'terminal operating cash flow is not positive under the assumptions', 'inputs': inputs}
    values = {k: v['equity_per_share'] for k,v in scenarios.items()}
    result = {'status': 'computed', 'low': min(values.values()), 'mid': values['base'], 'high': max(values.values()), 'inputs': inputs, 'net_cash': net_cash,
              'cash_margin_basis': 'net_capex_allocation_v1', 'residual_net_capex': residual_net_capex,
              'initial_growth': growth, 'cash_margin': margin, 'tax': tax, 'dilution_rate': dilution, 'assumptions': dict(config), 'scenarios': scenarios}
    if isinstance(reference_price, (int, float)) and not isinstance(reference_price, bool) and math.isfinite(reference_price) and reference_price > 0:
        base_rates = [row['growth'] for row in scenarios['base']['rows']]
        args = dict(revenue=revenue, growth_rates=base_rates, reinvestment_rate=float(config['reinvestment_rate']),
                    discount_rate=float(config['discount_rate']), terminal_growth=terminal, net_cash=net_cash,
                    shares=shares, annual_dilution=dilution)
        zero = forecast_value(cash_margin=0, **args)['equity_per_share']
        one = forecast_value(cash_margin=1, **args)['equity_per_share']
        if one > zero:
            result['reference_price'] = float(reference_price)
            result['implied_cash_margin'] = (reference_price - zero) / (one - zero)
    return result


def convertible_settlement_scenarios(*, equity_before_convertible: float,
                                    shares: float, principal: float,
                                    conversion_shares: float,
                                    capped_call_shares: float) -> dict:
    """Compare stylized cash and share settlement without counting both.

    All inputs must be sourced for the same balance-sheet date. The cash case
    assumes principal is settled for cash with no conversion premium. The share
    case assumes the whole convertible is settled in gross shares and deducts
    explicitly established capped-call shares. Actual settlement may be mixed;
    this function does not model premium cash or price-dependent cap outcomes.
    """
    values = (equity_before_convertible, shares, principal, conversion_shares, capped_call_shares)
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in values):
        raise ValueError('all convertible scenario inputs must be known finite values')
    if shares <= 0 or principal < 0 or conversion_shares < 0 or capped_call_shares < 0 or capped_call_shares > conversion_shares:
        raise ValueError('invalid convertible settlement inputs')
    return {'cash_settled': (equity_before_convertible - principal) / shares,
            'share_settled': equity_before_convertible / (shares + conversion_shares - capped_call_shares)}
