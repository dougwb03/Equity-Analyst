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


def extract_annual_balance(text: str, fiscal_end: str) -> dict:
    """Read explicit annual balance-sheet rows, retaining source line numbers.

    A blank or missing row is unknown. An aggregate debt figure is emitted
    only when both current and noncurrent sections report a single Debt row.
    """
    headings = list(re.finditer(r'(?im)^CONSOLIDATED BALANCE SHEETS\s*\n\s*\((?:Amounts )?in (thousands|millions)[^\n]*\)', text))
    results = []
    for h in headings:
        tail = text[h.end():h.end()+16000]
        date_match = re.search(r'\b(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{1,2}),\s*(\d{4})', tail[:500], re.I)
        split_years = re.search(r'\b(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{1,2}),\s*\n\s*(\d{4})\s*\n\s*(\d{4})\s*\n', tail[:500], re.I)
        if not date_match and not split_years: continue
        try:
            if split_years:
                first, second = int(split_years[3]), int(split_years[4])
                if second != first + 1: continue
                current = dt.datetime.strptime(f'{split_years[1]} {split_years[2]} {second}', '%B %d %Y').date().isoformat()
                column = 2
            else:
                current = dt.datetime.strptime(' '.join(date_match.groups()), '%B %d %Y' if len(date_match[1]) > 4 else '%b %d %Y').date().isoformat()
                column = 1
            if current != fiscal_end: continue
        except ValueError: continue
        end = re.search(r'(?im)^Commitments and contingencies(?:\s*\(Note\s+\d+\)|\s*[-–]\s*see Note\s+\d+)?\s*$', tail)
        if not end: continue
        body = tail[:end.start()]; scale = 1000 if h.group(1).lower() == 'thousands' else 1_000_000
        def row(label, section=body):
            pattern = r'(?im)^'+label+r'\s*\n\s*(?:\$\s*\n\s*)?([\d,]+|[—–-])\s*\n\s*(?:\$\s*\n\s*)?([\d,]+|[—–-])\s*(?:\n|$)'
            matches=list(re.finditer(pattern,section))
            if len(matches)!=1:return None
            m=matches[0]; value=0 if m[column] in ('—','–','-') else int(m[column].replace(',',''))*scale
            pos=h.end()+tail.find(section)+m.start()
            return {'value':value,'line':text.count('\n',0,pos)+1,'label':m[0].splitlines()[0]}
        cash=row(r'Cash and cash equivalents')
        investments=row(r'Short.term investments')
        marketable=row(r'Marketable securities')
        current=re.search(r'(?ims)^Current liabilities:?\s*\n(.*?)(?=^Long.term liabilities:?\s*$)',body)
        noncurrent=re.search(r'(?ims)^Long.term liabilities:?\s*\n(.*?)(?=^Total liabilities\s*$)',body)
        debt=None
        if current and noncurrent:
            c,n=row(r'Debt',current[1]),row(r'Debt',noncurrent[1])
            if c and n and not re.search(r'(?im)^.*(?:borrowings|notes payable|convertible|finance lease).*(?:debt|borrow|payable|convertible|lease)',current[1]+'\n'+noncurrent[1]):
                debt={'value':c['value']+n['value'],'current':c,'noncurrent':n}
        result={'cash':cash,'short_term_investments':investments,'aggregate_debt':debt,'period_end':fiscal_end}
        if marketable: result['marketable_securities'] = marketable
        results.append(result)
    return results[0] if len(results)==1 else {}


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
        date_pattern = r'\b(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},\s+\d{4}\b'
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
