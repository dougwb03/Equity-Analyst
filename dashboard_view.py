"""Read saved desk artifacts for the client dashboard. No investment decisions are made here."""
from __future__ import annotations

import json
import html
import math
import re
from datetime import date, timedelta
from pathlib import Path


def packet(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def section(text: str, heading: str) -> str:
    match = re.search(r'(?ms)^## ' + re.escape(heading) + r'\s*\n(.*?)(?=^## |\Z)', text)
    return match.group(1).strip() if match else ''


def withhold_legacy_peer_conclusions(report: str, peers: list[dict], target: dict | None = None) -> str:
    """Keep saved reports intact while withholding unvalidated historical peers."""
    from scripts.peer_suitability import SCREEN_VERSION, saved_mix_mismatch
    supported = [peer for peer in peers if peer.get('business_suitability') == 'supported']
    mix_mismatch = bool(target and saved_mix_mismatch(target, peers))
    if not mix_mismatch and (not peers or (supported and all(peer.get('business_screen_version') == SCREEN_VERSION for peer in supported)) or (not supported and any(peer.get('business_screen_version') == SCREEN_VERSION for peer in peers))):
        return report
    explanation = (('The saved peers do not establish comparable retail and technology-infrastructure activities. '
                    'The consolidated relative price and peer conclusion are withheld.') if mix_mismatch else
                   ('Business comparability was not established under the current peer screen. '
                    'The historical relative price and peer conclusion are withheld.'))
    for heading in ('Peer-relative valuation', 'Relative value analysis'):
        report = re.sub(r'(?ms)^## ' + re.escape(heading) + r'\s*\n.*?(?=^## |\Z)',
                        lambda _: f'## {heading}\n\n{explanation}\n\n', report, count=1)
    report = re.sub(r'(?m)^\*\*Peer evidence:\*\*.*$', '**Peer evidence:** ' + explanation, report)
    report = re.sub(r'(?im)^\*\*Evidence in conflict:\*\*[^\n]*\bpeer\b[^\n]*$',
                    '**Evidence in conflict:** Historical peer comparisons are withheld pending business validation.', report)
    return report



def strategy_highlights(text: str, limit: int = 2) -> str:
    """Select the first distinct cited actions and their paired implications."""
    blocks = re.findall(r'(?ms)^\*\*(?:Expansion|Product development|Capital allocation|Operating action|Forward outlook):\*\*.*?(?=^\*\*(?:Expansion|Product development|Capital allocation|Operating action|Forward outlook):\*\*|\Z)', text)
    return '\n\n'.join(block.strip() for block in blocks[:limit])

def dashboard_data(run: Path, report_path: Path | None = None) -> dict:
    sheets = sorted(run.glob('worksheet_*.md'))
    try:
        worksheet = sheets[-1].read_text(encoding='utf-8') if sheets else ''
    except OSError:
        worksheet = ''
    report_text = ''
    if report_path is not None:
        try:
            report_text = report_path.read_text(encoding='utf-8', errors='replace')
            marker = re.search(r'(?m)^## Worksheet(?: — sole authoritative client view)?\s*$', report_text)
            # A selected report is authoritative for its own embedded worksheet.
            # Do not silently substitute a newer worksheet from the same folder.
            worksheet = report_text[marker.end():] if marker else ''
        except OSError:
            worksheet = ''
    rec = re.search(r'(?m)^- \*\*Recommendation: (Buy|Hold|Sell)\.\*\*\s*(.*)$', worksheet)
    conviction = re.search(r'(?im)^- Conviction:\s*(.*)$', worksheet)
    annual = packet(run / 'bull_bear_thesis.json')
    forecast = packet(run / 'forecast_valuation.json')
    market = packet(run / 'market_data.json')
    guidance = packet(run / 'guidance_monitor.json')
    if guidance:
        from scripts.guidance_monitor import matched_guidance_summary
        guidance['guidance_action'], guidance['guidance_signal'] = matched_guidance_summary(guidance)
    manifest = packet(run / 'run_manifest.json')
    peer = packet(run / 'peer_relative_valuation.json')
    filings = packet(run / '02_step_2_output.json')
    try:
        thesis = (run / 'bull_bear_thesis.md').read_text(encoding='utf-8')
    except OSError:
        thesis = ''
    if report_path is not None:
        # A saved report is authoritative for its own embedded conditions.
        # Do not silently substitute a later side artifact from the folder.
        thesis = section(report_text, 'Filing-bounded Bull / Base / Bear thesis matrix')
    return {'recommendation': rec.group(1) if rec else None,
            'rationale': rec.group(2) if rec else '',
            'conviction': conviction.group(1) if conviction else 'Not established',
            'worksheet': worksheet, 'manifest': manifest, 'annual': annual,
            'forecast': forecast, 'market': market, 'guidance': guidance,
            'peer': peer, 'filings': filings, 'thesis': thesis}


def price_rows(data: dict) -> list[dict]:
    rows = []
    for row in data.get('rows', []):
        try:
            day = date.fromisoformat(str(row['date'])[:10])
            close = float(row['close'])
            volume = float(row['volume']) if row.get('volume') is not None else None
            if not math.isfinite(close) or close <= 0:
                continue
            if volume is not None and (not math.isfinite(volume) or volume < 0):
                volume = None
            rows.append({'date': day, 'close': close, 'volume': volume})
        except (ValueError, TypeError, KeyError):
            continue
    return sorted(rows, key=lambda r: r['date'])


def price_window(rows: list[dict], days: int) -> list[dict]:
    if not rows:
        return []
    cutoff = rows[-1]['date'] - timedelta(days=days)
    return [row for row in rows if row['date'] >= cutoff]


def money(value) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return 'Not available'
    if abs(value) >= 1e9:
        return f"{'-' if value < 0 else ''}${abs(value) / 1e9:,.2f}B"
    if abs(value) >= 1e6:
        return f"{'-' if value < 0 else ''}${abs(value) / 1e6:,.2f}M"
    return f"{'-' if value < 0 else ''}${abs(value):,.2f}"


def percent(value) -> str:
    return f'{value * 100:,.1f}%' if not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value) else 'Not available'


