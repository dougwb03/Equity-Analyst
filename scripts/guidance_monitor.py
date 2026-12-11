#!/usr/bin/env python3
"""Compare filing-disclosed guidance and reported results where safely comparable.

The monitor is additive.  It reviews the current Exhibit 99.1 and up to four
earlier Item 2.02 exhibits, then reports the disclosure evidence it can save.
It does not estimate missing facts or compare incompatible metrics.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import checkpoint_1.equity_desk as sec


GUIDANCE_PATTERN = re.compile(r"\b(?:guidance|outlook|forecast|expect(?:s|ed|ation)?|reaffirm(?:s|ed|ing)|rais(?:e|es|ed|ing)|lower(?:s|ed|ing)|withdraw(?:s|n|ing)?)\b", re.I)
ITEM_202 = re.compile(r"item\s*2\.02", re.I)
VERSUS_GUIDANCE_PATTERN = re.compile(r"\b(?:above|below)\s+the\s+(?:mid-?point|midpoint)\s+of\s+(?:the\s+)?(?:company(?:['’]s)?\s+)?guidance\b", re.I)

# The grammar is deliberately narrow: a value is only emitted inside an
# identified management-outlook section with an explicit reporting period.
METRIC = re.compile(r'\b(?:non-GAAP\s+)?(?:adjusted\s+)?(?:product\s+gross\s+margin|(?:adjusted\s+)?free.cash.flow\s+margin|operating\s+margin|operating\s+income|gross\s+margin|weighted.average\s+shares[^\n•]*?diluted|diluted\s+earnings\s+per\s+share|earnings\s+per\s+share|(?:underlying\s+)?(?:effective\s+)?(?:income\s+)?tax\s+rate|organic\s+revenues?|(?:advertising|product|net)\s+revenue|net\s+sales|free.cash.flow|cash\s+(?:flow\s+)?from\s+operations|capital\s+expenditures|comparable\s+currency\s+neutral\s+EPS(?:\s+excluding\s+acquisitions\s+and\s+divestitures)?|comparable\s+EPS|revenue)\b', re.I)
TARGET = re.compile(r'(?:(?:at least|at most|up to|approximately|approx\.?|about|between)\s+)?\$?\d[\d,]*(?:\.\d+)?(?:\s*(?:billion|million|%|percent))?(?:\s+(?:to|and|–|—|-)\s+\$?\d[\d,]*(?:\.\d+)?(?:\s*(?:billion|million|%|percent))?)?(?:\s+(?:year.over.year\s+)?growth)?', re.I)
PERIOD_LINE = re.compile(r'^For\s+(?:the\s+)?(?P<period>(?:(?:first|second|third|fourth)\s+quarter|full.year)(?:\s+of)?\s+(?:fiscal\s+)?(?:year\s+)?20\d{2}|(?:fiscal\s+)?(?:year\s+)?20\d{2})\s*,?\s*(?:the\s+company\s+)?(?:now\s+)?expects\b', re.I)
OUTLOOK_HEADING = re.compile(r'^\s*(?:(?:(?:fiscal\s+)?20\d{2}\s+)?(?:financial\s+)?(?:outlook|guidance)|(?:full.year|(?:first|second|third|fourth)\s+quarter)\s+(?:of\s+)?(?:fiscal\s+)?(?:year\s+)?20\d{2}\s+(?:(?:financial|business)\s+)?(?:outlook|guidance))\s*:?\s*$', re.I)
SUBPERIOD_HEADING = re.compile(r'^(?:full.year|(?:first|second|third|fourth)\s+quarter)\s+(?:of\s+)?(?:fiscal\s+)?(?:year\s+)?20\d{2}$', re.I)


def _unit(metric: str, target: str) -> str:
    if ('%' in target or re.search(r'\bpercent\b', target, re.I)) and not re.match(r'\s*\$.*\bplus or minus\b', target, re.I):
        return 'percent'
    if re.search(r'\bshares\b', metric, re.I):
        return 'million shares' if re.search(r'\bmillion\b', target, re.I) else 'shares'
    if re.search(r'\b(?:EPS|earnings per share)\b', metric, re.I):
        return '$ per diluted share' if re.search(r'diluted', metric, re.I) else '$ per share'
    unit = re.search(r'\b(billion|million)\b', target, re.I)
    return ('$ ' + unit.group(1).lower()) if unit and '$' in target else ('$' if '$' in target else 'not stated')


def _basis(metric: str, context: str) -> str:
    if re.search(r'\bnon.GAAP\b', metric + ' ' + context, re.I):
        return 'non-GAAP'
    if re.search(r'\badjusted\b|\bexcluding\b', metric + ' ' + context, re.I):
        return 'adjusted (exclusion stated)'
    if re.search(r'\bGAAP\b', metric, re.I):
        return 'GAAP as disclosed'
    return 'not explicitly stated'


def _target_rows(disclosure: str, period: str, source: str, accession: str, line: int, line_end: int | None = None) -> list[dict[str, str]]:
    clean = re.sub(r'\s+', ' ', re.sub(r'\(\d+(?:\),\(\d+)*\)', ' ', disclosure)).strip()
    if re.search(r'\b(?:analysts?|consensus|actuals?|reported|achieved)\b', clean, re.I):
        return []
    metrics = [match for match in METRIC.finditer(clean)
               if not (re.search(r'\binternal\s*$', clean[:match.start()], re.I)
                       and re.match(r'\s+service\b', clean[match.end():], re.I))]
    rows = []
    for i, match in enumerate(metrics):
        metric = match.group().strip()
        tail = clean[match.end():metrics[i+1].start() if i+1 < len(metrics) else len(clean)]
        target = TARGET.search(tail)
        if not target:
            continue
        value = target.group().strip()
        tolerance = re.match(r'\s*,?\s*plus or minus\s+\d+(?:\.\d+)?\s*(?:%|percent)', tail[target.end():], re.I)
        if tolerance and value.startswith('$'):
            value += tolerance.group(0)
        qualifier = tail[:target.start()]
        if re.search(r'\b(?:grew|increased|decreased|declined|was|were)\b', qualifier, re.I) and not re.search(r'\b(?:expect|expects|expected|forecast|guidance)\b', qualifier, re.I):
            continue
        excluded = re.search(r'\bexcluding\s+(.+?)(?=\s*\(non.GAAP\)|\s+of\b|$)', qualifier, re.I)
        if excluded:
            metric += ' excluding ' + excluded.group(1).strip()
        if re.search(r'\(non.GAAP\)', qualifier, re.I):
            metric += ' (non-GAAP)'
        # Standalone footnote numbers and dates are not guidance targets.
        if not re.search(r'\$|%|\bmillion\b|\bbillion\b|\bpercent\b', value, re.I):
            continue
        if re.search(r'\b(?:currency|acquisitions?|divestitures?)\s+(?:tailwind|headwind)\b', tail[target.end():target.end()+80], re.I):
            continue  # A component effect is not the metric's total target.
        explicit_annual = re.search(r'\b(20\d{2})\s+(?:cash\s+)?capital\s+expenditures\b', clean, re.I) if re.fullmatch(r'capital\s+expenditures', metric, re.I) else None
        row_period = 'Full year ' + explicit_annual.group(1) if explicit_annual else period
        rows.append({'period': row_period, 'metric': metric, 'target': value, 'units': _unit(metric, value),
                     'basis': _basis(metric, qualifier), 'disclosure': clean,
                     'line': str(line), 'line_end': str(line_end or line), 'source_file': source, 'accession': accession})
        # A second EPS range explicitly introduced by "or" and qualified by
        # an exclusion is a distinct adjusted measure, not the first range.
        if re.search(r'earnings per share|\bEPS\b', metric, re.I):
            remainder = tail[target.end():]
            alternate = re.search(r'\bor\s+(\$[\d,.]+\s+to\s+\$[\d,.]+)\s+(excluding\s+[^.]+)', remainder, re.I)
            if alternate:
                rows.append({'period': period, 'metric': metric + ' (' + alternate.group(2).strip() + ')',
                             'target': alternate.group(1), 'units': _unit(metric, alternate.group(1)),
                             'basis': 'adjusted (exclusion stated)', 'disclosure': clean,
                             'line': str(line), 'line_end': str(line_end or line), 'source_file': source, 'accession': accession})
        if re.search(r'revenue', metric, re.I):
            growth = re.search(r'\brepresenting\s+(?:(?:a\s+)?(?:decline|decrease|growth|increase)\s+of\s+)?(?:\d+(?:\.\d+)?%\s+to\s+)?\d+(?:\.\d+)?%[^,.]*', tail[target.end():], re.I)
            if growth:
                rows.append({'period': period, 'metric': metric + ' growth', 'target': growth.group().strip(),
                             'units': 'percent', 'basis': _basis(metric, ''), 'disclosure': clean,
                             'line': str(line), 'line_end': str(line_end or line), 'source_file': source, 'accession': accession})
    return rows


def structured_guidance(text: str, accession: str, source: str = '8-K_exhibit_99_1.txt') -> list[dict[str, str]]:
    """Extract explicit targets with period and source; do not compare releases."""
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if OUTLOOK_HEADING.fullmatch(line)]
    rows: list[dict[str, str]] = []
    # A narrative may state a fiscal-year growth range outside a table. Only
    # expand an FY abbreviation when the full year is also stated in an
    # explicit fiscal-year heading; keep constant-currency growth distinct
    # from reported revenue and from a currency-denominated revenue target.
    fiscal_years = {m.group(1) for line in lines for m in [re.fullmatch(r'\s*Fiscal year\s+(20\d{2})\s*', line, re.I)] if m}
    for index, line in enumerate(lines, 1):
        match = re.search(r'\b(net sales|total revenue|net revenue)\s+for\s+FY(\d{2})\s+(?:are|is)\s+expected\s+to\s+grow\s+(\d+(?:\.\d+)?%\s+to\s+\d+(?:\.\d+)?%)', line, re.I)
        if not match or '20' + match[2] not in fiscal_years:
            continue
        basis = 'constant currency' if re.search(r'constant.currency', line, re.I) else 'not explicitly stated'
        rows.append({'period':'Fiscal year 20' + match[2], 'metric':match[1] + ' growth',
                     'target':match[3], 'units':'percent', 'basis':basis, 'disclosure':' '.join(line.split()),
                     'line':str(index), 'line_end':str(index), 'source_file':source, 'accession':accession})
    for start in starts:
        if re.search(r'the following table summarizes our guidance', ' '.join(lines[start + 1:start + 8]), re.I):
            continue  # Plain-text extraction loses the table's column alignment.
        heading = lines[start].strip().rstrip(':')
        heading_period = re.sub(r'\s+(?:(?:financial|business)\s+)?(?:outlook|guidance)\s*$', '', heading, flags=re.I)
        period = heading_period if re.search(r'20\d{2}', heading_period) else ''
        buffer: list[str] = []
        buffer_line = start + 1
        buffer_end = buffer_line
        table = False
        def flush() -> None:
            if period and buffer:
                rows.extend(_target_rows(' '.join(buffer), period, source, accession, buffer_line, buffer_end))
            buffer.clear()
        for index in range(start + 1, min(len(lines), start + 140)):
            line = lines[index].strip()
            if (OUTLOOK_HEADING.fullmatch(line) or re.match(r'^(?:Conference Call|Quarterly Dividends|Share Repurchases|Forward.Looking Statements|A reconciliation of GAAP|Notes$|(?:first|second|third|fourth) quarter.*(?:results|considerations)|full year.*considerations)', line, re.I)):
                break
            if SUBPERIOD_HEADING.fullmatch(line):
                flush(); period = line; buffer_line = index + 2
                continue
            # Some issuers put the outlook period in an introductory sentence
            # instead of the heading. Keep the exact quarter and fiscal year.
            intro = re.search(r'\boutlook for the ((?:first|second|third|fourth) quarter of (?:fiscal )?(?:year )?20\d{2})\b.*\bis as follows\s*:', line, re.I)
            if intro:
                flush(); period = intro.group(1); buffer_line = index + 2
                continue
            # A separate full-year outlook within a quarterly section must not
            # inherit the surrounding quarter. Preserve its accounting basis.
            annual = re.match(r'^For the (full year (?:fiscal )?20\d{2}),\s*(.*)$', line, re.I)
            if annual and re.search(r'\b(?:expects?|expected|anticipates?|forecast)\b', annual.group(2), re.I):
                flush(); period = annual.group(1); buffer_line = index + 1
                if annual.group(2):
                    buffer.append(annual.group(2)); buffer_end = index + 1
                    if METRIC.search(annual.group(2)) and TARGET.search(annual.group(2)):
                        flush()
                continue
            period_match = PERIOD_LINE.match(line)
            if period_match:
                flush(); period = period_match.group('period'); buffer_line = index + 1
                remainder = line[period_match.end():].lstrip(' :')
                if remainder:
                    buffer.append(remainder); buffer_end = index + 1
                    if METRIC.search(remainder) and TARGET.search(remainder):
                        flush()  # A complete paragraph already states its targets.
                continue
            if line.lower() == 'current' and index+1 < len(lines) and lines[index+1].strip().lower() == 'prior':
                flush(); table = True; continue
            if table:
                # In a current/prior table, the first target after a metric is
                # the current column. Never attach prior-column values to it.
                if METRIC.fullmatch(re.sub(r'\s*\([^)]*\)\s*', ' ', line).strip()) or (METRIC.search(line) and not re.search(r'\d|•', line)):
                    flush(); buffer_line = index + 1; buffer.append(line); buffer_end = index + 1
                elif buffer and re.fullmatch(r'\(non.GAAP\)', line, re.I):
                    buffer.append(line); buffer_end = index + 1
                elif buffer and re.fullmatch(r'\(?\d+(?:\),\(\d+)*\)?', line):
                    continue
                elif buffer and line.startswith('•'):
                    buffer.clear()  # Qualitative bridge, not a headline target.
                elif buffer and TARGET.match(line):
                    buffer.append(line); buffer_end = index + 1; flush()
                continue
            if line in ('•', '·'):
                flush(); buffer_line = index + 2
            elif (re.fullmatch(r'\d{1,2}(?:,\d{1,2})*', line) and index + 1 < len(lines)
                  and re.match(r'\s*of\b', lines[index + 1], re.I)):
                continue  # A stand-alone footnote, not the following target.
            elif line:
                if not buffer: buffer_line = index + 1
                buffer.append(line); buffer_end = index + 1
                if (period and re.search(r'(?:[.!?]|—\s*(?:no update|updated[^.]*))\s*$', line, re.I)
                        and METRIC.search(' '.join(buffer)) and TARGET.search(' '.join(buffer))):
                    flush()
        flush()
    # Overlapping outlook headings must not duplicate a disclosed target.
    unique = {}
    for row in rows:
        unique[(row['period'], row['metric'], row['target'], row['line'])] = row
    return list(unique.values())


def _quarter_period(text: str) -> tuple[int, int] | None:
    match = re.search(r'\b(first|second|third|fourth)\s+quarter\s+(?:of\s+)?(?:fiscal\s+)?(?:year\s+)?(20\d{2})\b', text, re.I)
    if not match:
        annual = re.search(r'\bfull.year\s+(?:of\s+)?(?:fiscal\s+)?(?:year\s+)?(20\d{2})\b', text, re.I)
        return (int(annual.group(1)), 0) if annual else None
    return int(match.group(2)), {'first':1, 'second':2, 'third':3, 'fourth':4}[match.group(1).lower()]


def _guidance_metric(row: dict) -> tuple[str, str] | None:
    metric = row.get('metric', '').lower()
    basis = row.get('basis', '')
    if metric == 'net revenue' and basis == 'not explicitly stated':
        return 'net revenue', 'unadjusted; guidance basis not explicitly labelled'
    if metric == 'product revenue' and basis == 'not explicitly stated':
        return 'product revenue', 'unadjusted; guidance basis not explicitly labelled'
    if metric == 'diluted earnings per share' and basis == 'not explicitly stated':
        return 'diluted earnings per share', 'unadjusted; guidance basis not explicitly labelled'
    if metric == 'non-gaap operating margin' and basis == 'non-GAAP':
        return 'non-gaap operating margin', 'non-GAAP'
    if re.fullmatch(r'organic revenues?(?: \(non-gaap\))?', metric) and basis == 'non-GAAP' and row.get('units') == 'percent':
        return 'organic revenue growth', 'non-GAAP'
    return None


def _currency_evidence(text: str) -> int | None:
    pattern = r'(?:consolidated financial statements are presented in U\.S\. dollars|reporting currency is the U\.S\. dollar)'
    match = re.search(pattern, text, re.I)
    return text.count('\n', 0, match.start()) + 1 if match else None


def reported_quarterly_actuals(text: str, accession: str, source: str, filed: str) -> list[dict]:
    """Read narrowly identified consolidated results, never outlook tables."""
    result = []
    annual_year = re.search(r'\bfull year\s+(20\d{2})\b', text[:1200], re.I)
    annual_growth = list(re.finditer(r'For the full year,[^\n]*?organic revenues?\s*\(non.GAAP\)\s+grew\s+(\d+(?:\.\d+)?)%', text, re.I))
    if annual_year and len(annual_growth) == 1:
        match = annual_growth[0]; amount = Decimal(match[1])
        result.append({'metric':'organic revenue growth','year':int(annual_year[1]),'quarter':0,
            'value':str(amount),'rounding':str(Decimal('0.5') * (Decimal(10) ** amount.as_tuple().exponent)),
            'units':'percent','basis':'non-GAAP','accession':accession,'source_file':source,
            'line':str(text.count('\n', 0, match.start()) + 1),'filed':filed})
    heading = re.search(r'(?im)^Condensed Consolidated Statements of Operations\s*$', text)
    if heading:
        body = text[heading.end():heading.end()+8000]
        header = re.match(r'\s*Unaudited; Expressed in thousands, except per share amounts\s*'
                          r'(First|Second|Third|Fourth) Quarter\s*(?:First [^\n]+\s*)?(20\d{2})\s*(20\d{2})', body, re.I)
        if header:
            quarter = {'first':1,'second':2,'third':3,'fourth':4}[header[1].lower()]
            year = int(header[2])
            for label, pattern, scale, unit in (
                    ('net revenue', r'(?im)^Net revenue\s*\n\$?\s*([\d,]+)', 1000, 'USD'),
                    ('diluted earnings per share', r'(?im)^Diluted earnings per share\s*\n\$?\s*([\d,.]+)', 1, 'USD per diluted share')):
                matches = list(re.finditer(pattern, body))
                if len(matches) == 1:
                    m = matches[0]
                    amount = Decimal(m[1].replace(',',''))
                    result.append({'metric':label,'year':year,'quarter':quarter,'value':str(amount*scale),
                        'rounding':str(Decimal('0.5') * Decimal(scale) * (Decimal(10) ** amount.as_tuple().exponent)),
                        'units':unit,'basis':'unadjusted; guidance basis not explicitly labelled','accession':accession,
                        'source_file':source,'line':str(text.count('\n',0,heading.end()+m.start())+1),'filed':filed})
                    if label == 'diluted earnings per share':
                        disclosure = re.search(r'Diluted earnings per share[^\n]*\n(?:[–•-]\s*\n)?(This includes [^\n]*tariff refunds[^\n]*)', text, re.I)
                        if disclosure:
                            result[-1]['note'] = 'Reported diluted EPS includes disclosed tariff refunds and associated interest.'
                            result[-1]['note_line'] = str(text.count('\n', 0, disclosure.start(1)) + 1)
    header = re.search(r'The following table summarizes our financial results for the\s+(first|second|third|fourth) quarter of fiscal (20\d{2}):', text, re.I)
    if header:
        body = text[header.end():header.end()+3000]
        if re.search(r'GAAP Results.*?Non-GAAP Results.*?Amount\s*\(millions\)', body, re.I | re.S):
            year = int(header[2]); quarter = {'first':1,'second':2,'third':3,'fourth':4}[header[1].lower()]
            revenue = re.search(r'(?im)^Product revenue\s*\n\$([\d,.]+)\s*\n', body)
            margin = re.search(r'(?im)^Operating income \(loss\)\s*\n\(?\$[\d,.]+\)?\s*\n\(?-?[\d.]+\s*\n?%\)?\s*\n\$[\d,.]+\s*\n([\d.]+)\s*\n%', body)
            for label, match, scale, unit, basis in (
                    ('product revenue', revenue, 1_000_000, 'USD', 'unadjusted; guidance basis not explicitly labelled'),
                    ('non-gaap operating margin', margin, 1, 'percent', 'non-GAAP')):
                if match:
                    amount = Decimal(match[1].replace(',',''))
                    result.append({'metric':label,'year':year,'quarter':quarter,'value':str(amount*scale),
                        'rounding':str(Decimal('0.5') * Decimal(scale) * (Decimal(10) ** amount.as_tuple().exponent)),
                        'units':unit,'basis':basis,'accession':accession,'source_file':source,
                        'line':str(text.count('\n',0,header.end()+match.start())+1),'filed':filed})
    return result


def _range(row: dict) -> tuple[Decimal | None, Decimal | None] | None:
    target = row.get('target', '')
    if re.search(r'\b(?:approx|approximately|about|representing|decline|decrease|plus or minus)\b', target, re.I):
        return None
    values = re.findall(r'\$?([\d,]+(?:\.\d+)?)', target)
    if not 1 <= len(values) <= 2:
        return None
    try:
        nums = [Decimal(x.replace(',', '')) for x in values]
    except InvalidOperation:
        return None
    units = row.get('units', '')
    factor = Decimal(1_000_000_000 if units == '$ billion' else 1_000_000 if units in ('$ million','million shares') else 1)
    nums = [x*factor for x in nums]
    if len(nums) == 2 and nums[0] > nums[1]: return None
    if re.match(r'\s*at least\b', target, re.I): return nums[0], None
    if re.match(r'\s*(?:at most|up to)\b', target, re.I): return None, nums[0]
    return nums[0], nums[-1]


def compare_delivery(guidance: list[dict], actuals: list[dict], currency_line: int | None, annual_filed: str) -> list[dict]:
    """Compare only explicit, date-ordered, dimension-matched observations."""
    grouped: dict[tuple, list[dict]] = {}
    for row in guidance:
        metric = _guidance_metric(row); period = _quarter_period(row.get('period','')); limits = _range(row)
        if not metric or not period or limits is None or not row.get('filed'):
            continue
        try: date.fromisoformat(row['filed'])
        except (ValueError, TypeError): continue
        if row['units'].startswith('$') and (not currency_line or not annual_filed or annual_filed > row['filed']):
            continue
        grouped.setdefault((metric[0], *period), []).append(row)
    comparisons = []
    for actual in actuals:
        try: date.fromisoformat(actual['filed'])
        except (ValueError, TypeError, KeyError): continue
        candidates = [row for row in grouped.get((actual['metric'], actual['year'], actual['quarter']), [])
                      if row['filed'] < actual['filed'] and _guidance_metric(row)[1] == actual['basis']]
        if not candidates: continue
        candidates.sort(key=lambda x:(x['filed'],x['accession']))
        if sum(row['filed'] == candidates[-1]['filed'] for row in candidates) != 1:
            continue  # Same-day targets have no established order.
        row = candidates[-1]; limits = _range(row); value = Decimal(actual['value'])
        expected_unit = 'percent' if row['units'] == 'percent' else 'USD per diluted share' if row['units'] == '$ per diluted share' else 'USD'
        if actual['units'] != expected_unit: continue
        low, high = limits; rounding = Decimal(actual['rounding'])
        boundary = (low is not None and value-rounding < low <= value+rounding or
                    high is not None and value-rounding <= high < value+rounding)
        if boundary and value not in (low, high):
            continue  # Published rounding cannot establish which side of the boundary applies.
        outcome = 'missed' if low is not None and value < low else 'exceeded' if high is not None and value > high else 'met'
        comparisons.append({'metric':actual['metric'], 'period':row['period'], 'guidance':row['target'],
            'guidance_source':row, 'actual':actual, 'outcome':outcome, 'basis':actual['basis'],
            'currency_source_line':currency_line if expected_unit.startswith('USD') else None,
            'earliest_saved_guidance':candidates[0]['target'], 'earliest_saved_source':candidates[0], 'guidance_versions':len(candidates),
            'rounding_boundary':bool(boundary),
            'guidance_scope':'latest available before result; earliest saved is not necessarily original'})
    return comparisons


def guidance_revisions(rows: list[dict], currency_line: int | None, annual_filed: str) -> list[dict]:
    groups: dict[tuple, list[dict]] = {}
    for row in rows:
        target = _range(row)
        if target is None or not row.get('filed') or row.get('basis') == 'not explicitly stated' and not _guidance_metric(row):
            continue
        try: date.fromisoformat(row['filed'])
        except (ValueError, TypeError): continue
        if row['units'].startswith('$') and (not currency_line or not annual_filed or row['filed'] < annual_filed):
            continue
        metric = re.sub(r'\s+', ' ', row['metric'].lower()).strip()
        period = re.sub(r'\s+', ' ', row['period'].lower()).strip()
        groups.setdefault((metric,period,row['units'],row['basis']), []).append(row)
    changes = []
    for group in groups.values():
        group.sort(key=lambda row:(row['filed'],row['accession']))
        if len({row['filed'] for row in group}) != len(group):
            continue  # Do not select arbitrarily among same-day targets.
        for before, after in zip(group,group[1:]):
            if before['filed'] >= after['filed']: continue
            a, b = _range(before), _range(after)
            if None in a or None in b:  # One-sided targets are not ranges with known upper and lower bounds.
                continue
            direction = ('reaffirmed' if a == b else 'raised' if b[0] >= a[0] and b[1] >= a[1]
                         else 'cut' if b[0] <= a[0] and b[1] <= a[1] else 'mixed')
            changes.append({'metric':after['metric'],'period':after['period'],'basis':after['basis'],
                            'units':after['units'],'prior':before,'current':after,'change':direction,
                            'scope':'earliest saved target may not be original'})
    return changes


def guidance_signal(text: str) -> tuple[str, str]:
    """Classify only an explicit management guidance action in saved text."""
    compact = re.sub(r"\s+", " ", text)
    def linked(words: str) -> bool:
        return bool(re.search(rf"(?:\b{words}\b.{{0,90}}\b(?:guidance|outlook)\b|\b(?:guidance|outlook)\b.{{0,90}}\b{words}\b)", compact, re.I))
    raised = linked(r"(?:raises?|raised|increases?|increased)") or bool(re.search(r"\bup from (?:the )?previous guidance\b", compact, re.I))
    lowered = linked(r"(?:lowers?|lowered|cuts?|cut|reduces?|reduced|withdraws?|withdrawn)") or bool(re.search(r"\bdown from (?:the )?previous guidance\b", compact, re.I))
    if raised and lowered:
        return "mixed changes", "management disclosed both increases and decreases; inspect each metric and period"
    if raised:
        return "raised or increased", "supportive disclosure context: management explicitly raised or increased its outlook; confirm the next reported metric before treating it as durable"
    if lowered:
        return "lowered, reduced, or withdrawn", "cautionary disclosure context: management explicitly reduced or withdrew its outlook; monitor the cited metric in the next filing"
    if linked(r"reaffirm(?:s|ed|ing)?"):
        return "reaffirmed", "neutral disclosure context: management repeated its outlook, but the release does not by itself establish a beat or miss"
    if re.search(r"\b(?:revised|updated)\b.{0,240}\b(?:outlook|guidance)\b.{0,320}\b(?:decline|decrease|lower)\b", compact, re.I):
        return "revised outlook with stated decline", "cautionary disclosure context: management's saved outlook includes a stated decline; compare the next reported result with the disclosed range"
    if GUIDANCE_PATTERN.search(compact):
        return "disclosed without a safely classified change", "neutral disclosure context"
    return "not disclosed in the saved release", "not established"


def guidance_excerpts(text: str, limit: int = 3) -> list[str]:
    """Return short saved-filing excerpts that contain a guidance term."""
    excerpts: list[str] = []
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    for index, line in enumerate(lines):
        if not line or not GUIDANCE_PATTERN.search(line):
            continue
        excerpt = " ".join(part for part in lines[index:index + 2] if part)
        if excerpt and excerpt not in excerpts:
            excerpts.append(excerpt[:600])
        if len(excerpts) == limit:
            break
    return excerpts


def outlook_block(text: str) -> str:
    """Keep the issuer's outlook table with periods, metrics and units intact."""
    match = re.search(r"(?im)^[ \t]*(?:(?:(?:fiscal\s+)?20\d{2}\s+)|(?:(?:full.year|fourth|third|second|first)(?:\s+quarter)?(?:\s+of)?\s+(?:fiscal\s+)?(?:year\s+)?20\d{2}\s+))?(?:financial )?(?:outlook|guidance)[ \t]*:?[ \t]*$", text)
    if not match:
        return ""
    tail = text[match.end():]
    end = re.search(r"(?im)^[ \t]*(?:a reconciliation of|this release and|conference call|(?:first|second|third|fourth) quarter.*(?:results|highlights))", tail)
    block = tail[:end.start()] if end else tail[:4000]
    return re.sub(r"\n{3,}", "\n\n", block).strip()[:4000]


