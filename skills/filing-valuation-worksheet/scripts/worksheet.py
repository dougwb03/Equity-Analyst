#!/usr/bin/env python3
"""Create an evidence-first worksheet from one saved equity-desk run."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import statistics
import sys
import time
from pathlib import Path
from typing import Any

import requests

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


JUDGMENT_NUMBER = re.compile(r"(?<![A-Za-z])-?\$?\d[\d,]*(?:\.\d+)?%?")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_env(path: Path) -> dict[str, str]:
    values = dict(os.environ)
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")
    return values


class EdgarClient:
    """Use the supplied SEC identity and remain below eight requests per second."""
    def __init__(self, user_agent: str):
        if not user_agent:
            raise ValueError("SEC_USER_AGENT is required in the environment file.")
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent, "Accept-Encoding": "gzip, deflate"})
        self.last_request = 0.0

    def get(self, url: str) -> bytes:
        wait = 0.125 - (time.monotonic() - self.last_request)
        if wait > 0:
            time.sleep(wait)
        self.last_request = time.monotonic()
        response = self.session.get(url, timeout=45)
        response.raise_for_status()
        return response.content

    def text(self, url: str) -> str:
        return self.get(url).decode("utf-8", "replace")


def first_value(value: Any) -> Any:
    return value.get("value") if isinstance(value, dict) else value


def source_text(source: dict[str, Any] | None) -> str:
    if not source:
        return "source not known"
    filing = source.get("filing") or source.get("accession") or "filing not known"
    section = source.get("section") or "section not known"
    return f"{filing}, {section}"


def filing_line(label: str, value: Any, source: dict[str, Any] | None, basis: str) -> str:
    shown = "not known" if value is None or value == "" else str(value)
    return f"- {label}: {shown}; {source_text(source)}; {basis}."


def as_cik(value: str | int) -> str:
    return str(value).zfill(10)


def registry_row(registry_path: Path | None, manifest: dict[str, Any]) -> dict[str, Any] | None:
    if not registry_path or not registry_path.exists():
        return None
    rows = load_json(registry_path)
    cik, ticker = as_cik(manifest.get("cik", "")), manifest.get("ticker", "").upper()
    for row in rows:
        if as_cik(row.get("new_company_cik", "")) == cik:
            return row
        if str(first_value(row.get("symbol", {}))).upper() == ticker:
            return row
    return None


def saved_texts(run_dir: Path) -> dict[str, str]:
    return {path.name: path.read_text(encoding="utf-8", errors="replace")
            for path in sorted(run_dir.glob("*.txt"))}


def nearby_section(text: str, index: int) -> str:
    before = text[:index].splitlines()
    for line in reversed(before):
        value = re.sub(r"\s+", " ", line).strip()
        if re.match(r"^(?:Liquidity and Capital Resources|Cash Flows|Management.?s Discussion and Analysis(?: of Financial Condition and Results of Operations)?)$", value, re.I):
            return value
        # Item numbers and numbered heading prefixes are source identifiers,
        # not financial facts. Keep the descriptive title so a worksheet
        # citation cannot be mistaken for a numeric claim by the hook.
        item = re.match(r"^ITEM\s+\d+[A-Z]?\.?\s*(.*)$", value, re.I)
        if item:
            return item.group(1).strip(' .:—–-') or 'section not identified in saved text'
        numbered = re.match(r"^\d+\.\s+(.{3,})$", value)
        if numbered:
            return numbered.group(1).strip()
        if re.match(r"^[A-Z][A-Z ,&/()-]{4,}$", value):
            return value
    return "section not identified in saved text"


def amount_string(value: Any) -> str:
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, float):
        if value.is_integer():
            return f"{int(value):,}"
        return f"{value:,.6g}"
    return str(value)


def source_for_accession(texts: dict[str, str], accession: str | None, label: str, amount: Any) -> dict[str, str] | None:
    if not accession:
        return None
    likely = [name for name in texts if name.startswith("10-K") or name.startswith("10-Q")]
    needle = re.escape(label.split("(")[0].strip())
    value = re.escape(str(int(amount))) if isinstance(amount, (int, float)) else ""
    for name in likely:
        text = texts[name]
        # A risk section can use the same labels as the statements. Prefer a
        # hit that sits under a saved consolidated-financial-statement heading.
        hits = list(re.finditer(needle, text, re.I))
        statements = list(re.finditer(r"CONSOLIDATED\s+STATEMENTS?(?:\s+OF\s+[A-Z ]+)?", text, re.I))
        statement_hit = next((candidate for candidate in hits
                              if any(header.start() < candidate.start() <= header.start() + 4_000 for header in statements)), None)
        hit = statement_hit or next((candidate for candidate in hits
                    if re.search(r"consolidated\s+statements?", text[max(0, candidate.start() - 2_500):candidate.start()], re.I)), None)
        hit = hit or (hits[0] if hits else None)
        if not hit and value:
            hit = re.search(value, text)
        if hit:
            header = next((item for item in reversed(statements)
                           if item.start() < hit.start() <= item.start() + 4_000), None)
            if header:
                return {"filing": accession, "section": re.sub(r"\s+", " ", header.group(0)).strip()}
            return {"filing": accession, "section": nearby_section(text, hit.start())}
    return {"filing": accession, "section": "XBRL fact; section not identified in saved text"}


def concept_fact(facts: dict[str, Any], texts: dict[str, str], aliases: tuple[str, ...]) -> tuple[Any, dict[str, str] | None]:
    concepts = facts.get("concepts", {})
    for name in aliases:
        item = concepts.get(name)
        current = item.get("current") if isinstance(item, dict) else None
        if current and current.get("val") is not None:
            if item.get('tag') == 'filing:compensation_note_expense':
                return current['val'], {'filing':'10-K.txt', 'section':'Share-based compensation expense table'}
            if item.get('tag') == 'filing:cash_flow_depreciation':
                return current['val'], {'filing':'10-K.txt', 'section':'Consolidated statements of cash flows'}
            return current["val"], source_for_accession(texts, current.get("accn"), item.get("label", name), current["val"])
    return None, None


def text_fact(texts: dict[str, str], labels: tuple[str, ...]) -> tuple[int | None, dict[str, str] | None]:
    """Read one reported number from the saved statement text, never infer it."""
    ordered = sorted(texts, key=lambda name: (not name.startswith(("10-K", "10-Q")), name))

    def amount(match: re.Match[str]) -> int | None:
        token, unit = match.group(1), (match.group(2) or "").lower()
        # Ignore statement-footnote markers such as "Depreciation and
        # amortization (1)".  A usable amount has a decimal, comma, at least
        # two digits, or an explicit magnitude.
        if not ("." in token or "," in token or len(token) >= 2 or unit):
            return None
        try:
            scale = {"billion": 1_000_000_000, "million": 1_000_000}.get(unit, 1_000_000)
            return int(round(float(token.replace(",", "")) * scale))
        except ValueError:
            return None

    for name in ordered:
        text = texts[name]
        for label in labels:
            # MD&A commonly states the cash-flow adjustment as "$3.6 billion
            # of depreciation and amortization." Prefer that explicit amount
            # over a later footnote marker with the same words.
            before = re.compile(r"\$?\s*([0-9][0-9,]*(?:\.\d+)?)\s*(billion|million)?\s+of\s+" + re.escape(label), re.I)
            for hit in before.finditer(text):
                value = amount(hit)
                if value is not None:
                    return value, {"filing": name, "section": nearby_section(text, hit.start())}
            after = re.compile(re.escape(label) + r"(?:\s|\n|\$|\(|\)){1,100}?\$?\s*([0-9][0-9,]*(?:\.\d+)?)\s*(billion|million)?", re.I)
            for hit in after.finditer(text):
                value = amount(hit)
                if value is not None:
                    return value, {"filing": name, "section": nearby_section(text, hit.start())}
    return None, None


def annual_facts_match_selection(facts: dict[str, Any], selected: dict[str, Any]) -> bool:
    """Do not use facts restated in a filing outside the selected annual packet."""
    accession = selected.get('10-K', {}).get('accession')
    if not accession:
        return False
    relevant = ('total_revenue', 'operating_income', 'depreciation', 'capex', 'stock_compensation',
                'cash_and_equivalents', 'marketable_securities', 'long_term_debt', 'current_debt', 'short_term_debt',
                'equity_method_investments', 'public_equity_method_carrying_value', 'public_equity_method_fair_value')
    for key in relevant:
        current = ((facts.get('concepts', {}).get(key) or {}).get('current') or {})
        if current.get('val') is not None and current.get('accn') != accession:
            return False
    previous = ((facts.get('concepts', {}).get('total_revenue') or {}).get('prior') or {})
    if previous.get('val') is not None and previous.get('accn') != accession:
        return False
    return True


def public_equity_method_facts(facts: dict, annual_text: str) -> dict:
    """Map a uniquely identified, date-matched public-investment totals table."""
    result = {**facts, 'concepts': dict(facts.get('concepts', {}))}
    equity = (result['concepts'].get('equity_method_investments') or {}).get('current') or {}
    if not equity.get('val') or not equity.get('accn') or not facts.get('fiscal_year_end'):
        return result
    pattern = (r'table presents the difference between calculated fair value[^\n]*publicly traded[^\n]*equity method\s*\(in millions\):'
               r'\s*([A-Za-z]+\s+\d{1,2},\s+\d{4})\s*Fair Value\s*Carrying Value\s*Difference'
               r'(?:(?!\nTotal\s*\n).){0,4000}\nTotal\s*\n\$?\s*([\d,]+)\s*\n\$?\s*([\d,]+)\s*\n\$?\s*([\d,]+)')
    matches = list(re.finditer(pattern, annual_text, re.I | re.S))
    if len(matches) != 1:
        return result
    match = matches[0]
    try:
        date = dt.datetime.strptime(match[1], '%B %d, %Y').date().isoformat()
        fair, book, difference = (int(match[n].replace(',', '')) * 1_000_000 for n in (2, 3, 4))
    except ValueError:
        return result
    if date != facts['fiscal_year_end'] or fair - book != difference or book > equity['val']:
        return result
    for key, label, value in (('public_equity_method_fair_value', 'Public equity-method fair value', fair),
                              ('public_equity_method_carrying_value', 'Public equity-method carrying value', book)):
        result['concepts'][key] = {'label': label, 'tag': 'filing:equity_method_public_total',
            'current': {'val': value, 'end': date, 'accn': equity['accn']}, 'prior': None}
    return result


def interim_operating_evidence(text: str, accepted: str, fiscal_year_end: str) -> dict | None:
    """Read a uniquely identified nine-month consolidated GAAP comparison."""
    pattern = (r'Consolidated Statements of Income\s*\(In millions except per share data\)\s*'
               r'Nine Months Ended\s*([A-Za-z]+\s+\d{1,2},\s*\d{4})\s*'
               r'([A-Za-z]+\s+\d{1,2},\s*\d{4})\s*% Change\s*'
               r'Net Operating Revenues\s*\$\s*([\d,]+)\s*\$\s*([\d,]+)'
               r'(?:(?!Consolidated Statements of Income).){0,1500}?'
               r'Operating Income\s*([\d,]+)\s*([\d,]+)')
    matches = list(re.finditer(pattern, text, re.I | re.S))
    if len(matches) != 1:
        return None
    m = matches[0]
    try:
        current, previous = [dt.datetime.strptime(re.sub(r'\s+', ' ', m[i]), '%B %d, %Y').date() for i in (1, 2)]
        cutoff = dt.datetime.fromisoformat(str(accepted).replace('Z', '+00:00')).date()
        annual_end = dt.date.fromisoformat(fiscal_year_end)
        values = [int(m[i].replace(',', '')) * 1_000_000 for i in (3, 4, 5, 6)]
    except (ValueError, TypeError):
        return None
    if current > cutoff or not 1 <= (current-annual_end).days <= 380 or not 350 <= (current-previous).days <= 380 or min(values) <= 0:
        return None
    return {'period_end': current.isoformat(), 'prior_period_end': previous.isoformat(),
            'revenue': values[0], 'prior_revenue': values[1], 'operating_income': values[2],
            'prior_operating_income': values[3], 'source': '8-K_exhibit_99_1.txt', 'basis': 'reported GAAP nine-month consolidated results'}


def annual_revenue_guidance(run_dir: Path, selection: dict, revenue: float) -> float | None:
    """Use a unique, source-matched consolidated full-year revenue range."""
    try:
        guidance = load_json(run_dir / 'guidance_monitor.json')
        release = ' '.join((run_dir / '8-K_exhibit_99_1.txt').read_text().split())
        if guidance.get('current_accession') != selection['8-K']['accession']:
            return None
        year = dt.datetime.fromisoformat(selection['8-K']['accepted'].replace('Z', '+00:00')).year
        rates = []
        for row in guidance.get('guidance_rows', []):
            if row.get('source_file') != '8-K_exhibit_99_1.txt' or row.get('accession') != selection['8-K']['accession']:
                continue
            if not re.fullmatch(r'(?:full[- ]year(?: of)? |fiscal )?' + str(year), str(row.get('period', '')).strip(), re.I):
                continue
            if not re.fullmatch(r'(?:net |total )?(?:revenue|revenues|sales)', str(row.get('metric', '')).strip(), re.I):
                continue
            target = str(row.get('target', ''))
            if ' '.join(target.split()) not in release:
                continue
            m = re.fullmatch(r'\$\s*([\d,.]+)\s*(billion|million)\s+to\s+\$\s*([\d,.]+)\s*(billion|million)', target, re.I)
            if not m: continue
            scale = {'million':1e6, 'billion':1e9}
            low = float(m[1].replace(',', ''))*scale[m[2].lower()]
            high = float(m[3].replace(',', ''))*scale[m[4].lower()]
            if 0 < low <= high and revenue > 0: rates.append((low+high)/2/revenue-1)
        return rates[0] if len(rates) == 1 else None
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
        return None


def fourth_quarter_revenue_guidance(run_dir: Path, selection: dict, facts: dict, interim: dict | None) -> float | None:
    """Compare a sourced next-quarter target with the prior comparable quarter."""
    try:
        if not interim or interim.get('period_kind') in ('annual','three_month'):
            return None
        annual_end = dt.date.fromisoformat(facts['fiscal_year_end'])
        current_end = dt.date.fromisoformat(interim['period_end'])
        if not 250 <= (current_end-annual_end).days <= 290:
            return None
        prior_quarter = facts['concepts']['total_revenue']['current']['val'] - interim['total_revenue'][1]
        fiscal_year = facts['concepts']['total_revenue']['current'].get('fy')
        if isinstance(fiscal_year, bool) or not isinstance(fiscal_year, int):
            return None
        if prior_quarter <= 0:
            return None
        guidance = load_json(run_dir/'guidance_monitor.json')
        source = ' '.join((run_dir/'8-K_exhibit_99_1.txt').read_text().split())
        accession = selection['8-K']['accession']
        if guidance.get('current_accession') != accession:
            return None
        candidates=[]
        for row in guidance.get('guidance_rows',[]):
            if (row.get('accession') != accession or row.get('source_file') != '8-K_exhibit_99_1.txt'
                    or not re.search(r'\b(?:fourth|4th)\s+quarter\b',str(row.get('period','')),re.I)
                    or not re.search(r'\b' + str(fiscal_year+1) + r'\b',str(row.get('period','')))
                    or not re.fullmatch(r'(?:net |total )?(?:revenue|revenues|sales)',str(row.get('metric','')).strip(),re.I)):
                continue
            target=' '.join(str(row.get('target','')).split())
            if target not in source:
                continue
            match=re.fullmatch(r'\$\s*([\d,.]+)\s*(billion|million),?\s+plus or minus\s+[\d.]+%',target,re.I)
            between=re.fullmatch(r'between\s+\$\s*([\d,.]+)\s*(billion|million)\s+and\s+\$\s*([\d,.]+)\s*(billion|million)',target,re.I)
            scale={'million':1e6,'billion':1e9}
            if match:
                amount=float(match[1].replace(',',''))*scale[match[2].lower()]
            elif between:
                low=float(between[1].replace(',',''))*scale[between[2].lower()]
                high=float(between[3].replace(',',''))*scale[between[4].lower()]
                if not 0<low<=high: continue
                amount=(low+high)/2
            else:
                continue
            candidates.append(amount/prior_quarter-1)
        return candidates[0] if len(candidates)==1 and math.isfinite(candidates[0]) and candidates[0]>-1 else None
    except (OSError,KeyError,TypeError,ValueError,ZeroDivisionError,json.JSONDecodeError):
        return None


def recover_annual_depreciation(facts: dict, text: str, accession: str) -> dict:
    """Recover matching annual depreciation from a dated cash-flow statement."""
    existing = (facts.get('concepts', {}).get('depreciation') or {})
    if (existing.get('current') or {}).get('val') is not None:
        return facts
    revenue = facts.get('concepts', {}).get('total_revenue') or {}
    current, prior = revenue.get('current') or {}, revenue.get('prior') or {}
    try:
        if current.get('accn') != accession or prior.get('accn') != accession: return facts
        dates = [dt.date.fromisoformat(x['end']) for x in (current, prior)]
        candidates = []
        for heading in re.finditer(r'(?im)^Consolidated Statements of Cash Flows\s*$', text):
            part = text[heading.end():heading.end()+18000]
            stop = re.search(r'(?im)^(?:cash flows from investing activities|investing activities)\s*:?\s*$', part)
            if not stop: continue
            body = part[:stop.start()]; head = ' '.join(body[:600].split())
            if not re.search(r'(?i)\bin millions\b', head): continue
            date_pattern = r'\b' + dates[0].strftime('%B') + r'\s+' + str(dates[0].day) + r'\s*,?'
            if not re.search(date_pattern, head, re.I): continue
            years = re.findall(r'\b20\d{2}\b', head)
            if len(years) < 2 or list(map(int, years[:2])) != [d.year for d in dates]: continue
            rows = list(re.finditer(r'(?im)^Depreciation and amortization\s*\n\s*\$?\s*([\d,]+)\s*\n\s*\$?\s*([\d,]+)\s*(?:\n|$)', body))
            if len(rows) == 1:
                candidates.append(tuple(int(rows[0][i].replace(',', ''))*1_000_000 for i in (1, 2)))
        if len(candidates) != 1: return facts
        result = {**facts, 'concepts':dict(facts['concepts'])}
        result['concepts']['depreciation'] = {'label':'Depreciation and amortization', 'tag':'filing:cash_flow_depreciation',
            'current':{'val':candidates[0][0], 'start':current['start'], 'end':current['end'], 'accn':accession},
            'prior':{'val':candidates[0][1], 'start':prior['start'], 'end':prior['end'], 'accn':accession}}
        return result
    except (KeyError, TypeError, ValueError, OverflowError):
        return facts


def recover_cashflow_compensation(facts: dict, text: str, accession: str) -> dict:
    """Map an unambiguous annual cash-flow stock-compensation row."""
    existing = (facts.get('concepts', {}).get('stock_compensation') or {})
    if (existing.get('current') or {}).get('val') is not None: return facts
    revenue = facts.get('concepts', {}).get('total_revenue') or {}
    current,prior=revenue.get('current') or {},revenue.get('prior') or {}
    if current.get('accn')!=accession or prior.get('accn')!=accession: return facts
    candidates=[]
    for h in re.finditer(r'(?im)^Consolidated Statements of Cash Flows\s*$',text):
        part=text[h.end():h.end()+16000]
        end=re.search(r'(?im)^Cash flows from investing activities:?\s*$',part)
        if not end: continue
        body=part[:end.start()];head=body[:1000]
        unit=re.search(r'(?i)\((?:amounts )?in (thousands|millions)[^\n]*\)',head)
        if not unit: continue
        try:
            dates=[dt.date.fromisoformat(x['end']) for x in (current,prior)]
        except (ValueError,KeyError): continue
        def date_pattern(d): return r'(?:'+d.strftime('%B')+'|'+d.strftime('%b')+r')\.?\s+'+str(d.day)+r',\s*'+str(d.year)
        if not re.search(date_pattern(dates[0])+r'.{0,160}'+date_pattern(dates[1]),head,re.I|re.S): continue
        rows=list(re.finditer(r'(?im)^(?:stock|share)[- ]based compensation(?: expense)?\s*\n\s*([\d,]+)\s*\n\s*([\d,]+)\s*(?:\n|$)',body))
        if len(rows)!=1: continue
        scale=1000 if unit[1].lower()=='thousands' else 1_000_000
        candidates.append((int(rows[0][1].replace(',',''))*scale,int(rows[0][2].replace(',',''))*scale))
    tag = 'filing:cash_flow_stock_compensation'
    if not candidates:
        # A compensation note can disclose the consolidated expense in a
        # dated award-type table even when cash flows aggregate the adjustment.
        dates = [dt.date.fromisoformat(x['end']) for x in (current, prior)]
        for h in re.finditer(r'(?im)^The following table summarizes the Company.s share.based compensation expense by award type for all plans:\s*$', text):
            part = text[h.end():h.end()+2500]
            header = re.match(r'\s*Fiscal Years Ended\s+([A-Za-z]+)\s+(\d{1,2}),\s*\n\s*\(Amounts in millions\)\s*\n\s*(\d{4})\s*\n\s*(\d{4})\s*\n\s*(\d{4})', part, re.I)
            if not header or [int(header[3]), int(header[4])] != [d.year for d in dates]: continue
            if (header[1].lower(), int(header[2])) != (dates[0].strftime('%B').lower(), dates[0].day): continue
            rows = list(re.finditer(r'(?im)^Share.based compensation expense\s*\n\s*\$?\s*([\d,]+)\s*\n\s*\$?\s*([\d,]+)\s*\n', part))
            if len(rows) == 1:
                candidates.append(tuple(int(rows[0][i].replace(',', '')) * 1_000_000 for i in (1, 2)))
        tag = 'filing:compensation_note_expense'
    if len(candidates)!=1: return facts
    values=candidates[0]; result={**facts,'concepts':dict(facts['concepts'])}
    result['concepts']['stock_compensation']={'label':'Stock-based compensation','tag':tag,
        'current':{'val':values[0],'start':current['start'],'end':current['end'],'accn':accession},
        'prior':{'val':values[1],'start':prior['start'],'end':prior['end'],'accn':accession}}
    return result


def release_standard_cashflows(text: str, facts: dict, accepted: str) -> dict | None:
    """Read matched annual or first-quarter consolidated release statements."""
    try:
        found = []
        for heading in (r'(?:CONSOLIDATED STATEMENTS OF INCOME|INCOME STATEMENTS)',
                        r'(?:CONDENSED CONSOLIDATED STATEMENTS OF CASH FLOWS|CASH FLOWS STATEMENTS)'):
            hits = list(re.finditer(r'(?im)^' + heading + r'\s*$', text))
            if len(hits) != 1:
                return None
            part = text[hits[0].end():]
            stop = re.search(r'(?im)^(?:CONSOLIDATED STATEMENTS OF|CONDENSED CONSOLIDATED STATEMENTS OF|CASH FLOWS STATEMENTS|COMPREHENSIVE INCOME STATEMENTS|BALANCE SHEETS)\b', part)
            if stop:
                part = part[:stop.start()]
            if not re.search(r'(?i)\bin millions\b', part[:250]):
                return None
            marker = re.search(r'(?im)^(52\s+Weeks|53\s+Weeks|Twelve Months|Three Months) Ended\s*$', part[:400])
            if not marker:
                return None
            kind = 'three_month' if marker[1].lower().startswith('three') else 'annual'
            dates = re.match(r'\s*([A-Za-z]+\s+\d{1,2}),\s*\n\s*(\d{4})\s*\n\s*(?:([A-Za-z]+\s+\d{1,2}),\s*\n\s*)?(\d{4})', part[marker.end():])
            if not dates:
                return None
            current = dt.datetime.strptime(dates[1]+' '+dates[2], '%B %d %Y').date()
            prior = dt.datetime.strptime((dates[3] or dates[1])+' '+dates[4], '%B %d %Y').date()
            if current > dt.datetime.fromisoformat(accepted.replace('Z', '+00:00')).date() or not 350 <= (current-prior).days <= 380:
                return None
            annual_end = dt.date.fromisoformat(facts['fiscal_year_end'])
            if kind == 'annual' and prior != annual_end:
                return None
            if kind == 'three_month' and not 60 <= (current-annual_end).days <= 120:
                return None
            found.append((kind, current, prior, part, 4 if kind == 'annual' and heading.startswith('(?:CONSOLIDATED') else 2))
        if found[0][:3] != found[1][:3]:
            return None
        def row(section, label):
            matches = list(re.finditer(r'(?im)^' + label + r'\s*$', section[3]))
            if len(matches) != 1:
                raise ValueError('ambiguous release row')
            vals = []
            for line in section[3][matches[0].end():].splitlines():
                token = line.strip().lstrip('$').strip()
                if not token:
                    continue
                if not re.fullmatch(r'\(?[\d,]+\)?', token):
                    break
                vals.append(int(token.strip('()').replace(',', '')) * (-1 if token.startswith('(') else 1) * 1_000_000)
                if len(vals) == section[4]:
                    return vals[-2:]
            raise ValueError('incomplete release row')
        kind, current, prior = found[0][:3]
        result = {'period_end':current.isoformat(), 'prior_period_end':prior.isoformat(),
                  'total_revenue':row(found[0], r'Total revenue'),
                  'cash_from_operations':row(found[1], r'Net cash (?:provided by operating activities|from operations)'),
                  'capex':[-x for x in row(found[1], r'Additions to property and equipment')],
                  'stock_compensation':row(found[1], r'Stock.based compensation(?: expense)?'),
                  'net_income':row(found[1], r'Net income'),
                  'source':'8-K_exhibit_99_1.txt', 'period_kind':kind}
        if kind == 'annual' and any(result[key][1] != facts['concepts'][key]['current']['val'] for key in ('total_revenue','cash_from_operations','capex','stock_compensation','net_income')):
            return None
        if any(min(result[key]) <= 0 for key in ('total_revenue','capex','stock_compensation')):
            return None
        return result
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def release_twelve_month_cashflows(text: str, facts: dict, accepted: str) -> dict | None:
    """Read matching twelve-month columns in release operations and cash-flow tables."""
    try:
        sections = []
        for kind in ('OPERATIONS', 'CASH FLOWS'):
            heads = list(re.finditer(r'(?im)^.{0,80}Consolidated Statements of ' + kind + r'\s*\(unaudited\)\s*$', text))
            if len(heads) != 1:
                return None
            part = text[heads[0].end():]
            stop = re.search(r'(?im)^.{0,80}Consolidated Statements of ', part)
            if stop:
                part = part[:stop.start()]
            if kind == 'CASH FLOWS':
                end = re.search(r'(?im)^Supplemental Disclosure\s*$', part)
                if end: part = part[:end.start()]
            header = re.match(r'\s*(?:Three Months Ended\s*\n\s*[A-Za-z]+\s+\d{1,2},\s*\n\s*)?Twelve Months Ended\s*\n\s*([A-Za-z]+\s+\d{1,2}),\s*\n\s*((?:20\d{2}\s*\n\s*){2,4})\(in\s+millions[^\n]*\)', part, re.I)
            if not header:
                return None
            years = re.findall(r'20\d{2}', header[2])
            count = 4 if kind == 'OPERATIONS' else 2
            if len(years) != count or (count == 4 and years[:2] != years[2:]):
                return None
            current, prior = (dt.datetime.strptime(header[1] + ' ' + y, '%B %d %Y').date() for y in years[-2:])
            if prior.isoformat() != facts['fiscal_year_end'] or not 350 <= (current-prior).days <= 380 or current > dt.datetime.fromisoformat(accepted.replace('Z', '+00:00')).date():
                return None
            sections.append((current, prior, part[header.end():], count))
        if sections[0][:2] != sections[1][:2]:
            return None
        def row(section, label):
            matches = list(re.finditer(r'(?im)^' + label + r'\s*$', section[2]))
            if len(matches) != 1:
                raise ValueError('ambiguous release row')
            values = []
            for line in section[2][matches[0].end():].splitlines():
                token = line.strip().lstrip('$').strip()
                if not token: continue
                if not re.fullmatch(r'\(?[\d,]+\)?', token): break
                values.append(int(token.strip('()').replace(',', '')) * (-1 if token.startswith('(') else 1) * 1_000_000)
                if len(values) == section[3]: return values[-2:]
            raise ValueError('incomplete release row')
        result = {'period_end': sections[0][0].isoformat(), 'prior_period_end': sections[0][1].isoformat(),
                  'total_revenue': row(sections[0], r'Net revenue'),
                  'cash_from_operations': row(sections[1], r'Net cash provided by \(used in\) operating activities'),
                  'capex': [-x for x in row(sections[1], r'Purchases of property, equipment and technology')],
                  'stock_compensation': row(sections[1], r'Share.based compensation'),
                  'net_income': row(sections[1], r'Net income'),
                  'source': '8-K_exhibit_99_1.txt', 'period_kind': 'annual'}
        for key in ('total_revenue', 'cash_from_operations', 'capex', 'stock_compensation', 'net_income'):
            if result[key][1] != facts['concepts'][key]['current']['val']:
                return None
        if any(min(result[key]) <= 0 for key in ('total_revenue', 'capex', 'stock_compensation')):
            return None
        return result
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def release_five_column_annual_cashflows(text: str, facts: dict, accepted: str) -> dict | None:
    """Read annual columns of matched quarter/year statements and reconcile the prior year."""
    try:
        sections = []
        for name in ('OPERATIONS', 'CASH FLOWS'):
            pattern = r'(?im)^CONDENSED CONSOLIDATED STATEMENTS OF ' + name + r'\s*[—–-]\s*UNAUDITED\s*\n\s*\(IN MILLIONS[^\n]*\)\s*\n\s*Fiscal Quarter Ended\s*\n\s*Fiscal Year Ended\s*\n'
            hits = list(re.finditer(pattern, text))
            if len(hits) != 1:
                return None
            part = text[hits[0].end():]
            header = re.match(r'\s*((?:[A-Za-z]+\s+\d{1,2},\s*\n\s*\d{4}\s*\n\s*){5})', part)
            if not header:
                return None
            dates = [dt.datetime.strptime(m + ' ' + d + ' ' + y, '%B %d %Y').date()
                     for m, d, y in re.findall(r'([A-Za-z]+)\s+(\d{1,2}),\s*\n\s*(\d{4})', header[1])]
            current, prior = dates[-2:]
            if (dates[0] != current or dates[2] != prior or prior.isoformat() != facts['fiscal_year_end']
                    or not 350 <= (current-prior).days <= 380
                    or current > dt.datetime.fromisoformat(accepted.replace('Z', '+00:00')).date()):
                return None
            body = part[header.end():]
            stop = re.search(r'(?im)^CONDENSED CONSOLIDATED STATEMENTS OF ', body)
            sections.append((current, prior, body[:stop.start()] if stop else body))
        if sections[0][:2] != sections[1][:2]:
            return None
        def row(section, label):
            matches = list(re.finditer(r'(?im)^' + label + r'\s*$', section[2]))
            if len(matches) != 1:
                raise ValueError('ambiguous row')
            values = []
            for line in section[2][matches[0].end():].splitlines():
                token = line.strip().lstrip('$').strip()
                if not token:
                    continue
                if not re.fullmatch(r'\(?[\d,]+\)?', token):
                    break
                values.append(int(token.strip('()').replace(',', '')) * (-1 if token.startswith('(') else 1) * 1_000_000)
                if len(values) == 5:
                    return values[-2:]
            raise ValueError('incomplete row')
        result = {'period_end': sections[0][0].isoformat(), 'prior_period_end': sections[0][1].isoformat(),
                  'total_revenue': row(sections[0], r'Revenue'),
                  'cash_from_operations': row(sections[1], r'Net cash provided by operating activities'),
                  'capex': [-x for x in row(sections[1], r'Purchases of property, plant and equipment')],
                  'stock_compensation': row(sections[1], r'Stock.based compensation'),
                  'net_income': row(sections[1], r'Net income'),
                  'source': '8-K_exhibit_99_1.txt', 'period_kind': 'annual'}
        for key in ('total_revenue', 'cash_from_operations', 'capex', 'stock_compensation', 'net_income'):
            if result[key][1] != facts['concepts'][key]['current']['val']:
                return None
        if any(min(result[key]) <= 0 for key in ('total_revenue', 'capex', 'stock_compensation')):
            return None
        return result
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def release_annual_cashflows(text: str, facts: dict, accepted: str) -> dict | None:
    """Use a complete, comparable annual release only when its prior year matches the 10-K."""
    try:
        statements = []
        for kind, columns in (('OPERATIONS', 4), ('CASH FLOWS', 2)):
            heading = re.compile(r'(?im)^CONDENSED CONSOLIDATED STATEMENTS OF ' + kind + r' \(Unaudited\)\s*\n\s*\(In millions[^\n]*\)\s*\n')
            matches = list(heading.finditer(text))
            if len(matches) != 1:
                return None
            section = text[matches[0].end():]
            stop = re.search(r'(?im)^CONDENSED CONSOLIDATED STATEMENTS OF ', section)
            if stop:
                section = section[:stop.start()]
            if kind == 'OPERATIONS':
                segment = re.search(r'(?im)^Net sales by reportable segment\s*:', section)
                if segment:
                    section = section[:segment.start()]
            marker = re.search(r'(?im)^Twelve Months Ended\s*$', section[:300])
            if not marker:
                return None
            header = section[marker.end():]
            dates = re.match(r'\s*((?:[A-Za-z]+\s+\d{1,2},\s*\n\s*\d{4}\s*\n\s*){' + str(columns) + r'})', header)
            if not dates:
                return None
            parsed = [dt.datetime.strptime(m + ' ' + d + ' ' + y, '%B %d %Y').date()
                      for m, d, y in re.findall(r'([A-Za-z]+)\s+(\d{1,2}),\s*\n\s*(\d{4})', dates[1])]
            current, prior = parsed[-2:]
            if (prior.isoformat() != facts.get('fiscal_year_end') or not 350 <= (current-prior).days <= 380
                    or current > dt.datetime.fromisoformat(accepted.replace('Z', '+00:00')).date()):
                return None
            statements.append((current, prior, header[dates.end():], columns))
        if statements[0][:2] != statements[1][:2]:
            return None
        def row(statement, label):
            body, columns = statement[2:]
            matches = list(re.finditer(r'(?im)^' + label + r'\s*$', body))
            if len(matches) != 1:
                raise ValueError('ambiguous annual row')
            values = []
            for line in body[matches[0].end():].splitlines():
                token = line.strip()
                if not token or token == '$' or (not values and re.fullmatch(r'\(\d\)', token)):
                    continue
                if not re.fullmatch(r'\(?[\d,]+\)?', token):
                    break
                values.append(int(token.strip('()').replace(',', '')) * (-1 if token.startswith('(') else 1) * 1_000_000)
                if len(values) == columns:
                    break
            if len(values) != columns:
                raise ValueError('incomplete annual row')
            return values[-2:]
        result = {'period_end': statements[0][0].isoformat(), 'prior_period_end': statements[0][1].isoformat(),
                  'total_revenue': row(statements[0], r'Total net sales'),
                  'cash_from_operations': row(statements[1], r'Cash generated by operating activities'),
                  'capex': [-x for x in row(statements[1], r'Payments for acquisition of property, plant and equipment')],
                  'stock_compensation': row(statements[1], r'Share.based compensation expense'),
                  'net_income': row(statements[1], r'Net income'),
                  'source': '8-K_exhibit_99_1.txt', 'period_kind': 'annual'}
        for key in ('total_revenue', 'cash_from_operations', 'capex', 'stock_compensation', 'net_income'):
            if result[key][1] != facts['concepts'][key]['current']['val']:
                return None
        if any(min(result[key]) <= 0 for key in ('total_revenue', 'capex', 'stock_compensation')):
            return None
        return result
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def release_ascending_trailing_cashflows(text: str, facts: dict, accepted: str) -> dict | None:
    """Read a release with ascending prior/current quarter and nine-month columns."""
    try:
        sections = []
        for statement, count in (('OPERATIONS', 4), ('CASH FLOWS', 6)):
            heading = re.compile(r'(?im)^Consolidated Statements of ' + statement + r'\s*\n\s*\(in millions[^\n]*\)\s*\n\s*\(unaudited\)\s*\n')
            hits = list(heading.finditer(text))
            if len(hits) != 1:
                return None
            part = text[hits[0].end():]
            header = (r'\s*Three Months Ended\s*\n\s*([A-Za-z]+\s+\d{1,2}),\s*\n\s*Nine Months Ended\s*\n\s*([A-Za-z]+\s+\d{1,2}),\s*\n'
                      + (r'\s*Twelve Months Ended\s*\n\s*([A-Za-z]+\s+\d{1,2}),\s*\n' if count == 6 else '')
                      + r'\s*((?:20\d{2}\s*\n\s*){' + str(count) + r'})')
            match = re.match(header, part, re.I)
            if not match:
                return None
            month_days = [match[i] for i in range(1, 4 if count == 6 else 3)]
            years = [int(y) for y in re.findall(r'20\d{2}', match[4 if count == 6 else 3])]
            if len(set(month_days)) != 1 or len(years) != count or any(years[i:i+2] != years[:2] for i in range(0, count, 2)) or years[1] != years[0] + 1:
                return None
            current = dt.datetime.strptime(month_days[0] + ' ' + str(years[1]), '%B %d %Y').date()
            previous = dt.datetime.strptime(month_days[0] + ' ' + str(years[0]), '%B %d %Y').date()
            if (current > dt.datetime.fromisoformat(accepted.replace('Z', '+00:00')).date()
                    or not 250 <= (current - dt.date.fromisoformat(facts['fiscal_year_end'])).days <= 290):
                return None
            body = part[match.end():]
            stop = re.search(r'(?im)^Consolidated Statements of ', body)
            if stop:
                body = body[:stop.start()]
            sections.append((current, previous, body, count))
        if sections[0][:2] != sections[1][:2]:
            return None
        def row(section, label):
            matches = list(re.finditer(r'(?im)^' + label + r'\s*$', section[2]))
            if len(matches) != 1:
                raise ValueError('ambiguous release row')
            values = []
            for line in section[2][matches[0].end():].splitlines():
                token = line.strip()
                if not token or token == '$':
                    continue
                if not re.fullmatch(r'\(?[\d,]+\)?', token):
                    break
                values.append(int(token.strip('()').replace(',', '')) * (-1 if token.startswith('(') else 1) * 1_000_000)
                if len(values) == section[3]:
                    break
            if len(values) != section[3]:
                raise ValueError('incomplete release row')
            return values
        sales = row(sections[0], r'Total net sales')
        cfo = row(sections[1], r'Net cash provided by \(used in\) operating activities')
        capex = [-n for n in row(sections[1], r'Purchases of property and equipment')]
        stock = row(sections[1], r'Stock.based compensation')
        if not str(facts['concepts']['capex']['tag']).endswith(('PaymentsToAcquireProductiveAssets', 'PaymentsToAcquirePropertyPlantAndEquipment')):
            return None
        for key, values in (('cash_from_operations', cfo), ('capex', capex), ('stock_compensation', stock)):
            annual = facts['concepts'][key]['current']['val']
            if annual + values[3] - values[2] != values[5] or min(values[2:]) <= 0:
                return None
        return {'period_end': sections[0][0].isoformat(), 'prior_period_end': sections[0][1].isoformat(),
                'total_revenue': [sales[3], sales[2]], 'cash_from_operations': [cfo[3], cfo[2]],
                'capex': [capex[3], capex[2]], 'stock_compensation': [stock[3], stock[2]],
                'source': '8-K_exhibit_99_1.txt', 'period_kind': 'nine_month_ascending'}
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def release_trailing_cashflows(text: str, fiscal_end: str, accepted: str) -> dict | None:
    """Read four-column quarter/nine-month GAAP statements when unambiguous."""
    try:
        heads=[]
        for kind in ('INCOME', 'CASH FLOWS'):
            pattern=r'(?im)^CONDENSED CONSOLIDATED STATEMENTS OF '+kind+r'\s*\n\s*\(In millions[^\n]*\)\s*\n\s*\(Unaudited\)\s*\n\s*Three Months Ended\s*\n\s*Nine Months Ended\s*\n'
            matches=list(re.finditer(pattern,text))
            if len(matches)!=1:return None
            start=matches[0].end(); header=text[start:start+400]
            dates=re.match(r'\s*((?:[A-Za-z]+\s+\d{1,2},\s*\n\s*){4})((?:\d{4}\s*\n\s*){4})',header)
            if not dates:return None
            md=re.findall(r'([A-Za-z]+\s+\d{1,2}),',dates[1]); years=re.findall(r'\d{4}',dates[2])
            current=dt.datetime.strptime(md[2]+' '+years[2],'%B %d %Y').date()
            previous=dt.datetime.strptime(md[3]+' '+years[3],'%B %d %Y').date()
            if (current>dt.datetime.fromisoformat(accepted.replace('Z','+00:00')).date()
                    or not 250 <= (current-dt.date.fromisoformat(fiscal_end)).days <= 290
                    or not 350 <= (current-previous).days <= 380):return None
            body=text[start+dates.end():start+dates.end()+14000]
            next_statement=re.search(r'(?im)^CONDENSED CONSOLIDATED STATEMENTS? OF ',body)
            if next_statement:body=body[:next_statement.start()]
            if kind == 'CASH FLOWS':
                financing=re.search(r'(?im)^Cash flows from financing activities:?\s*$',body)
                if financing:body=body[:financing.start()]
            heads.append((current,previous,body))
        if heads[0][:2]!=heads[1][:2]:return None
        def row(body,label):
            matches=list(re.finditer(r'(?im)^'+label+r'\s*$',body))
            if len(matches)!=1: raise ValueError('ambiguous interim row')
            lines=body[matches[0].end():].splitlines();numbers=[]
            for line in lines:
                v=line.strip()
                if not v or v=='$':continue
                if not re.fullmatch(r'\(?[\d,]+\)?',v):break
                numbers.append(int(v.strip('()').replace(',',''))*(-1 if v.startswith('(') else 1)*1_000_000)
                if len(numbers)==4:break
            if len(numbers)!=4:raise ValueError('incomplete interim row')
            return numbers[2:]
        revenue=row(heads[0][2],r'Revenue')
        cfo=row(heads[1][2],r'Net cash provided by operating activities')
        capex=row(heads[1][2],r'Purchases related to property and equipment and intangible assets')
        stock=row(heads[1][2],r'Stock.based compensation expense')
        if min(revenue+cfo+stock)<=0 or max(capex)>=0:return None
        return {'period_end':heads[0][0].isoformat(),'prior_period_end':heads[0][1].isoformat(),
                'total_revenue':revenue,'cash_from_operations':cfo,'capex':[-x for x in capex],
                'stock_compensation':stock,'source':'8-K_exhibit_99_1.txt'}
    except (ValueError,KeyError,TypeError,OverflowError):return None


def automatic_component_assumptions(facts: dict, forecast: dict, interim: dict | None = None) -> dict | None:
    """Create bounded, transparent illustrations from annual revenue and EBIT."""
    concepts = facts.get('concepts', {})
    def val(k, period='current'):
        return ((concepts.get(k) or {}).get(period) or {}).get('val')
    revenue, prior, operating = val('total_revenue'), val('total_revenue', 'prior'), val('operating_income')
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in (revenue, prior, operating)) or min(revenue, prior) <= 0 or operating <= 0:
        return None
    growth = revenue / prior - 1
    margin = operating / revenue
    if interim:
        growth = (growth + interim['revenue'] / interim['prior_revenue'] - 1) / 2
        margin = (margin + interim['operating_income'] / interim['revenue']) / 2
    growth = max(-.10, min(.15, growth))
    terminal = float(forecast['terminal_growth']); rate = float(forecast['discount_rate'])
    years = int(forecast['forecast_years']); spread = float(forecast.get('discount_spread', .02))
    if not 2 <= years <= 20 or not 0 <= terminal < rate-spread or margin <= .02:
        return None
    cases = {}
    for label, offset, discount, book in (('low', -.03, rate+spread, .7), ('base', 0, rate, 1.), ('high', .03, rate-spread, 1.3)):
        initial = max(-.10, min(.15, growth+offset))
        cases[label] = {'growth_rates': [initial + (terminal-initial)*i/(years-1) for i in range(years)],
                        'operating_margin': margin+offset*2/3, 'working_capital_per_incremental_revenue': .1,
                        'tax_rate': float(forecast['tax_rate']), 'discount_rate': discount, 'terminal_growth': terminal,
                        'terminal_return_on_capital': .15, 'required_cash_fraction': .1,
                        'awards_fraction_revenue': 0., 'residual_book_multiple': book, 'public_gain_tax_rate': .2}
    return cases


def component_forecast(facts: dict, shares: float | None, config: dict, legacy_config: dict) -> dict:
    """Run explicitly configured component scenarios after the filing safeguards."""
    from scripts.forecast_valuation import filing_forecast
    from scripts.scenario_dcf import scenario_dcf, equity_method_sum_of_parts
    from scripts.component_dcf import component_dcf
    # Reuse the existing period, overlap, debt, and loss safeguards. Remove only
    # the equity-method block, which is handled separately below.
    checked = dict(facts)
    checked['concepts'] = dict(facts.get('concepts', {}))
    checked['concepts'].pop('equity_method_investments', None)
    guard = filing_forecast(checked, shares, legacy_config)
    if guard['status'] != 'computed':
        return guard
    concepts = facts.get('concepts', {})
    def value(key):
        return ((concepts.get(key) or {}).get('current') or {}).get('val')
    equity = value('equity_method_investments')
    if equity is None:
        return {'status': 'not computed', 'reason': 'equity-method investment balance is not established', 'inputs': guard['inputs']}
    public_book = value('public_equity_method_carrying_value')
    public_fair = value('public_equity_method_fair_value')
    if equity and (public_book is None or public_fair is None):
        return {'status': 'not computed', 'reason': 'equity-method public fair value and carrying value are not established', 'inputs': guard['inputs']}
    if not equity:
        public_book = public_fair = 0
    end = facts.get('fiscal_year_end')
    if not end:
        return {'status': 'not computed', 'reason': 'annual fiscal period is not established', 'inputs': guard['inputs']}
    if end and any(((concepts.get(k) or {}).get('current') or {}).get('end') != end for k in
                   (('equity_method_investments', 'public_equity_method_carrying_value', 'public_equity_method_fair_value') if equity else ('equity_method_investments',))):
        return {'status': 'not computed', 'reason': 'equity-method investment dates do not match the balance sheet', 'inputs': guard['inputs']}
    i = guard['inputs']; revenue = i['total_revenue']
    cash = i['cash_and_equivalents'] + i['marketable_securities']
    debt = i['long_term_debt'] + i['current_debt'] + i['short_term_debt']
    cases = {}
    try:
        for label in ('low', 'base', 'high'):
            a = config[label]
            sop = equity_method_sum_of_parts(total_carrying_value=equity, public_carrying_value=public_book,
                public_fair_value=public_fair, residual_book_multiple=a['residual_book_multiple'],
                public_gain_tax_rate=a['public_gain_tax_rate'])
            result = scenario_dcf(revenue=revenue, operating_margin=a['operating_margin'],
                depreciation_margin=i['depreciation']/revenue, capex_margin=i['capex']/revenue,
                growth_rates=a['growth_rates'], working_capital_per_incremental_revenue=a['working_capital_per_incremental_revenue'],
                tax_rate=a['tax_rate'], discount_rate=a['discount_rate'], terminal_growth=a['terminal_growth'],
                terminal_return_on_capital=a['terminal_return_on_capital'], cash_and_investments=cash,
                required_operating_cash=cash*a['required_cash_fraction'], ordinary_claims=debt,
                equity_method_earnings=0, equity_method_multiple=0, equity_method_other_value=sop['value'],
                outstanding_awards_value=revenue*a['awards_fraction_revenue'], shares=shares)
            result['sum_of_parts'] = sop
            cases[label] = result
        numbers = [cases[k]['per_share'] for k in ('low', 'base', 'high')]
        if not numbers[0] <= numbers[1] <= numbers[2]:
            raise ValueError('scenario values are not ordered')
        base = cases['base']; base_inputs = base['inputs']
        sensitivity = {}
        for label, delta in (('lower_rate', -.01), ('higher_rate', .01)):
            rate = base_inputs['discount_rate'] + delta
            if rate <= base_inputs['terminal_growth']:
                continue
            sensitivity[label] = component_dcf(annual_forecasts=base['rows'], discount_rate=rate,
                terminal_growth=base_inputs['terminal_growth'], terminal_return_on_capital=base_inputs['terminal_return_on_capital'],
                nonoperating_assets=base_inputs['nonoperating_assets'], debt_and_other_claims=base_inputs['debt_and_other_claims'],
                outstanding_awards_value=base_inputs['outstanding_awards_value'], shares=shares)
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError) as exc:
        return {'status': 'not computed', 'reason': 'invalid scenario assumptions or bridge: ' + str(exc), 'inputs': i}
    return {'status': 'computed', 'model': 'component_scenarios', 'inputs': i,
            'low': numbers[0], 'mid': numbers[1], 'high': numbers[2], 'scenarios': cases, 'discount_sensitivity': sensitivity}


def valuation_filing_texts(texts: dict[str, str], selected: dict[str, Any]) -> tuple[dict[str, str], list[str]]:
    """Exclude financial statements accepted after the earnings-release cutoff."""
    allowed = dict(texts)
    excluded = []
    try:
        cutoff = dt.datetime.fromisoformat(str(selected['8-K']['accepted']).replace('Z', '+00:00'))
    except (KeyError, TypeError, ValueError):
        cutoff = None
    for form in ('10-K', '10-Q'):
        names = [name for name in allowed if name.startswith(form)]
        if not names:
            continue
        try:
            accepted = dt.datetime.fromisoformat(str(selected[form]['accepted']).replace('Z', '+00:00'))
            permitted = cutoff is not None and accepted <= cutoff
        except (KeyError, TypeError, ValueError):
            permitted = False
        if not permitted:
            for name in names:
                allowed.pop(name, None)
            excluded.append(form)
    return allowed, excluded


def extract_shares(texts: dict[str, str], selection: dict | None = None) -> tuple[int | None, dict[str, str] | None]:
    # For unequal share classes, use an explicitly disclosed as-converted
    # total, never the sum of raw common shares. The table's reported total
    # includes participating preferred classes and may be rounded.
    if selection is not None:
        for name in ('10-Q.txt', '10-K.txt'):
            text = texts.get(name, '')
            try:
                filing = selection[name[:-4]]
                if dt.datetime.fromisoformat(filing['accepted'].replace('Z', '+00:00')) > dt.datetime.fromisoformat(selection['8-K']['accepted'].replace('Z', '+00:00')):
                    continue
                end = dt.date.fromisoformat(filing['report_period'])
                for head in re.finditer(r'(?i)number of shares outstanding and the number of shares of class\s+a common stock on an as.converted basis were as follows\s*:', text):
                    part = text[head.end():head.end()+3500]
                    dates = re.match(r'\s*([A-Za-z]+\s+\d{1,2},\s*\d{4})\s*\n\s*([A-Za-z]+\s+\d{1,2},\s*\d{4})', part)
                    if not dates or dt.datetime.strptime(dates[1], '%B %d, %Y').date() != end:
                        continue
                    if not re.search(r'(?i)\(in millions, except conversion rate\)', part[:900]):
                        continue
                    body = part[:part.find('\nTotal\n')+1] if '\nTotal\n' in part else ''
                    if not re.search(r'(?i)series\s+[a-z]\s+preferred stock', body) or not re.search(r'(?i)class\s+[a-z].{0,5}common stock', body):
                        continue
                    total = re.search(r'(?im)^Total\s*\n\s*([\d,]+)\s*\n\s*([\d,]+)\s*(?:\n|$)', part)
                    if total and int(total[1].replace(',', '')) > 0:
                        return int(total[1].replace(',', '')) * 1_000_000, {'filing': name, 'section': 'As-converted shares (reported in millions; rounded)'}
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
    # Some covers put the dated heading on one line and the count below it.
    heading = re.compile(r'number\s+of\s+shares\s+of\s+common\s+stock\s+outstanding\s+as\s+of\s+(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{1,2}),?\s+(\d{4})\s*\n\s*([0-9][0-9,]{2,})\s*(?:\n|$)', re.I)
    for name in sorted((n for n in texts if n in ('10-K.txt', '10-Q.txt')), key=lambda n: n != '10-Q.txt'):
        for hit in heading.finditer(texts[name][:100000]):
            try:
                date = dt.datetime.strptime(' '.join(hit.group(i) for i in (1, 2, 3)), '%B %d %Y').date()
                if selection is not None:
                    filing = dt.datetime.fromisoformat(str(selection[name[:-4]]['accepted']).replace('Z', '+00:00'))
                    cutoff = dt.datetime.fromisoformat(str(selection['8-K']['accepted']).replace('Z', '+00:00'))
                    if filing > cutoff or date > filing.date() or date > cutoff.date():
                        continue
            except (KeyError, TypeError, ValueError):
                continue
            return int(hit[4].replace(',', '')), {'filing': name, 'section': 'Cover page'}
    cover = re.compile(r"as of .{0,300}?outstanding\s+([0-9][0-9,]*)\s+shares?\s+of\s+Class\s+A\s+common stock,?\s+([0-9][0-9,]*)\s+shares?\s+of\s+Class\s+B\s+common stock", re.I | re.S)
    ordered = sorted((name for name in texts if name.startswith(("10-Q", "10-K"))), key=lambda name: (not name.startswith("10-Q"), name))
    for name in ordered:
        text = texts[name]
        hit = cover.search(text)
        if hit:
            total = int(hit.group(1).replace(",", "")) + int(hit.group(2).replace(",", ""))
            return total, {"filing": name, "section": nearby_section(text, hit.start())}
    # Cover-page counts can precede the stock description and include a
    # par-value clause. Require a dated, standalone common-stock statement.
    dated_cover = re.compile(
        r"(?im)^\s*([0-9][0-9,]{2,})\s*\n\s*shares?\s+of\s+common\s+stock,?\s*"
        r"(?:par\s+value\s+\$[\d.]+\s+per\s+share,?\s*)?outstanding\s+as\s+of\s+"
        r"(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{1,2}),?\s+(\d{4})\s*$"
    )
    for name in ordered:
        for hit in dated_cover.finditer(texts[name][:100000]):
            try:
                share_date = dt.datetime.strptime(f"{hit[2]} {hit[3]} {hit[4]}", "%B %d %Y").date()
                if selection is not None:
                    filing = dt.datetime.fromisoformat(str(selection[name[:-4]]['accepted']).replace('Z', '+00:00'))
                    cutoff = dt.datetime.fromisoformat(str(selection['8-K']['accepted']).replace('Z', '+00:00'))
                    if filing > cutoff or share_date > filing.date() or share_date > cutoff.date():
                        continue
            except (KeyError, TypeError, ValueError):
                continue
            return int(hit[1].replace(',', '')), {"filing": name, "section": "Cover page"}
    registrant_outstanding = re.compile(
        r"number\s+of\s+shares\s+outstanding\s+of\s+the\s+registrant['’]s\s+common\s+stock\s+as\s+of.{0,80}?\bwas\s*([0-9][0-9,]{2,})", re.I | re.S)
    for name in ordered:
        hit = registrant_outstanding.search(texts[name])
        if hit:
            return int(hit.group(1).replace(',', '')), {"filing": name, "section": "Cover page"}
    # NIKE-style dual-class cover pages list the Class A and Class B counts on
    # separate table rows after a single outstanding-shares instruction. Both
    # are direct filing facts, so summing them is a transparent share-count
    # calculation rather than an estimate.
    dual_class_table = re.compile(
        r"as\s+of\s+.{0,180}?number\s+of\s+shares\s+of\s+the\s+registrant.?s\s+common\s+stock\s+outstanding\s+were\s*:"
        r"\s*class\s*a\s*([0-9][0-9,]{2,})\s*class\s*b\s*([0-9][0-9,]{2,})",
        re.I | re.S,
    )
    for name in ordered:
        text = texts[name]
        hit = dual_class_table.search(text)
        if hit:
            total = int(hit.group(1).replace(",", "")) + int(hit.group(2).replace(",", ""))
            return total, {"filing": name, "section": "Cover page"}
    # Many issuers use the standard SEC cover-page sentence rather than the
    # Class A/Class B wording above.  EDGAR plain text can split the sentence
    # across several lines, and the quantity can be stated in millions.
    cover_total = re.compile(
        r"number\s+of\s+shares\s+of\s+common\s+stock\s+of\s+the\s+registrant\s+"
        r"outstanding\s+as\s+of.{0,140}?was\s+([0-9][0-9,]*(?:\.\d+)?)\s*(million|billion)?",
        re.I | re.S,
    )
    for name in ordered:
        text = texts[name]
        hit = cover_total.search(text)
        if hit:
            amount = float(hit.group(1).replace(",", ""))
            scale = {"million": 1_000_000, "billion": 1_000_000_000}.get((hit.group(2) or "").lower(), 1)
            return int(round(amount * scale)), {"filing": name, "section": "Cover page"}
    # Some cover pages insert a par-value clause between "common stock" and
    # "outstanding". The disclosed quantity remains an explicit share count.
    registrant_common = re.compile(
        r"number\s+of\s+shares\s+of\s+(?:the\s+)?registrant.?s\s+common\s+stock.{0,180}?"
        r"outstanding\s+as\s+of.{0,140}?was\s+([0-9][0-9,]*(?:\.\d+)?)\s*(million|billion)?\s+shares?",
        re.I | re.S,
    )
    for name in ordered:
        text = texts[name]
        hit = registrant_common.search(text)
        if hit:
            amount = float(hit.group(1).replace(",", ""))
            scale = {"million": 1_000_000, "billion": 1_000_000_000}.get((hit.group(2) or "").lower(), 1)
            return int(round(amount * scale)), {"filing": name, "section": "Cover page"}
    # NVIDIA-style cover pages omit the word "registrant" but disclose the
    # same direct fact: common-stock count, par value, date, and quantity.
    common_cover = re.compile(
        r"number\s+of\s+shares\s+of\s+common\s+stock.{0,180}?"
        r"outstanding\s+as\s+of.{0,140}?was\s+([0-9][0-9,]*(?:\.\d+)?)\s*(million|billion)?",
        re.I | re.S,
    )
    for name in ordered:
        text = texts[name]
        hit = common_cover.search(text)
        if hit:
            amount = float(hit.group(1).replace(",", ""))
            scale = {"million": 1_000_000, "billion": 1_000_000_000}.get((hit.group(2) or "").lower(), 1)
            return int(round(amount * scale)), {"filing": name, "section": "Cover page"}
    # Adobe- and Lululemon-style cover pages place the count between the
    # phrase "there were" and "shares of the registrant's common stock" and
    # may insert a par-value clause before "outstanding". This remains an
    # explicit cover-page count, even when EDGAR splits it across lines.
    cover_single = re.compile(
        r"as\s+of\s+.{0,160}?(?:there\s+(?:were|was)\s+)?"
        r"([0-9][0-9,]*(?:\.\d+)?)\s*(million|billion)?\s+shares?\s+of\s+(?:the\s+)?registrant.?s\s+common\s+stock"
        r".{0,180}?(?:were\s+)?(?:issued\s+and\s+)?outstanding",
        re.I | re.S,
    )
    for name in ordered:
        text = texts[name]
        hit = cover_single.search(text)
        if hit:
            amount = float(hit.group(1).replace(",", ""))
            scale = {"million": 1_000_000, "billion": 1_000_000_000}.get((hit.group(2) or "").lower(), 1)
            return int(round(amount * scale)), {"filing": name, "section": "Cover page"}
    # Some EDGAR text extracts place the date, number, unit, and words
    # "shares outstanding" on separate lines.  This is still an explicit
    # cover-page disclosure, not a derived share count.
    approximate_total = re.compile(
        r"as\s+of\s+.{0,140}?there\s+were\s+approximately\s+"
        r"([0-9][0-9,]*(?:\.\d+)?)\s*(million|billion)\s+shares?\s+"
        r"of\s+the\s+registrant.?s\s+common\s+stock\s+outstanding",
        re.I | re.S,
    )
    for name in ordered:
        text = texts[name]
        hit = approximate_total.search(text)
        if hit:
            amount = float(hit.group(1).replace(",", ""))
            scale = {"million": 1_000_000, "billion": 1_000_000_000}[hit.group(2).lower()]
            return int(round(amount * scale)), {"filing": name, "section": "Cover page"}
    # Some cover pages render the required SEC disclosure as a table: the
    # instruction is followed by a class label, a date header, a par-value
    # row, and then the share count.  The count is still an explicit cover
    # page fact.  Limit the window to keep a later statement-table amount
    # from being mistaken for shares outstanding.
    table_total = re.compile(
        r"indicate\s+the\s+number\s+of\s+shares\s+outstanding\s+of\s+each\s+of\s+the\s+issuer.?s\s+classes\s+of\s+common\s+stock"
        r".{0,700}?shares\s+outstanding\s+as\s+of[^\n]{0,120}?(?:\n[^\n]{0,180}){0,5}?\n\s*([0-9][0-9,]{2,})\s*(?:\n|$)",
        re.I | re.S,
    )
    for name in ordered:
        text = texts[name]
        hit = table_total.search(text)
        if hit:
            return int(hit.group(1).replace(",", "")), {"filing": name, "section": "Cover page"}
    expression = re.compile(r"([0-9][0-9,]{2,})\s+shares?\s+of[^.]{0,120}?common stock[^.]{0,120}?(?:outstanding|issued and outstanding)", re.I | re.S)
    for name in ordered:
        text = texts[name]
        hit = expression.search(text)
        if hit:
            return int(hit.group(1).replace(",", "")), {"filing": name, "section": nearby_section(text, hit.start())}
    return None, None


def fetch_information_statement(run_dir: Path, row: dict[str, Any], client: EdgarClient) -> list[str]:
    registration = row.get("registration", {})
    url = registration.get("filing", "")
    accession = registration.get("accession", "")
    cik = row.get("new_company_cik", "")
    if not url or not accession or not cik:
        return []
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/"
    try:
        index = json.loads(client.text(base + "index.json"))
    except (requests.RequestException, json.JSONDecodeError):
        return []
    saved = []
    for item in index.get("directory", {}).get("item", []):
        name = item.get("name", "")
        if not re.search(r"\.(?:htm|html|txt)$", name, re.I):
            continue
        try:
            text = client.text(base + name)
        except requests.RequestException:
            continue
        if "information statement" not in text.lower() and name.lower() not in {"primary_doc.xml", "primary-document.html"}:
            continue
        target = run_dir / f"spinoff_{accession}_{name}.txt"
        target.write_text(text, encoding="utf-8")
        saved.append(target.name)
    return saved


def spinoff_detail(texts: dict[str, str], row: dict[str, Any], label: str, patterns: tuple[str, ...]) -> tuple[str | None, dict[str, str] | None]:
    """Return only an express filing statement; an unmatched fact stays unknown."""
    accession = row.get("registration", {}).get("accession", "Form 10")
    amount = r"(?:\$\s*[0-9][0-9,]*(?:\.\d+)?|[0-9][0-9,]*(?:\.\d+)?\s+(?:million|billion|thousand))"
    for name, text in texts.items():
        if not name.startswith("spinoff_"):
            continue
        for pattern in patterns:
            hit = re.search(pattern, text, re.I | re.S)
            if not hit:
                continue
            window = re.sub(r"\s+", " ", text[hit.start():hit.start() + 700]).strip()
            money = re.search(amount, window, re.I)
            if money:
                value = money.group(0).strip()
                return value, {"filing": accession, "section": nearby_section(text, hit.start())}
    return None, None


def spinoff_facts(row: dict[str, Any] | None, texts: dict[str, str]) -> tuple[list[str], list[str]]:
    labels = (("Parent", "parent_company"), ("Distribution ratio", "distribution_ratio"),
              ("Record date", "record_date"), ("Distribution date", "distribution_date"))
    if row is None:
        return ([f"- {label}: not applicable." for label, _ in labels] +
                ["- Debt raised: not applicable.", "- Cash to parent: not applicable.",
                 "- Liabilities left by parent: not applicable.", "- Restrictions left by parent: not applicable."], [])
    lines, missing = [], []
    for label, key in labels:
        item = row.get(key, {})
        value = first_value(item)
        lines.append(filing_line(label, value, item.get("source") if isinstance(item, dict) else None, "spinoff filing fact"))
        if value in (None, ""):
            missing.append(label.lower())
    details = (
        ("Debt raised", (r"(?:will |expect to )?(?:incur|raise|borrow)[^.]{0,300}?(?:debt|indebtedness|borrowings)",)),
        ("Cash to parent", (r"(?:cash|net) proceeds[^.]{0,350}?(?:to|paid to|distributed to)[^.]{0,100}?(?:parent|former parent)",
                              r"(?:parent|former parent)[^.]{0,250}?(?:cash|net) proceeds")),
        ("Liabilities left by parent", (r"(?:assume|responsible for)[^.]{0,350}?liabilit",)),
        ("Restrictions left by parent", (r"(?:tax matters agreement|restriction)[^.]{0,350}?(?:restrict|limit|prohibit)",)),
    )
    for label, patterns in details:
        value, source = spinoff_detail(texts, row, label, patterns)
        lines.append(filing_line(label, value, source, "spinoff filing fact"))
        if value is None:
            missing.append(label.lower())
    return lines, missing


def form4_purchases(texts: dict[str, str]) -> tuple[int | None, dict[str, str] | None]:
    total, source = 0, None
    for name, text in texts.items():
        if not name.startswith("4"):
            continue
        for block in re.finditer(r"<nonDerivativeTransaction>(.*?)</nonDerivativeTransaction>", text, re.I | re.S):
            if not re.search(r"<transactionCode>\s*P\s*</transactionCode>", block.group(1), re.I):
                continue
            shares = re.findall(r"<transactionShares>\s*<value>\s*([0-9,.]+)", block.group(1), re.I)
            if shares:
                total += int(float(shares[0].replace(",", "")))
                source = {"filing": name, "section": "Table I, non-derivative securities"}
    return (total, source) if source else (None, None)


def market_inputs(path: Path | None, accepted: str | None = None, *, require_filing_time: bool = False) -> tuple[dict[str, Any] | None, dict[str, Any] | None, dict[str, Any] | None]:
    if not path or not path.exists():
        return None, None, None
    data = load_json(path)
    if data.get("close") == "not available":
        return None, None, None
    rows = [row for row in data.get("rows", []) if isinstance(row.get("close"), (int, float))]
    if not rows:
        return None, None, None
    rows.sort(key=lambda row: row["date"])
    selected = data.get("valuation_price")
    if require_filing_time:
        # Recompute the selection from the saved series and the filing cutoff;
        # a cached valuation_price or the newest row alone is not evidence.
        try:
            from zoneinfo import ZoneInfo
            moment = dt.datetime.fromisoformat(str(accepted).replace('Z', '+00:00'))
            if moment.tzinfo is not None:
                moment = moment.astimezone(ZoneInfo('America/New_York')).replace(tzinfo=None)
            cutoff = moment.date() if moment.time() > dt.time(16) else moment.date() - dt.timedelta(days=1)
            eligible = [row for row in rows if dt.date.fromisoformat(row['date']) <= cutoff and not isinstance(row['close'], bool) and math.isfinite(row['close']) and row['close'] > 0]
            selected = max(eligible, key=lambda row: row['date']) if eligible else None
        except (ValueError, TypeError, KeyError):
            selected = None
        price = None if selected is None else {"value": selected['close'], "date": selected['date'],
                 "source": data.get('source', str(path)), "selection": "last saved regular-session close before EDGAR Accepted time"}
    elif isinstance(selected, dict) and isinstance(selected.get("close"), (int, float)) and selected.get("date"):
        price = {"value": selected["close"], "date": selected["date"],
                 "source": data.get("source", str(path)), "selection": selected.get("selection", "filing-time selection")}
    else:
        latest = rows[-1]
        price = {"value": latest["close"], "date": latest["date"], "source": data.get("source", str(path)),
                 "selection": "latest saved daily close; no EDGAR Accepted time was supplied"}
    values = [float(row["close"]) * float(row["volume"]) for row in rows if isinstance(row.get("volume"), (int, float))]
    liquidity = None if not values else {"value": statistics.median(values), "start_date": rows[0]["date"], "end_date": rows[-1]["date"], "source": data.get("source", str(path))}
    return price, liquidity, {"rows": len(rows), "source": data.get("source", str(path))}


def period_context(run_dir: Path, facts: dict[str, Any]) -> list[str]:
    """State the periods used and prevent an implicit annual/quarterly mix."""
    selected = load_json(run_dir / "02_step_2_output.json") if (run_dir / "02_step_2_output.json").exists() else {}
    annual, interim, release = selected.get("10-K", {}), selected.get("10-Q", {}), selected.get("8-K", {})
    lines = [
        f"- Owner-cash-flow valuation period: fiscal year ended {facts.get('fiscal_year_end', annual.get('report_period', 'not known'))}; "
        f"10-K {annual.get('accession', 'not known')}. The worksheet uses annual reported inputs for this calculation.",
        f"- Latest saved interim filing: 10-Q {interim.get('accession', 'not known')}; period ended {interim.get('report_period', 'not known')}.",
        f"- Latest saved earnings release: 8-K {release.get('accession', 'not known')}; report date {release.get('report_period', 'not known')}.",
        "- Period rule: the worksheet does not mix annual owner-cash-flow inputs with a quarterly earnings-release figure. It leaves a current-period adjustment not computed unless saved filings establish every required input.",
    ]
    call_source = run_dir / "conference_call_source.json"
    if call_source.exists() and (run_dir / "conference_call.txt").exists():
        details = load_json(call_source)
        lines.append(f"- Company-call evidence: saved user-supplied transcript; source URL {details.get('source_url', 'not known')}. The report cites this file only when a claim names its exact saved line.")
    else:
        lines.append("- Company-call evidence: not included. EDGAR does not normally supply earnings-call transcripts, and no saved company transcript with a source URL is available for this run.")
    return lines


def valuation(owner_cash_flow: float | None, shares: int | None, config: dict[str, Any]) -> dict[str, Any]:
    spec = config["valuation"]
    if owner_cash_flow is None or shares is None or shares <= 0:
        return {"low": None, "mid": None, "reason": "owner cash flow or filing-sourced share count is not known"}
    if owner_cash_flow <= 0:
        return {"low": None, "mid": None, "reason": "owner cash flow is not positive; a positive owner-cash-flow multiple cannot establish a value"}
    method, low_rate, mid_rate = spec["method"], float(spec["low_rate"]), float(spec["mid_rate"])
    if low_rate <= 0 or mid_rate <= 0:
        raise ValueError("valuation rates must be greater than zero")
    if method == "owner_cash_flow_multiple":
        low_equity, mid_equity = owner_cash_flow * low_rate, owner_cash_flow * mid_rate
    elif method == "capitalization_rate":
        low_equity, mid_equity = owner_cash_flow / low_rate, owner_cash_flow / mid_rate
    else:
        raise ValueError("valuation.method must be owner_cash_flow_multiple or capitalization_rate")
    return {"low": low_equity / shares, "mid": mid_equity / shares, "method": method,
            "low_rate": low_rate, "mid_rate": mid_rate, "shares": shares}


def conviction(config: dict[str, Any], available: dict[str, bool]) -> str:
    required = config["conviction"]["high_if_all_of"]
    return "high" if all(available.get(key, False) for key in required) else "low"


DEFAULT_DECISION_POLICY = {
    "buy_min_margin_of_safety": 0.15,
    "sell_min_overvaluation": 0.20,
    "buy_min_financial_strength_signals": 3,
    "sell_requires_financial_weakness": True,
    "cash_conversion_floor": 0.90,
    "debt_to_free_cash_flow_warning": 4.00,
}


def finite_number(value: Any) -> float | None:
    """Return a finite number or leave an unsupported input unknown."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def conservative_cash_flow(earnings_owner_cash_flow: float | None,
                           cash_flow_proxy: float | None) -> tuple[float | None, str]:
    """Use the lower positive filing-derived cash-flow anchor when possible."""
    earnings = finite_number(earnings_owner_cash_flow)
    cash_based = finite_number(cash_flow_proxy)
    usable = [("earnings-based owner cash flow", earnings),
              ("cash-flow-based owner cash flow", cash_based)]
    positive = [(name, value) for name, value in usable if value is not None and value > 0]
    if not positive:
        return None, "neither filing-derived cash-flow anchor is positive"
    if len(positive) == 2:
        name, selected = min(positive, key=lambda item: item[1])
        return selected, f"lower of earnings-based and cash-flow-based owner cash flow ({name})"
    name, selected = positive[0]
    return selected, f"only positive available filing-derived cash-flow anchor ({name})"