def financial_markdown(text: str) -> str:
    """Escape currency delimiters for Markdown without changing code or source comments."""
    parts = re.split(r'(```[^\n]*\n[\s\S]*?```|`[^`\n]*`|<!--[\s\S]*?-->|https?://[^\s<>)]+)', text)
    for index in range(0, len(parts), 2):
        parts[index] = re.sub(r'(?<!\\)\$(?=\s*-?(?:\d|\.\d))', r'\\$', parts[index])
    return ''.join(parts)


def quarterly_value(row: dict) -> str:
    """Format a displayed quarterly value without changing its stored units."""
    value, units = row.get('Value'), str(row.get('Units') or '')
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return 'Not available'
    if units == 'USD':
        return money(value)
    if units.lower() in ('usd per diluted share', 'usd per share'):
        return f'{money(value)} per share'
    return f'{value:,.2f} {units}'.strip()


def scenario_cards(data: dict, run: Path) -> list[dict]:
    """Present saved thesis conditions and supported worksheet scenarios."""
    thesis = (data.get('thesis') or '').replace('\\$', '$')
    rows = []
    for line in thesis.splitlines():
        cells = [cell.strip() for cell in line.strip().strip('|').split('|')]
        if len(cells) == 5 and cells[0] in ('Revenue trend', 'Operating margin', 'Cash flow and debt'):
            rows.append(cells)
    guidance = (data.get('annual') or {}).get('annual_guidance_scenario') or (data.get('annual') or {}).get('guidance_scenario') or {}
    guided = None
    try:
        source = guidance['source_file']; line = int(guidance['line']); target = str(guidance['target'])
        saved = (run / '8-K_exhibit_99_1.txt').read_text(encoding='utf-8').splitlines()
        if (source == '8-K_exhibit_99_1.txt' and 1 <= line <= len(saved)
                and target in ' '.join(saved[line-1].split()) and target in thesis.replace('\\$', '$')):
            guided = f"{guidance['metric']} · {guidance['period']}: {target}"
    except (KeyError, OSError, TypeError, ValueError):
        pass
    forecast = data.get('forecast') or {}
    # The existing description checks the saved worksheet and value alignment.
    value_ready = (forecast.get('model') == 'owner_earnings_scenarios'
                   and valuation_description(data).startswith('Owner-earnings estimate'))
    result = []
    for label, index, value_key, prefix in (('Bull',2,'high','Above'), ('Base',1,'mid','Within'), ('Bear',3,'low','Below')):
        conditions = []
        if guided:
            conditions.append(f'{prefix} management guidance range — {guided}.')
        for row in rows:
            if guided and row[0] == 'Revenue trend':
                continue
            value = row[index]
            if value and not re.search(r'not (?:established|meaningful)|missing|reassess|instead|unknown', value, re.I):
                conditions.append(f'{row[0]}: {value}.')
            if len(conditions) >= 2:
                break
        if not conditions and not value_ready:
            continue
        result.append({'label':label, 'conditions':conditions,
                       'value':money(forecast[value_key]) if value_ready else None})
    return result


def investment_snapshot(data: dict, run: Path) -> dict[str, list[str]]:
    """Select only existing reported signals and saved, measurable monitors."""
    derived = (data.get('annual') or {}).get('derived') or {}
    strengths, risks, monitors = [], [], []
    margin, cash, growth = (derived.get(k) for k in ('operating_margin','free_cash_flow_proxy','revenue_growth'))
    if isinstance(margin,(int,float)) and not isinstance(margin,bool) and math.isfinite(margin):
        (strengths if margin > 0 else risks if margin < 0 else []).append(f'Annual operating margin: {percent(margin)}.')
    if isinstance(cash,(int,float)) and not isinstance(cash,bool) and math.isfinite(cash):
        (strengths if cash > 0 else risks if cash < 0 else []).append(f'Annual cash flow after capital spending: {money(cash)}.')
    if isinstance(growth,(int,float)) and not isinstance(growth,bool) and math.isfinite(growth) and growth < 0:
        risks.append(f'Annual revenue changed {percent(growth)}.')
    conversion=derived.get('cash_conversion')
    if isinstance(conversion,(int,float)) and not isinstance(conversion,bool) and math.isfinite(conversion) and conversion < 1:
        risks.append(f'Annual operating cash flow was {conversion:.2f}× net income.')
    from scripts.peer_interpretation import recent_context
    for item in recent_context(run):
        if not item.startswith('Recent result'):
            continue
        evidence = item.split(': ',1)[-1]
        if re.search(r'\b(?:decreased|declined|decline)\b', evidence, re.I):
            risks.insert(0,evidence)
        elif re.search(r'\b(?:increased|grew|growth)\b', evidence, re.I):
            strengths.insert(0,evidence)
        break
    cards = scenario_cards(data, run)
    base = next((card for card in cards if card['label']=='Base'), None)
    if base:
        monitors.extend(base['conditions'])
    return {'strengths':strengths[:2], 'risks':risks[:2], 'monitors':monitors[:3]}