def guidance_rows(text: str, limit: int = 8) -> list[dict[str, str]]:
    """Extract complete bullet disclosures without inventing comparisons."""
    block = outlook_block(text)
    if not block:
        return []
    rows: list[dict[str, str]] = []
    heading_match = re.search(r"(?im)^[ \t]*(?:(?:fourth|third|second|first) quarter of fiscal(?: year)? \d{4} )?(?:financial )?(?:outlook|guidance)[ \t]*:?[ \t]*$", text)
    source_line = str(text.count("\n", 0, heading_match.start()) + 1) if heading_match else "not known"
    heading = re.search(r"(?im)^[ \t]*((?:fourth|third|second|first) quarter of fiscal(?: year)? \d{4} financial outlook)", text)
    period = heading.group(1) if heading else "period not established"
    parts = re.split(r"(?m)^[ \t]*[•·][ \t]*$", block)
    for part in parts:
        period_match = re.search(r"(?im)^\s*(For (?:the )?[^\n]{2,120}?(?:expects|outlook|guidance)[^\n]*:)\s*$", part)
        before_period = part[:period_match.start()] if period_match else part
        disclosure = re.sub(r"\s+", " ", re.sub(r"(?m)^\s*\(\d+(?:\),\(\d+)*\)\s*$", "", before_period)).strip()
        if rows or period != "period not established" or re.search(r"\b(?:FY\d{2}|fiscal|quarter|year)\b", disclosure, re.I):
            if re.search(r"\d", disclosure) and len(disclosure) < 500:
                rows.append({"period": period, "disclosure": disclosure, "line": source_line})
        if period_match:
            period = re.sub(r"\s+", " ", period_match.group(1)).strip()
            after = re.sub(r"\s+", " ", part[period_match.end():]).strip()
            if re.search(r"\d", after) and len(after) < 500:
                rows.append({"period": period, "disclosure": after, "line": source_line})
        if len(rows) >= limit:
            break
    return rows[:limit]