def complete_debt(long_term: float | None, current: float | None) -> float | None:
    """Do not silently treat an unavailable debt component as zero."""
    long_term, current = finite_number(long_term), finite_number(current)
    if long_term is None or current is None or long_term < 0 or current < 0:
        return None
    return long_term + current


def financial_strength(operating_income: float | None, net_income: float | None,
                       cash_flow_proxy: float | None, cash_from_operations: float | None,
                       debt: float | None, policy: dict[str, Any]) -> dict[str, Any]:
    """Score only observable annual strength and weakness conditions.

    Unknown inputs are omitted. They never become a positive or negative
    signal. This keeps the action reproducible across issuers with different
    filing tags.
    """
    confirmed: list[str] = []
    weaknesses: list[str] = []
    cautions: list[str] = []
    op_income, earnings = finite_number(operating_income), finite_number(net_income)
    fcf, cfo = finite_number(cash_flow_proxy), finite_number(cash_from_operations)
    total_debt = finite_number(debt)
    cash_floor = float(policy["cash_conversion_floor"])
    leverage_warning = float(policy["debt_to_free_cash_flow_warning"])
    if op_income is not None:
        (confirmed if op_income > 0 else weaknesses if op_income < 0 else cautions).append(
            'positive operating income' if op_income > 0 else 'operating loss' if op_income < 0 else 'zero operating income')
    if earnings is not None:
        (confirmed if earnings > 0 else weaknesses if earnings < 0 else cautions).append(
            'positive net income' if earnings > 0 else 'net loss' if earnings < 0 else 'zero net income')
    if fcf is not None:
        (confirmed if fcf > 0 else weaknesses if fcf < 0 else cautions).append(
            'positive cash-flow proxy' if fcf > 0 else 'negative cash-flow proxy' if fcf < 0 else 'zero cash-flow proxy')
    conversion = None if cfo is None or earnings is None or earnings <= 0 else cfo / earnings
    if conversion is not None:
        if conversion >= cash_floor:
            confirmed.append(f"cash conversion at or above {cash_floor:.2f}x")
        else:
            # A single annual CFO-to-net-income difference can result from
            # working capital, tax timing, or non-cash earnings. It is useful
            # for review, but it does not by itself establish a structural
            # weakness that can select Sell.
            cautions.append(f"cash conversion below {cash_floor:.2f}x; requires normalization before it can support Sell")
    debt_to_fcf = None if total_debt is None or fcf is None or fcf <= 0 else total_debt / fcf
    if debt_to_fcf is not None:
        (confirmed if debt_to_fcf <= leverage_warning else weaknesses).append(
            f"debt to cash-flow proxy at or below {leverage_warning:.2f}x" if debt_to_fcf <= leverage_warning else f"debt to cash-flow proxy above {leverage_warning:.2f}x"
        )
    return {"confirmed": confirmed, "weaknesses": weaknesses, "cautions": cautions,
            "cash_conversion": conversion,
            "debt_to_cash_flow_proxy": debt_to_fcf}