def valuation_description(data: dict) -> str:
    """Describe only a range that belongs to the selected worksheet."""
    forecast = data.get('forecast') or {}
    worksheet = data.get('worksheet') or ''
    if forecast.get('status') != 'computed' or not all(
            not isinstance(forecast.get(k), bool) and isinstance(forecast.get(k), (int, float)) and math.isfinite(forecast[k])
            for k in ('low', 'mid', 'high')):
        return ''
    range_line = (f"Low value per share: {forecast['low']:.4f}; mid value per share: {forecast['mid']:.4f}; "
                  f"high value per share: {forecast['high']:.4f}.")
    if range_line not in worksheet:
        return ''
    values = ' / '.join(money(forecast[k]) for k in ('low', 'mid', 'high'))
    if forecast.get('model') == 'owner_earnings_scenarios' and '- Owner-earnings forecast:' in worksheet:
        text = ('Owner-earnings estimate, low / base / high: ' + values + ' per share. '
                'This approximation deducts capital spending and stock compensation from operating cash flow. '
                'It is not conventional free cash flow to equity: it assumes no net new borrowing and does not separately add cash or deduct debt. '
                'Growth, discount rates and future cash conversion are assumptions; the range is not a price target.')
        for line in worksheet.splitlines():
            if line.startswith(('- Implied upside or downside versus the reference price:', '- Initial base growth assumption:', '- Growth basis:', '- Base operating assumptions:', '- Long-term capital spending:', '- Growth horizon:')):
                text += ' ' + line[2:]
        sensitivity = forecast.get('discount_sensitivity') or {}
        lower, higher = sensitivity.get('lower_rate') or {}, sensitivity.get('higher_rate') or {}
        if all(not isinstance(item.get(key), bool) and isinstance(item.get(key), (int, float)) and math.isfinite(item[key])
               for item in (lower, higher) for key in ('discount_rate', 'per_share')) and (
                f"{lower['discount_rate']*100:.2f}% gives {lower['per_share']:.4f} per share; "
                f"{higher['discount_rate']*100:.2f}% gives {higher['per_share']:.4f} per share.") in worksheet:
            text += (f" Holding other base assumptions fixed, {percent(lower['discount_rate'])} and {percent(higher['discount_rate'])} "
                     f"discount rates give {money(lower['per_share'])} and {money(higher['per_share'])} per share.")
        stress = forecast.get('reinvestment_stress') or {}
        amount = stress.get('per_share')
        if (not isinstance(amount, bool) and isinstance(amount, (int, float)) and math.isfinite(amount)
                and f"Favorable reinvestment stress: {amount:.4f} per share." in worksheet):
            text += f" A favorable stress using earlier investment intensity and stronger growth gives {money(amount)} per share; it is not a value ceiling."
        return text
    return ('Illustrative valuation, low / base / high: ' + values +
            ' per share. The component model has unresolved equity-bridge limits; this is not a validated price target.')


def safe_error(stage: str) -> str:
    return f'The desk could not complete the {stage} stage. The run is incomplete. Check the technical log, then retry.'


def recommendation_reasons(rationale: str, worksheet: str = '') -> list[str]:
    """Present the worksheet's own rationale in at most three points."""
    sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+(?=[A-Z])', rationale.strip())
                 if s.strip() and s.strip() != 'The scenarios are estimates, not price targets.']
    if sentences and re.search(r'does not establish a filing.supported forecast range', rationale, re.I):
        # The following worksheet sentences restate that one evidence limit.
        # Use independently checked strength signals as a separate point only
        # when the worksheet explicitly records both.
        result = [sentences[0]]
        strength = re.search(r'(?im)^- Financial-strength review:\s*Confirmed:\s*(.*?)(?:\.\s*Weaknesses:|$)', worksheet)
        if strength and 'positive operating income' in strength.group(1).lower() and 'positive cash-flow proxy' in strength.group(1).lower():
            result.append('The filing supports positive operating income and a positive cash-flow proxy; these do not establish a share value.')
        return result
    if len(sentences) > 3:
        return sentences[:2] + [' '.join(sentences[2:])]
    return sentences


STATEMENTS = {
    'Income Statement': [('Revenue', 'total_revenue'), ('Operating income', 'operating_income'), ('Net income', 'net_income'), ('Diluted EPS', 'diluted_eps')],
    'Balance Sheet': [('Cash and equivalents', 'cash_and_equivalents'), ('Short-term investments', 'marketable_securities'), ('Current debt', 'current_debt'), ('Short-term debt', 'short_term_debt'), ('Long-term debt', 'long_term_debt'), ('Equity-method investments', 'equity_method_investments'), ('Stockholders’ equity', 'stockholders_equity')],
    'Cash Flow Statement': [('Operating cash flow', 'cash_from_operations'), ('Capital expenditure', 'capex'), ('Depreciation and amortization', 'depreciation'), ('Stock compensation', 'stock_compensation')],
}