def target_comparison(disclosure: str) -> tuple[str, str, str]:
    """Separate a prior target only when the issuer explicitly links it."""
    match = re.search(r"\b(up|down) from (?:the )?previous guidance of\s+(\$?[\d,]+(?:\.\d+)?\s*(?:billion|million|%|m\b)?)", disclosure, re.I)
    if not match:
        return disclosure, "not stated", "not established"
    return disclosure[:match.start()].rstrip(" ,"), match.group(2).strip(), "raised" if match.group(1).lower() == "up" else "lowered"


def investor_monitors(rows: list[dict[str, str]]) -> list[str]:
    """Tie monitors to disclosed metrics; never infer numeric thresholds."""
    rules = ((r"\brevenues?\b", "revenue", "test demand and execution"),
             (r"\b(?:operating|gross) margin\b", "margin", "test whether growth converts into operating profit"),
             (r"\b(?:free )?cash flow\b", "cash flow", "test cash generation after reinvestment"),
             (r"\b(?:earnings per share|EPS)\b", "earnings per share", "test earnings available per share"),
             (r"\btax rate\b", "tax rate", "test the tax burden on earnings"),
             (r"\b(?:weighted.average shares|shares outstanding)\b", "share count", "test dilution of each owner's claim"))
    monitors = []
    for pattern, label, reason in rules:
        match = next((row for row in rows if re.search(pattern, row.get('metric', row['disclosure']), re.I)), None)
        if match:
            period = re.sub(r"(?i)^for\s+(?:the\s+)?", "", match["period"]).rstrip(": ")
            period = re.sub(r"(?i),?\s+the company expects$", "", period)
            if match.get('target'):
                monitors.append(f"{match['metric']}: monitor {match['target']} for {period} to {reason}; basis: {match['basis']}. Source: {match['accession']}, {match['source_file']}, line {match['line']}.")
            else:
                monitors.append(f"{label.capitalize()}: compare the next matching reported result with the disclosed target for {period} to {reason}; keep GAAP and non-GAAP measures separate.")
    return monitors


