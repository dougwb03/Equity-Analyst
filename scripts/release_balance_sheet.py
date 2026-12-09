"""Extract narrowly identified balance-sheet evidence from an earnings release.

This is an evidence packet, not a valuation or an assertion that book values
are fair values. Unknown or ambiguous amounts remain unavailable.
"""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

from bs4 import BeautifulSoup

LABELS = {
    'cash_and_equivalents': r'cash and cash equivalents',
    'short_term_investments': r'short.term investments',
    'long_term_investments': r'long.term investments',
    'short_term_borrowings': r'(?:short.term (?:debt|borrowings)|loans and notes payable)',
    'current_long_term_debt': r'(?:current (?:portion|maturities) of long.term debt|long.term debt,? current)',
    'noncurrent_long_term_debt': r'(?:long.term debt,? (?:net of|excluding) current (?:portion|maturities)|long.term debt,? non.current)',
    'equity_method_investments': r'(?:equity.method investments|investments accounted for by the equity method)',
    'convertible_current': r'convertible senior notes,?\s*(?:net,?\s*)?current',
    'convertible_noncurrent': r'convertible senior notes,?\s*(?:net,?\s*)?non.current',
}


def extract_release_balance(path: Path) -> dict:
    soup = BeautifulSoup(path.read_bytes(), 'lxml')
    matches = []
    for table in soup.select('table'):
        preceding = [str(s).strip() for s in table.find_all_previous(string=True, limit=8)]
        if not any(re.fullmatch(r'(?:condensed\s+)?consolidated balance sheets?', s, re.I) for s in preceding):
            continue
        units = [s for s in preceding if re.fullmatch(
            r'(?:\(in (?:thousands|millions)\)|(?:unaudited;\s*)?expressed in (?:thousands|millions))',
            s, re.I)]
        if len(units) != 1:
            continue
        rows = []
        for tr in table.select('tr'):
            cells = [re.sub(r'\s+', ' ', cell.get_text(' ', strip=True)).strip()
                     for cell in tr.find_all(['td', 'th'], recursive=False)]
            rows.append([cell for cell in cells if cell])
        date_pattern = r'\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}\b'
        date_rows = [re.findall(date_pattern, ' '.join(row)) for row in rows]
        date_rows = [row for row in date_rows if len(row) >= 2]
        if len(date_rows) != 1:
            continue
        try:
            dates = [dt.datetime.strptime(x, '%B %d, %Y').date().isoformat() for x in date_rows[0]]
        except ValueError:
            continue
        if dates != sorted(dates, reverse=True) or len(set(dates)) != len(dates):
            continue
        scale = 1000 if 'thousands' in units[0].lower() else 1_000_000
        amounts = {}
        for key, pattern in LABELS.items():
            found = [row for row in rows if row and re.fullmatch(pattern, row[0], re.I)]
            if len(found) != 1:
                continue
            cells = found[0]
            numbers = [cell.replace(',', '') for cell in cells[1:]
                       if re.fullmatch(r'[0-9][0-9,]*(?:\.\d+)?|[—–-]', cell)]
            if len(numbers) < len(dates) or not re.fullmatch(r'[0-9]+(?:\.\d+)?', numbers[0]):
                continue
            amounts[key] = {'value': float(numbers[0]) * scale, 'period_end': dates[0],
                            'source_row': ' | '.join(cells), 'scale': scale}
        if amounts:
            matches.append({'period_end': dates[0], 'comparison_period_end': dates[1],
                            'source': path.name, 'currency': 'not independently established',
                            'amounts': amounts})
    if len(matches) != 1:
        return {'status': 'not extracted', 'reason': 'balance sheet or period is missing or ambiguous'}
    return {'status': 'extracted', **matches[0]}