def market_multiple_crosschecks(facts: dict, selection: dict, forecast: dict, shares: float | None, price: dict | None) -> list[str]:
    """Compare the saved filing-time equity price with reported annual results."""
    try:
        if not price or not shares or shares <= 0 or price['value'] <= 0:
            return []
        # The independent hook permits annual cross-checks only when the
        # annual filing was available at the earnings-release cutoff.
        filing_time = dt.datetime.fromisoformat(selection['10-K']['accepted'].replace('Z', '+00:00'))
        release_time = dt.datetime.fromisoformat(selection['8-K']['accepted'].replace('Z', '+00:00'))
        if filing_time > release_time:
            return []
        packet_shares = forecast.get('shares') or (forecast.get('inputs') or {}).get('shares')
        if packet_shares != shares:
            return []
        accession = selection['10-K']['accession']
        end = facts['fiscal_year_end']
        annual = forecast.get('interim_evidence') or {}
        released_annual = annual.get('period_kind') == 'annual'
        lines = []
        for key, title in (('net_income', 'earnings'), ('cash_from_operations', 'operating cash flow')):
            item = facts['concepts'][key]['current'] or {}
            if item.get('accn') != accession or item.get('end') != end:
                continue
            if not 350 <= (dt.date.fromisoformat(item['end']) - dt.date.fromisoformat(item['start'])).days + 1 <= 380:
                continue
            value = annual[key][0] if released_annual else item['val']
            period = annual['period_end'] if released_annual else end
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or value <= 0:
                continue
            source = 'earnings release' if released_annual else 'annual filing'
            lines.append(f'- Market cross-check: price to {title} {price["value"] * shares / value:.2f}x, using {source} results for the year ended {period} and the filing-time price and shares. This historical multiple is not a valuation.')
        return lines
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
        return []