def financial_statement(run: Path, statement: str) -> list[dict]:
    """Return selected annual filing facts and checked annual release inputs."""
    facts = packet(run / 'facts.json').get('concepts', {})
    forecast = packet(run / 'forecast_valuation.json')
    annual = forecast.get('interim_evidence') or {}
    # The worksheet verifies this release packet before publishing a computed
    # forecast. Reuse the same annual basis rather than showing an older 10-K
    # as the current statement. Keep the 10-K value as the prior comparison.
    release_keys = {'total_revenue', 'net_income', 'cash_from_operations', 'capex', 'stock_compensation'}
    annual_ok = forecast.get('status') == 'computed' and annual.get('period_kind') == 'annual'
    result = []
    for label, key in STATEMENTS.get(statement, []):
        concept = facts.get(key) or {}
        if annual_ok and key in release_keys and isinstance(annual.get(key), list) and len(annual[key]) == 2:
            old = concept.get('current') or {}
            try:
                prior_end = date.fromisoformat(annual['prior_period_end'])
                end = date.fromisoformat(annual['period_end'])
                from datetime import timedelta
                if old.get('end') == str(prior_end) and old.get('val') == annual[key][1] and 350 <= (end-prior_end).days <= 380:
                    concept = {'tag':'earnings release, annual statement',
                               'current':{'start':str(prior_end+timedelta(days=1)), 'end':str(end), 'val':annual[key][0], 'form':'8-K', 'accn':annual.get('source', '8-K_exhibit_99_1.txt')},
                               'prior':old}
            except (KeyError, TypeError, ValueError):
                pass
        if key == 'depreciation' and forecast.get('status') == 'computed':
            recovered = (forecast.get('input_sources') or {}).get('depreciation') or {}
            if recovered.get('tag') == 'filing:cash_flow_depreciation' and not (concept.get('current') or {}).get('val'):
                concept = recovered
        for version in ('current', 'prior'):
            fact = concept.get(version)
            if not isinstance(fact, dict) or isinstance(fact.get('val'), bool) or not isinstance(fact.get('val'), (int, float)) or not math.isfinite(fact['val']):
                continue
            try:
                end = date.fromisoformat(fact['end'])
                start = date.fromisoformat(fact['start']) if fact.get('start') else None
            except (ValueError, KeyError, TypeError):
                continue
            if statement == 'Balance Sheet':
                if start is not None:
                    continue
            elif start is None or not 330 <= (end - start).days <= 380:
                continue
            result.append({'Line item': label, 'Period start': str(start) if start else 'As of',
                           'Period end': str(end), 'Value': fact['val'],
                           'Units': 'USD per share' if key == 'diluted_eps' else 'USD',
                           'Basis': 'Reported GAAP', 'Source': f"{fact.get('form', 'filing')} {fact.get('accn', 'accession not established')} · {concept.get('tag', 'tag not established')}"})
        matching = [row for row in result if row['Line item'] == label]
        if len(matching) == 2:
            current, prior = matching
            current_end, prior_end = date.fromisoformat(current['Period end']), date.fromisoformat(prior['Period end'])
            aligned = 350 <= (current_end - prior_end).days <= 380
            if current['Period start'] != 'As of' and prior['Period start'] != 'As of':
                current_length = (current_end - date.fromisoformat(current['Period start'])).days
                prior_length = (prior_end - date.fromisoformat(prior['Period start'])).days
                aligned = aligned and abs(current_length - prior_length) <= 7
            if aligned and prior['Value'] > 0:
                current['Year-over-year change'] = (current['Value'] / prior['Value'] - 1) * 100
    return result


def quarterly_income(run: Path) -> list[dict]:
    """Reuse matched quarterly actuals from the saved guidance packet without inference."""
    guidance = packet(run / 'guidance_monitor.json')
    rows, seen = [], set()
    for item in guidance.get('guidance_delivery') or []:
        if not isinstance(item, dict) or not isinstance(item.get('actual'), dict):
            continue
        actual = item['actual']
        metric = actual.get('metric')
        if metric not in ('net revenue', 'product revenue', 'diluted earnings per share', 'non-GAAP operating margin'):
            continue
        try:
            year, quarter = int(actual['year']), int(actual['quarter'])
            value = float(actual['value'])
            if quarter not in (1, 2, 3, 4) or not math.isfinite(value):
                continue
        except (KeyError, ValueError, TypeError):
            continue
        key = (metric, year, quarter, actual.get('basis'))
        if key in seen:
            continue
        seen.add(key)
        rows.append({'Line item': metric, 'Fiscal period': f'Q{quarter} FY{year}', 'Value': value,
                     'Units': actual.get('units', 'not established'), 'Basis': actual.get('basis', 'not established'),
                     'Source': f"{actual.get('accession', 'accession not established')} · {actual.get('source_file', '')} line {actual.get('line', '')}",
                     'Note': (str(actual.get('note', '')) + (f" (line {actual['note_line']})" if actual.get('note_line') else ''))})
    return rows


