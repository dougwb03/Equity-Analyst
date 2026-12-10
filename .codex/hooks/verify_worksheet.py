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
        for amount in re.findall(r"(?:depreciation\s+and\s+amortization|depreciation,\s+amortization,\s+and\s+other)(?:\s|\n|\$|\(|\)){1,80}([0-9][0-9,]*)", text, re.I):
            values.add(float(amount.replace(",", "")) * 1_000_000)
        for amount in re.findall(r"\$\s*([0-9][0-9,]*(?:\.\d+)?)\s*(?:million|m)\s+of\s+depreciation\s+and\s+amortization", text, re.I):
            values.add(float(amount.replace(",", "")) * 1_000_000)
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
    return [token for token in NUMBER.findall(line) if not re.fullmatch(r"\d+", token) or not re.search(r"(?:line|section)\s+" + re.escape(token) + r"\b", line, re.I)]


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
        part=text[h.end():h.end()+16000]; date=re.search(r'\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s*(\d{4})',part[:500],re.I)
        if date and dt.datetime.strptime(' '.join(date.groups()),'%B %d %Y').date().isoformat()==evidence['period_end']:
            end=re.search(r'(?im)^Commitments and contingencies\s*$',part)
            if end: candidates.append((h,part[:end.start()]))
    if len(candidates)!=1: raise ValueError('ambiguous balance sheet')
    h,body=candidates[0]; first_line=text.count('\n',0,h.end())+1; last_line=first_line+body.count('\n');scale=1000 if h.group(1).lower()=='thousands' else 1_000_000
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
        if len(nums)<2 or item['value']!=nums[0] or item.get('label')!=lines[i]: raise ValueError('balance amount mismatch')
        return nums[0]
    values=set()
    for key,label in (('cash',r'Cash and cash equivalents'),('short_term_investments',r'Short.term investments')):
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