def recommendation(price: float | None, low_value: float | None,
                   strength: dict[str, Any] | None = None,
                   config: dict[str, Any] | None = None,
                   high_value: float | None = None, forecast: dict | None = None) -> tuple[str, str]:
    """Return one evidence-bounded action from value and financial strength.

    Price alone cannot create a Sell. The desk requires both a material gap to
    the conservative value anchor and a filing-derived weakness. Analyst
    consensus remains a separately labeled context check and never overrides
    this deterministic rule.
    """
    policy = {**DEFAULT_DECISION_POLICY, **((config or {}).get("decision_policy") or {})}
    strength = strength or {"confirmed": [], "weaknesses": [], "cautions": []}
    price, low_value = finite_number(price), finite_number(low_value)
    if price is not None and price <= 0:
        price = None
    if price is None or low_value is None:
        missing: list[str] = []
        if price is None:
            missing.append("a filing-time regular-way price")
        if low_value is None:
            missing.append("a filing-supported forecast range" if (config or {}).get("valuation", {}).get("method") == "forecast_dcf" else "a filing-sourced low owner-cash-flow value per share")
        required = " and ".join(missing)
        return (
            "Hold",
            "The desk makes an explicit Hold decision because the saved packet does not establish "
            + required
            + ". A Buy or Sell would require the missing input rather than an assumption. Reassess when the required input is saved; this is a valuation-data limit, not a negative operating judgment.",
        )
    if (config or {}).get("valuation", {}).get("method") == "forecast_dcf":
        if not forecast or forecast.get('model') != 'owner_earnings_scenarios' or forecast.get('status') != 'computed':
            return ("Hold", "The low and upper forecast scenarios have unresolved equity-bridge limitations. This Hold reflects a valuation-method limit, not an affirmative investment judgment.")
        high = finite_number(high_value)
        inputs = forecast['inputs']; guided = forecast.get('guidance_growth')
        demand_weak = forecast['historical_growth'] < 0 or (guided is not None and guided < 0)
        annual_release = forecast.get('interim_evidence') or {}
        earnings = annual_release.get('net_income') if annual_release.get('period_kind') == 'annual' else None
        earnings_weak = (earnings[0] < .8 * earnings[1]) if earnings else inputs['net_income_current'] < .8 * inputs['net_income_prior']
        base_value = finite_number(forecast.get('mid'))
        if (policy.get('use_base_case_buy') and base_value is not None and low_value > 0
                and (base_value-price)/price >= float(policy['buy_min_margin_of_safety'])
                and len(strength.get('confirmed', [])) >= int(policy['buy_min_financial_strength_signals'])
                and not demand_weak):
            downside = ('The lower scenario is also above the price, although outcomes can still be worse.' if low_value > price else 'The lower scenario falls below the price.')
            return ('Buy', 'The base estimate exceeds the filing-time price by the required margin, supported by reported financial strength and no established revenue contraction. ' + downside + ' Growth, spending and financing may differ from these assumptions.')
        if ((low_value-price)/price >= float(policy['buy_min_margin_of_safety'])
                and len(strength.get('confirmed', [])) >= int(policy['buy_min_financial_strength_signals'])
                and not demand_weak):
            return ('Buy', 'The low equity-cash-flow scenario exceeds the filing-time price by the required margin, annual financial strength is supported, and the available revenue trend and guidance do not show contraction. The scenarios are estimates, and debt refinancing and future cash conversion remain assumptions.')
        if (high is not None and (price-high)/price >= float(policy['sell_min_overvaluation'])
                and policy['sell_requires_financial_weakness'] and demand_weak and earnings_weak):
            return ('Sell', 'The filing-time price exceeds even the high equity-cash-flow scenario by the required margin, while revenue or guidance has contracted and annual earnings have fallen materially. These are separate demand and profitability signals; the scenarios remain estimates.')
        stress = finite_number((forecast.get('reinvestment_stress') or {}).get('per_share'))
        stress_threshold = finite_number(policy.get('sell_stress_min_overvaluation'))
        if (low_value > 0 and high is not None and stress is not None and stress > 0
                and stress_threshold is not None and 0 < stress_threshold < 1
                and (price-high)/price >= float(policy['sell_min_overvaluation'])
                and (price-stress)/price >= stress_threshold):
            return ('Sell', 'The filing-time price is substantially above both the high cash-flow scenario and a favorable reinvestment stress. The stress assumes that capital spending can return to its earlier share of revenue and uses stronger growth and a lower discount rate. It is a scenario, not a value ceiling; financing, excess cash and future investment returns could change the result.')
        if high is not None and price > high:
            if low_value <= 0:
                reason = ('The filing-time price exceeds the high scenario, but the bear case exhausts the modeled equity claim and the result depends heavily on uncertain capital spending and recovery. The valuation alone does not establish a Sell.')
            elif stress is not None and price <= stress:
                reason = ('The filing-time price exceeds the high base-range scenario, but a favorable case with stronger growth and lower investment intensity reaches the price. The decision remains Hold because the result is sensitive to future investment returns.')
            elif stress is not None:
                reason = ('The filing-time price exceeds the high scenario and the favorable reinvestment stress, but the gap to the stress is not large enough for the valuation-only Sell rule. The result is sensitive to investment returns.')
            else:
                reason = ('The filing-time price exceeds the high scenario, but the policy conditions for Sell are not established. '
                          'Reported financial strength supports the business; it does not prove the growth, cash conversion or investment returns required to justify the price.')
        elif price < low_value:
            reason = 'The filing-time price is below the low scenario, but the required margin, financial strength or demand conditions are not all established for Buy.'
        else:
            reason = ('The filing-time price falls within the forecast range, so the valuation does not establish the required margin for a directional decision. '
                      'The cases differ in growth, discount rates, capital spending and cash conversion; working-capital changes can distort the historical cash-flow relationship.')
        if demand_weak:
            reason += ' Reported revenue or source-matched guidance indicates demand deterioration.'
        return ('Hold', reason + ' The scenarios are estimates, not price targets.')
    upside = (low_value - price) / price
    downside = (price - low_value) / price
    confirmed = len(strength.get("confirmed", []))
    weaknesses = strength.get("weaknesses", [])
    if upside >= float(policy["buy_min_margin_of_safety"]) and confirmed >= int(policy["buy_min_financial_strength_signals"]):
        return ("Buy", "The filing-time regular-way price is at least "
                f"{float(policy['buy_min_margin_of_safety']):.0%} below the conservative filing-derived value anchor, and "
                "the required financial-strength signals are established. External analyst context is reported separately and does not override this rule.")
    # Operating and net losses can describe the same underlying earnings
    # weakness. Require a separate cash-flow or leverage concern for Sell.
    earnings_risk = any(item in ('operating loss', 'net loss') for item in weaknesses)
    cash_risk = 'negative cash-flow proxy' in weaknesses
    leverage_risk = any(item.startswith('debt to cash-flow proxy above ') for item in weaknesses)
    strong_weakness = sum((earnings_risk, cash_risk, leverage_risk)) >= 2
    if (downside >= float(policy["sell_min_overvaluation"]) and strong_weakness
            and bool(policy["sell_requires_financial_weakness"])):
        return ("Sell", "The filing-time regular-way price is at least "
                f"{float(policy['sell_min_overvaluation']):.0%} above the conservative filing-derived value anchor and the saved annual facts show "
                + "; ".join(weaknesses) + ".")
    if downside >= float(policy["sell_min_overvaluation"]) and not strong_weakness:
        cautions = strength.get("cautions", [])
        if cautions and not weaknesses and all(item.startswith("cash conversion below") for item in cautions):
            return ("Hold", "The filing-time regular-way price is above the conservative value anchor, but the only adverse signal is a single-period cash-flow caution. The desk requires a persistent or independently supported financial weakness before Sell, so it preserves a neutral action pending normalization.")
        return ("Hold", "The filing-time regular-way price is above the conservative value anchor, but the saved annual facts do not establish at least two distinct financial-weakness categories for Sell. The desk preserves a neutral action until valuation and sufficiently strong fundamental evidence point in the same direction.")
    if upside >= float(policy["buy_min_margin_of_safety"]):
        return ("Hold", "The conservative value anchor is above the filing-time regular-way price, but the saved annual facts do not establish enough financial-strength signals for Buy.")
    return ("Hold", "The filing-time regular-way price is within the policy margin around the conservative value anchor, so the saved evidence does not establish the asymmetry required for Buy or Sell.")