def latest_release_profile(run: Path) -> dict:
    """Use the same independently checked annual release as the worksheet."""
    forecast = packet(run / 'forecast_valuation.json')
    annual = forecast.get('interim_evidence') or {}
    if forecast.get('status') != 'computed' or annual.get('period_kind') != 'annual':
        return {}
    rows = financial_statement(run, 'Income Statement') + financial_statement(run, 'Cash Flow Statement')
    period = annual.get('period_end')
    current = {r['Line item']: r['Value'] for r in rows if r['Period end'] == period and 'earnings release, annual statement' in r['Source']}
    if 'Revenue' not in current or 'Operating cash flow' not in current or 'Capital expenditure' not in current:
        return {}
    return {'period':period, 'revenue':current['Revenue'], 'net_income':current.get('Net income'),
            'free_cash_flow_proxy':current['Operating cash flow']-current['Capital expenditure']}


def report_summary(run: Path, report_path: Path | None = None) -> str:
    """Condense saved research artifacts without producing a new recommendation."""
    data = dashboard_data(run, report_path)
    company = str(data['manifest'].get('company') or data['manifest'].get('ticker') or 'Company')
    ticker = str(data['manifest'].get('ticker') or '')
    lines = [f'# Research summary: {company}' + (f' ({ticker})' if ticker else ''), '', '## Investment decision']
    semantic = packet(run / 'semantic_verification.json')
    marks = verification_rows_for_display(run)
    unresolved = sum(item['Result'].lower() in ('wrong', 'unsupported') for item in marks)
    if semantic.get('status') != 'completed' or not (run / 'verified_report.md').exists() or not marks or unresolved:
        lines += ['', '**Evidence status:** The saved verification record is incomplete or contains unresolved marks. Review it before relying on this summary.']
    if data['recommendation']:
        lines += ['', f"**{data['recommendation'].upper()}**", '',
                  *['- ' + point for point in recommendation_reasons(data['rationale'], data['worksheet'])]]
        lines += ['', 'This model-based research conclusion does not guarantee the estimated value or future return.']
        if data['conviction'] != 'Not established':
            lines += ['', 'Conviction: ' + data['conviction']]
    else:
        lines.append('The saved worksheet does not establish a recommendation.')
    selected_price = data['market'].get('valuation_price') or {}
    if isinstance(selected_price, dict) and isinstance(selected_price.get('close'), (int, float)):
        lines += ['', f"Filing-time reference close: {money(selected_price['close'])} on {selected_price.get('date', 'date not established')}. Source: saved LSEG market data."]
    latest = latest_release_profile(run)
    if latest:
        lines += ['', '## Latest annual earnings release', f"Year ended {latest['period']}; source: saved earnings-release statements.", '',
                  f"- **Revenue:** {money(latest['revenue'])}", f"- **Net income:** {money(latest['net_income'])}",
                  f"- **Operating cash flow after capital spending:** {money(latest['free_cash_flow_proxy'])}"]
    annual = data['annual']
    metrics, derived = annual.get('metrics') or {}, annual.get('derived') or {}
    period = data['filings'].get('10-K', {}).get('report_period') or data['peer'].get('target', {}).get('fiscal_year_end')
    facts = [('Revenue', money((metrics.get('total_revenue') or {}).get('current'))),
             ('Revenue change', percent(derived.get('revenue_growth'))),
             ('Operating margin', percent(derived.get('operating_margin'))),
             ('Net income', money((metrics.get('net_income') or {}).get('current'))),
             ('Operating cash flow after capital spending', money(derived.get('free_cash_flow_proxy')))]
    facts = [(k, v) for k, v in facts if v != 'Not available']
    if facts:
        lines += ['', '## Annual financial profile', 'Annual filing' + (f' — year ended {period}' if period else ' — period not established') + '.', '',
                  *[f'- **{label}:** {value}' for label, value in facts]]
    report_path = run / 'investment_report.md'
    try:
        saved_report = report_path.read_text(encoding='utf-8', errors='replace')
    except OSError:
        saved_report = ''
    from scripts.company_position import build as saved_company_context
    overview = section(saved_report, 'Overview')
    generated_overview, _ = saved_company_context(run)
    if not overview:
        overview = generated_overview
    elif 'Latest release, reported result:' not in overview:
        # Older saved reports can omit the release result even though its
        # cited source remains in the saved packet.
        result = next((line for line in generated_overview.splitlines()
                       if line.startswith('Latest release, reported result:') and '[source:' in line), '')
        if result:
            overview += '\n\n' + result
    sourced = [x.strip() for x in overview.splitlines() if '[source:' in x]
    if sourced:
        selected = sourced[:5]
        result = next((line for line in sourced if line.startswith('Latest release, reported result:')), '')
        if result and result not in selected:
            selected.append(result)
        lines += ['', '## Company overview and recent performance', '\n\n'.join(selected)]
    quarterly = quarterly_income(run)
    if quarterly:
        def fiscal_key(item):
            match = re.fullmatch(r'Q([1-4]) FY(\d{4})', item.get('Fiscal period', ''))
            return (int(match.group(2)), int(match.group(1))) if match else (0, 0)
        latest = max(fiscal_key(item) for item in quarterly)
        latest_rows = [item for item in quarterly if fiscal_key(item) == latest]
        if latest_rows:
            lines += ['', '## Recent reported quarter', *[f"- {row['Fiscal period']} {row['Line item']}: {quarterly_value(row)} ({row['Basis']}; {row['Source'].split(' · ', 1)[-1]})" for row in latest_rows[:4]]]
    positioning = section(saved_report, 'Market Positioning and Growth Outlook')
    if positioning:
        assessments = [x.strip() for x in positioning.splitlines() if re.match(r'^\*\*(?:Demand momentum|Expansion capacity|Strategic durability):', x) and 'not scored' not in x]
        if assessments:
            lines += ['', '## Market positioning', '\n\n'.join(assessments)]
    valuation = valuation_description(data)
    if valuation:
        lines += ['', '## Valuation', valuation]
    relative = packet(run / 'relative_value.json')
    if relative:
        from scripts.peer_interpretation import interpretation
        result = relative.get('result') if isinstance(relative.get('result'), dict) else {}
        try:
            peer_text = interpretation(relative.get('target') or {}, relative.get('peers') or [], result)
            if peer_text.startswith('A relative P/E price is not established:'):
                peer_text = peer_text.split('. ', 1)[0].rstrip('.') + '.'
            lines += ['', '## Peer and relative valuation', peer_text,
                      'The relative comparison is not intrinsic value or a validated price target.']
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            pass
    guidance = data['guidance']
    from scripts.company_position import guidance_context
    from scripts.guidance_presentation import guidance_presentation, guidance_interpretation, management_commentary, summary_guidance
    presented = guidance_presentation(run)
    try:
        revenue_revisions = [row for row in guidance.get('guidance_revisions', [])
                             if row.get('current', {}).get('accession') == guidance.get('current_accession')
                             and re.fullmatch(r'(?:net |total |product )?revenue(?: growth)?', str(row.get('metric', '')), re.I)
                             and row.get('change') in ('cut', 'raised', 'reaffirmed')]
        exceeded = [row for row in guidance.get('guidance_delivery', []) if row.get('outcome') == 'exceeded'
                    and row.get('actual', {}).get('accession') == guidance.get('current_accession')]
        revision = guidance_context(run) if revenue_revisions and all(row in presented['revisions'] for row in revenue_revisions) and all(row in presented['delivery'] for row in exceeded) else ''
    except (TypeError, KeyError, AttributeError, ValueError):
        revision = ''
    delivery = presented['delivery']
    summary_rows = summary_guidance(presented)
    if revision or delivery or summary_rows:
        lines += ['', '## Management guidance and delivery']
        if summary_rows:
            lines += ['', '| Metric | Forecast period | Previous guidance | Latest guidance | Revision |',
                      '|---|---|---|---|---|']
            icons = {'Raised':'🟢', 'Lowered':'🔴', 'Unchanged':'⚪', 'Mixed':'🟠', 'Not compared':'⚪'}
            def cell(value):
                return str(value).replace('|', '\\|').replace('\n', ' ')
            for row in summary_rows:
                direction = f"{icons.get(row['Revision'], '⚪')} {row['Revision']}"
                lines.append('| ' + ' | '.join(cell(row[k]) for k in ('Metric','Forecast period','Previous guidance','Latest guidance')) + ' | ' + direction + ' |')
            lines += ['', 'Previous and latest guidance use matching metric, forecast period, units and accounting basis. A dash means no comparable previous target was established.',
                      'Sources: ' + '; '.join(dict.fromkeys(source for row in summary_rows for source in (row['Previous source'], row['Latest source']) if source)) + '.']
            current_revisions = [r for r in presented['revisions'] if r['current']['accession'] == presented['current_accession']]
            if current_revisions:
                current_revisions.sort(key=lambda r: (r['change'] in ('raised', 'cut'), bool(re.search(r'\b(?:revenue|sales)\b', r['metric'], re.I))), reverse=True)
                lines += ['', guidance_interpretation(current_revisions[0])]
        if revision:
            lines += ['', revision]
        recent = [x for x in presented['delivery'] if x.get('actual', {}).get('accession') == presented.get('current_accession')]
        if recent:
            lines += ['', '**Reported actuals, separate from forecasts**']
        from scripts.guidance_monitor import format_guidance_actual
        for item in recent[:2]:
            actual = item['actual']
            lines.append(f"- {item['metric']} — {item['period']}: {format_guidance_actual(actual)} {item['outcome']} the earlier {item['guidance']} range. Source: {actual['source_file']}:{actual['line']}.")
    quotes = management_commentary(presented, limit=1)
    if quotes:
        quote = quotes[0]
        lines += ['', '## Management commentary', f"“{quote['quote']}” — {quote['speaker']}, {quote['date']}. Source: {quote['source_file']}:{quote['line']} ({quote['accession']}).", '', quote['implication']]
    strategy = strategy_highlights(section(saved_report, 'Future Developments and Strategic Recommendations'), limit=2)
    if not strategy:
        from scripts.company_position import strategy_section
        strategy = strategy_highlights(strategy_section(run), limit=2)
    if strategy:
        lines += ['', '## Strategic developments', strategy]
    thesis = data['thesis']
    table = re.search(r'(?ms)^\| Monitor \|.*?(?=\n\s*\n|\Z)', thesis)
    if table:
        lines += ['', '## Bull / base / bear conditions', '', table.group(0), '', 'These are monitoring conditions, not predictions.']
    guided = re.search(r'(?m)^\*\*Guided operating scenario[^\n]+', thesis)
    if guided:
        lines += ['', guided.group(0)]
    cases = re.search(r'(?ms)^\*\*Investment cases[^\n]*\n(?:- [^\n]+\n){3}[^\n]+', thesis)
    if cases:
        lines += ['', cases.group(0)]
    synthesis_path = run / 'investment_synthesis.md'
    try:
        synthesis = synthesis_path.read_text(encoding='utf-8', errors='replace')
    except OSError:
        synthesis = ''
    conflict = re.search(r'(?m)^\*\*Evidence in conflict:\*\* .+$', synthesis)
    if conflict and re.search(r'\bpeer\b', conflict.group(0), re.I):
        from scripts.peer_interpretation import result_supported
        if not result_supported(relative.get('peers', []), relative.get('result', {}), relative.get('target', {})):
            conflict = None
    if not conflict and (run / 'investment_synthesis.md').exists():
        # Older saved summaries may predate the current deterministic synthesis.
        # Reuse the existing renderer on the saved packets without writing files.
        try:
            from scripts.investment_synthesis import render as render_synthesis
            conflict = re.search(r'(?m)^\*\*Evidence in conflict:\*\* .+$', render_synthesis(run))
        except (OSError, ValueError, TypeError, KeyError):
            conflict = None
    if conflict:
        lines += ['', '## Investment synthesis', conflict.group(0)]
    analyst = packet(run / 'analyst_consensus.json')
    if analyst.get('status') == 'available' and analyst.get('recommendation'):
        lines += ['', '## Analyst consensus', f"Provider category: {analyst['recommendation']}; worksheet action: {data['recommendation'] or 'not established'}. The provider snapshot is external context and does not determine the worksheet action."]
    lines += ['', 'The saved final desk report and verification records contain the full analysis and source evidence.', '']
    return '\n'.join(lines)