def management_quotes(text: str, limit: int = 2) -> list[dict[str, str]]:
    """Extract only a short exact quotation immediately attributed by issuer."""
    pattern = re.compile(r'[“"]([^”"\n]{15,300})[”"]\s*,?\s*said\s+([A-Z][A-Za-z.\-]+(?:\s+[A-Z][A-Za-z.\-]+){1,3}),\s*([^\n.]{3,100})', re.I)
    result = []
    for match in pattern.finditer(text):
        result.append({"quote": match.group(1), "speaker": match.group(2) + ", " + match.group(3).strip(),
                       "line": str(text.count("\n", 0, match.start()) + 1)})
        if len(result) >= limit:
            break
    return result


def result_vs_guidance_excerpts(text: str, limit: int = 2) -> list[str]:
    """Return only an issuer's explicit reported comparison with prior guidance."""
    excerpts: list[str] = []
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    for index, line in enumerate(lines):
        if not line or not VERSUS_GUIDANCE_PATTERN.search(line):
            continue
        excerpt = " ".join(part for part in lines[max(0, index - 1):index + 2] if part)
        if excerpt and excerpt not in excerpts:
            excerpts.append(excerpt[:700])
        if len(excerpts) >= limit:
            break
    return excerpts


def historic_earnings_releases(client: sec.EdgarClient, cik: str, current_accession: str,
                                output_dir: Path, limit: int = 4, cutoff_date: str | None = None) -> tuple[list[dict[str, Any]], list[str]]:
    """Save older Item 2.02 exhibits. Errors exclude one release, not the run."""
    history: list[dict[str, Any]] = []
    errors: list[str] = []
    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        cutoff = date.fromisoformat(cutoff_date or '')
    except ValueError:
        return [], ['historical guidance cutoff date is unavailable']
    try:
        candidates = [filing for filing in sec.submissions(client, cik)
                      if filing.form == "8-K" and filing.accession != current_accession
                      and filing.filing_date and date.fromisoformat(filing.filing_date) < cutoff]
        candidates.sort(key=lambda filing: filing.filing_date, reverse=True)
    except Exception as error:  # The monitor is additive and must not block the desk.
        return history, [f"could not read historical SEC submissions: {error}"]
    for filing in candidates:
        if len(history) == limit:
            break
        try:
            time.sleep(0.12)  # Keep this monitor below the SEC's request-rate limit.
            filing.content = client.get(sec.filing_url(cik, filing)).content
            if not ITEM_202.search(sec.plain_text(filing.content)):
                continue
            time.sleep(0.12)
            release = client.get(sec.exhibit_99_1_url(client, cik, filing)).content
            release_path = output_dir / f"{filing.accession}_99_1.txt"
            release_path.write_text(sec.plain_text(release), encoding="utf-8")
            text = release_path.read_text(encoding="utf-8")
            history.append({
                "accession": filing.accession,
                "filed": filing.filing_date,
                "path": str(release_path.name),
                "guidance_excerpts": guidance_excerpts(text),
                "guidance_rows": structured_guidance(text, filing.accession, 'guidance_history/' + release_path.name),
            })
        except Exception as error:  # A missing exhibit is not evidence and is not fatal.
            errors.append(f"{filing.accession}: {error}")
    return history, errors