def call_judgment(persona_path: Path, packet: dict[str, Any], env: dict[str, str], model_name: str) -> str:
    """The sole model call. All numbers have already been calculated."""
    from openai import OpenAI
    api_key = env.get("API_KEY", "")
    if not api_key:
        raise ValueError("API_KEY is required for the single judgment call.")
    instructions = persona_path.read_text(encoding="utf-8") + "\n\nUse only the JSON packet. Do not calculate, alter, add, or repeat a number. Your response must contain no digits, currency symbols, percentages, or numerical thresholds. The worksheet prints every established number outside your response. Do not state that a metric grew, declined, improved, or weakened unless the packet explicitly supplies that comparison. A single revenue amount is not evidence that revenue grew or failed to grow; say that sustained revenue growth is not established from the packet. Explain why this name may be cheap or why it does not fit that story, and state what in the next filing would change the view."
    client = OpenAI(api_key=api_key, base_url=env.get("OPENAI_BASE_URL") or "https://genai.rcac.purdue.edu/api",
                    timeout=90.0, max_retries=0)
    try:
        response = client.chat.completions.create(
            model=model_name,
            messages=[{"role": "system", "content": instructions},
                      {"role": "user", "content": json.dumps(packet, ensure_ascii=False)}],
            max_tokens=1200,
            extra_body={"chat_template_kwargs": {"enable_thinking": False}},
        )
        output = str(response.choices[0].message.content or "").strip()
    except Exception:
        return ("Judgment not computed because the narrative provider did not return within the live-run limit. "
                "The deterministic facts, valuation, and recommendation remain authoritative.")
    if not output:
        raise ValueError("judgment model returned an empty response")
    return evidence_bounded_judgment(output)


