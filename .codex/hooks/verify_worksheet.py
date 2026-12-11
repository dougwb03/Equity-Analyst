#!/usr/bin/env python3
"""Refuse completion when a saved worksheet has an unsupported numeric claim."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import re
import statistics
import sys
from pathlib import Path


NUMBER = re.compile(r"(?<![A-Za-z0-9.-])-?\$?[0-9][0-9,]*(?:\.\d+)?(?:e[+-]?\d+)?%?|(?<![A-Za-z0-9])\d+(?:\.\d+)?x\b", re.I)
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2})?\b")
ACCESSION = re.compile(r"(?<!\d)\d{10}-\d{2}-\d{6}(?!\d)")


def numeric(token: str) -> float:
    return float(token.lower().replace("$", "").replace(",", "").rstrip("%x"))


def facts_values(facts: dict) -> set[float]:
    values = set()
    for item in facts.get("concepts", {}).values():
        for period in ("current", "prior"):
            fact = item.get(period, {})
            if isinstance(fact, dict) and isinstance(fact.get("val"), (int, float)):
                values.add(float(fact["val"]))
    return values


def market_values(data: dict) -> tuple[set[float], float | None]:
    rows = data.get("rows", [])
    values = {float(row["close"]) for row in rows if isinstance(row.get("close"), (int, float))}
    dollars = [float(row["close"]) * float(row["volume"]) for row in rows if isinstance(row.get("close"), (int, float)) and isinstance(row.get("volume"), (int, float))]
    return values, statistics.median(dollars) if dollars else None


def filing_time_close(run_dir: Path, market: dict) -> dict | None:
    """Independently select a saved close available before release acceptance."""
    try:
        from zoneinfo import ZoneInfo
        selection = json.loads((run_dir / '02_step_2_output.json').read_text())
        moment = dt.datetime.fromisoformat(str(selection['8-K']['accepted']).replace('Z', '+00:00'))
        if moment.tzinfo is not None:
            moment = moment.astimezone(ZoneInfo('America/New_York')).replace(tzinfo=None)
        cutoff = moment.date() if moment.time() > dt.time(16) else moment.date() - dt.timedelta(days=1)
        eligible = [row for row in market.get('rows', [])
                    if isinstance(row.get('close'), (int, float)) and not isinstance(row['close'], bool)
                    and math.isfinite(row['close']) and row['close'] > 0
                    and dt.date.fromisoformat(row['date']) <= cutoff]
        return max(eligible, key=lambda row: row['date']) if eligible else None
    except (OSError, KeyError, TypeError, ValueError):
        return None


def filing_share_values(run_dir: Path, allowed_forms: set[str] | None = None) -> set[float]:
    """Read an explicit common-share total from saved filing text."""
    values: set[float] = set()
    for text_file in run_dir.glob("*.txt"):
        if allowed_forms is not None and not any(text_file.name.startswith(form) for form in allowed_forms):
            continue
        text = text_file.read_text(errors="replace")
        if text_file.name in ('10-K.txt', '10-Q.txt'):
            try:
                selected = json.loads((run_dir / '02_step_2_output.json').read_text())
                form = selected[text_file.stem]
                accepted = dt.datetime.fromisoformat(form['accepted'].replace('Z', '+00:00'))
                cutoff = dt.datetime.fromisoformat(selected['8-K']['accepted'].replace('Z', '+00:00'))
                if accepted <= cutoff:
                    end = dt.date.fromisoformat(form['report_period'])
                    headings = re.finditer(r'(?i)number of shares outstanding and the number of shares of class\s+a common stock on an as.converted basis were as follows\s*:', text)
                    for heading in headings:
                        part = text[heading.end():heading.end()+3500]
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
                            values.add(float(int(total[1].replace(',', '')) * 1_000_000))
            except (OSError, KeyError, TypeError, ValueError, OverflowError, json.JSONDecodeError):
                pass
        # Independently verify dated, count-first cover disclosures. A count
        # dated after the filing or release cannot support a release-time view.
        if text_file.name in ('10-K.txt', '10-Q.txt'):
            heading = (r'number\s+of\s+shares\s+of\s+common\s+stock\s+outstanding\s+as\s+of\s+'
                       r'(january|february|march|april|may|june|july|august|september|october|november|december)\s+'
                       r'(\d{1,2}),?\s+(\d{4})\s*\n\s*([0-9][0-9,]{2,})\s*(?:\n|$)')
            for month, day, year, amount in re.findall(heading, text[:100000], re.I):
                try:
                    share_date = dt.datetime.strptime(f'{month} {day} {year}', '%B %d %Y').date()
                    selection = json.loads((run_dir / '02_step_2_output.json').read_text())
                    filing = dt.datetime.fromisoformat(str(selection[text_file.stem]['accepted']).replace('Z', '+00:00'))
                    cutoff = dt.datetime.fromisoformat(str(selection['8-K']['accepted']).replace('Z', '+00:00'))
                    if filing <= cutoff and share_date <= filing.date() and share_date <= cutoff.date():
                        values.add(float(amount.replace(',', '')))
                except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
                    continue
            pattern = (r"(?im)^\s*([0-9][0-9,]{2,})\s*\n\s*shares?\s+of\s+common\s+stock,?\s*"
                       r"(?:par\s+value\s+\$[\d.]+\s+per\s+share,?\s*)?outstanding\s+as\s+of\s+"
                       r"(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{1,2}),?\s+(\d{4})\s*$")
            for amount, month, day, year in re.findall(pattern, text[:100000]):
                try:
                    share_date = dt.datetime.strptime(f'{month} {day} {year}', '%B %d %Y').date()
                    selection_path = run_dir / '02_step_2_output.json'
                    if selection_path.exists():
                        selection = json.loads(selection_path.read_text())
                        filing = dt.datetime.fromisoformat(str(selection[text_file.stem]['accepted']).replace('Z', '+00:00'))
                        cutoff = dt.datetime.fromisoformat(str(selection['8-K']['accepted']).replace('Z', '+00:00'))
                        if filing > cutoff or share_date > filing.date() or share_date > cutoff.date():
                            continue
                    values.add(float(amount.replace(',', '')))
                except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
                    continue
        for amount in re.findall(r"number\s+of\s+shares\s+outstanding\s+of\s+the\s+registrant['’]s\s+common\s+stock\s+as\s+of.{0,80}?\bwas\s*([0-9][0-9,]{2,})", text, re.I | re.S):
            values.add(float(amount.replace(",", "")))
        for amount in re.findall(r"([0-9][0-9,]*)\s+shares?\s+of[^.\n]{0,120}?common stock(?:\s+were)?\s+(?:issued\s+and\s+)?outstanding", text, re.I):
            values.add(float(amount.replace(",", "")))
        # Some SEC covers place the dated count and its description on
        # separate lines. Require the complete direct statement, including
        # the registrant and outstanding status, rather than accepting a
        # nearby weighted-average or issued-share figure.
        if text_file.name in ('10-K.txt', '10-Q.txt'):
            dated_registrant = (
                r"\b(?:at|as\s+of)\s+(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\.?"
                r"\s+(\d{1,2}),?\s+(\d{4})\s*,?\s+([0-9][0-9,]{2,})\s+shares?\s+of\s+"
                r"(?:common\s+stock\s+of\s+(?:the\s+)?registrant|(?:the\s+)?registrant['’]s\s+common\s+stock)"
                r"\s+(?:were|was|are|is)\s+outstanding\b"
            )
            for month, day, year, amount in re.findall(dated_registrant, text, re.I):
                try:
                    short_month = 'Sep' if month.lower() == 'sept' else month[:3].title()
                    share_date = dt.datetime.strptime(f'{short_month} {day} {year}', '%b %d %Y').date()
                    selection_path = run_dir / '02_step_2_output.json'
                    if selection_path.exists():
                        selection = json.loads(selection_path.read_text())
                        form = text_file.name[:-4]
                        filing_time = dt.datetime.fromisoformat(str(selection[form]['accepted']).replace('Z', '+00:00'))
                        cutoff_time = dt.datetime.fromisoformat(str(selection['8-K']['accepted']).replace('Z', '+00:00'))
                        if filing_time > cutoff_time or share_date > filing_time.date() or share_date > cutoff_time.date():
                            continue
                    values.add(float(amount.replace(',', '')))
                except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
                    continue
        for amount, unit in re.findall(
            r"number\s+of\s+shares\s+of\s+common\s+stock\s+of\s+the\s+registrant\s+outstanding\s+as\s+of.{0,140}?was\s+([0-9][0-9,]*(?:\.\d+)?)\s*(million|billion)?",
            text, re.I | re.S,
        ):
            scale = {"million": 1_000_000, "billion": 1_000_000_000}.get(unit.lower(), 1)
            values.add(float(amount.replace(",", "")) * scale)
        for first, second in re.findall(
            r"as\s+of\s+.{0,180}?number\s+of\s+shares\s+of\s+the\s+registrant.?s\s+common\s+stock\s+outstanding\s+were\s*:"
            r"\s*class\s*a\s*([0-9][0-9,]{2,})\s*class\s*b\s*([0-9][0-9,]{2,})",
            text, re.I | re.S,
        ):
            values.add(float(int(first.replace(",", "")) + int(second.replace(",", ""))))
        # A common SEC cover-page layout places the required instruction,
        # class heading, date, par-value row, and share count in a table.
        # The count is an express filing fact and can support a printed per-
        # share calculation. Keep the match near the cover-page instruction.
        for amount in re.findall(
            r"indicate\s+the\s+number\s+of\s+shares\s+outstanding\s+of\s+each\s+of\s+the\s+issuer.?s\s+classes\s+of\s+common\s+stock"
            r".{0,700}?shares\s+outstanding\s+as\s+of[^\n]{0,120}?(?:\n[^\n]{0,180}){0,5}?\n\s*([0-9][0-9,]{2,})\s*(?:\n|$)",
            text, re.I | re.S,
        ):
            values.add(float(amount.replace(",", "")))
        for amount, unit in re.findall(
            r"as\s+of\s+.{0,160}?(?:there\s+(?:were|was)\s+)?"
            r"([0-9][0-9,]*(?:\.\d+)?)\s*(million|billion)?\s+shares?\s+of\s+(?:the\s+)?registrant.?s\s+common\s+stock"
            r".{0,180}?(?:were\s+)?(?:issued\s+and\s+)?outstanding",
            text, re.I | re.S,
        ):
            scale = {"million": 1_000_000, "billion": 1_000_000_000}.get(unit.lower(), 1)
            values.add(float(amount.replace(",", "")) * scale)
        for amount, unit in re.findall(
            r"number\s+of\s+shares\s+of\s+common\s+stock.{0,180}?"
            r"outstanding\s+as\s+of.{0,140}?was\s+([0-9][0-9,]*(?:\.\d+)?)\s*(million|billion)?",
            text, re.I | re.S,
        ):
            scale = {"million": 1_000_000, "billion": 1_000_000_000}.get(unit.lower(), 1)
            values.add(float(amount.replace(",", "")) * scale)
        for amount, unit in re.findall(
            r"number\s+of\s+shares\s+of\s+the\s+registrant.?s\s+common\s+stock.{0,180}?"
            r"outstanding\s+as\s+of.{0,140}?was\s+([0-9][0-9,]*(?:\.\d+)?)\s*(million|billion)?\s+shares?",
            text, re.I | re.S,
        ):
            scale = {"million": 1_000_000, "billion": 1_000_000_000}.get(unit.lower(), 1)
            values.add(float(amount.replace(",", "")) * scale)
    return values


def supported_values(run_dir: Path, settings: dict, market: dict) -> set[float]:
    facts = json.loads((run_dir / "facts.json").read_text())
    values = facts_values(facts)
    decision = settings.get("decision_policy", {})
    for item in (settings.get("client_purchase_size"), settings.get("valuation", {}).get("low_rate"), settings.get("valuation", {}).get("mid_rate"),
                 decision.get("buy_min_margin_of_safety"), decision.get("sell_min_overvaluation"),
                 decision.get("cash_conversion_floor"), decision.get("debt_to_free_cash_flow_warning")):
        if isinstance(item, (int, float)):
            values.add(float(item))
    # A policy rate can appear in prose as either 0.15 or 15%.
    for item in (decision.get("buy_min_margin_of_safety"), decision.get("sell_min_overvaluation")):
        if isinstance(item, (int, float)):
            values.add(float(item) * 100)
    closes, median = market_values(market)
    values |= closes
    if median is not None:
        values.add(median)
    values |= filing_share_values(run_dir)
    # Direct statement values are allowed only when their named row is in saved filing text.
    for text_file in run_dir.glob("*.txt"):
        text = text_file.read_text(errors="replace")
        for amount in re.findall(r"(?:depreciation\s+and\s+amortization|depreciation,\s+amortization,\s+and\s+other)(?:\s|\n|\$|\(|\)){1,80}([0-9][0-9,]*)(?![0-9.,])", text, re.I):
            values.add(float(amount.replace(",", "")) * 1_000_000)
        for amount in re.findall(r"\$\s*([0-9][0-9,]*(?:\.\d+)?)\s*(?:million|m)\s+of\s+depreciation\s+and\s+amortization", text, re.I):
            values.add(float(amount.replace(",", "")) * 1_000_000)
        # MD&A can put an explicit unit and amount on either side of the
        # named adjustment. Do not infer a scale from a nearby table here.
        for amount, unit in re.findall(
            r"(?:depreciation\s+and\s+amortization|depreciation,\s+amortization,\s+and\s+other)\s+of\s+\$\s*([0-9][0-9,]*(?:\.\d+)?)\s+(million|billion)\b",
            text, re.I,
        ):
            values.add(float(amount.replace(",", "")) * (1_000_000 if unit.lower() == 'million' else 1_000_000_000))
        for amount, unit in re.findall(
            r"\$\s*([0-9][0-9,]*(?:\.\d+)?)\s+(million|billion)\s+of\s+(?:depreciation\s+and\s+amortization|depreciation,\s+amortization,\s+and\s+other)\b",
            text, re.I,
        ):
            values.add(float(amount.replace(",", "")) * (1_000_000 if unit.lower() == 'million' else 1_000_000_000))
        cover = re.search(r"outstanding\s+([0-9][0-9,]*)\s+shares?\s+of\s+Class\s+A\s+common stock,?\s+([0-9][0-9,]*)\s+shares?\s+of\s+Class\s+B\s+common stock", text, re.I | re.S)
        if cover:
            values.add(float(int(cover.group(1).replace(",", "")) + int(cover.group(2).replace(",", ""))))
    # The judgment may state the same established dollar fact in millions or billions.
    values |= {value / 1_000_000 for value in list(values)}
    values |= {value / 1_000_000_000 for value in list(values)}
    return values


def relevant_numbers(line: str) -> list[str]:
    line = re.sub(r"^\s*(?:[-*]\s+)?\d+\.\s+", "", line)
    line = re.sub(r"https?://\S+", "", line)
    line = re.sub(r"\bCIK\s*:?[ ]*\d+\b", "", line, flags=re.I)
    line = DATE.sub("", line)
    line = ACCESSION.sub("", line)
    # Field identifiers in a vendor source name (for example TRDPRC_1) are
    # identifiers, not numeric claims.
    line = re.sub(r"\b[A-Za-z][A-Za-z0-9_]*_\d+\b", "", line)
    # SEC form names identify a document; their leading number is not a claim.
    line = re.sub(r"\b(?:\d{1,3}-[A-Z](?:/[A-Z])?|S-\d+|20-F|40-F)\b", "", line, flags=re.I)
    line = re.sub(r"\bForm\s+\d+\b", "", line, flags=re.I)
    # Remove only the citation, not an equal-valued financial claim elsewhere
    # on the same line.
    line = re.sub(r"\b(?:line|section)\s+\d+\b", "", line, flags=re.I)
    return NUMBER.findall(line)


def as_of_filing_forms(run_dir: Path) -> set[str]:
    """Only filings accepted by the release cutoff can support valuation."""
    path = run_dir / "02_step_2_output.json"
    if not path.exists():
        return set()
    try:
        selected = json.loads(path.read_text())
        cutoff = dt.datetime.fromisoformat(str(selected['8-K']['accepted']).replace('Z', '+00:00'))
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        return set()
    result = set()
    for form in ('10-K','10-Q'):
        try:
            accepted = dt.datetime.fromisoformat(str(selected[form]['accepted']).replace('Z', '+00:00'))
            if accepted <= cutoff:
                result.add(form)
        except (ValueError, KeyError, TypeError):
            continue
    return result


def checked_annual_balance(run_dir: Path, packet: dict) -> set[float]:
    evidence=packet.get('annual_balance_evidence') or {}
    if not evidence: return set()
    if '10-K' not in as_of_filing_forms(run_dir): raise ValueError('annual balance is ineligible')
    facts=json.loads((run_dir/'facts.json').read_text())
    if evidence.get('period_end') != facts.get('fiscal_year_end'): raise ValueError('balance period mismatch')
    text=(run_dir/'10-K.txt').read_text(); lines=text.splitlines()
    headings=list(re.finditer(r'(?im)^CONSOLIDATED BALANCE SHEETS\s*\n\s*\((?:Amounts )?in (thousands|millions)[^\n]*\)',text))
    candidates=[]
    for h in headings:
        part=text[h.end():h.end()+16000]; date=re.search(r'\b(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{1,2}),\s*(\d{4})',part[:500],re.I)
        split=re.search(r'\b(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{1,2}),\s*\n\s*(\d{4})\s*\n\s*(\d{4})\s*\n',part[:500],re.I)
        if split:
            if int(split[4]) != int(split[3]) + 1:
                continue
            selected=dt.datetime.strptime(f'{split[1]} {split[2]} {split[4]}','%B %d %Y').date().isoformat(); column=1
        elif date:
            selected=dt.datetime.strptime(' '.join(date.groups()),'%B %d %Y' if len(date[1]) > 4 else '%b %d %Y').date().isoformat(); column=0
        else:
            continue
        if selected==evidence['period_end']:
            end=re.search(r'(?im)^Commitments and contingencies(?:\s*\(Note\s+\d+\)|\s*[-–]\s*see Note\s+\d+)?\s*$',part)
            if end: candidates.append((h,part[:end.start()],column))
    if len(candidates)!=1: raise ValueError('ambiguous balance sheet')
    h,body,column=candidates[0]; first_line=text.count('\n',0,h.end())+1; last_line=first_line+body.count('\n');scale=1000 if h.group(1).lower()=='thousands' else 1_000_000
    def check(item,label):
        if not item:return None
        i=item['line']-1
        if not first_line <= i+1 <= last_line or not re.fullmatch(label,lines[i],re.I): raise ValueError('balance row mismatch')
        nums=[]
        for s in lines[i+1:i+7]:
            s=s.strip()
            if s=='$' or not s: continue
            if not re.fullmatch(r'[\d,]+|[—–-]',s): break
            nums.append(0 if s in ('—','–','-') else int(s.replace(',',''))*scale)
        if len(nums)<2 or item['value']!=nums[column] or item.get('label')!=lines[i]: raise ValueError('balance amount mismatch')
        return nums[column]
    values=set()
    for key,label in (('cash',r'Cash and cash equivalents'),('short_term_investments',r'Short.term investments'),('marketable_securities',r'Marketable securities')):
        v=check(evidence.get(key),label)
        if v is not None:values.add(v)
    debt=evidence.get('aggregate_debt')
    if debt:
        current=check(debt['current'],r'Debt');noncurrent=check(debt['noncurrent'],r'Debt')
        c=re.search(r'(?ims)^Current liabilities:?\s*\n(.*?)(?=^Long.term liabilities:?\s*$)',body)
        n=re.search(r'(?ims)^Long.term liabilities:?\s*\n(.*?)(?=^Total liabilities\s*$)',body)
        if not c or not n or re.search(r'(?im)^.*(?:borrowings|notes payable|convertible|finance lease).*(?:debt|borrow|payable|convertible|lease)',c[1]+'\n'+n[1]): raise ValueError('debt is not aggregate')
        cl=text.count('\n',0,h.end()+c.start(1))+1; nl=text.count('\n',0,h.end()+n.start(1))+1; ne=text.count('\n',0,h.end()+n.end(1))+1
        if not cl <= debt['current']['line'] < nl <= debt['noncurrent']['line'] <= ne or debt['value']!=current+noncurrent: raise ValueError('debt sections mismatch')
        values.update((current,noncurrent,debt['value']))
    return values


def checked_standard_cashflows(run_dir: Path, facts: dict, selection: dict) -> dict:
    """Independently reconstruct dated annual or first-quarter release rows."""
    text = (run_dir/'8-K_exhibit_99_1.txt').read_text()
    statements = []
    for expression, is_income in ((r'(?:CONSOLIDATED STATEMENTS OF INCOME|INCOME STATEMENTS)', True),
                                  (r'(?:CONDENSED CONSOLIDATED STATEMENTS OF CASH FLOWS|CASH FLOWS STATEMENTS)', False)):
        headings = list(re.finditer(r'(?im)^'+expression+r'\s*$', text))
        if len(headings) != 1: raise ValueError('statement missing or ambiguous')
        body = text[headings[0].end():]
        end = re.search(r'(?im)^(?:CONSOLIDATED STATEMENTS OF|CONDENSED CONSOLIDATED STATEMENTS OF|CASH FLOWS STATEMENTS|COMPREHENSIVE INCOME STATEMENTS|BALANCE SHEETS)\b', body)
        if end: body = body[:end.start()]
        if not re.search(r'(?i)\bin millions\b', body[:250]): raise ValueError('unit missing')
        period = re.search(r'(?im)^(52\s+Weeks|53\s+Weeks|Twelve Months|Three Months) Ended\s*$', body[:400])
        if not period: raise ValueError('period missing')
        date_match = re.match(r'\s*([A-Za-z]+\s+\d{1,2}),\s*\n\s*(\d{4})\s*\n\s*(?:([A-Za-z]+\s+\d{1,2}),\s*\n\s*)?(\d{4})', body[period.end():])
        if not date_match: raise ValueError('dates missing')
        current = dt.datetime.strptime(date_match[1]+' '+date_match[2], '%B %d %Y').date()
        prior = dt.datetime.strptime((date_match[3] or date_match[1])+' '+date_match[4], '%B %d %Y').date()
        kind = 'three_month' if period[1].lower().startswith('three') else 'annual'
        annual = dt.date.fromisoformat(facts['fiscal_year_end'])
        cutoff = dt.datetime.fromisoformat(selection['8-K']['accepted'].replace('Z', '+00:00')).date()
        if current > cutoff or not 350 <= (current-prior).days <= 380 or (kind == 'annual' and prior != annual) or (kind == 'three_month' and not 60 <= (current-annual).days <= 120):
            raise ValueError('ineligible release dates')
        statements.append((kind,current,prior,body,4 if is_income and kind == 'annual' and expression.startswith('(?:CONSOLIDATED') else 2))
    if statements[0][:3] != statements[1][:3]: raise ValueError('release dates differ')
    def read(section, name):
        hits = list(re.finditer(r'(?im)^'+name+r'\s*$', section[3]))
        if len(hits) != 1: raise ValueError('ambiguous row')
        nums=[]
        for line in section[3][hits[0].end():].splitlines():
            val=line.strip().lstrip('$').strip()
            if not val: continue
            if not re.fullmatch(r'\(?[\d,]+\)?',val): break
            nums.append(int(val.strip('()').replace(',',''))*(-1 if val.startswith('(') else 1)*1_000_000)
            if len(nums)==section[4]: return nums[-2:]
        raise ValueError('incomplete row')
    kind,current,prior=statements[0][:3]
    result={'period_end':current.isoformat(),'prior_period_end':prior.isoformat(),
            'total_revenue':read(statements[0],r'Total revenue'),
            'cash_from_operations':read(statements[1],r'Net cash (?:provided by operating activities|from operations)'),
            'capex':[-v for v in read(statements[1],r'Additions to property and equipment')],
            'stock_compensation':read(statements[1],r'Stock.based compensation(?: expense)?'),
            'net_income':read(statements[1],r'Net income'),
            'source':'8-K_exhibit_99_1.txt','period_kind':kind}
    if kind == 'annual' and any(result[k][1] != facts['concepts'][k]['current']['val'] for k in ('total_revenue','cash_from_operations','capex','stock_compensation','net_income')):
        raise ValueError('annual release does not reconcile')
    if any(min(result[k]) <= 0 for k in ('total_revenue','capex','stock_compensation')): raise ValueError('invalid release amounts')
    return result


def checked_release_annual_cashflows(run_dir: Path, facts: dict, selection: dict) -> dict:
    """Independently read and reconcile the full-year release statement columns."""
    text = (run_dir / '8-K_exhibit_99_1.txt').read_text()
    if re.search(r'(?im)^.{0,80}Consolidated Statements of OPERATIONS\s*\(unaudited\)\s*\n\s*Three Months Ended\s*\n\s*[A-Za-z]+\s+\d{1,2},\s*\n\s*Twelve Months Ended', text):
        return checked_twelve_month_release(text, facts, selection)
    sections = []
    five_column = bool(re.search(r'(?im)^CONDENSED CONSOLIDATED STATEMENTS OF OPERATIONS\s*[—–-]\s*UNAUDITED\s*$', text))
    for statement, count in (('OPERATIONS', 4), ('CASH FLOWS', 2)):
        if five_column:
            count = 5
            pattern = r'(?im)^CONDENSED CONSOLIDATED STATEMENTS OF ' + statement + r'\s*[—–-]\s*UNAUDITED\s*\n\s*\(In millions[^\n]*\)\s*\n\s*Fiscal Quarter Ended\s*\n\s*Fiscal Year Ended\s*\n'
        else:
            pattern = r'(?im)^CONDENSED CONSOLIDATED STATEMENTS OF ' + statement + r' \(Unaudited\)\s*\n\s*\(In millions[^\n]*\)\s*\n'
        heads = list(re.finditer(pattern, text))
        if len(heads) != 1:
            raise ValueError('annual release statement ambiguous')
        part = text[heads[0].end():]
        stop = re.search(r'(?im)^CONDENSED CONSOLIDATED STATEMENTS OF ', part)
        if stop:
            part = part[:stop.start()]
        if statement == 'OPERATIONS':
            segment = re.search(r'(?im)^Net sales by reportable segment\s*:', part)
            if segment:
                part = part[:segment.start()]
        if not five_column:
            marker = re.search(r'(?im)^Twelve Months Ended\s*$', part[:300])
            if not marker:
                raise ValueError('annual release period missing')
            part = part[marker.end():]
        dates = re.match(r'\s*((?:[A-Za-z]+\s+\d{1,2},\s*\n\s*\d{4}\s*\n\s*){' + str(count) + r'})', part)
        if not dates:
            raise ValueError('annual release columns missing')
        periods = [dt.datetime.strptime(f'{m} {d} {y}', '%B %d %Y').date()
                   for m, d, y in re.findall(r'([A-Za-z]+)\s+(\d{1,2}),\s*\n\s*(\d{4})', dates[1])]
        current, prior = periods[-2:]
        if five_column and (periods[0] != current or periods[2] != prior):
            raise ValueError('quarter and annual dates do not match')
        cutoff = dt.datetime.fromisoformat(selection['8-K']['accepted'].replace('Z', '+00:00')).date()
        if prior.isoformat() != facts['fiscal_year_end'] or not 350 <= (current-prior).days <= 380 or current > cutoff:
            raise ValueError('annual release periods do not match')
        sections.append((current, prior, part[dates.end():], count))
    if sections[0][:2] != sections[1][:2]:
        raise ValueError('annual statement periods differ')
    def read_row(section, label):
        matches = list(re.finditer(r'(?im)^' + label + r'\s*$', section[2]))
        if len(matches) != 1:
            raise ValueError('annual row ambiguous')
        numbers = []
        for line in section[2][matches[0].end():].splitlines():
            value = line.strip()
            if not value or value == '$' or (not numbers and re.fullmatch(r'\(\d\)', value)):
                continue
            if not re.fullmatch(r'\(?[\d,]+\)?', value):
                break
            numbers.append(int(value.strip('()').replace(',', '')) * (-1 if value.startswith('(') else 1) * 1_000_000)
            if len(numbers) == section[3]:
                break
        if len(numbers) != section[3]:
            raise ValueError('annual row incomplete')
        return numbers[-2:]
    actual = {'period_end': sections[0][0].isoformat(), 'prior_period_end': sections[0][1].isoformat(),
              'total_revenue': read_row(sections[0], r'Revenue' if five_column else r'Total net sales'),
              'cash_from_operations': read_row(sections[1], r'Net cash provided by operating activities' if five_column else r'Cash generated by operating activities'),
              'capex': [-x for x in read_row(sections[1], r'Purchases of property, plant and equipment' if five_column else r'Payments for acquisition of property, plant and equipment')],
              'stock_compensation': read_row(sections[1], r'Stock.based compensation' if five_column else r'Share.based compensation expense'),
              'net_income': read_row(sections[1], r'Net income'),
              'source': '8-K_exhibit_99_1.txt', 'period_kind': 'annual'}
    for key in ('total_revenue', 'cash_from_operations', 'capex', 'stock_compensation', 'net_income'):
        if actual[key][1] != facts['concepts'][key]['current']['val']:
            raise ValueError('annual release does not reconcile to annual filing')
    if any(min(actual[key]) <= 0 for key in ('total_revenue', 'capex', 'stock_compensation')):
        raise ValueError('annual release inputs invalid')
    return actual


def checked_twelve_month_release(text: str, facts: dict, selection: dict) -> dict:
    """Independently check matching twelve-month release statement columns."""
    sections = []
    for kind, count in (('OPERATIONS', 4), ('CASH FLOWS', 2)):
        heads = list(re.finditer(r'(?im)^.{0,80}Consolidated Statements of ' + kind + r'\s*\(unaudited\)\s*$', text))
        if len(heads) != 1: raise ValueError('release statement ambiguous')
        part = text[heads[0].end():]
        stop = re.search(r'(?im)^.{0,80}Consolidated Statements of ', part)
        if stop: part = part[:stop.start()]
        if kind == 'CASH FLOWS':
            end = re.search(r'(?im)^Supplemental Disclosure\s*$', part)
            if end: part = part[:end.start()]
        header = re.match(r'\s*(?:Three Months Ended\s*\n\s*[A-Za-z]+\s+\d{1,2},\s*\n\s*)?Twelve Months Ended\s*\n\s*([A-Za-z]+\s+\d{1,2}),\s*\n\s*((?:20\d{2}\s*\n\s*){2,4})\(in\s+millions[^\n]*\)', part, re.I)
        if not header: raise ValueError('release period missing')
        years = re.findall(r'20\d{2}', header[2])
        if len(years) != count or (count == 4 and years[:2] != years[2:]): raise ValueError('release columns invalid')
        current, prior = (dt.datetime.strptime(header[1] + ' ' + y, '%B %d %Y').date() for y in years[-2:])
        cutoff = dt.datetime.fromisoformat(selection['8-K']['accepted'].replace('Z', '+00:00')).date()
        if prior.isoformat() != facts['fiscal_year_end'] or not 350 <= (current-prior).days <= 380 or current > cutoff: raise ValueError('release dates invalid')
        sections.append((current, prior, part[header.end():], count))
    if sections[0][:2] != sections[1][:2]: raise ValueError('release periods differ')
    def row(section, label):
        matches = list(re.finditer(r'(?im)^' + label + r'\s*$', section[2]))
        if len(matches) != 1: raise ValueError('release row ambiguous')
        values = []
        for line in section[2][matches[0].end():].splitlines():
            token = line.strip().lstrip('$').strip()
            if not token: continue
            if not re.fullmatch(r'\(?[\d,]+\)?', token): break
            values.append(int(token.strip('()').replace(',', '')) * (-1 if token.startswith('(') else 1) * 1_000_000)
            if len(values) == section[3]: return values[-2:]
        raise ValueError('release row incomplete')
    actual = {'period_end':sections[0][0].isoformat(), 'prior_period_end':sections[0][1].isoformat(),
              'total_revenue':row(sections[0], r'Net revenue'),
              'cash_from_operations':row(sections[1], r'Net cash provided by \(used in\) operating activities'),
              'capex':[-x for x in row(sections[1], r'Purchases of property, equipment and technology')],
              'stock_compensation':row(sections[1], r'Share.based compensation'),
              'net_income':row(sections[1], r'Net income'), 'source':'8-K_exhibit_99_1.txt', 'period_kind':'annual'}
    for key in ('total_revenue','cash_from_operations','capex','stock_compensation','net_income'):
        if actual[key][1] != facts['concepts'][key]['current']['val']: raise ValueError('prior year differs from filing')
    if any(min(actual[k]) <= 0 for k in ('total_revenue','capex','stock_compensation')): raise ValueError('release inputs invalid')
    return actual


def checked_ascending_trailing_cashflows(run_dir: Path, facts: dict, selection: dict) -> dict:
    """Reconcile ascending release columns and trailing totals independently."""
    text = (run_dir / '8-K_exhibit_99_1.txt').read_text()
    sections = []
    for kind, count in (('OPERATIONS', 4), ('CASH FLOWS', 6)):
        heads = list(re.finditer(r'(?im)^Consolidated Statements of ' + kind + r'\s*\n\s*\(in millions[^\n]*\)\s*\n\s*\(unaudited\)\s*\n', text))
        if len(heads) != 1:
            raise ValueError('release statements ambiguous')
        part = text[heads[0].end():]
        pattern = (r'\s*Three Months Ended\s*\n\s*([A-Za-z]+\s+\d{1,2}),\s*\n\s*Nine Months Ended\s*\n\s*([A-Za-z]+\s+\d{1,2}),\s*\n'
                   + (r'\s*Twelve Months Ended\s*\n\s*([A-Za-z]+\s+\d{1,2}),\s*\n' if count == 6 else '')
                   + r'\s*((?:20\d{2}\s*\n\s*){' + str(count) + r'})')
        header = re.match(pattern, part, re.I)
        if not header:
            raise ValueError('release columns missing')
        days = [header[i] for i in range(1, 4 if count == 6 else 3)]
        years = [int(y) for y in re.findall(r'20\d{2}', header[4 if count == 6 else 3])]
        if len(set(days)) != 1 or len(years) != count or any(years[i:i+2] != years[:2] for i in range(0, count, 2)) or years[1] != years[0] + 1:
            raise ValueError('release periods mismatch')
        current = dt.datetime.strptime(days[0] + ' ' + str(years[1]), '%B %d %Y').date()
        prior = dt.datetime.strptime(days[0] + ' ' + str(years[0]), '%B %d %Y').date()
        cutoff = dt.datetime.fromisoformat(selection['8-K']['accepted'].replace('Z', '+00:00')).date()
        if current > cutoff or not 250 <= (current - dt.date.fromisoformat(facts['fiscal_year_end'])).days <= 290:
            raise ValueError('release period ineligible')
        body = part[header.end():]
        stop = re.search(r'(?im)^Consolidated Statements of ', body)
        if stop:
            body = body[:stop.start()]
        sections.append((current, prior, body, count))
    if sections[0][:2] != sections[1][:2]:
        raise ValueError('statement dates differ')
    def row(section, label):
        matches = list(re.finditer(r'(?im)^' + label + r'\s*$', section[2]))
        if len(matches) != 1:
            raise ValueError('release row ambiguous')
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
            raise ValueError('release row incomplete')
        return values
    sales = row(sections[0], r'Total net sales')
    cfo = row(sections[1], r'Net cash provided by \(used in\) operating activities')
    capex = [-n for n in row(sections[1], r'Purchases of property and equipment')]
    stock = row(sections[1], r'Stock.based compensation')
    if not str(facts['concepts']['capex']['tag']).endswith(('PaymentsToAcquireProductiveAssets', 'PaymentsToAcquirePropertyPlantAndEquipment')):
        raise ValueError('capital-spending definition differs')
    acc = selection['10-K']['accession']
    for key, values in (('cash_from_operations', cfo), ('capex', capex), ('stock_compensation', stock)):
        annual = facts['concepts'][key]['current']
        if annual.get('accn') != acc or annual.get('end') != facts['fiscal_year_end'] or annual['val'] + values[3] - values[2] != values[5] or min(values[2:]) <= 0:
            raise ValueError('trailing totals do not reconcile')
    return {'period_end': sections[0][0].isoformat(), 'prior_period_end': sections[0][1].isoformat(),
            'total_revenue': [sales[3], sales[2]], 'cash_from_operations': [cfo[3], cfo[2]],
            'capex': [capex[3], capex[2]], 'stock_compensation': [stock[3], stock[2]],
            'source': '8-K_exhibit_99_1.txt', 'period_kind': 'nine_month_ascending'}


def checked_interim_cashflows(run_dir: Path, facts: dict, selection: dict, evidence: dict) -> dict:
    """Check nine-month statement columns directly against the saved release."""
    text=(run_dir/'8-K_exhibit_99_1.txt').read_text(); sections=[]
    for kind in ('INCOME','CASH FLOWS'):
        header=r'(?im)^CONDENSED CONSOLIDATED STATEMENTS OF '+kind+r'\s*\n\s*\(In millions[^\n]*\)\s*\n\s*\(Unaudited\)\s*\n\s*Three Months Ended\s*\n\s*Nine Months Ended\s*\n'
        matches=list(re.finditer(header,text))
        if len(matches)!=1:raise ValueError('interim statement missing or ambiguous')
        start=matches[0].end(); chunk=text[start:start+400]
        cols=re.match(r'\s*((?:[A-Za-z]+\s+\d{1,2},\s*\n\s*){4})((?:\d{4}\s*\n\s*){4})',chunk)
        if not cols:raise ValueError('interim dates missing')
        days=re.findall(r'([A-Za-z]+\s+\d{1,2}),',cols[1]); years=re.findall(r'\d{4}',cols[2])
        current=dt.datetime.strptime(days[2]+' '+years[2],'%B %d %Y').date();previous=dt.datetime.strptime(days[3]+' '+years[3],'%B %d %Y').date()
        cutoff=dt.datetime.fromisoformat(selection['8-K']['accepted'].replace('Z','+00:00')).date()
        if current>cutoff or not 250 <= (current-dt.date.fromisoformat(facts['fiscal_year_end'])).days <= 290 or not 350 <= (current-previous).days <= 380:raise ValueError('interim periods invalid')
        body=text[start+cols.end():start+cols.end()+14000]
        stop=re.search(r'(?im)^CONDENSED CONSOLIDATED STATEMENTS? OF ',body)
        if stop:body=body[:stop.start()]
        if kind=='CASH FLOWS':
            stop=re.search(r'(?im)^Cash flows from financing activities:?\s*$',body)
            if stop:body=body[:stop.start()]
        sections.append((current,previous,body))
    if sections[0][:2]!=sections[1][:2]:raise ValueError('interim dates do not align')
    def row(body,label):
        found=list(re.finditer(r'(?im)^'+label+r'\s*$',body))
        if len(found)!=1:raise ValueError('interim row is ambiguous')
        amounts=[]
        for line in body[found[0].end():].splitlines():
            value=line.strip()
            if not value or value=='$':continue
            if not re.fullmatch(r'\(?[\d,]+\)?',value):break
            amounts.append(int(value.strip('()').replace(',',''))*(-1 if value.startswith('(') else 1)*1_000_000)
            if len(amounts)==4:break
        if len(amounts)!=4:raise ValueError('interim row incomplete')
        return amounts[2:]
    actual={'period_end':sections[0][0].isoformat(),'prior_period_end':sections[0][1].isoformat(),
            'total_revenue':row(sections[0][2],r'Revenue'),
            'cash_from_operations':row(sections[1][2],r'Net cash provided by operating activities'),
            'capex':[-v for v in row(sections[1][2],r'Purchases related to property and equipment and intangible assets')],
            'stock_compensation':row(sections[1][2],r'Stock.based compensation expense'),'source':'8-K_exhibit_99_1.txt'}
    if (evidence is not None and actual!=evidence) or min(actual['total_revenue']+actual['cash_from_operations']+actual['stock_compensation']+actual['capex'])<=0:raise ValueError('interim evidence mismatch')
    return actual


def owner_filing_row_supported(filing: str, key: str, reported_label: str, current: float, prior: float, current_year: int | None = None, prior_year: int | None = None) -> bool:
    """Match both annual amounts on one named filing row, allowing common labels."""
    patterns = {
        'total_revenue': r'(?:total\s+)?' + re.escape(reported_label or 'total revenue'),
        'cash_from_operations': r'(?:net cash (?:provided by|from)(?:\s*\(used in\))? (?:operating activities|operations)|cash generated by operating activities)',
        'capex': r'(?:(?:purchases? (?:of|related to)|payments? (?:to acquire|for(?: acquisition of)?)|additions to)\s*(?:property (?:and|&) equipment|property, plant and equipment|property, equipment and technology)(?: and intangible assets)?|capital expenditures)',
        'stock_compensation': r'(?:stock|share)[- ]based compensation(?: expense)?',
        'depreciation': r'(?:depreciation and amortization(?: of property and equipment and capitalized content costs, operating lease assets, and other)?|depreciation, amortization and accretion)',
        'net_income': r'(?:net income(?: \(loss\))?|(?:consolidated )?net (?:income|earnings) attributable to (?!non[ -]?controlling|minority)[^\n]{1,100})',
    }
    pattern = patterns[key]
    for scale in (1, 1000, 1_000_000, 1_000_000_000):
        a, b = current / scale, prior / scale
        if not a.is_integer() or not b.is_integer():
            continue
        aa, bb = re.escape(format(abs(int(a)), ',')), re.escape(format(abs(int(b)), ','))
        def token(value: str) -> str:
            # Capex may be parenthesized as an outflow. Other eligible inputs
            # are positive and must not match a parenthesized loss.
            positive = r'(?:\$\s*)?' + value
            return r'(?:\(\s*' + positive + r'\s*\)|' + positive + r')' if key == 'capex' else positive
        separator = r'(?:[ \t]*\n[ \t]*|[ \t]+)'
        if re.search(r'(?im)^' + pattern + separator + token(aa) + separator + token(bb) + r'(?=$|[ \t\r\n])', filing):
            return True
    # Some SEC statements list three annual columns in ascending order and
    # put parentheses and currency marks on their own lines. Restrict the
    # match to a named statement whose years agree with the selected facts.
    if current_year is not None and prior_year is not None and current_year == prior_year + 1:
        kind = r'OPERATIONS|INCOME' if key in ('total_revenue', 'net_income') else r'CASH FLOWS'
        for heading in re.finditer(r'(?im)^CONSOLIDATED STATEMENTS OF (?:'+kind+r')\s*$', filing):
            part=filing[heading.end():heading.end()+30000]
            head=re.search(r'(?is)^\s*\(in millions[^\n]*\)\s*\n\s*Year Ended [A-Za-z]+\s+\d{1,2},\s*\n\s*(\d{4})\s*\n\s*(\d{4})\s*\n\s*(\d{4})',part)
            if not head or [int(head[2]),int(head[3])] != [prior_year,current_year]: continue
            body=part[head.end():]
            stop=re.search(r'(?im)^CONSOLIDATED STATEMENTS OF ',body)
            if stop: body=body[:stop.start()]
            rows=list(re.finditer(r'(?im)^'+pattern+r'\s*$',body))
            if len(rows)!=1: continue
            tail=body[rows[0].end():]
            tokens=re.match(r'\s*((?:(?:\$|\(|\)|[\d,]+)\s*){3,15})',tail)
            if not tokens: continue
            numbers=[int(v.replace(',',''))*1_000_000 for v in re.findall(r'\d[\d,]*',tokens[1])]
            if len(numbers)==3 and numbers[1:]==[abs(prior),abs(current)]:
                if key != 'capex' and '(' in tokens[1]: continue
                return True
    return False


def checked_cost_of_equity(run_dir: Path, market: dict, premium: float) -> dict:
    """Independently recompute the dated historical-beta sensitivity."""
    evidence = json.loads((run_dir / 'discount_inputs.json').read_text())
    benchmark, treasury = evidence['benchmark'], evidence['treasury']
    selected = filing_time_close(run_dir, market)
    if (not selected or evidence.get('status') != 'available' or 'LSEG' not in str(market.get('source', '')) or benchmark.get('symbol') != 'SPY'
            or 'LSEG' not in str(benchmark.get('source', '')) or treasury.get('series') != 'DGS10'
            or treasury.get('source') != 'Federal Reserve via ALFRED'
            or isinstance(premium, bool) or not isinstance(premium, (int, float)) or not math.isfinite(premium) or not 0 < premium < .15):
        raise ValueError('discount sources invalid')
    cutoff = dt.date.fromisoformat(selected['date'])
    selection = json.loads((run_dir / '02_step_2_output.json').read_text())
    moment = dt.datetime.fromisoformat(str(selection['8-K']['accepted']).replace('Z', '+00:00'))
    if moment.tzinfo is not None:
        from zoneinfo import ZoneInfo
        moment = moment.astimezone(ZoneInfo('America/New_York')).replace(tzinfo=None)
    if treasury.get('vintage_date') != (moment.date() - dt.timedelta(days=1)).isoformat():
        raise ValueError('Treasury vintage is not prior to the filing date')
    from pandas.tseries.holiday import USFederalHolidayCalendar
    holidays = {day.date() for day in USFederalHolidayCalendar().holidays(start=cutoff-dt.timedelta(days=14), end=moment.date()+dt.timedelta(days=7))}
    def available(day):
        publication = day + dt.timedelta(days=1)
        while publication.weekday() >= 5 or publication in holidays:
            publication += dt.timedelta(days=1)
        return dt.datetime.combine(publication, dt.time(16, 15)) < moment
    def prices(rows):
        out = {}
        for row in rows:
            day = dt.date.fromisoformat(str(row['date']))
            if day > cutoff or day < cutoff - dt.timedelta(days=370):
                continue
            val = row['close']
            if day in out or isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val) or val <= 0:
                raise ValueError('invalid market history')
            out[day] = float(val)
        return out
    stocks, index = prices(market['rows']), prices(benchmark['rows'])
    dates = sorted(stocks.keys() & index.keys())
    if len(dates) < 61 or (cutoff - dates[-1]).days > 7:
        raise ValueError('insufficient market history')
    x, y = [], []
    for previous, current in zip(dates, dates[1:]):
        if (current - previous).days > 7:
            raise ValueError('market history has a gap')
        a, b = index[current] / index[previous] - 1, stocks[current] / stocks[previous] - 1
        if max(abs(a), abs(b)) > .4:
            raise ValueError('unadjusted price move needs review')
        x.append(a); y.append(b)
    xm, ym = sum(x) / len(x), sum(y) / len(y)
    variance = sum((v-xm)**2 for v in x)
    if variance <= 0:
        raise ValueError('benchmark variance missing')
    beta = sum((a-xm)*(b-ym) for a,b in zip(x,y)) / variance
    choices = []
    for row in treasury['observations']:
        day, val = dt.date.fromisoformat(str(row['date'])), row['yield_percent']
        if day <= cutoff and 0 <= (cutoff-day).days <= 7 and available(day) and isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val) and 0 < val < 20:
            choices.append((day, float(val)))
    if not choices or not math.isfinite(beta) or beta <= 0:
        raise ValueError('discount data unsuitable')
    day, value = max(choices)
    return {'method':'historical_capm', 'beta':beta, 'observations':len(x), 'benchmark':'SPY',
            'start':dates[0].isoformat(), 'end':dates[-1].isoformat(), 'risk_free_date':day.isoformat(),
            'risk_free_percent':value, 'equity_risk_premium':float(premium), 'cost_of_equity':value/100+beta*premium}


def independently_checked_owner(run_dir: Path, settings: dict, packet: dict, market: dict | None = None) -> tuple[set[float], list[str]]:
    """Reconstruct the equity cash-flow sensitivity without the production calculator."""
    try:
        facts = json.loads((run_dir/'facts.json').read_text())
        selection = json.loads((run_dir/'02_step_2_output.json').read_text())
        if '10-K' not in as_of_filing_forms(run_dir): raise ValueError('ineligible filing')
        acc = selection['10-K']['accession']; concepts = facts['concepts']; data = {}
        keys = ('total_revenue','cash_from_operations','capex','stock_compensation','net_income')
        for k in keys:
            source = packet['input_sources'][k]; saved = concepts.get(k) or {}
            if k == 'stock_compensation' and ((saved.get('current') or {}).get('val') is None) and source.get('tag') == 'filing:compensation_note_expense':
                filing = (run_dir/'10-K.txt').read_text(); revenue = concepts['total_revenue']; candidates = []
                dates = [dt.date.fromisoformat(revenue[p]['end']) for p in ('current', 'prior')]
                for h in re.finditer(r'(?im)^The following table summarizes the Company.s share.based compensation expense by award type for all plans:\s*$', filing):
                    part = filing[h.end():h.end()+2500]
                    header = re.match(r'\s*Fiscal Years Ended\s+([A-Za-z]+)\s+(\d{1,2}),\s*\n\s*\(Amounts in millions\)\s*\n\s*(\d{4})\s*\n\s*(\d{4})\s*\n\s*(\d{4})', part, re.I)
                    if not header or [int(header[3]), int(header[4])] != [d.year for d in dates]: continue
                    if (header[1].lower(), int(header[2])) != (dates[0].strftime('%B').lower(), dates[0].day): continue
                    rows = list(re.finditer(r'(?im)^Share.based compensation expense\s*\n\s*\$?\s*([\d,]+)\s*\n\s*\$?\s*([\d,]+)\s*\n', part))
                    if len(rows) == 1: candidates.append(tuple(int(rows[0][i].replace(',', '')) * 1_000_000 for i in (1, 2)))
                if len(candidates) != 1: raise ValueError('compensation note missing or ambiguous')
                saved = {'tag':'filing:compensation_note_expense'}
                for i, period in enumerate(('current', 'prior')):
                    saved[period] = {'val':candidates[0][i], 'start':revenue[period]['start'], 'end':revenue[period]['end'], 'accn':acc}
            if k=='stock_compensation' and ((saved.get('current') or {}).get('val') is None) and source.get('tag')=='filing:cash_flow_stock_compensation':
                filing=(run_dir/'10-K.txt').read_text(); revenue=concepts['total_revenue']; candidates=[]
                for h in re.finditer(r'(?im)^Consolidated Statements of Cash Flows\s*$',filing):
                    part=filing[h.end():h.end()+16000]; end=re.search(r'(?im)^Cash flows from investing activities:?\s*$',part)
                    if not end:continue
                    body=part[:end.start()];head=body[:1000];unit=re.search(r'(?i)\((?:amounts )?in (thousands|millions)[^\n]*\)',head)
                    if not unit:continue
                    dates=[dt.date.fromisoformat(revenue[p]['end']) for p in ('current','prior')]
                    def dp(d):return r'(?:'+d.strftime('%B')+'|'+d.strftime('%b')+r')\.?\s+'+str(d.day)+r',\s*'+str(d.year)
                    if not re.search(dp(dates[0])+r'.{0,160}'+dp(dates[1]),head,re.I|re.S):continue
                    rows=list(re.finditer(r'(?im)^(?:stock|share)[- ]based compensation(?: expense)?\s*\n\s*([\d,]+)\s*\n\s*([\d,]+)\s*(?:\n|$)',body))
                    if len(rows)==1:
                        scale=1000 if unit[1].lower()=='thousands' else 1_000_000
                        candidates.append(tuple(int(rows[0][i].replace(',',''))*scale for i in (1,2)))
                if len(candidates)!=1:raise ValueError('stock compensation source missing or ambiguous')
                saved={'tag':'filing:cash_flow_stock_compensation'}
                for i,p in enumerate(('current','prior')):
                    saved[p]={'val':candidates[0][i],'start':revenue[p]['start'],'end':revenue[p]['end'],'accn':acc}
            if source != {x:saved.get(x) for x in ('tag','current','prior')}:
                raise ValueError('source mismatch')
            for period, end in (('current', facts['fiscal_year_end']), ('prior', facts['prior_fiscal_year_end'])):
                item = saved[period]; v = item['val']
                if item.get('accn') != acc or item.get('end') != end or isinstance(v, bool) or not isinstance(v, (int,float)) or not math.isfinite(v):
                    raise ValueError('ineligible input')
                if not 350 <= (dt.date.fromisoformat(item['end'])-dt.date.fromisoformat(item['start'])).days+1 <= 380:
                    raise ValueError('nonannual input')
                data[k+'_'+period] = float(v)
        # Require the two amounts to appear together on a named filing row.
        # The period and accession checks above prevent mixing annual packets;
        # this additional check catches changes to the saved facts JSON.
        filing=(run_dir/'10-K.txt').read_text()
        for k in keys:
            if not owner_filing_row_supported(filing, k, str(concepts['total_revenue'].get('reported_label') or ''),
                                              data[k + '_current'], data[k + '_prior'],
                                              dt.date.fromisoformat(facts['fiscal_year_end']).year,
                                              dt.date.fromisoformat(facts['prior_fiscal_year_end']).year):
                raise ValueError('annual source row is not supported')
        if packet['inputs'] != data or packet['assumptions'] != settings['valuation']['forecast']:
            raise ValueError('input mismatch')
        if any(min(data[k+'_current'],data[k+'_prior']) < 0 for k in ('total_revenue','capex','stock_compensation')) or min(data['total_revenue_current'],data['total_revenue_prior'],data['net_income_current'],data['net_income_prior']) <= 0:
            raise ValueError('invalid annual input')
        shares = packet['shares']
        if shares not in filing_share_values(run_dir, as_of_filing_forms(run_dir)) or shares <= 0:
            raise ValueError('unsupported shares')
        cash = [data['cash_from_operations_'+p]-data['capex_'+p]-data['stock_compensation_'+p] for p in ('current','prior')]
        historical = data['total_revenue_current']/data['total_revenue_prior']-1
        try:
            if packet.get('anchor_method') != 'latest':
                raise ValueError('legacy forecast')
            interim=checked_release_annual_cashflows(run_dir,facts,selection)
        except (OSError,KeyError,TypeError,ValueError,OverflowError):
            try:
                if packet.get('anchor_method') != 'latest':
                    raise ValueError('legacy forecast')
                interim=checked_standard_cashflows(run_dir,facts,selection)
            except (OSError,KeyError,TypeError,ValueError,OverflowError):
                try:
                    interim=checked_ascending_trailing_cashflows(run_dir,facts,selection)
                except (OSError,KeyError,TypeError,ValueError,OverflowError):
                    try: interim=checked_interim_cashflows(run_dir,facts,selection,None)
                    except (OSError,KeyError,TypeError,ValueError,OverflowError):interim=None
        if packet.get('interim_evidence') != interim:raise ValueError('interim evidence mismatch')
        if interim:
            if interim.get('period_kind') == 'annual' and min(interim['net_income']) <= 0:
                raise ValueError('annual loss requires a recovery forecast')
            ttm={k:data[k+'_current']+interim[k][0]-interim[k][1] for k in ('total_revenue','cash_from_operations','capex','stock_compensation')}
            if min(ttm.values())<=0:raise ValueError('invalid trailing period')
            cash=[ttm['cash_from_operations']-ttm['capex']-ttm['stock_compensation'],cash[0]]
            if settings['valuation']['forecast'].get('normalize_capex'):
                annual_growth=data['total_revenue_current']/data['total_revenue_prior']-1
                period_growth=interim['total_revenue'][0]/interim['total_revenue'][1]-1
                historical=period_growth if interim.get('period_kind')=='annual' else (annual_growth+period_growth)/2
            else:
                historical=ttm['total_revenue']/data['total_revenue_current']-1
        normalized = bool(settings['valuation']['forecast'].get('normalize_capex', False))
        if (cash[0] <= 0 and not normalized) or (packet.get('anchor_method') != 'latest' and cash[1] <= 0):
            raise ValueError('nonpositive cash-flow anchor')
        anchor_method = packet.get('anchor_method', 'legacy_lower_average')
        if anchor_method not in ('latest', 'legacy_lower_average'):
            raise ValueError('unknown cash-flow anchor')
        base = cash[0] if anchor_method == 'latest' else min(cash[0],sum(cash)/2)
        guided = None
        try:
            g = json.loads((run_dir/'guidance_monitor.json').read_text()); text = ' '.join((run_dir/'8-K_exhibit_99_1.txt').read_text().split()); candidates=[]
            year = dt.datetime.fromisoformat(selection['8-K']['accepted'].replace('Z','+00:00')).year
            if g.get('current_accession') == selection['8-K']['accession']:
                for row in g.get('guidance_rows', []):
                    if row.get('source_file') != '8-K_exhibit_99_1.txt' or row.get('accession') != selection['8-K']['accession']: continue
                    if not re.fullmatch(r'(?:full[- ]year(?: of)? |fiscal )?'+str(year), str(row.get('period','')).strip(), re.I): continue
                    if not re.fullmatch(r'(?:net |total )?(?:revenue|revenues|sales)', str(row.get('metric','')).strip(), re.I): continue
                    target=str(row.get('target',''))
                    if ' '.join(target.split()) not in text: continue
                    m=re.fullmatch(r'\$\s*([\d,.]+)\s*(billion|million)\s+to\s+\$\s*([\d,.]+)\s*(billion|million)',target,re.I)
                    if not m: continue
                    scale={'million':1e6,'billion':1e9}; low=float(m[1].replace(',',''))*scale[m[2].lower()]; high=float(m[3].replace(',',''))*scale[m[4].lower()]
                    guidance_base = ttm['total_revenue'] if interim else data['total_revenue_current']
                    if 0 < low <= high and guidance_base > 0: candidates.append((low+high)/2/guidance_base-1)
            if len(candidates)==1: guided=candidates[0]
        except (OSError,KeyError,TypeError,ValueError,json.JSONDecodeError): pass
        guidance_kind = None
        if guided is None and settings['valuation']['forecast'].get('quarterly_guidance') and interim and interim.get('period_kind') not in ('annual','three_month'):
            try:
                current_end=dt.date.fromisoformat(interim['period_end'])
                annual_end=dt.date.fromisoformat(facts['fiscal_year_end'])
                if 250 <= (current_end-annual_end).days <= 290:
                    previous_quarter=data['total_revenue_current']-interim['total_revenue'][1]
                    fiscal_year=(concepts.get('total_revenue') or {}).get('current',{}).get('fy')
                    if isinstance(fiscal_year,bool) or not isinstance(fiscal_year,int): raise ValueError('fiscal year missing')
                    g=json.loads((run_dir/'guidance_monitor.json').read_text())
                    text=' '.join((run_dir/'8-K_exhibit_99_1.txt').read_text().split())
                    candidates=[]
                    if previous_quarter>0 and g.get('current_accession')==selection['8-K']['accession']:
                        for row in g.get('guidance_rows',[]):
                            if (row.get('source_file')!='8-K_exhibit_99_1.txt' or row.get('accession')!=selection['8-K']['accession']
                                    or not re.search(r'\b(?:fourth|4th)\s+quarter\b',str(row.get('period','')),re.I)
                                    or not re.search(r'\b'+str(fiscal_year+1)+r'\b',str(row.get('period','')))
                                    or not re.fullmatch(r'(?:net |total )?(?:revenue|revenues|sales)',str(row.get('metric','')).strip(),re.I)): continue
                            target=' '.join(str(row.get('target','')).split())
                            if target not in text: continue
                            point=re.fullmatch(r'\$\s*([\d,.]+)\s*(billion|million),?\s+plus or minus\s+[\d.]+%',target,re.I)
                            span=re.fullmatch(r'between\s+\$\s*([\d,.]+)\s*(billion|million)\s+and\s+\$\s*([\d,.]+)\s*(billion|million)',target,re.I)
                            scale={'million':1e6,'billion':1e9}
                            if point: amount=float(point[1].replace(',',''))*scale[point[2].lower()]
                            elif span:
                                low=float(span[1].replace(',',''))*scale[span[2].lower()]; high=float(span[3].replace(',',''))*scale[span[4].lower()]
                                if not 0<low<=high: continue
                                amount=(low+high)/2
                            else: continue
                            candidates.append(amount/previous_quarter-1)
                    if len(candidates)==1 and math.isfinite(candidates[0]) and candidates[0]>-1:
                        guided=candidates[0]; guidance_kind='quarterly_yoy'
            except (OSError,KeyError,TypeError,ValueError,ZeroDivisionError,json.JSONDecodeError):
                pass
        if packet.get('guidance_kind') != guidance_kind: raise ValueError('guidance type mismatch')
        if guided is not None and (not math.isfinite(guided) or guided<=-1 or (guidance_kind is None and not -.5 <= guided <= .5)): raise ValueError('invalid guidance')
        config=settings['valuation']['forecast']; growth_cap=None if normalized else .25
        if guided is not None and guidance_kind=='quarterly_yoy' and config.get('quarterly_run_rate'):
            prior_quarter=data['total_revenue_current']-interim['total_revenue'][1]
            if prior_quarter<=0: raise ValueError('invalid guidance comparison')
            annual_proxy=4*prior_quarter*guided/ttm['total_revenue']
            trailing_growth=ttm['total_revenue']/data['total_revenue_current']-1
            if packet.get('guidance_annual_proxy') != annual_proxy: raise ValueError('annual proxy differs')
            initial=(annual_proxy+trailing_growth)/2
            if initial<=-1: raise ValueError('invalid annual growth')
        else:
            if packet.get('guidance_annual_proxy') is not None: raise ValueError('unexpected annual proxy')
            initial=(guided+historical)/2 if guided is not None and guidance_kind=='quarterly_yoy' else guided if guided is not None else historical
        if not normalized: initial=max(-.10,min(growth_cap,initial))
        terminal=float(config['terminal_growth']); rate=float(config['discount_rate']); spread=float(config['discount_spread']); years=int(config['forecast_years'])
        discount = packet.get('discount_evidence')
        if discount is not None:
            expected = checked_cost_of_equity(run_dir, market or {}, settings['valuation'].get('equity_risk_premium', .05))
            weight = settings['valuation'].get('beta_adjustment_weight', 0)
            if isinstance(weight, bool) or not isinstance(weight, (int, float)) or not math.isfinite(weight) or not 0 <= weight <= 1:
                raise ValueError('invalid beta adjustment weight')
            if weight:
                adjusted = (1-weight)*expected['beta'] + weight
                expected['beta_adjustment_weight'] = weight
                expected['adjusted_beta'] = adjusted
                expected['cost_of_equity'] = expected['risk_free_percent']/100 + adjusted*expected['equity_risk_premium']
            if set(discount) != set(expected):
                raise ValueError('discount evidence differs')
            for key, value in expected.items():
                actual = discount[key]
                if isinstance(value, (int, float)):
                    if isinstance(actual, bool) or not isinstance(actual, (int, float)) or not math.isfinite(actual) or abs(actual-value) > max(1e-8, abs(value)*1e-10):
                        raise ValueError('discount estimate differs')
                elif actual != value:
                    raise ValueError('discount evidence differs')
            rate = expected['cost_of_equity']
        if not 2 <= years <= 20 or not 0 <= terminal < min(rate-spread, rate-.01) or spread < 0: raise ValueError('invalid assumptions')
        def close(a,b): return isinstance(a,(int,float)) and math.isfinite(a) and abs(a-b)<=max(1e-5,abs(b)*1e-10)
        for key,expected in (('base_cash',base),('historical_growth',historical),('initial_growth',initial)):
            if not close(packet[key],expected): raise ValueError('basis mismatch')
        if packet.get('guidance_growth') != guided: raise ValueError('guidance mismatch')
        supported=set(data.values()) | {initial*100, rate*100, terminal*100}
        if guided is not None: supported.add(guided*100)
        if discount is not None:
            supported.update((discount['beta'], discount['observations'], discount['risk_free_percent'], discount['equity_risk_premium']*100))
            if discount.get('beta_adjustment_weight'):
                supported.update((discount['beta_adjustment_weight']*100, discount['adjusted_beta']))
        supported |= {v/1_000_000 for v in data.values()} | {v/1_000_000_000 for v in data.values()}
        current_revenue = ttm['total_revenue'] if interim else data['total_revenue_current']
        current_cfo = ttm['cash_from_operations'] if interim else data['cash_from_operations_current']
        current_capex = ttm['capex'] if interim else data['capex_current']
        current_stock = ttm['stock_compensation'] if interim else data['stock_compensation_current']
        prior_revenue = data['total_revenue_current'] if interim else data['total_revenue_prior']
        prior_capex = data['capex_current'] if interim else data['capex_prior']
        current_ratio, prior_ratio = current_capex/current_revenue, prior_capex/prior_revenue
        earlier_ratio = data['capex_prior']/data['total_revenue_prior']
        targets = ({'low':max(current_ratio,prior_ratio), 'base':(prior_ratio+earlier_ratio)/2, 'high':min(current_ratio,prior_ratio,earlier_ratio)} if interim else
                   {'low':max(current_ratio,prior_ratio), 'base':(current_ratio+prior_ratio)/2, 'high':min(current_ratio,prior_ratio)})
        if config.get('terminal_reinvestment'):
            targets['low'] = max(prior_ratio,(current_ratio+prior_ratio)/2)
        terminal_capex = None
        dep = concepts.get('depreciation') or {}
        source_dep = packet.get('input_sources', {}).get('depreciation') or {}
        if ((dep.get('current') or {}).get('val') is None and source_dep.get('tag') == 'filing:cash_flow_depreciation'):
            revenue_source = concepts['total_revenue']; dates = [dt.date.fromisoformat(revenue_source[p]['end']) for p in ('current', 'prior')]
            candidates = []
            for heading in re.finditer(r'(?im)^Consolidated Statements of Cash Flows\s*$', filing):
                part = filing[heading.end():heading.end()+18000]
                stop = re.search(r'(?im)^(?:cash flows from investing activities|investing activities)\s*:?\s*$', part)
                if not stop: continue
                body = part[:stop.start()]; head = ' '.join(body[:600].split())
                if not re.search(r'(?i)\bin millions\b', head): continue
                if not re.search(r'\b'+dates[0].strftime('%B')+r'\s+'+str(dates[0].day)+r'\s*,?', head, re.I): continue
                header_years = re.findall(r'\b20\d{2}\b', head)
                if len(header_years) < 2 or list(map(int, header_years[:2])) != [d.year for d in dates]: continue
                rows = list(re.finditer(r'(?im)^Depreciation and amortization\s*\n\s*\$?\s*([\d,]+)\s*\n\s*\$?\s*([\d,]+)\s*(?:\n|$)', body))
                if len(rows) == 1: candidates.append(tuple(int(rows[0][i].replace(',', ''))*1_000_000 for i in (1, 2)))
            if len(candidates) != 1: raise ValueError('annual depreciation row ambiguous')
            dep = {'tag':'filing:cash_flow_depreciation'}
            for i, period in enumerate(('current', 'prior')):
                dep[period] = {'val':candidates[0][i], 'start':revenue_source[period]['start'], 'end':revenue_source[period]['end'], 'accn':acc}
        dc, dp = dep.get('current') or {}, dep.get('prior') or {}
        if normalized and config.get('terminal_reinvestment'):
            amount, old = dc.get('val'), dp.get('val')
            if (isinstance(amount,(int,float)) and not isinstance(amount,bool) and math.isfinite(amount) and amount>=0
                    and isinstance(old,(int,float)) and not isinstance(old,bool) and math.isfinite(old) and old>=0
                    and dc.get('end')==facts.get('fiscal_year_end') and dp.get('end')==facts.get('prior_fiscal_year_end')
                    and dc.get('accn')==acc and dp.get('accn')==acc):
                investment=float(config['reinvestment_rate'])
                if not math.isfinite(investment) or investment<0:
                    raise ValueError('invalid terminal investment')
                source = packet.get('input_sources',{}).get('depreciation')
                if source != {x:dep.get(x) for x in ('tag','current','prior')}:
                    raise ValueError('depreciation source mismatch')
                if not owner_filing_row_supported(filing,'depreciation','',amount,old,
                        dt.date.fromisoformat(facts['fiscal_year_end']).year,
                        dt.date.fromisoformat(facts['prior_fiscal_year_end']).year):
                    raise ValueError('depreciation row unsupported')
                terminal_capex=amount/data['total_revenue_current']+terminal*investment
                expected={'depreciation':amount,'annual_revenue':data['total_revenue_current'],
                          'growth_reinvestment_per_revenue':investment,'ratio':terminal_capex}
                if packet.get('terminal_capex_basis') != expected:
                    raise ValueError('terminal investment basis mismatch')
                supported.update((terminal_capex*100,min(targets['base'],terminal_capex)*100,investment,amount,amount/1e9))
        if terminal_capex is None and packet.get('terminal_capex_basis') is not None:
            raise ValueError('unexpected terminal investment basis')
        previous_revenue=data['total_revenue_current'] if interim else data['total_revenue_prior']
        previous_cash=(data['cash_from_operations_current']-data['stock_compensation_current'] if interim else data['cash_from_operations_prior']-data['stock_compensation_prior'])
        gross_margin=(current_cfo-current_stock)/current_revenue
        increment=current_revenue-previous_revenue
        incremental_margin=(current_cfo-current_stock-previous_cash)/increment if increment > 0 else gross_margin
        incremental_margin=max(0.,min(1.,incremental_margin))
        cash_targets={'low':min(gross_margin,incremental_margin),'base':(gross_margin+incremental_margin)/2,'high':max(gross_margin,incremental_margin)}
        if normalized and packet.get('capex_normalization') != {'current_ratio':current_ratio, 'prior_ratio':prior_ratio, 'targets':targets}:
            raise ValueError('capital spending assumptions differ')
        if normalized and packet.get('cash_conversion') != {'current_margin':gross_margin,'incremental_margin':incremental_margin,'targets':cash_targets}:
            raise ValueError('cash-conversion assumptions differ')
        if normalized:
            supported.update((years, current_ratio*100, prior_ratio*100, targets['base']*100,
                              gross_margin*100, incremental_margin*100, cash_targets['base']*100))
        def verify_case(case,growth,discount,target=None,cash_target=None,allow_distress=False):
            flow=base; pv=0.
            revenue=current_revenue
            if not close(case['discount_rate'],discount) or len(case['rows'])!=years: raise ValueError('scenario mismatch')
            for i,row in enumerate(case['rows']):
                gr=terminal+(growth-terminal)*(.5**(i/2)) if normalized else growth+(terminal-growth)*i/(years-1)
                if normalized:
                    revenue*=1+gr
                    ratio=current_ratio+(target-current_ratio)*min(1.,i/4)
                    if terminal_capex is not None and i>=4:
                        ratio+=(min(target,terminal_capex)-target)*min(1.,(i-4)/max(1,years-5))
                    gross_cash=current_cfo-current_stock+(revenue-current_revenue)*cash_target
                    flow=gross_cash-revenue*ratio
                else:
                    flow*=1+gr
                pv+=flow/(1+discount)**(i+1)
                if row.get('year')!=i+1 or not close(row['growth'],gr) or not close(row['cash_flow'],flow): raise ValueError('row mismatch')
            consistent = normalized and bool(config.get('terminal_growth_consistency'))
            if normalized and flow <= 0 and allow_distress and not consistent:
                if case.get('distress_zero') is not True or not close(case['terminal_present_value'],0) or not close(case['per_share'],0):
                    raise ValueError('invalid distress assumption')
                supported.update((0.,discount*100))
                return 0.
            if consistent:
                fixed=current_cfo-current_stock-current_revenue*cash_target
                variable=revenue*(1+terminal)*(cash_target-ratio)
                tv=(fixed/discount+variable/(discount-terminal))/(1+discount)**years
                if (tv <= 0 or pv+tv <= 0) and allow_distress:
                    if case.get('distress_zero') is not True or not close(case['terminal_present_value'],0) or not close(case['per_share'],0):
                        raise ValueError('invalid distress assumption')
                    supported.update((0.,discount*100)); return 0.
                if tv <= 0 or pv+tv <= 0: raise ValueError('invalid continuation')
            else:
                if normalized and flow <= 0: raise ValueError('unsupported terminal cash flow')
                tv=flow*(1+terminal)/(discount-terminal)/(1+discount)**years
            if case.get('distress_zero'): raise ValueError('unexpected distress assumption')
            per=(pv+tv)/shares
            if not close(case['terminal_present_value'],tv) or not close(case['per_share'],per): raise ValueError('value mismatch')
            supported.update((per,discount*100)); return per
        for label,offset,dr,output in (('low',-.03,spread,'low'),('base',0,0,'mid'),('high',.03,-spread,'high')):
            scenario_growth = max(-.99,initial+offset) if normalized else max(-.10,min(growth_cap,initial+offset))
            value=verify_case(packet['scenarios'][label],scenario_growth,rate+dr,targets[label],cash_targets[label],label=='low')
            if not close(packet[output],value): raise ValueError('range mismatch')
        for label,dr in (('lower_rate',-.01),('higher_rate',.01)):
            verify_case(packet['discount_sensitivity'][label],initial,rate+dr,targets['base'],cash_targets['base'])
        if 'reinvestment_stress' in packet:
            stress = packet['reinvestment_stress']
            current_revenue = ttm['total_revenue'] if interim else data['total_revenue_current']
            current_cfo = ttm['cash_from_operations'] if interim else data['cash_from_operations_current']
            current_capex = ttm['capex'] if interim else data['capex_current']
            current_stock = ttm['stock_compensation'] if interim else data['stock_compensation_current']
            prior_revenue = data['total_revenue_current'] if interim else data['total_revenue_prior']
            prior_capex = data['capex_current'] if interim else data['capex_prior']
            stress_capex = min(current_capex, current_revenue * prior_capex / prior_revenue)
            stress_cash = current_cfo - stress_capex - current_stock
            stress_growth = max(.10, min(.25, historical + .05))
            stress_years, stress_rate = max(10, years), rate - spread
            if stress_cash <= 0:
                raise ValueError('stress cash flow is not positive')
            flow, pv = stress_cash, 0.
            for i in range(stress_years):
                growth = stress_growth + (terminal - stress_growth) * i / (stress_years - 1)
                flow *= 1 + growth
                pv += flow / (1 + stress_rate) ** (i + 1)
            tv = flow * (1 + terminal) / (stress_rate - terminal) / (1 + stress_rate) ** stress_years
            expected_stress = {'cash_anchor': stress_cash, 'capex_anchor': stress_capex, 'growth': stress_growth,
                               'years': stress_years, 'discount_rate': stress_rate, 'per_share': (pv + tv) / shares}
            if stress_growth <= initial or expected_stress['per_share'] <= packet['high']:
                raise ValueError('favorable stress does not exceed the base growth and bull value')
            if set(stress) != set(expected_stress) or any(not close(stress[key], val) for key, val in expected_stress.items()):
                raise ValueError('reinvestment stress does not recompute')
            supported.update((stress_years, stress_growth * 100, stress_rate * 100, expected_stress['per_share']))
        if 'implied_initial_cash_growth' in packet:
            selected = filing_time_close(run_dir, market or {})
            growth = packet['implied_initial_cash_growth']
            if not selected or not isinstance(growth, (int, float)) or isinstance(growth, bool) or not math.isfinite(growth) or not -.9 <= growth <= 2:
                raise ValueError('invalid reverse-model input')
            flow, pv = base, 0.
            revenue=current_revenue
            for i in range(years):
                gr = terminal+(growth-terminal)*(.5**(i/2)) if normalized else growth+(terminal-growth)*i/(years-1)
                if normalized:
                    revenue *= 1+gr
                    ratio=current_ratio+(targets['base']-current_ratio)*min(1.,i/4)
                    if terminal_capex is not None and i>=4:
                        ratio+=(min(targets['base'],terminal_capex)-targets['base'])*min(1.,(i-4)/max(1,years-5))
                    gross_cash=current_cfo-current_stock+(revenue-current_revenue)*cash_targets['base']
                    flow=gross_cash-revenue*ratio
                else:
                    flow *= 1+gr
                pv += flow / (1 + rate) ** (i + 1)
            if normalized and config.get('terminal_growth_consistency'):
                fixed=current_cfo-current_stock-current_revenue*cash_targets['base']
                variable=revenue*(1+terminal)*(cash_targets['base']-ratio)
                tv=(fixed/rate+variable/(rate-terminal))/(1+rate)**years
            else:
                tv=flow*(1+terminal)/(rate-terminal)/(1+rate)**years
            value = (pv+tv)/shares
            if not close(value, selected['close']):
                raise ValueError('reverse-model result differs')
            supported.add(growth * 100)
        supported.add(packet['scenarios']['base']['terminal_present_value']/(packet['mid']*shares)*100)
        selected = filing_time_close(run_dir, market or {})
        if selected:
            supported.update((packet[k]/selected['close']-1)*100 for k in ('low', 'mid', 'high'))
        return supported, []
    except (OSError,KeyError,TypeError,ValueError,OverflowError,ZeroDivisionError):
        return set(), ['refused: owner-earnings sources, assumptions or calculations are invalid']


def independently_checked_forecast(run_dir: Path, settings: dict, market: dict | None = None) -> tuple[set[float], list[str]]:
    """Recalculate each scenario from saved facts without using the model output."""
    packet_path = run_dir / "forecast_valuation.json"
    if not packet_path.exists():
        return set(), ["refused: forecast packet is missing"]
    packet = json.loads(packet_path.read_text())
    if packet.get('model') == 'owner_earnings_scenarios':
        return independently_checked_owner(run_dir, settings, packet, market)
    if settings.get('valuation', {}).get('component_scenarios') is not None or settings.get('valuation', {}).get('automatic_component_scenarios'):
        return independently_checked_component(run_dir, settings, market, packet)
    saved_facts = json.loads((run_dir / "facts.json").read_text())
    facts = saved_facts.get("concepts", {})
    for key, source in packet.get("input_sources", {}).items():
        entry = facts.get(key) or {}
        if source != {"tag": entry.get("tag"), "current": entry.get("current"), "prior": entry.get("prior")}:
            return set(), ["refused: forecast source record differs from saved facts"]
    def get(key, period="current"):
        return ((facts.get(key) or {}).get(period) or {}).get("val")
    names = ("total_revenue", "operating_income", "depreciation", "capex", "stock_compensation", "cash_and_equivalents", "marketable_securities", "long_term_debt", "current_debt", "short_term_debt")
    vals = {k: get(k) for k in names}; prior = get("total_revenue", "prior")
    equity_method = get("equity_method_investments")
    if isinstance(equity_method, (int, float)) and not isinstance(equity_method, bool) and equity_method != 0:
        return (set(), [] if packet.get("status") == "not computed" else ["refused: equity-method investments require a separately sourced valuation"])
    saved_shares = packet.get("inputs", {}).get("shares")
    safe_forms = as_of_filing_forms(run_dir)
    share_candidates = filing_share_values(run_dir, safe_forms)
    required = tuple(k for k in names if k != 'stock_compensation')
    stock = vals['stock_compensation']
    eligible = ("10-K" in safe_forms) and (all(isinstance(vals[k], (int, float)) and not isinstance(vals[k], bool) and math.isfinite(vals[k]) for k in required)
                and (stock is None or (isinstance(stock, (int, float)) and not isinstance(stock, bool) and math.isfinite(stock) and stock >= 0))
                and isinstance(prior, (int, float)) and prior > 0 and vals.get("total_revenue", 0) > 0
                and isinstance(saved_shares, (int, float)) and saved_shares in share_candidates
                and all(vals[k] >= 0 for k in ("depreciation", "capex", "cash_and_equivalents", "marketable_securities", "long_term_debt", "current_debt", "short_term_debt"))
                and not any("convertible" in str((facts.get(k) or {}).get("tag", "")).lower() for k in ("long_term_debt", "current_debt", "short_term_debt")))
    if not eligible:
        return (set(), [] if packet.get("status") == "not computed" else ["refused: forecast packet has unsupported or missing inputs"])
    investment_tag = str((facts.get("marketable_securities") or {}).get("tag") or "").split(":")[-1]
    if investment_tag and investment_tag not in {"OtherShortTermInvestments", "AvailableForSaleSecuritiesDebtSecuritiesCurrent", "ShortTermInvestments"}:
        return (set(), [] if packet.get("status") == "not computed" else ["refused: forecast investment balance may overlap cash"])
    selected = json.loads((run_dir / "02_step_2_output.json").read_text())
    annual_accession = (selected.get("10-K") or {}).get("accession")
    if not annual_accession or any(((facts.get(k) or {}).get("current") or {}).get("accn") != annual_accession for k in required) or ((facts.get("total_revenue") or {}).get("prior") or {}).get("accn") != annual_accession:
        return (set(), [] if packet.get("status") == "not computed" else ["refused: forecast annual facts do not match selected filing"])
    fiscal_end = saved_facts.get("fiscal_year_end")
    if fiscal_end and any(((facts.get(k) or {}).get("current") or {}).get("end") != fiscal_end for k in ("cash_and_equivalents", "marketable_securities", "long_term_debt", "current_debt", "short_term_debt")):
        return (set(), [] if packet.get("status") == "not computed" else ["refused: forecast balance-sheet periods differ"])
    try:
        c = settings["valuation"]["forecast"]
        if packet.get("assumptions") != c or any(packet.get("inputs", {}).get(k) != v for k, v in vals.items()) or packet.get("inputs", {}).get("prior_revenue") != prior:
            return set(), ["refused: forecast packet inputs or assumptions differ from saved facts and settings"]
        r, terminal, tax = (float(c[k]) for k in ("discount_rate", "terminal_growth", "tax_rate"))
        investment, cap, n = float(c["reinvestment_rate"]), float(c["growth_cap"]), int(c["forecast_years"])
        # Future stock compensation remains an operating expense, so do not
        # apply a second forecast-share dilution for those future grants.
        dilution = 0.0
        if r <= terminal or r <= 0 or not 0 <= tax <= 1 or dilution < 0 or investment < 0 or n < 2 or n > 20:
            raise ValueError("invalid assumptions")
        rev = vals['total_revenue']
        if packet.get('cash_margin_basis') == 'net_capex_allocation_v1':
            residual = max(0., vals['capex'] - vals['depreciation'] - max(0., rev - prior) * investment)
            if not isinstance(packet.get('residual_net_capex'), (int, float)) or abs(packet['residual_net_capex'] - residual) > max(.00001, abs(residual) * 1e-10):
                raise ValueError('net capital allocation differs')
            margin = (vals['operating_income'] - max(0, vals['operating_income']) * tax - residual) / rev
        elif packet.get('cash_margin_basis') is None:
            margin = (vals['operating_income'] - max(0, vals['operating_income']) * tax + vals['depreciation'] - vals['capex']) / rev
        else:
            raise ValueError('unknown cash margin basis')
        if margin <= 0:
            return (set(), [] if packet.get('status') == 'not computed' else ['refused: forecast requires a recovery model'])
        net = vals['cash_and_equivalents'] + vals['marketable_securities'] - vals['long_term_debt'] - vals['current_debt'] - vals['short_term_debt']
        initial = min(cap, max(-.2, rev / prior - 1))
        results = []
        base_margin_multiplier = None
        for label, factor in (("growth_downside", .5), ("base", 1.), ("growth_upside", 1.3)):
            base_discount = float(c["discount_rate"])
            spread = float(c.get("discount_spread", 0))
            r = base_discount + (spread if label == "growth_downside" else -spread if label == "growth_upside" else 0)
            if r <= terminal or r <= 0 or spread < 0 or packet.get("scenarios", {}).get(label, {}).get("discount_rate") != r:
                return set(), ["refused: invalid forecast scenario discount rate"]
            stored_rows = packet.get("scenarios", {}).get(label, {}).get("rows", [])
            if len(stored_rows) != n:
                return set(), ["refused: forecast scenario rows are missing"]
            growth = max(-.2, min(cap, initial * factor)); current = rev; pv = net / saved_shares
            margin_multiplier = 0.0
            for i in range(n):
                g = growth + (terminal - growth) * i / (n - 1)
                next_rev = current * (1 + g)
                flow = next_rev * margin - max(0, next_rev - current) * investment
                pv_share = flow / ((1 + r) * (1 + dilution)) ** (i + 1) / saved_shares
                expected_row = {"year": i + 1, "growth": g, "revenue": next_rev,
                                "reinvestment": max(0, next_rev - current) * investment,
                                "cash_flow": flow, "shares": saved_shares * (1 + dilution) ** (i + 1), "pv_per_share": pv_share}
                if any(not isinstance(stored_rows[i].get(k), (int, float)) or not math.isfinite(stored_rows[i][k]) or abs(stored_rows[i][k] - v) > max(.00001, abs(v) * 1e-10) for k, v in expected_row.items()):
                    return set(), ["refused: forecast scenario row does not match independent calculation"]
                pv += pv_share
                margin_multiplier += next_rev / ((1 + r) * (1 + dilution)) ** (i + 1) / saved_shares
                current = next_rev
            next_rev = current * (1 + terminal)
            flow = next_rev * margin - max(0, next_rev - current) * investment
            if flow <= 0:
                return (set(), [] if packet.get('status') == 'not computed' else ['refused: forecast terminal cash flow is not positive'])
            terminal_pv = flow / ((1 + r) * (1 + dilution) - 1 - terminal) / (((1 + r) * (1 + dilution)) ** n) / saved_shares
            pv += terminal_pv
            margin_multiplier += next_rev / ((1 + r) * (1 + dilution) - 1 - terminal) / (((1 + r) * (1 + dilution)) ** n) / saved_shares
            if label == "base":
                base_margin_multiplier = margin_multiplier
            stored_scenario = packet["scenarios"][label]
            for key, expected_value in (("terminal_pv_per_share", terminal_pv), ("equity_per_share", pv)):
                actual = stored_scenario.get(key)
                if not isinstance(actual, (int, float)) or not math.isfinite(actual) or abs(actual - expected_value) > max(.00001, abs(expected_value) * 1e-10):
                    return set(), ["refused: forecast scenario result does not match independent calculation"]
            results.append(pv)
        expected = {"low": min(results), "mid": results[1], "high": max(results)}
        if packet.get('status') != 'computed' or any(not math.isfinite(float(packet.get(k, float('nan')))) or abs(float(packet.get(k, float('nan'))) - v) > .00001 for k,v in expected.items()):
            return set(), ["refused: forecast packet does not match independent calculation"]
        supported = set(expected.values())
        if "implied_cash_margin" in packet:
            if not market:
                return set(), ["refused: forecast reverse check lacks market evidence"]
            selected = filing_time_close(run_dir, market) or {}
            price = selected.get("close")
            if not isinstance(price, (int, float)) or price <= 0 or packet.get("reference_price") != price or not base_margin_multiplier:
                return set(), ["refused: forecast reverse-check price is unsupported"]
            implied = margin + (price - results[1]) / base_margin_multiplier
            saved = packet.get("implied_cash_margin")
            if not isinstance(saved, (int, float)) or not math.isfinite(saved) or abs(saved-implied) > 1e-8:
                return set(), ["refused: forecast reverse-check margin does not recompute"]
            supported.add(implied * 100)
        return supported, []
    except (KeyError, ValueError, TypeError, ZeroDivisionError, OverflowError):
        return set(), ["refused: forecast inputs or assumptions are invalid"]


def independently_checked_component(run_dir: Path, settings: dict, market: dict | None, packet: dict) -> tuple[set[float], list[str]]:
    """Check the component model from saved facts and settings, without its calculator."""
    if packet.get('status') == 'not computed':
        return set(), []
    import importlib.util
    spec = importlib.util.spec_from_file_location('independent_component_dcf', Path(__file__).with_name('verify_component_dcf.py'))
    checker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checker)
    try:
        facts = json.loads((run_dir / 'facts.json').read_text())
        concepts = facts['concepts']
        selection = json.loads((run_dir / '02_step_2_output.json').read_text())
        accn = selection['10-K']['accession']
        if '10-K' not in as_of_filing_forms(run_dir):
            raise ValueError('annual filing is not eligible')
        automatic = bool(settings['valuation'].get('automatic_component_scenarios')) and settings['valuation'].get('component_scenarios') is None
        if automatic and ((concepts.get('equity_method_investments') or {}).get('current') or {}).get('val'):
            text = (run_dir / '10-K.txt').read_text(errors='replace')
            blocks = re.findall(r'table presents the difference between calculated fair value[^\n]*publicly traded[^\n]*equity method\s*\(in millions\):\s*([A-Za-z]+\s+\d{1,2},\s+\d{4})\s*Fair Value\s*Carrying Value\s*Difference((?:(?!\nTotal\s*\n).){0,4000})\nTotal\s*\n\$?\s*([\d,]+)\s*\n\$?\s*([\d,]+)\s*\n\$?\s*([\d,]+)', text, re.I | re.S)
            if len(blocks) != 1:
                raise ValueError('public investment table missing or ambiguous')
            date, _, fair, book, diff = blocks[0]
            end = dt.datetime.strptime(date, '%B %d, %Y').date().isoformat()
            fair, book, diff = (int(s.replace(',', '')) * 1_000_000 for s in (fair, book, diff))
            equity = concepts['equity_method_investments']['current']
            if end != facts.get('fiscal_year_end') or fair-book != diff or book > equity['val'] or equity.get('accn') != accn:
                raise ValueError('public investment table not aligned')
            for key, label, amount in (('public_equity_method_fair_value', 'Public equity-method fair value', fair), ('public_equity_method_carrying_value', 'Public equity-method carrying value', book)):
                concepts[key] = {'label': label, 'tag': 'filing:equity_method_public_total', 'current': {'val':amount,'end':end,'accn':accn}, 'prior':None}
        names = ('total_revenue', 'operating_income', 'depreciation', 'capex',
                 'cash_and_equivalents', 'marketable_securities', 'long_term_debt', 'current_debt', 'short_term_debt', 'equity_method_investments')
        def fact(k):
            entry = concepts[k]['current']
            if entry.get('accn') != accn or not isinstance(entry.get('val'), (int, float)) or isinstance(entry['val'], bool) or not math.isfinite(entry['val']):
                raise ValueError('missing or ineligible fact')
            return entry['val']
        v = {k: fact(k) for k in names}
        public_book = fact('public_equity_method_carrying_value') if v['equity_method_investments'] else 0
        public_fair = fact('public_equity_method_fair_value') if v['equity_method_investments'] else 0
        if v['equity_method_investments'] < public_book or min(public_book, public_fair, *[v[k] for k in names[2:]]) < 0:
            raise ValueError('invalid balance')
        prior = concepts['total_revenue']['prior']
        if prior.get('accn') != accn or not isinstance(prior.get('val'), (int, float)) or prior['val'] <= 0:
            raise ValueError('invalid prior revenue')
        if any('convertible' in str(concepts[k].get('tag', '')).lower() for k in ('long_term_debt','current_debt','short_term_debt')):
            raise ValueError('convertible settlement is unresolved')
        investment_tag = str(concepts['marketable_securities'].get('tag') or '').split(':')[-1]
        if investment_tag and investment_tag not in {'OtherShortTermInvestments','AvailableForSaleSecuritiesDebtSecuritiesCurrent','ShortTermInvestments'}:
            raise ValueError('potential investment overlap')
        end = facts.get('fiscal_year_end')
        if not end:
            raise ValueError('annual fiscal period is missing')
        if end:
            balance = ('cash_and_equivalents','marketable_securities','long_term_debt','current_debt','short_term_debt','equity_method_investments')
            balance += ('public_equity_method_carrying_value','public_equity_method_fair_value') if v['equity_method_investments'] else ()
            if any(concepts[k]['current'].get('end') != end for k in balance):
                raise ValueError('balance sheet dates differ')
            flows = ('total_revenue','operating_income','depreciation','capex')
            start = concepts['total_revenue']['current']['start']
            if not 350 <= (dt.date.fromisoformat(end)-dt.date.fromisoformat(start)).days+1 <= 380 or any(concepts[k]['current'].get('start') != start or concepts[k]['current'].get('end') != end for k in flows):
                raise ValueError('annual flow periods differ')
            ps, pe = dt.date.fromisoformat(prior['start']), dt.date.fromisoformat(prior['end'])
            if not 350 <= (pe-ps).days+1 <= 380 or (dt.date.fromisoformat(start)-pe).days != 1:
                raise ValueError('prior period is not comparable')
        shares = packet['inputs']['shares']
        if shares not in filing_share_values(run_dir, as_of_filing_forms(run_dir)) or shares <= 0:
            raise ValueError('shares are unsupported')
        if packet.get('model') != 'component_scenarios' or packet.get('status') != 'computed':
            raise ValueError('component packet not computed')
        if packet.get('assumptions') != settings['valuation']['forecast']:
            raise ValueError('legacy assumptions differ')
        for k in names[:-1]:
            if packet['inputs'].get(k) != v[k]:
                raise ValueError('inputs differ from facts')
        stock = ((concepts.get('stock_compensation') or {}).get('current') or {}).get('val')
        if stock is not None and (not isinstance(stock, (int, float)) or isinstance(stock, bool) or not math.isfinite(stock) or stock < 0):
            raise ValueError('invalid stock compensation')
        if packet['inputs'].get('stock_compensation') != stock:
            raise ValueError('stock compensation differs from facts')
        if packet['inputs'].get('prior_revenue') != prior['val']:
            raise ValueError('prior revenue differs')
        for k, source in packet.get('input_sources', {}).items():
            e = concepts.get(k) or {}
            if source != {'tag': e.get('tag'), 'current': e.get('current'), 'prior': e.get('prior')}:
                raise ValueError('source differs from facts')
        revenue = v['total_revenue']
        if revenue <= 0 or v['operating_income'] <= 0:
            raise ValueError('operating recovery requires review')
        cash = v['cash_and_equivalents'] + v['marketable_securities']
        debt = v['long_term_debt'] + v['current_debt'] + v['short_term_debt']
        assumptions = settings['valuation'].get('component_scenarios')
        if automatic:
            config = settings['valuation']['forecast']
            terminal = float(config['terminal_growth']); rate = float(config['discount_rate'])
            count = int(config['forecast_years']); spread = float(config.get('discount_spread', .02))
            growth = revenue/prior['val']-1; margin = v['operating_income']/revenue
            release_path = run_dir/'8-K_exhibit_99_1.txt'
            release = release_path.read_text(errors='replace') if release_path.exists() else ''
            pattern = (r'Consolidated Statements of Income\s*\(In millions except per share data\)\s*Nine Months Ended\s*'
                       r'([A-Za-z]+\s+\d{1,2},\s*\d{4})\s*([A-Za-z]+\s+\d{1,2},\s*\d{4})\s*% Change\s*'
                       r'Net Operating Revenues\s*\$\s*([\d,]+)\s*\$\s*([\d,]+)'
                       r'(?:(?!Consolidated Statements of Income).){0,1500}?Operating Income\s*([\d,]+)\s*([\d,]+)')
            rows = re.findall(pattern, release, re.I | re.S)
            interim = None
            if len(rows) == 1:
                try:
                    date, old, rev, old_rev, ebit, old_ebit = rows[0]
                    date, old = (dt.datetime.strptime(re.sub(r'\s+', ' ', x), '%B %d, %Y').date() for x in (date,old))
                    cutoff = dt.datetime.fromisoformat(str(selection['8-K']['accepted']).replace('Z','+00:00')).date()
                    rev, old_rev, ebit, old_ebit = (int(x.replace(',',''))*1_000_000 for x in (rev,old_rev,ebit,old_ebit))
                    annual_end = dt.date.fromisoformat(facts['fiscal_year_end'])
                    if date <= cutoff and 1 <= (date-annual_end).days <= 380 and 350 <= (date-old).days <= 380 and min(rev,old_rev,ebit,old_ebit)>0:
                        interim = {'period_end':date.isoformat(), 'prior_period_end':old.isoformat(), 'revenue':rev,
                                   'prior_revenue':old_rev, 'operating_income':ebit, 'prior_operating_income':old_ebit,
                                   'source':'8-K_exhibit_99_1.txt', 'basis':'reported GAAP nine-month consolidated results'}
                except (ValueError, TypeError, KeyError):
                    interim = None
            if packet.get('interim_operating_evidence') != interim:
                raise ValueError('interim source differs')
            if interim:
                growth = (growth + interim['revenue']/interim['prior_revenue']-1)/2
                margin = (margin + interim['operating_income']/interim['revenue'])/2
            growth = max(-.10, min(.15, growth))
            if not 2 <= count <= 20 or not 0 <= terminal < rate-spread or margin <= .02:
                raise ValueError('automatic scenario inputs invalid')
            assumptions = {}
            for label, offset, discount, multiple in (('low',-.03,rate+spread,.7),('base',0,rate,1.),('high',.03,rate-spread,1.3)):
                initial = max(-.10,min(.15,growth+offset))
                assumptions[label] = {'growth_rates':[initial+(terminal-initial)*i/(count-1) for i in range(count)],
                    'operating_margin':margin+offset*2/3,'working_capital_per_incremental_revenue':.1,
                    'tax_rate':float(config['tax_rate']),'discount_rate':discount,'terminal_growth':terminal,
                    'terminal_return_on_capital':.15,'required_cash_fraction':.1,'awards_fraction_revenue':0.,
                    'residual_book_multiple':multiple,'public_gain_tax_rate':.2}
        if packet.get('scenario_assumptions') != assumptions or packet.get('scenario_basis') != ('automatic' if automatic else 'configured'):
            raise ValueError('scenario assumptions differ')
        values = []
        for label in ('low','base','high'):
            a, case = assumptions[label], packet['scenarios'][label]
            if (not 0 <= a['required_cash_fraction'] <= 1 or a['awards_fraction_revenue'] < 0
                    or a['residual_book_multiple'] < 0 or not 0 <= a['public_gain_tax_rate'] <= 1
                    or not a['growth_rates'] or any(g <= -1 for g in a['growth_rates'])):
                raise ValueError('invalid scenario assumptions')
            if checker.verify_component_dcf(case):
                raise ValueError('component DCF does not recompute')
            close = lambda x,y: isinstance(x,(float,int)) and not isinstance(x,bool) and math.isfinite(x) and math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-6)
            sop_value = public_fair - max(0, public_fair-public_book)*a['public_gain_tax_rate'] + (v['equity_method_investments']-public_book)*a['residual_book_multiple']
            sop = case['sum_of_parts']
            if not all(close(sop[k], expected) for k,expected in {'public_fair_value':public_fair,'public_gain_tax_proxy':max(0,public_fair-public_book)*a['public_gain_tax_rate'],'residual_carrying_value':v['equity_method_investments']-public_book,'residual_value':(v['equity_method_investments']-public_book)*a['residual_book_multiple'],'value':sop_value}.items()):
                raise ValueError('investment sum of parts differs')
            inp = case['inputs']
            expected = {'discount_rate':a['discount_rate'],'terminal_growth':a['terminal_growth'], 'terminal_return_on_capital':a['terminal_return_on_capital'], 'shares':shares, 'nonoperating_assets':cash*(1-a['required_cash_fraction'])+sop_value, 'debt_and_other_claims':debt, 'outstanding_awards_value':revenue*a['awards_fraction_revenue']}
            if not all(close(inp[k], x) for k,x in expected.items()) or len(case['rows']) != len(a['growth_rates']):
                raise ValueError('bridge or scenario differs')
            bridge = case['bridge_detail']
            expected_bridge = {'cash_and_investments':cash, 'required_operating_cash':cash*a['required_cash_fraction'],
                               'equity_method_earnings':0, 'equity_method_multiple':0,
                               'equity_method_other_value':sop_value, 'equity_method_value':sop_value}
            if not all(close(bridge[k], x) for k,x in expected_bridge.items()):
                raise ValueError('bridge detail differs')
            current = revenue
            for row, growth in zip(case['rows'], a['growth_rates']):
                nxt = current*(1+growth)
                expected_row = {'revenue':nxt,'ebit':nxt*a['operating_margin'], 'tax_rate':a['tax_rate'], 'depreciation':nxt*v['depreciation']/revenue, 'capex':nxt*v['capex']/revenue, 'working_capital_investment':(nxt-current)*a['working_capital_per_incremental_revenue']}
                if not all(close(row[k],x) for k,x in expected_row.items()):
                    raise ValueError('scenario row differs')
                current = nxt
            values.append(case['per_share'])
        if values != sorted(values) or not all(close(packet[k], x) for k,x in zip(('low','mid','high'),values)):
            raise ValueError('range differs')
        supported = set(values)
        base_case = packet['scenarios']['base']
        sensitivity = packet.get('discount_sensitivity', {})
        for label, delta in (('lower_rate', -.01), ('higher_rate', .01)):
            rate = base_case['inputs']['discount_rate'] + delta
            if rate <= base_case['inputs']['terminal_growth']:
                if label in sensitivity: raise ValueError('invalid sensitivity rate')
                continue
            case = sensitivity[label]
            if checker.verify_component_dcf(case): raise ValueError('sensitivity does not recompute')
            for key, value in base_case['inputs'].items():
                if not close(case['inputs'][key], rate if key == 'discount_rate' else value):
                    raise ValueError('sensitivity changes another assumption')
            keys = ('revenue','ebit','tax_rate','depreciation','capex','working_capital_investment')
            if len(case['rows']) != len(base_case['rows']) or any(not close(row[k], base[k]) for row,base in zip(case['rows'],base_case['rows']) for k in keys):
                raise ValueError('sensitivity forecast differs')
            supported.update((rate*100, case['per_share']))
        if base_case['enterprise_value'] > 0:
            supported.add(base_case['terminal_present_value']/base_case['enterprise_value']*100)
        def add_numbers(x):
            if isinstance(x, dict):
                for val in x.values(): add_numbers(val)
            elif isinstance(x, list):
                for val in x: add_numbers(val)
            elif isinstance(x, (int,float)) and not isinstance(x,bool): supported.add(float(x))
        add_numbers(assumptions)
        if market:
            prices,_ = market_values(market)
            for price in prices:
                if price > 0: supported.update((x/price-1)*100 for x in values)
        return supported, []
    except (KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError):
        return set(), ['refused: component forecast inputs, sources, assumptions, or calculations are invalid']


def checked_owner_action(run_dir: Path, settings: dict, market: dict, packet: dict) -> str:
    """Apply the decision rule again to the independently verified packet."""
    selected = filing_time_close(run_dir, market)
    if not selected: return 'Hold'
    facts=json.loads((run_dir/'facts.json').read_text()); concepts=facts['concepts']
    accession=json.loads((run_dir/'02_step_2_output.json').read_text())['10-K']['accession']
    def value(key):
        item=(concepts.get(key) or {}).get('current') or {}; v=item.get('val')
        if v is None: return None
        if item.get('accn') != accession or item.get('end') != facts.get('fiscal_year_end') or isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v):
            raise ValueError('ineligible financial-strength input')
        return v
    op, net, cfo, capex = (value(k) for k in ('operating_income','net_income','cash_from_operations','capex'))
    fcf = None if cfo is None or capex is None else cfo-capex
    policy=settings.get('decision_policy',{}); confirmed=sum((op is not None and op>0, net is not None and net>0, fcf is not None and fcf>0))
    if net is not None and net>0 and cfo is not None and cfo/net >= float(policy.get('cash_conversion_floor',.9)): confirmed+=1
    debt=[value(k) for k in ('long_term_debt','current_debt','short_term_debt')]
    aggregate=sum(debt) if all(v is not None and v>=0 for v in debt) else (packet.get('annual_balance_evidence',{}).get('aggregate_debt') or {}).get('value')
    if aggregate is not None and fcf is not None and fcf>0 and aggregate/fcf <= float(policy.get('debt_to_free_cash_flow_warning',4.)): confirmed+=1
    p=selected['close']; demand=packet['historical_growth']<0 or (packet.get('guidance_growth') is not None and packet['guidance_growth']<0)
    if (policy.get('use_base_case_buy') and packet['low'] > 0
            and (packet['mid']-p)/p >= float(policy.get('buy_min_margin_of_safety',.15))
            and confirmed >= int(policy.get('buy_min_financial_strength_signals',3)) and not demand):
        return 'Buy'
    if (packet['low']-p)/p >= float(policy.get('buy_min_margin_of_safety',.15)) and confirmed >= int(policy.get('buy_min_financial_strength_signals',3)) and not demand: return 'Buy'
    annual_release = packet.get('interim_evidence') or {}
    latest_earnings = annual_release.get('net_income') if annual_release.get('period_kind') == 'annual' else None
    earnings = latest_earnings[0] < .8 * latest_earnings[1] if latest_earnings else packet['inputs']['net_income_current'] < .8*packet['inputs']['net_income_prior']
    if (p-packet['high'])/p >= float(policy.get('sell_min_overvaluation',.2)) and policy.get('sell_requires_financial_weakness',True) and demand and earnings: return 'Sell'
    stress = (packet.get('reinvestment_stress') or {}).get('per_share')
    threshold = policy.get('sell_stress_min_overvaluation')
    if (packet['low'] > 0 and isinstance(stress, (int, float)) and not isinstance(stress, bool) and math.isfinite(stress) and stress > 0
            and isinstance(threshold, (int, float)) and not isinstance(threshold, bool) and math.isfinite(threshold) and 0 < threshold < 1
            and (p-packet['high'])/p >= float(policy.get('sell_min_overvaluation',.2))
            and (p-stress)/p >= threshold):
        return 'Sell'
    return 'Hold'


def check_market_multiple(line: str, run_dir: Path, market: dict, packet: dict, forecast_failures: list[str]) -> bool:
    """Recompute the historical multiple from eligible facts, shares and price."""
    try:
        match = re.fullmatch(r'- Market cross-check: price to (earnings|operating cash flow) ([\d.]+)x, using (earnings release|annual filing) results for the year ended (\d{4}-\d{2}-\d{2}) and the filing-time price and shares\. This historical multiple is not a valuation\.', line)
        if not match:
            return False
        selection = json.loads((run_dir / '02_step_2_output.json').read_text())
        facts = json.loads((run_dir / 'facts.json').read_text())
        if '10-K' not in as_of_filing_forms(run_dir):
            return False
        item = facts['concepts']['net_income' if match[1] == 'earnings' else 'cash_from_operations']['current']
        if item.get('accn') != selection['10-K']['accession'] or item.get('end') != facts['fiscal_year_end']:
            return False
        if not 350 <= (dt.date.fromisoformat(item['end']) - dt.date.fromisoformat(item['start'])).days + 1 <= 380:
            return False
        key = 'net_income' if match[1] == 'earnings' else 'cash_from_operations'
        if match[3] == 'earnings release':
            if forecast_failures or packet.get('status') != 'computed':
                return False
            try:
                annual = checked_release_annual_cashflows(run_dir, facts, selection)
            except (OSError, KeyError, TypeError, ValueError, OverflowError):
                annual = checked_standard_cashflows(run_dir, facts, selection)
            if annual.get('period_kind') != 'annual':
                return False
            if annual != packet.get('interim_evidence'):
                return False
            value, end = annual[key][0], annual['period_end']
        else:
            value, end = item['val'], facts['fiscal_year_end']
        share_count = packet.get('shares') or (packet.get('inputs') or {}).get('shares')
        selected = filing_time_close(run_dir, market)
        if (not selected or not isinstance(share_count, (int, float)) or isinstance(share_count, bool)
                or share_count not in filing_share_values(run_dir, as_of_filing_forms(run_dir))
                or not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value)
                or value <= 0 or end != match[4]):
            return False
        return abs(float(match[2]) - selected['close'] * share_count / value) <= 0.0050001
    except (OSError, KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError):
        return False


def verify(worksheet: Path, settings_path: Path, market_path: Path) -> list[str]:
    run_dir = worksheet.parent
    settings = json.loads(settings_path.read_text())
    market = json.loads(market_path.read_text())
    # Historical saved worksheets used the original five-year policy. Verify
    # those reports against that exact recognized configuration, rather than
    # silently applying a later policy to an already-issued decision. New
    # production forecasts still undergo the current check before publication.
    try:
        historical = json.loads((run_dir/'forecast_valuation.json').read_text())
        recent = dict(settings['valuation']['forecast'])
        recent.pop('quarterly_run_rate', None)
        previous = dict(settings['valuation']['forecast'])
        previous.pop('terminal_growth_consistency', None)
        previous.pop('quarterly_run_rate', None)
        prior = dict(settings['valuation']['forecast'])
        prior.pop('terminal_reinvestment', None)
        prior.pop('quarterly_guidance', None)
        prior.pop('terminal_growth_consistency', None)
        prior.pop('quarterly_run_rate', None)
        legacy = dict(settings['valuation']['forecast'])
        legacy.pop('normalize_capex', None)
        legacy.pop('terminal_reinvestment', None)
        legacy.pop('quarterly_guidance', None)
        legacy.pop('terminal_growth_consistency', None)
        legacy.pop('quarterly_run_rate', None)
        legacy['forecast_years'] = 5
        if historical.get('model') == 'owner_earnings_scenarios' and historical.get('assumptions') == recent:
            settings = json.loads(json.dumps(settings))
            settings['valuation']['forecast'] = recent
        elif historical.get('model') == 'owner_earnings_scenarios' and historical.get('assumptions') == previous:
            settings = json.loads(json.dumps(settings))
            settings['valuation']['forecast'] = previous
        elif historical.get('model') == 'owner_earnings_scenarios' and historical.get('assumptions') == prior:
            settings = json.loads(json.dumps(settings))
            settings['valuation']['forecast'] = prior
        elif (historical.get('model') == 'owner_earnings_scenarios'
                and historical.get('assumptions') == legacy
                and 'normalize_capex' not in historical['assumptions']):
            settings = json.loads(json.dumps(settings))
            settings['valuation']['forecast'] = legacy
            settings.get('decision_policy', {}).pop('use_base_case_buy', None)
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
        pass
    values = supported_values(run_dir, settings, market)
    closes, _ = market_values(market)
    shares = filing_share_values(run_dir)
    failures = []
    trailing_expected = None
    if settings.get("valuation", {}).get("method") == "forecast_dcf":
        price_line = re.search(r'^- Price: ([0-9,.]+) on (\d{4}-\d{2}-\d{2});', worksheet.read_text(), re.M)
        if price_line:
            selected = filing_time_close(run_dir, market)
            if not selected or numeric(price_line.group(1)) != selected['close'] or price_line.group(2) != selected['date']:
                failures.append('refused: valuation price is not the saved filing-time close')
        forecast_values, forecast_failures = independently_checked_forecast(run_dir, settings, market)
        failures.extend(forecast_failures)
        match = re.search(r"\bRecommendation:\s*(Buy|Hold|Sell)\b", worksheet.read_text(), re.I)
        packet_path=run_dir/'forecast_valuation.json'
        packet=json.loads(packet_path.read_text()) if packet_path.exists() else {}
        try:
            balance_values=checked_annual_balance(run_dir, packet)
            values |= balance_values | {v/1_000_000 for v in balance_values} | {v/1_000_000_000 for v in balance_values}
        except (OSError,KeyError,TypeError,ValueError,IndexError,OverflowError):
            failures.append('refused: annual balance-sheet evidence is invalid')
        if packet.get('recent_cash_evidence'):
            try:
                if '10-K' not in as_of_filing_forms(run_dir):
                    raise ValueError('ineligible annual filing')
                facts = json.loads((run_dir/'facts.json').read_text())
                selection = json.loads((run_dir/'02_step_2_output.json').read_text())
                evidence = checked_ascending_trailing_cashflows(run_dir, facts, selection)
                if evidence != packet['recent_cash_evidence']:
                    raise ValueError('release evidence differs')
                amounts = {k: facts['concepts'][k]['current']['val'] + evidence[k][0] - evidence[k][1]
                           for k in ('cash_from_operations','capex','stock_compensation')}
                residual = amounts['cash_from_operations'] - amounts['capex'] - amounts['stock_compensation']
                values |= {v / 1_000_000_000 for v in (*amounts.values(), residual)}
                trailing_expected = (evidence['period_end'], *(v / 1_000_000_000 for v in (*amounts.values(), residual)))
            except (OSError,KeyError,TypeError,ValueError,IndexError,OverflowError):
                failures.append('refused: trailing cash-flow evidence is invalid')
        if match and packet.get('model') == 'owner_earnings_scenarios' and not forecast_failures:
            try:
                if match.group(1).lower() != checked_owner_action(run_dir,settings,market,packet).lower():
                    failures.append('refused: recommendation does not match independently checked decision criteria')
            except (OSError,KeyError,TypeError,ValueError,ZeroDivisionError):
                failures.append('refused: recommendation inputs are not supported by the selected filing')
        elif match and match.group(1).lower() in ('buy','sell'):
            failures.append("refused: unvalidated forecast cannot support a directional recommendation")
        values |= forecast_values
        values |= {v - close for v in forecast_values for close in closes}
    for line_number, line in enumerate(worksheet.read_text().splitlines(), 1):
        if line.startswith("# ") or line.startswith("## ") or line.lstrip().startswith("- not computed") or re.search(r":\s*(?:not known|not applicable)(?:\.|;|$)", line, re.I):
            continue
        if line.startswith('- Market cross-check:'):
            if settings.get('valuation', {}).get('method') != 'forecast_dcf' or not check_market_multiple(line, run_dir, market, packet, forecast_failures):
                failures.append(f'refused: line {line_number}, market multiple does not match eligible evidence')
            continue
        if line.startswith('- Latest trailing cash flow,'):
            match = re.match(r'- Latest trailing cash flow, year ended (\d{4}-\d{2}-\d{2}): operating cash flow (-?\$[\d,.]+) billion; purchases of property and equipment (-?\$[\d,.]+) billion; stock compensation (-?\$[\d,.]+) billion; after both deductions (-?\$[\d,.]+) billion\.', line)
            if (not match or trailing_expected is None or match[1] != trailing_expected[0]
                    or any(abs(numeric(match[i+2]) - trailing_expected[i+1]) > .0050001 for i in range(4))):
                failures.append(f'refused: line {line_number}, trailing cash-flow amounts do not match their sources')
            continue
        # Owner cash-flow arithmetic is a printed computation and must recompute exactly.
        arithmetic = re.search(r"(-?[0-9,]+) \+ (-?[0-9,]+) - ([0-9,]+) = (-?[0-9,]+)", line)
        if arithmetic:
            left, add, subtract, result = (numeric(part) for part in arithmetic.groups())
            if any(not any(abs(operand - candidate) <= 0.000001 for candidate in values)
                   for operand in (left, add, subtract)):
                failures.append(f"refused: line {line_number}, unsupported arithmetic input")
            elif left + add - subtract != result:
                failures.append(f"refused: line {line_number}, owner cash flow does not recompute")
            else:
                values.add(result)
                values.add(result / 1_000_000)
                values.add(result / 1_000_000_000)
                valuation = settings.get("valuation", {})
                for rate in (valuation.get("low_rate"), valuation.get("mid_rate")):
                    if isinstance(rate, (int, float)):
                        for share_count in shares:
                            if valuation.get("method") == "capitalization_rate":
                                per_share_value = result / float(rate) / share_count
                            else:
                                per_share_value = result * float(rate) / share_count
                            values.add(per_share_value)
                            values |= {per_share_value - close for close in closes}
            continue
        # Cash-flow-proxy arithmetic is another printed, filing-derived
        # calculation. Its result can be the conservative valuation anchor.
        cash_proxy = re.search(r"(-?[0-9,]+) - ([0-9,]+) = (-?[0-9,]+)", line)
        if cash_proxy:
            left, subtract, result = (numeric(part) for part in cash_proxy.groups())
            if any(not any(abs(operand - candidate) <= 0.000001 for candidate in values)
                   for operand in (left, subtract)):
                failures.append(f"refused: line {line_number}, unsupported arithmetic input")
            elif left - subtract != result:
                failures.append(f"refused: line {line_number}, cash-flow proxy does not recompute")
            else:
                values.add(result)
                values.add(result / 1_000_000)
                values.add(result / 1_000_000_000)
                valuation = settings.get("valuation", {})
                for rate in (valuation.get("low_rate"), valuation.get("mid_rate")):
                    if isinstance(rate, (int, float)):
                        for share_count in shares:
                            if valuation.get("method") == "capitalization_rate":
                                per_share_value = result / float(rate) / share_count
                            else:
                                per_share_value = result * float(rate) / share_count
                            values.add(per_share_value)
                            values |= {per_share_value - close for close in closes}
            continue
        for token in relevant_numbers(line):
            value = numeric(token)
            tolerance = 0.005 if "." in token else 0.000001
            if not any(abs(value - candidate) <= tolerance for candidate in values):
                failures.append(f"refused: line {line_number}, {token} has no filing, facts, settings, calculation, or reader support")
    return failures


def verify_final_report(report: Path, worksheet: Path, settings_path: Path, market_path: Path) -> list[str]:
    """Check that the final artifact retains the checked worksheet and filing list."""
    lines = report.read_text(errors="replace").splitlines()
    if not lines:
        return ["refused: final report is empty"]
    legacy = lines[0].startswith('Filings read:') and bool(lines[0].removeprefix('Filings read:').strip())
    if not legacy and not lines[0].startswith('# Final desk report: '):
        return ['refused: final report opening is not recognized']
    worksheet_text = worksheet.read_text(errors="replace").strip()
    report_text = report.read_text(errors="replace")
    # The detailed verifier artifact is saved beside the report.  The client
    # report embeds the source-gated team report and a deterministic summary,
    # rather than copying an entire semantic-review transcript into it.
    verified = report.parent / "verified_report.md"
    team_report = report.parent / "investment_report.md"
    if not verified.exists() or not team_report.exists():
        return ["refused: final report run lacks the saved verified or team report"]
    team_text = team_report.read_text(errors="replace")
    # The raw team artifact remains available for audit. The client copy must
    # retain all safe research lines, but must reject echoed instructions.
    root = Path(__file__).resolve().parents[2]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from desk import (client_team_report, readable_overview, readable_financial_facts, add_worksheet_valuation,
                      checked_saved_judgment, _PROMPT_ECHO_HEADING, _PROMPT_ECHO_TEXT,
                      filings_read, worksheet_decision, recommendation_opening)
    from dashboard_view import financial_markdown
    if not legacy:
        expected_inventory = 'Filings read: ' + filings_read(report.parent)
        if expected_inventory not in lines or not expected_inventory.removeprefix('Filings read:').strip():
            return ['refused: final report filing inventory does not match saved evidence']
        try:
            opening = '## Investment Recommendation\n' + recommendation_opening(worksheet_decision(worksheet_text), worksheet_text)
        except (ValueError, RuntimeError):
            return ['refused: worksheet recommendation cannot be displayed']
        lead = '\n'.join(lines[1:]).lstrip()
        if not (lead.startswith(opening) or lead.startswith(financial_markdown(opening))):
            return ['refused: opening recommendation differs from the worksheet']
    team_text = add_worksheet_valuation(readable_financial_facts(readable_overview(client_team_report(team_text)), report.parent), worksheet_text)
    if any(_PROMPT_ECHO_HEADING.match(line.strip()) or _PROMPT_ECHO_TEXT.search(line)
           for line in report_text.splitlines()):
        return ["refused: final report contains internal agent instructions"]
    # The client report may add the worksheet decision within the investment
    # section.  It must retain every substantive line from the saved,
    # source-gated team report, but an exact-byte comparison would reject
    # that safe additive formatting change.
    retained_lines = [line.strip() for line in team_text.splitlines() if line.strip()]
    formatted_lines = [line.strip() for line in financial_markdown(team_text).splitlines() if line.strip()]
    if not (all(line in report_text for line in retained_lines) or all(line in report_text for line in formatted_lines)):
        return ["refused: final report does not contain the saved source-gated team report"]
    if "## Verification record" not in report_text:
        return ["refused: final report has no verification record summary"]
    displayed_worksheet = checked_saved_judgment(worksheet_text, report.parent)
    if displayed_worksheet not in report_text and financial_markdown(displayed_worksheet) not in report_text:
        return ["refused: final report does not contain the checked worksheet"]
    return verify(worksheet, settings_path, market_path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worksheet", type=Path)
    parser.add_argument("--settings", type=Path, default=Path("worksheet_settings.json"))
    parser.add_argument("--market-data", type=Path)
    parser.add_argument("--final-report", type=Path)
    parser.add_argument("--latest", action="store_true")
    args = parser.parse_args()
    worksheet = args.worksheet
    if args.latest:
        choices = sorted(Path("runs").glob("**/worksheet_*.md"), key=lambda path: path.name)
        worksheet = choices[-1] if choices else None
    if worksheet is None:
        return
    if args.market_data is None:
        saved_market = worksheet.parent / "market_data.json"
        args.market_data = saved_market if saved_market.exists() else Path("worksheet_market_data.json")
    if args.final_report:
        failures = verify_final_report(args.final_report, worksheet, args.settings, args.market_data)
    else:
        failures = verify(worksheet, args.settings, args.market_data)
    if failures:
        print("\n".join(failures), file=sys.stderr)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