def matched_guidance_summary(result: dict[str, Any]) -> tuple[str, str]:
    """Prefer same-metric, same-period revisions to a text-only signal."""
    current = result.get('current_accession')
    revisions = [r for r in result.get('guidance_revisions', [])
                 if isinstance(r, dict) and isinstance(r.get('current'), dict)
                 and isinstance(r.get('prior'), dict) and current
                 and r['current'].get('accession') == current and r.get('metric') and r.get('period')
                 and r['current'].get('target') and r['prior'].get('target')
                 and r.get('change') in ('cut', 'raised', 'reaffirmed')]
    revenue = [r for r in revisions if re.fullmatch(r'(?:net |total |product )?revenue', str(r.get('metric', '')), re.I)]
    if revenue:
        revisions = revenue
    if revisions:
        changes = {r['change'] for r in revisions}
        if len(changes) == 1:
            row = next((r for r in revisions if re.search(r'full.year|^20\d{2}$', str(r.get('period', '')), re.I)), revisions[0])
            action = {'cut': 'lowered, reduced, or withdrawn', 'raised': 'raised or increased', 'reaffirmed': 'reaffirmed'}[row['change']]
            signal = f"the comparable {row['metric']} outlook for {row['period']} was {row['change']}; the previous range was {row['prior']['target']} and the latest range is {row['current']['target']}"
            if re.search(r'\btax\b|\binterest rate\b', str(row['metric']), re.I):
                action = 'financial assumption revised'
                signal += '; this is a financial assumption, not a demand or operating outlook revision'
            outcomes = [x for x in result.get('guidance_delivery', []) if isinstance(x, dict)
                        and isinstance(x.get('actual'), dict) and x['actual'].get('accession') == current
                        and x.get('metric') and x.get('period') and x.get('outcome') in ('exceeded', 'met', 'missed')]
            if outcomes:
                item = next((x for x in outcomes if re.search(r'revenue', str(x.get('metric', '')), re.I)), outcomes[0])
                signal += f"; {item['period']} {item['metric']} {item['outcome']} its earlier target"
            return action, signal
        return 'mixed comparable revisions', 'matched targets changed in different directions; review each metric and period separately'
    return result.get('guidance_action', 'not established'), result.get('guidance_signal', 'not established')


