"""Read saved desk artifacts for the client dashboard. No investment decisions are made here."""
from __future__ import annotations

import json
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



def strategy_highlights(text: str, limit: int = 2) -> str:
    """Select the first distinct cited actions and their paired implications."""
    blocks = re.findall(r'(?ms)^\*\*(?:Expansion|Product development|Capital allocation|Operating action|Forward outlook):\*\*.*?(?=^\*\*(?:Expansion|Product development|Capital allocation|Operating action|Forward outlook):\*\*|\Z)', text)
    return '\n\n'.join(block.strip() for block in blocks[:limit])

def dashboard_data(run: Path) -> dict:
    sheets = sorted(run.glob('worksheet_*.md'))
    try:
        worksheet = sheets[-1].read_text(encoding='utf-8') if sheets else ''
    except OSError:
        worksheet = ''
    rec = re.search(r'(?m)^- \*\*Recommendation: (Buy|Hold|Sell)\.\*\*\s*(.*)$', worksheet)
    conviction = re.search(r'(?im)^- Conviction:\s*(.*)$', worksheet)
    annual = packet(run / 'bull_bear_thesis.json')
    forecast = packet(run / 'forecast_valuation.json')
    market = packet(run / 'market_data.json')
    guidance = packet(run / 'guidance_monitor.json')
    manifest = packet(run / 'run_manifest.json')
    peer = packet(run / 'peer_relative_valuation.json')
    filings = packet(run / '02_step_2_output.json')
    try:
        thesis = (run / 'bull_bear_thesis.md').read_text(encoding='utf-8')
    except OSError:
        thesis = ''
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
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        return 'Not available'
    if abs(value) >= 1e9:
        return f'${value / 1e9:,.2f}B'
    if abs(value) >= 1e6:
        return f'${value / 1e6:,.2f}M'
    return f'${value:,.2f}'


def percent(value) -> str:
    return f'{value * 100:,.1f}%' if isinstance(value, (int, float)) and math.isfinite(value) else 'Not available'


def safe_error(stage: str) -> str:
    return f'The desk could not complete the {stage} stage. The run is incomplete. Check the technical log, then retry.'


STATEMENTS = {
    'Income Statement': [('Revenue', 'total_revenue'), ('Operating income', 'operating_income'), ('Net income', 'net_income'), ('Diluted EPS', 'diluted_eps')],
    'Balance Sheet': [('Cash and equivalents', 'cash_and_equivalents'), ('Short-term investments', 'marketable_securities'), ('Current debt', 'current_debt'), ('Short-term debt', 'short_term_debt'), ('Long-term debt', 'long_term_debt'), ('Equity-method investments', 'equity_method_investments'), ('Stockholders’ equity', 'stockholders_equity')],
    'Cash Flow Statement': [('Operating cash flow', 'cash_from_operations'), ('Capital expenditure', 'capex'), ('Depreciation and amortization', 'depreciation'), ('Stock compensation', 'stock_compensation')],
}


def financial_statement(run: Path, statement: str) -> list[dict]:
    """Return only selected, saved annual XBRL facts with their own periods and sources."""
    facts = packet(run / 'facts.json').get('concepts', {})
    result = []
    for label, key in STATEMENTS.get(statement, []):
        concept = facts.get(key) or {}
        for version in ('current', 'prior'):
            fact = concept.get(version)
            if not isinstance(fact, dict) or not isinstance(fact.get('val'), (int, float)):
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
    for item in guidance.get('guidance_delivery', []):
        actual = item.get('actual', {})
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