def evidence_bounded_judgment(judgment: str) -> str:
    """Reject a model judgment that inserts a numeric claim into the worksheet."""
    if not JUDGMENT_NUMBER.search(judgment):
        return judgment
    return ("Judgment not computed because the model introduced a numeric claim that the worksheet did not establish. "
            "The deterministic facts, valuation, price, and recommendation sections remain the authoritative evidence. "
            "The next filing can change the view only if it supplies supported operating, cash-flow, or valuation evidence.")



def filing_bounded_judgment(strength: dict[str, Any], release_text: str) -> str:
    """Replace rejected model prose with qualitative observations from saved facts."""
    confirmed = strength.get('confirmed', [])
    weaknesses = strength.get('weaknesses', [])
    pieces = []
    if 'positive operating income' in confirmed:
        pieces.append('The annual filing reports positive operating income.')
    elif 'operating loss' in weaknesses:
        pieces.append('The annual filing reports an operating loss.')
    if 'positive cash-flow proxy' in confirmed:
        pieces.append('Annual operating cash flow exceeded capital spending, supporting funding capacity before financing and other cash needs.')
    elif 'negative cash-flow proxy' in weaknesses:
        pieces.append('Annual operating cash flow did not exceed capital spending, leaving no surplus from this cash-flow proxy.')
    # Only a direct, consolidated revenue statement supports this observation.
    for line in release_text.splitlines():
        line = ' '.join(line.split())
        match = re.match(r'^(?:net|total) revenues?\s+(increased|decreased|grew|declined)\s+\d', line, re.I)
        if match:
            verb = match.group(1).lower()
            pieces.append('The latest release reports lower consolidated revenue, so historical annual strength should not be treated as a current demand trend.' if verb in ('decreased', 'declined') else 'The latest release reports higher consolidated revenue, although that change does not establish future growth.')
            break
    if not pieces:
        return 'The saved annual facts do not establish sufficient operating or cash-flow evidence for a qualitative judgment.'
    pieces.append('The next comparable filing can test demand and cash generation; the worksheet recommendation and its valuation limits remain authoritative.')
    return ' '.join(pieces)


def checked_judgment(judgment: str, strength: dict[str, Any], release_text: str) -> str:
    """Reject unsupported cash-spending comparisons as well as new numbers."""
    result = evidence_bounded_judgment(judgment)
    cash = strength.get('confirmed', [])
    weakness = strength.get('weaknesses', [])
    greater = re.search(r'(?:capital (?:spending|expenditures?)|capex)\s+(?:has\s+|have\s+)?(?:exceeds?|exceeded|outstrips?|outstripped|is greater than|was greater than)\s+(?:its\s+|the (?:company.s\s+)?)?(?:cash generation|cash (?:flow|from operations)|operating cash flow)', result, re.I)
    less = re.search(r'(?:capital (?:spending|expenditures?)|capex)\s+(?:has\s+|have\s+)?(?:is less than|was less than|fell below|is below|was below)\s+(?:its\s+|the (?:company.s\s+)?)?(?:cash generation|cash (?:flow|from operations)|operating cash flow)', result, re.I)
    if (result.startswith('Judgment not computed because')
            or (greater and 'negative cash-flow proxy' not in weakness)
            or (less and 'positive cash-flow proxy' not in cash)):
        return filing_bounded_judgment(strength, release_text)
    return result

def withhold_unverified_forecast(run_dir: Path, settings: dict[str, Any], market: dict[str, Any], forecast: dict[str, Any]) -> dict[str, Any]:
    """Withhold an unsupported scenario before it can enter the client worksheet.

    The final worksheet hook still checks every displayed figure and the Hold
    decision. Keep the rejected packet separately for diagnosis.
    """
    if forecast.get('status') != 'computed':
        return forecast
    import importlib.util
    path = ROOT / '.codex' / 'hooks' / 'verify_worksheet.py'
    try:
        spec = importlib.util.spec_from_file_location('worksheet_independent_check', path)
        if spec is None or spec.loader is None:
            raise OSError('independent verification is unavailable')
        checker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checker)
        _, failures = checker.independently_checked_forecast(run_dir, settings, market)
    except (OSError, ImportError, ValueError, TypeError, KeyError):
        failures = ['independent forecast verification could not be completed']
    if not failures:
        return forecast
    (run_dir / 'forecast_valuation_withheld.json').write_text(json.dumps({'forecast': forecast, 'verification_failures': failures}, indent=2) + '\n', encoding='utf-8')
    safe = {k: forecast[k] for k in ('excluded_valuation_filings', 'annual_balance_evidence', 'assumptions', 'input_sources', 'shares_source') if k in forecast}
    safe.update({'status': 'not computed', 'reason': 'The valuation is withheld because its filing evidence or calculations could not be independently verified.', 'inputs': {}})
    (run_dir / 'forecast_valuation.json').write_text(json.dumps(safe, indent=2) + '\n', encoding='utf-8')
    return safe