def format_guidance_actual(actual: dict) -> str:
    """Display reported units without changing the comparison or stored value."""
    value, unit = str(actual.get('value', '')), str(actual.get('units', ''))
    try:
        number = Decimal(value)
        if not number.is_finite():
            raise InvalidOperation
        if unit == 'USD per diluted share':
            return f'${number:,.2f} per diluted share'
        if unit == 'USD' and abs(number) >= 1_000_000_000:
            return f'${number / Decimal(1_000_000_000):,.2f} billion'
        if unit == 'USD' and abs(number) >= 1_000_000:
            return f'${number / Decimal(1_000_000):,.2f} million'
    except (InvalidOperation, ValueError):
        pass
    return f'{value} {unit}'.strip()


def render(result: dict[str, Any]) -> str:
    history = result.get("history", [])
    disclosures = sum(bool(item.get("guidance_excerpts")) for item in history)
    action, signal = matched_guidance_summary(result)
    lines = [
        "## Earnings versus filed projection",
        "",
        f"**Investment takeaway:** Management guidance was {action}; {signal}. This is not a valuation or proof of delivery.",
        "",
        "- Comparisons use management guidance and compatible reported results, not analyst consensus.",
    ]
    comparisons = result.get("result_vs_guidance", [])
    deliveries = result.get('guidance_delivery', [])
    if deliveries:
        counts = {key: sum(row['outcome'] == key for row in deliveries) for key in ('exceeded','met','missed')}
        lines += [f"- **Comparable observations: {len(deliveries)}.** Exceeded: {counts['exceeded']}; met: {counts['met']}; missed: {counts['missed']}. The latest saved target before each result is used.",
                  '', '| Metric and period | Earliest saved target | Latest target before result | Reported actual | Outcome | Sources |', '|---|---|---|---|---|---|']
        for row in deliveries:
            g, a = row['guidance_source'], row['actual']
            sources = f"[Guidance {g['accession']}, line {g['line']}]({g['source_file']}); [actual {a['accession']}, line {a['line']}]({a['source_file']})"
            if row['guidance_versions'] > 1:
                first = row['earliest_saved_source']
                sources += f"; [earliest saved {first['accession']}, line {first['line']}]({first['source_file']})"
            if row['currency_source_line']:
                sources += f"; [currency, annual filing line {row['currency_source_line']}](10-K.txt)"
            if a.get('note'):
                sources += f"; [actual-result adjustment note, line {a['note_line']}]({a['source_file']})"
            lines.append(f"| {row['metric']} — {row['period']} | {row['earliest_saved_guidance']} | {row['guidance']} | {format_guidance_actual(a)} | {row['outcome']} | {sources} |")
        lines += ['', '- These are filing-bounded observations, not a statistical estimate of forecasting skill. The earliest saved target may not be the original, and guidance without an explicitly labeled GAAP basis is matched only to the same unadjusted metric.',
                  '- Investor implication: use a compatible target as a monitor, and reassess after the next matching result; a small sample does not establish management credibility.']
        for row in deliveries:
            actual = row['actual']
            if row.get('rounding_boundary'):
                lines.append(f"- {row['period']}: the published actual equals a guidance boundary. The outcome compares reported rounded figures; the underlying unrounded result could fall on either side.")
            if actual.get('note'):
                lines.append(f"- {row['period']}: {actual['note']} [Source: {actual['accession']}, line {actual['note_line']}]({actual['source_file']}).")
    elif comparisons:
        lines += ["- **Result versus filed projection: established.** The issuer explicitly states the comparison below; the desk does not recalculate a beat or miss."]
        lines += [f"- {excerpt} [Exhibit 99.1, {result.get('current_accession', 'not known')}]" for excerpt in comparisons]
        directions = {m.lower() for excerpt in comparisons for m in re.findall(r"\b(above|below)\s+the\s+(?:mid-?point|midpoint)\b", excerpt, re.I)}
        interpretation = ("supportive" if directions == {"above"} else "cautionary" if directions == {"below"} else "mixed or unclear")
        lines += [f"- **Investor interpretation: {interpretation} operating context.** Check the metric and period in each cited comparison and monitor the next reported result against the new outlook."]
    else:
        lines += ["- **Result versus filed projection: not established.** The saved release does not contain an explicit, comparable reported result versus the issuer's stated guidance midpoint."]
        lines += ["- **Investor interpretation: neutral on delivery.** No comparable result versus prior guidance was established. Any disclosed change to the outlook is assessed separately below."]
    lines += ["- **Pricing-in monitor:** not established from the filing alone. The desk records the filing-time regular-way close; it treats the first regular close after the filing as the future reaction check, not as proof that guidance was already priced in.", "",
        "## Guidance credibility monitor",
        "",
        "- Method: the desk saves the current Exhibit 99.1 and up to four earlier Item 2.02 Exhibit 99.1 releases. It compares only matched metric, period, units, currency and accounting definitions.",
        f"- Current release: {result.get('current_accession', 'not known')}. Guidance-language excerpts found: {len(result.get('current_guidance_excerpts', []))}.",
        f"- Historical releases reviewed: {len(history)}. Releases with guidance-language excerpts: {disclosures}.",
    ]
    rows = result.get("guidance_rows", [])
    historical_rows = [row for item in history for row in item.get('guidance_rows', [])]
    if rows or historical_rows:
        lines += ["", "### Guidance to monitor", "", "| Release | Period | Metric | Target or range | Units | Accounting basis | Source |", "|---|---|---|---|---|---|---|"]
        for origin, row in [('Current', row) for row in rows] + [('Historical', row) for row in historical_rows]:
            columns = (origin, row['period'], row['metric'], row['target'], row['units'], row['basis'])
            values = ' | '.join(str(value).replace('|', '/') for value in columns)
            location = ('line ' + row['line'] if row.get('line_end', row['line']) == row['line']
                        else 'lines ' + row['line'] + '–' + row['line_end'])
            reference = f"[{row['accession']}, {location}]({row['source_file']})"
            lines.append(f"| {values} | {reference} |")
        lines += ["", "Current and historical disclosures are listed separately. A basis marked not explicitly stated must not be assumed to be GAAP or non-GAAP. A dollar sign does not by itself establish the currency."]
    else:
        lines += ["", "- Guidance table: not established from a safely parsed outlook; review the saved release."]
    revisions = result.get('guidance_revisions', [])
    if revisions:
        lines += ['', '### Comparable guidance revisions', '', '| Metric and period | Earlier saved target | Later target | Change | Sources |', '|---|---|---|---|---|']
        for row in revisions:
            old, new = row['prior'], row['current']
            refs = f"[{old['accession']}, line {old['line']}]({old['source_file']}); [{new['accession']}, line {new['line']}]({new['source_file']})"
            lines.append(f"| {row['metric']} — {row['period']} | {old['target']} | {new['target']} | {row['change']} | {refs} |")
        lines += ['', '- The earliest saved release is not necessarily the original guidance. Approximate, one-sided, differently defined, and ambiguous targets are not classified as revisions. A higher or lower target is a numerical change, not by itself a favorable or unfavorable operating judgment.']
    quotes = result.get("management_quotes", [])
    if quotes:
        lines += ["", "### Management on the business"]
        for quote in quotes:
            lines.append(f"- “{quote['quote']}” — {quote['speaker']} [saved Exhibit 99.1, line {quote['line']}].")
    lines += ["", "### Investor monitors"]
    monitors = investor_monitors(rows)
    lines += [f"- {item}" for item in monitors] if monitors else ["- No safely parsed metric is available. Read the saved release before setting a monitor."]
    credibility = ('limited to the comparable observations above' if deliveries else 'not established' if not comparisons else 'limited to the explicit comparison above')
    action, signal = matched_guidance_summary(result)
    lines += ["", f"- **Guidance conclusion: {action}.** Investor interpretation: {signal}. This is filing-based context, not a forecast or a change to the worksheet decision.",
              f"- **Credibility conclusion: {credibility}.** A disclosure is not a comparable management target unless the desk can match its metric, period, units, and range to a later reported result without estimation.",
              "- Investor checklist: identify the guided metric, period and range in the current disclosure; compare the next reported result on the same basis, and watch the operating decisions management links to that outlook. A target alone does not establish execution.",
              "- What would establish a score: an explicit prior target for revenue, EPS, margin, or cash flow with a stated period and units, plus the matching later reported metric from an SEC filing.",
              "- Limitation: no extracted target is not evidence that management gave no guidance. Unrecognized layouts, unstated accounting bases, presentations, calls and other unsaved documents require review."]
    if result.get("errors"):
        lines += ["", "- Historical-source limitations: " + "; ".join(result["errors"])]
    return "\n".join(lines) + "\n"