def investment_factsheet(run: Path, report_path: Path | None = None) -> str:
    """Render a compact HTML brief from the same saved worksheet and packets."""
    data = dashboard_data(run, report_path)
    summary = report_summary(run, report_path)
    def clean(value):
        value = str(value).replace('\\$', '$')
        value = re.sub(r'<!--\s*\[source: line\|file=([^|]+)\|line=(\d+)\]\s*-->', r'[\1:L\2]', value)
        value = re.sub(r'<!--\s*\[source: xbrl\|tag=([^|]+)\|period=([^|]+)\|value=[^]]+\]\s*-->', r'[\1, \2]', value)
        value = re.sub(r'<!--.*?-->', '', value)
        return html.escape(value.replace('**', '').strip(), quote=True)
    company = clean(data['manifest'].get('company') or data['manifest'].get('ticker') or 'Company')
    ticker = clean(data['manifest'].get('ticker') or '')
    decision = clean((data['recommendation'] or 'Not established').upper())
    rationale = clean(' '.join(recommendation_reasons(data['rationale'], data['worksheet'])) or 'The saved worksheet does not establish a recommendation.')
    decision_class = str(data['recommendation'] or '').lower() if data['recommendation'] in ('Buy', 'Hold', 'Sell') else 'unknown'
    evidence_warning = '<p><strong>Evidence status:</strong> Review the saved verification record before relying on this brief.</p>' if '**Evidence status:**' in summary else ''
    annual = data['annual']; metrics, derived = annual.get('metrics') or {}, annual.get('derived') or {}
    values = [('Revenue', money((metrics.get('total_revenue') or {}).get('current'))),
              ('Revenue change', percent(derived.get('revenue_growth'))),
              ('Operating margin', percent(derived.get('operating_margin'))),
              ('Cash after capital spending', money(derived.get('free_cash_flow_proxy')))]
    cards = ''.join(f'<div class="card"><span>{clean(k)}</span><strong>{clean(v)}</strong></div>' for k,v in values if v != 'Not available')
    annual_period = (data['filings'].get('10-K') or {}).get('report_period') or (data['peer'].get('target') or {}).get('fiscal_year_end')
    annual_label = f"Annual filing, year ended {clean(annual_period)}." if annual_period else 'Annual filing; fiscal period not established.'
    latest = latest_release_profile(run)
    if latest:
        values = [('Revenue', money(latest['revenue'])), ('Net income', money(latest['net_income'])),
                  ('Cash after capital spending', money(latest['free_cash_flow_proxy']))]
        cards = ''.join(f'<div class="card"><span>{clean(k)}</span><strong>{clean(v)}</strong></div>' for k,v in values if v != 'Not available')
        annual_label = f"Annual earnings release, year ended {clean(latest['period'])}."
    annual_section = f'<section><h2>Annual financial profile</h2><div class="cards">{cards}</div><small>{annual_label} See the final report for sources.</small></section>' if cards else ''
    rows = price_rows(data['market'])
    price = f"Latest available daily close: {money(rows[-1]['close'])} · {rows[-1]['date']}" if rows else ''
    def paragraphs(heading, limit=2):
        body = section(summary, heading)
        blocks = [x.strip() for x in body.split('\n\n')]
        return [x for x in blocks if x and not x.startswith('|')][:limit]
    overview_lines = section(summary, 'Company overview and recent performance').splitlines()
    overview = [x.removeprefix('Annual filing, business model: ') for x in overview_lines if x.startswith('Annual filing, business model:')][:1]
    if not overview:
        overview = paragraphs('Company overview and recent performance', 2)
    takeaways = []
    operating = (metrics.get('operating_income') or {}).get('current')
    cash = derived.get('free_cash_flow_proxy')
    if isinstance(operating, (int, float)) and math.isfinite(operating):
        takeaways.append('The annual filing reports an operating profit.' if operating > 0 else 'The annual filing reports an operating loss.' if operating < 0 else 'Annual operating income was zero.')
    if isinstance(cash, (int, float)) and math.isfinite(cash):
        takeaways.append('Annual operating cash flow exceeded capital spending.' if cash > 0 else 'Annual operating cash flow did not exceed capital spending.')
    takeaways += [x.removeprefix('Latest release, reported result: ') for x in overview_lines if x.startswith('Latest release, reported result:')][:1]
    valuation = paragraphs('Valuation', 1)
    peer = paragraphs('Peer and relative valuation', 1)
    if peer:
        sentences = re.split(r'(?<=[.!?])\s+', peer[0])
        peer = [' '.join(sentences[:1 if 'not established' in sentences[0].lower() else 2])]
    guidance = [x.lstrip('- ').strip() for x in section(summary, 'Management guidance and delivery').splitlines()
                if x.strip() and not x.lstrip().startswith('|') and not x.startswith(('Sources:', 'Previous and latest guidance'))][:3]
    strategy = paragraphs('Strategic developments', 2)
    analyst = packet(run / 'analyst_consensus.json')
    consensus = [f"Provider category: {analyst['recommendation']}. External context does not determine the worksheet decision."] if analyst.get('status') == 'available' and analyst.get('recommendation') else []
    monitors = []
    for line in data['thesis'].splitlines():
        cells = [x.strip() for x in line.strip().strip('|').split('|')]
        if len(cells) == 5 and cells[0] in ('Revenue trend', 'Operating margin', 'Cash flow and debt'):
            monitors.append(f"{cells[0]} — bull: {cells[2]}; bear: {cells[3]}.")
    if monitors:
        monitors.append('Compare like periods and accounting definitions; these are conditions, not forecasts.')

    def blocks(title, items):
        if not items:
            return ''
        return f'<section><h2>{clean(title)}</h2>' + ''.join(f'<p>{clean(item)}</p>' for item in items) + '</section>'
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{company} investment brief</title><style>
body{{margin:0;background:#f3f6f6;color:#203345;font:15px/1.5 Arial,sans-serif;overflow-wrap:anywhere}}main{{max-width:950px;margin:auto;padding:24px}}header{{background:#102339;color:white;border-radius:14px;padding:24px}}h1{{margin:0;font-size:26px}}header p{{margin:5px 0;color:#c4d2da}}section{{background:white;border:1px solid #dce5e4;border-radius:10px;padding:18px;margin-top:14px}}h2{{font-size:16px;color:#173f47;margin:0 0 8px}}p{{margin:7px 0}}.decision{{background:#f3f8f7;border-left:5px solid #87959a}}.decision.buy{{border-left-color:#208360}}.decision.hold{{border-left-color:#b18434}}.decision.sell{{border-left-color:#b05050}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:10px}}.card{{background:#eef5f3;border-radius:7px;padding:12px;border-top:3px solid #6b9b90}}.card span{{display:block;color:#516b73;font-size:12px}}.card strong{{font-size:18px;color:#173f47}}.label{{font-size:12px;letter-spacing:.1em;text-transform:uppercase;color:#a8d0c5}}.action{{font-size:25px;font-weight:bold}}small{{color:#627581}}
</style></head><body><main><header><div class="label">Team Ledger · Investment brief</div><h1>{company} {ticker}</h1><p>{clean(price)}</p></header><section class="decision {decision_class}"><div class="action">{decision}</div><p>{rationale}</p>{evidence_warning}</section>{blocks('Investment takeaways',takeaways[:3])}{annual_section}{blocks('Company overview',overview)}{blocks('Valuation',valuation)}{blocks('Peer valuation',peer)}{blocks('Guidance',guidance)}{blocks('Strategic developments',strategy)}{blocks('Investor monitors',monitors[:4])}{blocks('External analyst context',consensus)}<section><small>Based on saved research. The worksheet is the authoritative client decision; forecasts and relative prices are not validated targets. See the final report and verification records for sources and limitations.</small></section></main></body></html>'''


def verification_rows_for_display(run: Path) -> list[dict]:
    """Reformat saved verifier marks for display; do not reinterpret the marks."""
    try:
        verified = (run / 'verified_report.md').read_text(encoding='utf-8', errors='replace')
        report = (run / 'investment_report.md').read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return []
    table = section(verified, 'Verification Marks')
    result = []
    for line in table.splitlines():
        cells = [x.strip().replace('\\|', '|') for x in re.split(r'(?<!\\)\|', line.strip().strip('|'))]
        if len(cells) < 6 or not cells[0].isdigit() or cells[2].lower() not in ('correct', 'wrong', 'unsupported'):
            continue
        index = int(cells[0]) - 1
        claim = re.sub(r'<!--.*?-->', '', report[index]).strip() if 0 <= index < len(report) else ''
        claim = re.sub(r'\s+', ' ', claim)
        if len(claim) > 160:
            claim = claim[:157].rstrip() + '…'
        file = re.search(r'file=([^|\s]+)', cells[4])
        source_line = re.search(r'(?:^|\|)\s*line=(\d+)', cells[4])
        tag = re.search(r'tag=([^|\s]+)', cells[4])
        source = (file.group(1) + (':' + source_line.group(1) if source_line else '')) if file else (tag.group(1) if tag else cells[4])
        result.append({'Claim': claim or f'Report line {cells[0]}', 'Value': cells[1], 'Result': cells[2], 'Source': source, 'Correction': cells[5]})
    return result