def build_worksheet(run_dir: Path, settings: dict[str, Any], registry: Path | None, market_data: Path | None,
                    env: dict[str, str], persona: Path, model_name: str, test_judgment: str | None = None) -> Path:
    manifest, facts, texts = load_json(run_dir / "run_manifest.json"), load_json(run_dir / "facts.json"), saved_texts(run_dir)
    row = registry_row(registry, manifest)
    if row:
        fetch_information_statement(run_dir, row, EdgarClient(env.get("SEC_USER_AGENT", "")))
        texts = saved_texts(run_dir)
    spin_lines, unknown = spinoff_facts(row, texts)
    revenue, revenue_source = concept_fact(facts, texts, ("total_revenue", "revenue"))
    operating_income, operating_income_source = concept_fact(facts, texts, ("operating_income",))
    net_income, net_source = concept_fact(facts, texts, ("net_income", "after_tax_earnings"))
    depreciation, depreciation_source = concept_fact(facts, texts, ("depreciation", "depreciation_and_amortization"))
    if depreciation is None:
        depreciation, depreciation_source = text_fact(texts, ("depreciation and amortization", "depreciation, amortization, and other"))
    cash_from_operations, cash_source = concept_fact(facts, texts, ("cash_from_operations", "cash_flow_operations"))
    capex, capex_source = concept_fact(facts, texts, ("capex", "capital_expenditures"))
    long_term_debt, _ = concept_fact(facts, texts, ("long_term_debt",))
    current_debt, _ = concept_fact(facts, texts, ("current_debt",))
    short_term_debt, _ = concept_fact(facts, texts, ("short_term_debt",))
    total_debt = complete_debt(long_term_debt, current_debt)
    short_term_debt = finite_number(short_term_debt)
    total_debt = (total_debt + short_term_debt
                  if total_debt is not None and short_term_debt is not None and short_term_debt >= 0 else None)
    valuation_texts = texts
    selection = None
    excluded_valuation_filings: list[str] = []
    if settings["valuation"]["method"] == "forecast_dcf":
        selection_path = run_dir / "02_step_2_output.json"
        selection = load_json(selection_path) if selection_path.exists() else {}
        valuation_texts, excluded_valuation_filings = valuation_filing_texts(texts, selection)
        if '10-K' not in excluded_valuation_filings:
            facts = recover_cashflow_compensation(facts, valuation_texts.get('10-K.txt', ''), (selection.get('10-K') or {}).get('accession', ''))
            facts = recover_annual_depreciation(facts, valuation_texts.get('10-K.txt', ''), (selection.get('10-K') or {}).get('accession', ''))
            recovered_depreciation, recovered_source = concept_fact(facts, valuation_texts, ('depreciation',))
            if recovered_depreciation is not None:
                depreciation, depreciation_source = recovered_depreciation, recovered_source
    annual_balance = {}
    if settings['valuation']['method'] == 'forecast_dcf' and '10-K' not in excluded_valuation_filings:
        from scripts.release_balance_sheet import extract_annual_balance
        annual_balance = extract_annual_balance(valuation_texts.get('10-K.txt', ''), facts.get('fiscal_year_end', ''))
        aggregate = (annual_balance.get('aggregate_debt') or {}).get('value')
        if total_debt is None and isinstance(aggregate, (int,float)) and aggregate >= 0:
            total_debt = aggregate
    shares, shares_source = extract_shares(valuation_texts, selection)
    owner_cash_flow = None if None in (net_income, depreciation, capex) else float(net_income) + float(depreciation) - float(capex)
    cash_flow_proxy = None if None in (cash_from_operations, capex) else float(cash_from_operations) - float(capex)
    valuation_cash_flow, valuation_cash_flow_reason = conservative_cash_flow(owner_cash_flow, cash_flow_proxy)
    policy = {**DEFAULT_DECISION_POLICY, **(settings.get("decision_policy") or {})}
    strength = financial_strength(operating_income, net_income, cash_flow_proxy, cash_from_operations,
                                  total_debt, policy)
    if owner_cash_flow is None:
        unknown.append("owner cash flow inputs")
    purchase_count, purchase_source = form4_purchases(texts)
    if purchase_count is None:
        unknown.append("Form 4 open-market purchases (code P)")
    price, liquidity, _ = market_inputs(market_data,
        (selection.get('8-K') or {}).get('accepted') if settings['valuation']['method'] == 'forecast_dcf' else None,
        require_filing_time=settings['valuation']['method'] == 'forecast_dcf')
    if price is None:
        unknown.append("close")
    if liquidity is None:
        unknown.append("median daily dollar volume")
    if settings["valuation"]["method"] == "forecast_dcf":
        from scripts.forecast_valuation import filing_forecast, owner_earnings_forecast
        from scripts.release_balance_sheet import extract_release_balance
        release = run_dir / '8-K_exhibit_99_1.html'
        if release.exists():
            balance_evidence = extract_release_balance(release)
            try:
                release_source = selection['8-K']
                accepted = dt.datetime.fromisoformat(str(release_source['accepted']).replace('Z', '+00:00'))
                if balance_evidence.get('status') == 'extracted' and dt.date.fromisoformat(balance_evidence['period_end']) > accepted.date():
                    balance_evidence = {'status': 'not extracted', 'reason': 'balance-sheet period is after the release cutoff'}
                balance_evidence['filing_accession'] = release_source['accession']
                balance_evidence['accepted'] = release_source['accepted']
            except (KeyError, TypeError, ValueError):
                balance_evidence = {'status': 'not extracted', 'reason': 'release accession or acceptance time is missing'}
            (run_dir / 'release_balance_evidence.json').write_text(json.dumps(balance_evidence, indent=2) + '\n', encoding='utf-8')
        scenario_settings = settings["valuation"].get("component_scenarios")
        automatic = bool(settings['valuation'].get('automatic_component_scenarios')) and scenario_settings is None
        interim = None
        if automatic:
            facts = public_equity_method_facts(facts, valuation_texts.get('10-K.txt', ''))
            interim = interim_operating_evidence(valuation_texts.get('8-K_exhibit_99_1.txt', ''), (selection.get('8-K') or {}).get('accepted', ''), facts.get('fiscal_year_end', ''))
            scenario_settings = automatic_component_assumptions(facts, settings['valuation']['forecast'], interim)
        if scenario_settings is not None:
            forecast = component_forecast(facts, shares, scenario_settings, settings["valuation"]["forecast"])
        else:
            forecast = filing_forecast(facts, shares, settings["valuation"]["forecast"], reference_price=None if price is None else price["value"])
            if automatic and forecast.get('status') == 'computed':
                forecast = {'status': 'not computed', 'reason': 'annual operating evidence does not support automatic scenarios', 'inputs': forecast.get('inputs', {})}
        if automatic and forecast.get('status') != 'computed':
            annual_revenue = ((facts.get('concepts', {}).get('total_revenue') or {}).get('current') or {}).get('val')
            release_text = valuation_texts.get('8-K_exhibit_99_1.txt', '')
            release_accepted = (selection.get('8-K') or {}).get('accepted', '')
            interim_cash = (release_annual_cashflows(release_text, facts, release_accepted)
                            or release_twelve_month_cashflows(release_text, facts, release_accepted)
                            or release_five_column_annual_cashflows(release_text, facts, release_accepted)
                            or release_standard_cashflows(release_text, facts, release_accepted)
                            or release_ascending_trailing_cashflows(release_text, facts, release_accepted)
                            or release_trailing_cashflows(release_text, facts.get('fiscal_year_end', ''), release_accepted))
            guidance_base = annual_revenue + interim_cash['total_revenue'][0] - interim_cash['total_revenue'][1] if interim_cash and isinstance(annual_revenue, (int, float)) else annual_revenue
            guided_growth = annual_revenue_guidance(run_dir, selection, guidance_base) if isinstance(guidance_base, (int, float)) else None
            guidance_kind = None
            if guided_growth is None and settings['valuation']['forecast'].get('quarterly_guidance'):
                guided_growth = fourth_quarter_revenue_guidance(run_dir, selection, facts, interim_cash)
                if guided_growth is not None:
                    guidance_kind = 'quarterly_yoy'
            discount_evidence = None
            if price and (run_dir / 'discount_inputs.json').exists() and market_data:
                from scripts.cost_of_equity import estimate
                discount_evidence = estimate(load_json(market_data), load_json(run_dir / 'discount_inputs.json'),
                                             settings['valuation'].get('equity_risk_premium', .05), price['date'],
                                             str((selection.get('8-K') or {}).get('accepted', '')))
                if discount_evidence:
                    weight = settings['valuation'].get('beta_adjustment_weight', 0)
                    if isinstance(weight, bool) or not isinstance(weight, (int, float)) or not math.isfinite(weight) or not 0 <= weight <= 1:
                        raise ValueError('beta adjustment weight is invalid')
                    if weight:
                        adjusted = (1-weight)*discount_evidence['beta'] + weight
                        discount_evidence['beta_adjustment_weight'] = weight
                        discount_evidence['adjusted_beta'] = adjusted
                        discount_evidence['cost_of_equity'] = discount_evidence['risk_free_percent']/100 + adjusted*discount_evidence['equity_risk_premium']
                    candidate = discount_evidence['cost_of_equity']
                    cfg = settings['valuation']['forecast']
                    if candidate - max(float(cfg['discount_spread']), .01) <= float(cfg['terminal_growth']):
                        discount_evidence = None
            fallback = owner_earnings_forecast(facts, shares, settings['valuation']['forecast'], guided_growth, interim_cash,
                                               reference_price=price['value'] if price else None,
                                               discount_rate_override=discount_evidence['cost_of_equity'] if discount_evidence else None,
                                               guidance_kind=guidance_kind)
            if fallback.get('status') == 'computed':
                forecast = fallback
                if interim_cash and interim_cash.get('period_kind') == 'nine_month_ascending':
                    forecast['recent_cash_evidence'] = interim_cash
                if discount_evidence:
                    forecast['discount_evidence'] = discount_evidence
            else:
                forecast['reason'] = forecast.get('reason', 'component forecast unavailable') + '; equity cash-flow alternative: ' + fallback.get('reason', 'not supported')
                if interim_cash and interim_cash.get('period_kind') == 'nine_month_ascending':
                    forecast['recent_cash_evidence'] = interim_cash
        if "10-K" in excluded_valuation_filings or not annual_facts_match_selection(facts, selection):
            forecast = {"status": "not computed", "reason": "annual facts or their filing acceptance do not match the selected pre-release annual filing", "inputs": forecast.get("inputs", {})}
        # A reported balance is not necessarily excess cash. Show the source
        # fact, but do not silently put it into the equity-value bridge.
        reason = forecast.get('reason', '')
        if annual_balance.get('marketable_securities') and reason.startswith('missing '):
            parts = reason.split('; ')
            missing = parts[0].removeprefix('missing ').split(', ')
            if 'marketable securities' in missing:
                missing.remove('marketable securities')
                parts[0] = 'missing ' + ', '.join(missing) if missing else ''
                parts.insert(1, 'reported marketable securities require valuation classification')
                forecast['reason'] = '; '.join(part for part in parts if part)
        forecast["excluded_valuation_filings"] = excluded_valuation_filings
        forecast['annual_balance_evidence'] = annual_balance
        forecast["assumptions"] = dict(settings["valuation"]["forecast"])
        if forecast.get('model') == 'component_scenarios':
            forecast['scenario_assumptions'] = scenario_settings
            forecast['scenario_basis'] = 'automatic' if automatic else 'configured'
            forecast['interim_operating_evidence'] = interim
        forecast["input_sources"] = {key: {"tag": entry.get("tag"), "current": entry.get("current"), "prior": entry.get("prior")}
                                     for key, entry in facts.get("concepts", {}).items()
                                     if key in ("total_revenue", "operating_income", "net_income", "cash_from_operations", "depreciation", "capex", "stock_compensation", "cash_and_equivalents", "marketable_securities", "long_term_debt", "current_debt", "short_term_debt", "weighted_average_shares", "equity_method_investments", "public_equity_method_carrying_value", "public_equity_method_fair_value")}
        forecast["shares_source"] = shares_source
        (run_dir / "forecast_valuation.json").write_text(json.dumps(forecast, indent=2) + "\n", encoding="utf-8")
        forecast = withhold_unverified_forecast(run_dir, settings, load_json(market_data) if market_data else {}, forecast)
        value = {"low": forecast.get("low"), "mid": forecast.get("mid"), "high": forecast.get("high"),
                 "reason": forecast.get("reason", "forecast inputs are incomplete"), "method": "forecast_dcf", "shares": shares}
    else:
        forecast = None
        value = valuation(valuation_cash_flow, shares, settings)
    if value["low"] is None:
        unknown.append("low and mid value")
    filing_basis = "reported after the spinoff" if row else "reported (spinoff parts not applicable)"
    packet = {"filing_facts": {"spinoff": spin_lines, "revenue": revenue, "operating_income": operating_income,
              "after_tax_earnings": net_income, "depreciation": depreciation,
              "capital_spending": capex, "owner_cash_flow": owner_cash_flow,
              "cash_flow_proxy": cash_flow_proxy, "valuation_cash_flow": valuation_cash_flow,
              "financial_strength": strength, "value": value, "price": price},
              "instruction": "Write judgment only; no numeric calculation or new number."}
    raw_judgment = test_judgment if test_judgment is not None else call_judgment(persona, packet, env, model_name)
    judgment = checked_judgment(raw_judgment, strength, texts.get('8-K_exhibit_99_1.txt', ''))
    distribution_lines, parent_lines = spin_lines[:4], spin_lines[4:]
    period_lines = period_context(run_dir, facts)
    financial_lines = [
        filing_line("Revenue", revenue, revenue_source, filing_basis),
        filing_line("Operating income", operating_income, operating_income_source, filing_basis),
        filing_line("After-tax earnings", net_income, net_source, filing_basis),
        filing_line("Depreciation", depreciation, depreciation_source, filing_basis),
        filing_line("Cash from operations", cash_from_operations, cash_source, filing_basis),
        filing_line("Capital spending", capex, capex_source, filing_basis),
        filing_line("Filing-sourced shares outstanding", shares, shares_source, filing_basis),
    ]
    if forecast is not None:
        for key, label in (("stock_compensation", "Stock-based compensation"),
                           ("cash_and_equivalents", "Cash and cash equivalents"),
                           ("marketable_securities", "Short-term investments"),
                           ("long_term_debt", "Long-term debt"),
                           ("current_debt", "Current portion of long-term debt"),
                           ("short_term_debt", "Short-term debt")):
            amount, source = concept_fact(facts, texts, (key,))
            if key == 'cash_and_equivalents' and amount is None and annual_balance.get('cash'):
                amount = annual_balance['cash']['value']
                source = {'filing':'10-K.txt','section':f"line {annual_balance['cash']['line']}"}
            if key == 'marketable_securities' and amount is None and annual_balance.get('marketable_securities'):
                amount = annual_balance['marketable_securities']['value']
                source = {'filing':'10-K.txt','section':f"line {annual_balance['marketable_securities']['line']}"}
                label = 'Reported marketable securities (not automatically treated as excess cash)'
            financial_lines.append(filing_line(label, amount, source, filing_basis))
        if annual_balance.get('aggregate_debt'):
            balance=annual_balance['aggregate_debt']
            financial_lines.append(filing_line('Reported current and noncurrent debt', balance['value'], {'filing':'10-K.txt','section':f"line {balance['current']['line']} and line {balance['noncurrent']['line']}"}, filing_basis) + ' Excludes leases and other liabilities.')
    status = "applicable: a registry row matched the saved run" if row else "not applicable: no registry row matched the saved run"
    lines = [
        f"# {manifest.get('company', manifest.get('ticker', 'Unknown'))}: worksheet, {dt.datetime.now().isoformat(timespec='seconds')}",
        "Screens to look at, not a recommendation.", "", "## Filing scope",
        f"- Ticker: {manifest.get('ticker', 'not known')}; CIK: {manifest.get('cik', 'not known')}.",
        "- Evidence used: saved SEC filing text, the run facts file, the registry when applicable, and the supplied closes-and-volumes file.",
        f"- Spinoff status: {status}.",
        "- Evidence rule: a fact stays not known when the saved filing packet does not establish it; this worksheet does not estimate missing facts.",
        "", "## Distribution mechanics", *distribution_lines,
        "", "## What the parent pushed into it", *parent_lines,
        "", "## Period alignment", *period_lines,
        "", "## Financial facts and accounting basis",
        f"- Statement basis: {filing_basis}.", *financial_lines,
        "", "## Owner cash flow",
        "- Formula: after-tax earnings + depreciation - capital spending.",
    ]
    if owner_cash_flow is None:
        lines.append("- not computed: after-tax earnings, depreciation, or capital spending is not known.")
    else:
        lines.append(f"- {amount_string(net_income)} + {amount_string(depreciation)} - {amount_string(capex)} = {amount_string(owner_cash_flow)}.")
    lines.append("- Cash-flow proxy formula: cash from operations - capital spending.")
    if cash_flow_proxy is None:
        lines.append("- not computed: cash from operations or capital spending is not known.")
    else:
        lines.append(f"- {amount_string(cash_from_operations)} - {amount_string(capex)} = {amount_string(cash_flow_proxy)}.")
    lines += ["", "## Price, value, and liquidity",
              f"- Valuation method selected in worksheet settings: {settings['valuation']['method']}." if forecast is not None else f"- Valuation method selected in worksheet settings: {settings['valuation']['method']}; low input: {settings['valuation']['low_rate']}; mid input: {settings['valuation']['mid_rate']}.",
              "- Valuation cash-flow anchor: " + (f"{amount_string(valuation_cash_flow)}; {valuation_cash_flow_reason}." if valuation_cash_flow is not None else f"not computed; {valuation_cash_flow_reason}."),
              (("- Owner-earnings forecast: cash from operations less capital spending and stock compensation. The latest available annual or trailing period anchors cash flow. This approximation is not conventional free cash flow to equity: it assumes debt is refinanced with no net new borrowing, and does not separately add cash or deduct debt. Growth, discount rates and terminal growth are assumptions; cash conversion is assumed to persist, while capital spending follows the stated scenario. Outstanding awards, excess cash and changes in financing are not separately valued." if forecast.get('model') == 'owner_earnings_scenarios' else "- Component forecast: unlevered operating profit less assumed tax, plus depreciation, less capital spending and working-capital investment. Terminal reinvestment depends on assumed growth and return on capital. Excess cash and a separate equity-method sum of parts are added; debt and an assumed award claim are deducted. Scenario inputs are assumptions, not reported facts; see worksheet settings and forecast_valuation.json. Equity-method quoted values are as of the filing date, and the tax adjustment is a proxy." if (automatic or scenario_settings is not None) else "- Forecast model: annual operating cash flow, scenario growth, an equity bridge and assumed discount rates; see forecast_valuation.json.") if forecast is not None else "- Model limitation: this is a static annual cash-flow capitalization, not a forecast of growth or a market price target. The rates are assumptions, not facts from the filing. The method does not separately value excess cash or debt and can materially understate or overstate value, especially when current earnings do not represent future cash generation. Review growth, reinvestment, dilution, and the balance sheet before acting."),
              ("- Decision standard: Buy requires a margin below the base scenario, a positive low scenario, financial strength and no demonstrated revenue contraction. Sell requires a margin above the high scenario and either revenue and earnings deterioration or a larger margin above a favorable reinvestment stress. Forecasts are estimates; external analyst consensus is context only." if forecast is not None and settings.get('decision_policy', {}).get('use_base_case_buy') else "- Decision standard: Buy requires the stated margin of safety and sufficient filing-derived financial strength. Sell requires the stated overvaluation gap and independent adverse evidence. External analyst consensus is context only.")]
    if forecast is not None and excluded_valuation_filings:
        lines.append("- Valuation timing limit: " + ", ".join(excluded_valuation_filings) + " excluded because the filing was accepted after the earnings-release cutoff or its acceptance time was unavailable. The team report may discuss a later filing; those facts are not valuation inputs.")
    if forecast is not None and (run_dir / 'release_balance_evidence.json').exists():
        evidence = load_json(run_dir / 'release_balance_evidence.json')
        if evidence.get('status') == 'extracted':
            lines.append('- The release balance sheet was saved in release_balance_evidence.json for review; it has not been incorporated into the forecast bridge.')
    if value["low"] is None:
        lines.append(f"- not computed: {value['reason']}.")
    else:
        if forecast is not None:
            lines += [f"- Low value per share: {value['low']:.4f}; mid value per share: {value['mid']:.4f}; high value per share: {value['high']:.4f}.",
                      "- Forecast inputs, source facts, annual projections, scenario assumptions and per-share calculations: forecast_valuation.json; model settings: worksheet_settings.json."]
            if forecast.get('model') == 'component_scenarios':
                lines.append('- Scenario assumptions (model inputs, not reported facts): ' + json.dumps(scenario_settings, sort_keys=True) + '.')
                base_case = forecast['scenarios']['base']
                if base_case['enterprise_value'] > 0:
                    terminal_share = base_case['terminal_present_value'] / base_case['enterprise_value'] * 100
                    lines.append(f'- Terminal value is {terminal_share:.2f}% of base enterprise value. The scenario range changes growth, operating margin, discount rate and residual investment value together; it is not a one-variable sensitivity.')
                sensitivity = forecast['discount_sensitivity']
                if 'lower_rate' in sensitivity and 'higher_rate' in sensitivity:
                    lines.append(f"- Discount-rate sensitivity, all other base assumptions held fixed: {sensitivity['lower_rate']['inputs']['discount_rate']*100:.2f}% gives {sensitivity['lower_rate']['per_share']:.4f} per share; {sensitivity['higher_rate']['inputs']['discount_rate']*100:.2f}% gives {sensitivity['higher_rate']['per_share']:.4f} per share.")
                if automatic:
                    lines.append('- Automatic scenario basis: revenue growth and operating margin use the latest annual filing and, where an eligible comparable consolidated interim statement is mapped, an equally weighted interim measure. Growth is capped and fades to the assumed terminal rate. Discount rates, margin spreads, working-capital investment, terminal return on capital, cash reserve and investment adjustments are modelling assumptions. These are illustrations, not validated company-specific forecasts; annual operating and investment values may be stale at the reference price. Management guidance, contingent tax exposures, outstanding awards and other assets and claims are not modeled. Compensation remains in operating expense; the separate award claim is assumed zero and is not evidence that outstanding awards have no value. Review the balance sheet, guidance and capital structure before relying on the values.')
                if price is not None and price['value'] > 0:
                    lines.append(f"- Implied upside or downside versus the reference price: low {(value['low']/price['value']-1)*100:.2f}%; base {(value['mid']/price['value']-1)*100:.2f}%; high {(value['high']/price['value']-1)*100:.2f}%.")
            if forecast.get('model') == 'owner_earnings_scenarios':
                sensitivity = forecast['discount_sensitivity']
                if price is not None and price['value'] > 0:
                    lines.append(f"- Implied upside or downside versus the reference price: low {(value['low']/price['value']-1)*100:.2f}%; base {(value['mid']/price['value']-1)*100:.2f}%; high {(value['high']/price['value']-1)*100:.2f}%.")
                lines.append(f"- Discount-rate sensitivity, other base assumptions held fixed: {sensitivity['lower_rate']['discount_rate']*100:.2f}% gives {sensitivity['lower_rate']['per_share']:.4f} per share; {sensitivity['higher_rate']['discount_rate']*100:.2f}% gives {sensitivity['higher_rate']['per_share']:.4f} per share.")
                growth_basis = ('an average of trailing revenue growth and an illustrative four-quarter run rate based on the dollar change implied by source-matched next-quarter guidance' if forecast.get('guidance_annual_proxy') is not None else 'an average of historical growth and source-matched next-quarter revenue guidance compared with the prior-year quarter' if forecast.get('guidance_kind') == 'quarterly_yoy' else 'source-matched full-year consolidated revenue guidance' if forecast.get('guidance_growth') is not None else 'trailing consolidated revenue growth' if forecast.get('interim_evidence') else 'annual consolidated revenue growth')
                lines.append('- Growth basis: ' + growth_basis + '; growth fades toward the terminal assumption. Quarter length, seasonality and mix can affect the comparison. The model is a sensitivity, not a management forecast.')
                if forecast.get('capex_normalization'):
                    lines.append('- Capital spending is modeled as a share of revenue. It starts at the latest reported rate and reaches a blend of earlier reported rates in year five in the base case; the bear and bull cases use higher and lower rates. Prior spending is not proof of future maintenance needs.')
                    lines.append('- Cash flow on additional sales uses a scenario based on the latest average and the change in cash flow relative to the change in revenue. Working-capital swings can distort this historical relationship; future investment returns are uncertain.')
                    if settings['valuation']['forecast'].get('terminal_growth_consistency'):
                        lines.append('- Continuing value applies the same incremental cash-conversion assumption to revenue growth after the forecast. The base-period cash component is held fixed; this is a model assumption and actual margins can differ.')
                    if forecast.get('terminal_capex_basis'):
                        terminal_basis = forecast['terminal_capex_basis']
                        terminal_rate = min(forecast['capex_normalization']['targets']['base'], terminal_basis['ratio'])
                        lines.append(f'- Long-term capital spending: the base case moves toward {terminal_rate*100:.2f}% of revenue by the end of the forecast, using reported depreciation as a maintenance proxy plus an allowance for terminal growth. Depreciation can include non-capital items and is not a reported maintenance budget.')
                    spending = forecast['capex_normalization']; conversion = forecast['cash_conversion']
                    lines.append(f"- Base operating assumptions: capital spending moves from {spending['current_ratio']*100:.2f}% to {spending['targets']['base']*100:.2f}% of revenue by year five; cash flow before capital spending on added revenue is {conversion['targets']['base']*100:.2f}%. Both are estimates, not company guidance.")
                    lines.append(f"- Growth horizon: {settings['valuation']['forecast']['forecast_years']} years. The excess over terminal growth halves every two years; this is a model assumption, not a company forecast.")
                    if (forecast.get('scenarios', {}).get('low') or {}).get('distress_zero'):
                        lines.append('- Bear case: future cash flow remains negative under its spending assumption. The model assumes the equity claim is exhausted; zero is a stress assumption, not a liquidation appraisal. Funding needs and future operating changes can alter the outcome.')
                lines.append(f"- Initial base growth assumption: {forecast['initial_growth']*100:.2f}%; base equity discount rate: {forecast['scenarios']['base']['discount_rate']*100:.2f}%; terminal growth assumption: {settings['valuation']['forecast']['terminal_growth']*100:.2f}%.")
                if forecast.get('discount_evidence'):
                    rates = forecast['discount_evidence']
                    adjustment = (f" The beta is adjusted toward one with a {rates['beta_adjustment_weight']*100:.2f}% weight, producing an adjusted beta of {rates['adjusted_beta']:.2f}." if rates.get('beta_adjustment_weight') else '')
                    lines.append(f"- Discount-rate basis: a historical market beta of {rates['beta']:.2f} over {rates['observations']} daily returns against SPY, a {rates['risk_free_percent']:.2f}% Treasury yield dated {rates['risk_free_date']}, and an assumed {rates['equity_risk_premium']*100:.2f}% equity risk premium.{adjustment} Prices are unadjusted; this is a noisy sensitivity, not a validated future cost of equity. Sources: saved LSEG daily closes and Federal Reserve DGS10 via ALFRED, using a prior-day vintage.")
                else:
                    lines.append('- Discount-rate basis: the declared common rate is used because a complete dated benchmark and Treasury observation was unavailable or unsuitable; it is an assumption, not a company-specific estimate.')
                terminal_fraction = forecast['scenarios']['base']['terminal_present_value'] / (forecast['mid'] * forecast['shares'])
                lines.append(f'- Terminal value contributes {terminal_fraction*100:.2f}% of the base equity estimate; this makes the result sensitive to long-term assumptions.')
                if forecast.get('reinvestment_stress'):
                    stress = forecast['reinvestment_stress']
                    lines.append(f"- Favorable reinvestment stress: {stress['per_share']:.4f} per share, using {stress['growth']*100:.2f}% initial growth fading over {stress['years']} years and a {stress['discount_rate']*100:.2f}% discount rate. Capital spending is the lower of the latest amount or the prior annual share of revenue applied to current revenue; stock compensation remains a cost. This assumption can be wrong and is not a price target. The model still assumes refinancing and does not separately value excess cash or debt.")
                if forecast.get('implied_initial_cash_growth') is not None:
                    measure = 'revenue growth' if forecast.get('capex_normalization') else 'owner-cash-flow growth'
                    lines.append(f"- Reverse-model check: matching the filing-time price would require initial {measure} of {forecast['implied_initial_cash_growth']*100:.2f}%, fading toward the stated terminal growth over the forecast period at the base discount rate. This is a mathematical scenario under the model assumptions, not a market forecast; different reinvestment, financing or cash assumptions change the result.")
                if forecast.get('interim_evidence'):
                    if forecast['interim_evidence'].get('period_kind') == 'annual':
                        lines.append('- Cash-flow basis: the latest complete annual results in the earnings release, checked against the prior annual filing; the base uses current annual cash flow.')
                    else:
                        period = 'three-month' if forecast['interim_evidence'].get('period_kind') == 'three_month' else 'nine-month'
                        lines.append(f'- Cash-flow basis: the latest annual filing plus current {period} results less the comparable prior period; the base uses trailing cash flow.')
            if forecast.get("implied_cash_margin") is not None:
                lines.append(f"- Reverse check: the reference price implies a pre-incremental-reinvestment operating cash-flow margin of {forecast['implied_cash_margin'] * 100:.2f}% under the base growth, discount and balance-sheet assumptions. This is a hurdle, not a forecast; it keeps share compensation in operating expense.")
        else:
            formula = ("conservative filing-derived cash-flow anchor ÷ low or mid capitalization rate ÷ filing-sourced shares outstanding"
                       if value["method"] == "capitalization_rate"
                       else "conservative filing-derived cash-flow anchor × low or mid input ÷ filing-sourced shares outstanding")
            lines += [f"- Low value per share: {value['low']:.4f}; mid value per share: {value['mid']:.4f}.",
                      f"- Recomputable arithmetic: {formula} ({value['shares']})."]
    if forecast is not None and forecast.get('recent_cash_evidence'):
        evidence = forecast['recent_cash_evidence']
        concepts = facts['concepts']
        trailing = {key: concepts[key]['current']['val'] + evidence[key][0] - evidence[key][1]
                    for key in ('cash_from_operations', 'capex', 'stock_compensation')}
        residual = trailing['cash_from_operations'] - trailing['capex'] - trailing['stock_compensation']
        def billions(value):
            return ('-' if value < 0 else '') + f'${abs(value)/1_000_000_000:.2f} billion'
        lines.append(f"- Latest trailing cash flow, year ended {evidence['period_end']}: operating cash flow {billions(trailing['cash_from_operations'])}; purchases of property and equipment {billions(trailing['capex'])}; stock compensation {billions(trailing['stock_compensation'])}; after both deductions {billions(residual)}. This calculated measure is not reported free cash flow and does not by itself establish financial distress. Source: saved earnings release and annual filing.")
    if forecast is not None and selection:
        lines.extend(market_multiple_crosschecks(facts, selection, forecast, shares, price))
    if price is None:
        lines.append("- Price and price against low value: not computed; close is not available.")
    elif value["low"] is None:
        lines.append(f"- Price: {price['value']} on {price['date']}; source: {price['source']}; selection: {price['selection']}; price against low value: not computed.")
    else:
        lines.append(f"- Price: {price['value']} on {price['date']}; source: {price['source']}; selection: {price['selection']}; low-value difference: {value['low'] - price['value']:.4f}.")
    if liquidity is None:
        lines.append("- Median daily dollar volume: not known.")
    else:
        comparison = "meets or exceeds" if liquidity["value"] >= settings["client_purchase_size"] else "is below"
        lines.append(f"- Median daily dollar volume: {liquidity['value']:.2f}; {liquidity['start_date']} through {liquidity['end_date']}; {liquidity['source']}; {comparison} client purchase size of {settings['client_purchase_size']}.")
        lines.append(f"- Can you buy it: {comparison} the stated purchase size using the saved median daily dollar-volume calculation.")
    lines += ["", "## Insiders and catalysts",
              filing_line("Open-market insider purchases (Form 4, code P only)", purchase_count, purchase_source, filing_basis),
              "- Next filing to read: the next SEC report or earnings release, for reported operating results, cash flow, and any stated catalyst.",
              "", "## Judgment", judgment, "", "## View"]
    if price is None or value["low"] is None:
        lines.append("- not computed; close or low value is not available.")
    elif forecast is not None and forecast.get('model') != 'owner_earnings_scenarios':
        lines.append("- No directional valuation view: the scenario inputs and equity bridge have not been financially validated.")
    else:
        anchor = value['mid'] if settings.get('decision_policy', {}).get('use_base_case_buy') and value.get('mid') is not None else value['low']
        direction = "more" if anchor > price["value"] else "less"
        label = 'base' if anchor == value.get('mid') else 'low'
        lines.append(f"- View: {direction} than the price. Deciding number: {label} value per share {anchor:.4f} versus price {price['value']} on {price['date']}.")
    available = {"owner_cash_flow": valuation_cash_flow is not None, "low_value_per_share": value["low"] is not None,
                 "price": price is not None, "liquidity": liquidity is not None}
    if forecast is not None:
        lines.append("- Conviction: low; forecast assumptions and financing conditions can materially change the result.")
    else:
        lines.append(f"- Conviction: {conviction(settings, available)}; rule: all of {', '.join(settings['conviction']['high_if_all_of'])} are available.")
    lines.append(f"- Financial-strength review: Confirmed: {'; '.join(strength['confirmed']) or 'none established'}. Weaknesses: {'; '.join(strength['weaknesses']) or 'none established'}. Cautions: {'; '.join(strength['cautions']) or 'none established'}.")
    limits = sorted(set(unknown)) or ["No missing input was identified by the worksheet rules."]
    action, action_reason = recommendation(None if price is None else price["value"], value["low"], strength, settings, high_value=value.get("high"), forecast=forecast)
    if action == 'Hold' and value['low'] is None and forecast is not None and forecast.get('recent_cash_evidence') and residual < 0:
        action_reason += ' Recent operating cash flow was lower than capital spending and stock compensation combined. That spending may support future growth, but its future return is not established.'
    lines += ["", "## Recommendation",
              f"- **Recommendation: {action}.** {action_reason}",
              "- This is a model-based research conclusion. The estimated value and future return are not guaranteed.",
              ("- What could change the decision: compare future revenue growth, cash conversion and capital spending with the scenario assumptions. A persistent change in any of them, or in financing costs, debt or dilution, can change the estimated value and recommendation." if forecast is not None else "- Key risks and monitors: use the cited operating, cash-flow, leverage, and guidance evidence in the team report. The next filing can change this conclusion only if it establishes a different supported valuation input or operating evidence."),
              "", "## Evidence limits",
              "- This worksheet does not establish that a price move proves forced selling, insider intent, or future performance.",
              "- A model supplied only the judgment text. Code selected facts, performed arithmetic, and applied the conviction rule.",
              "", "## Not known"] + [f"- {item}." for item in limits]
    output = run_dir / f"worksheet_{dt.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.md"
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--settings", required=True, type=Path)
    parser.add_argument("--persona", required=True, type=Path)
    parser.add_argument("--market-data", required=True, type=Path)
    parser.add_argument("--env-file", default=Path(".env"), type=Path)
    parser.add_argument("--registry", type=Path)
    parser.add_argument("--model", default=os.environ.get("OPENAI_MODEL", "llama3.1:latest"))
    parser.add_argument("--test-judgment", help=argparse.SUPPRESS)
    args = parser.parse_args()
    registry = args.registry or (Path("spinoff_runs/registry.json") if Path("spinoff_runs/registry.json").exists() else None)
    output = build_worksheet(args.run_dir, load_json(args.settings), registry, args.market_data,
                             read_env(args.env_file), args.persona, args.model, args.test_judgment)
    print(output)


if __name__ == "__main__":
    main()