def build(run_dir: Path) -> tuple[dict[str, Any], Path]:
    """Always write a monitor report, even when historical documents are unavailable."""
    current_text = (run_dir / "8-K_exhibit_99_1.txt").read_text(encoding="utf-8", errors="replace")
    step = json.loads((run_dir / "02_step_2_output.json").read_text(encoding="utf-8"))
    manifest = json.loads((run_dir / "run_manifest.json").read_text(encoding="utf-8"))
    current_accession = step.get("8-K", {}).get("accession", "not known")
    result: dict[str, Any] = {
        "current_accession": current_accession,
        "current_guidance_excerpts": guidance_excerpts(current_text),
        "outlook_block": outlook_block(current_text),
        "guidance_rows": structured_guidance(current_text, current_accession),
        "management_quotes": management_quotes(current_text),
        "result_vs_guidance": result_vs_guidance_excerpts(current_text),
        "history": [],
        "errors": [],
    }
    result["guidance_action"], result["guidance_signal"] = guidance_signal(result["outlook_block"] or current_text)
    try:
        load_dotenv(ROOT / ".env")
        client = sec.EdgarClient()
        result["history"], result["errors"] = historic_earnings_releases(
            client, str(manifest["cik"]).zfill(10), current_accession, run_dir / "guidance_history",
            cutoff_date=str((step.get('8-K') or {}).get('accepted', ''))[:10]
        )
    except Exception as error:  # Preserve the primary desk output if the add-on cannot fetch history.
        result["errors"].append(f"historical guidance review unavailable: {error}")
    current_filed = str((step.get('8-K') or {}).get('filed', ''))
    for row in result['guidance_rows']:
        row['filed'] = current_filed
    all_guidance = list(result['guidance_rows'])
    all_actuals = reported_quarterly_actuals(current_text, current_accession, '8-K_exhibit_99_1.txt', current_filed)
    for item in result['history']:
        filed = item.get('filed', '')
        for row in item.get('guidance_rows', []):
            row['filed'] = filed
            all_guidance.append(row)
        path = run_dir / 'guidance_history' / str(item.get('path', ''))
        if path.is_file():
            all_actuals.extend(reported_quarterly_actuals(path.read_text(encoding='utf-8', errors='replace'),
                              item.get('accession', ''), 'guidance_history/' + path.name, filed))
    annual = step.get('10-K') or {}
    annual_accepted = str(annual.get('accepted', ''))[:10]
    annual_filed = annual_accepted if annual_accepted and annual_accepted <= str((step.get('8-K') or {}).get('accepted', ''))[:10] else ''
    annual_path = run_dir / '10-K.txt'
    currency_line = _currency_evidence(annual_path.read_text(encoding='utf-8', errors='replace')) if annual_filed and annual_path.exists() else None
    result['actuals'] = all_actuals
    result['guidance_delivery'] = compare_delivery(all_guidance, all_actuals, currency_line, annual_filed)
    result['guidance_revisions'] = guidance_revisions(all_guidance, currency_line, annual_filed)
    result['guidance_action'], result['guidance_signal'] = matched_guidance_summary(result)
    report = run_dir / "guidance_credibility.md"
    report.write_text(render(result), encoding="utf-8")
    (run_dir / "guidance_monitor.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result, report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    _, report = build(args.run_dir)
    print(report)


if __name__ == "__main__":
    main()