def owner_filing_row_supported(filing: str, key: str, reported_label: str, current: float, prior: float) -> bool:
    """Match both annual amounts on one named filing row, allowing common labels."""
    patterns = {
        'total_revenue': r'(?:total\s+)?' + re.escape(reported_label or 'total revenue'),
        'cash_from_operations': r'(?:net cash (?:provided by|from) (?:operating activities|operations)|cash generated by operating activities)',
        'capex': r'(?:(?:purchases? (?:of|related to)|payments? (?:to acquire|for(?: acquisition of)?)|additions to)\s*(?:property (?:and|&) equipment|property, plant and equipment)(?: and intangible assets)?|capital expenditures)',
        'stock_compensation': r'(?:stock|share)[- ]based compensation(?: expense)?',
        'net_income': r'(?:net income(?: \(loss\))?|net earnings attributable to (?!non[ -]?controlling|minority)[^\n]{1,100})',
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
    return False


def independently_checked_owner(run_dir: Path, settings: dict, packet: dict) -> tuple[set[float], list[str]]:
    """Reconstruct the equity cash-flow sensitivity without the production calculator."""
    try:
        facts = json.loads((run_dir/'facts.json').read_text())
        selection = json.loads((run_dir/'02_step_2_output.json').read_text())
        if '10-K' not in as_of_filing_forms(run_dir): raise ValueError('ineligible filing')
        acc = selection['10-K']['accession']; concepts = facts['concepts']; data = {}
        keys = ('total_revenue','cash_from_operations','capex','stock_compensation','net_income')
        for k in keys:
            source = packet['input_sources'][k]; saved = concepts.get(k) or {}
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
                                              data[k + '_current'], data[k + '_prior']):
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
        try: interim=checked_interim_cashflows(run_dir,facts,selection,None)
        except (OSError,KeyError,TypeError,ValueError,OverflowError):interim=None
        if packet.get('interim_evidence') != interim:raise ValueError('interim evidence mismatch')
        if interim:
            ttm={k:data[k+'_current']+interim[k][0]-interim[k][1] for k in ('total_revenue','cash_from_operations','capex','stock_compensation')}
            if min(ttm.values())<=0:raise ValueError('invalid trailing period')
            cash=[ttm['cash_from_operations']-ttm['capex']-ttm['stock_compensation'],cash[0]]
            historical=ttm['total_revenue']/data['total_revenue_current']-1
        if min(cash) <= 0: raise ValueError('loss-making cash flow')
        base = min(cash[0],sum(cash)/2)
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
        if guided is not None and not -.5 <= guided <= .5: raise ValueError('invalid guidance')
        initial=max(-.10,min(.25,guided if guided is not None else historical)); config=settings['valuation']['forecast']; terminal=float(config['terminal_growth']); rate=float(config['discount_rate']); spread=float(config['discount_spread']); years=int(config['forecast_years'])
        if not 2 <= years <= 20 or not 0 <= terminal < min(rate-spread, rate-.01) or spread < 0: raise ValueError('invalid assumptions')
        def close(a,b): return isinstance(a,(int,float)) and math.isfinite(a) and abs(a-b)<=max(1e-5,abs(b)*1e-10)
        for key,expected in (('base_cash',base),('historical_growth',historical),('initial_growth',initial)):
            if not close(packet[key],expected): raise ValueError('basis mismatch')
        if packet.get('guidance_growth') != guided: raise ValueError('guidance mismatch')
        supported=set(data.values()) | {initial*100, rate*100, terminal*100}
        supported |= {v/1_000_000 for v in data.values()} | {v/1_000_000_000 for v in data.values()}
        def verify_case(case,growth,discount):
            flow=base; pv=0.
            if not close(case['discount_rate'],discount) or len(case['rows'])!=years: raise ValueError('scenario mismatch')
            for i,row in enumerate(case['rows']):
                gr=growth+(terminal-growth)*i/(years-1); flow*=1+gr;pv+=flow/(1+discount)**(i+1)
                if row.get('year')!=i+1 or not close(row['growth'],gr) or not close(row['cash_flow'],flow): raise ValueError('row mismatch')
            tv=flow*(1+terminal)/(discount-terminal)/(1+discount)**years; per=(pv+tv)/shares
            if not close(case['terminal_present_value'],tv) or not close(case['per_share'],per): raise ValueError('value mismatch')
            supported.update((per,discount*100)); return per
        for label,offset,dr,output in (('low',-.03,spread,'low'),('base',0,0,'mid'),('high',.03,-spread,'high')):
            value=verify_case(packet['scenarios'][label],max(-.10,min(.25,initial+offset)),rate+dr)
            if not close(packet[output],value): raise ValueError('range mismatch')
        for label,dr in (('lower_rate',-.01),('higher_rate',.01)):
            verify_case(packet['discount_sensitivity'][label],initial,rate+dr)
        supported.add(packet['scenarios']['base']['terminal_present_value']/(packet['mid']*shares)*100)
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
        return independently_checked_owner(run_dir, settings, packet)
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
        margin = (vals['operating_income'] - max(0, vals['operating_income']) * tax + vals['depreciation'] - vals['capex']) / rev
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
        if revenue <= 0 or v['operating_income'] - max(v['operating_income'],0)*settings['valuation']['forecast']['tax_rate'] + v['depreciation'] - v['capex'] <= 0:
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
    if (packet['low']-p)/p >= float(policy.get('buy_min_margin_of_safety',.15)) and confirmed >= int(policy.get('buy_min_financial_strength_signals',3)) and not demand: return 'Buy'
    earnings=packet['inputs']['net_income_current'] < .8*packet['inputs']['net_income_prior']
    if (p-packet['high'])/p >= float(policy.get('sell_min_overvaluation',.2)) and policy.get('sell_requires_financial_weakness',True) and demand and earnings: return 'Sell'
    return 'Hold'


def verify(worksheet: Path, settings_path: Path, market_path: Path) -> list[str]:
    run_dir = worksheet.parent
    settings = json.loads(settings_path.read_text())
    market = json.loads(market_path.read_text())
    values = supported_values(run_dir, settings, market)
    closes, _ = market_values(market)
    shares = filing_share_values(run_dir)
    failures = []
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
    if not lines or not lines[0].startswith("Filings read:") or not lines[0].removeprefix("Filings read:").strip():
        return ["refused: final report has no first-line filing list"]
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
                      checked_saved_judgment, _PROMPT_ECHO_HEADING, _PROMPT_ECHO_TEXT)
    from dashboard_view import financial_markdown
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
