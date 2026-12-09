#!/usr/bin/env python3
"""Save and summarize filing-disclosed guidance without estimating a beat or miss.

The monitor is additive.  It reviews the current Exhibit 99.1 and up to four
earlier Item 2.02 exhibits, then reports the disclosure evidence it can save.
It extracts explicitly stated targets without calculating delivery or revisions.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import date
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
METRIC = re.compile(r'\b(?:non-GAAP\s+)?(?:adjusted\s+)?(?:product\s+gross\s+margin|(?:adjusted\s+)?free.cash.flow\s+margin|operating\s+margin|gross\s+margin|weighted.average\s+shares[^\n•]*?diluted|diluted\s+earnings\s+per\s+share|earnings\s+per\s+share|(?:underlying\s+)?(?:effective\s+)?(?:income\s+)?tax\s+rate|organic\s+revenues?|product\s+revenue|net\s+revenue|free.cash.flow|cash\s+(?:flow\s+)?from\s+operations|capital\s+expenditures|comparable\s+currency\s+neutral\s+EPS(?:\s+excluding\s+acquisitions\s+and\s+divestitures)?|comparable\s+EPS|revenue)\b', re.I)
TARGET = re.compile(r'(?:(?:at least|at most|up to|approximately|approx\.?|about|between)\s+)?\$?\d[\d,]*(?:\.\d+)?(?:\s*(?:billion|million|%|percent))?(?:\s+(?:to|–|—|-)\s+\$?\d[\d,]*(?:\.\d+)?(?:\s*(?:billion|million|%|percent))?)?(?:\s+(?:year.over.year\s+)?growth)?', re.I)
PERIOD_LINE = re.compile(r'^For\s+(?:the\s+)?(?P<period>(?:(?:first|second|third|fourth)\s+quarter|full.year)(?:\s+of)?\s+(?:fiscal\s+)?(?:year\s+)?20\d{2}|(?:fiscal\s+)?(?:year\s+)?20\d{2})\s*,?\s*(?:the\s+company\s+)?(?:now\s+)?expects\b', re.I)
OUTLOOK_HEADING = re.compile(r'^\s*(?:(?:(?:fiscal\s+)?20\d{2}\s+)?(?:financial\s+)?(?:outlook|guidance)|(?:full.year|(?:first|second|third|fourth)\s+quarter)\s+(?:of\s+)?(?:fiscal\s+)?(?:year\s+)?20\d{2}\s+(?:financial\s+)?(?:outlook|guidance))\s*:?\s*$', re.I)
SUBPERIOD_HEADING = re.compile(r'^(?:full.year|(?:first|second|third|fourth)\s+quarter)\s+(?:of\s+)?(?:fiscal\s+)?(?:year\s+)?20\d{2}$', re.I)


def _unit(metric: str, target: str) -> str:
    if '%' in target or re.search(r'\bpercent\b', target, re.I):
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
        qualifier = tail[:target.start()]
        if re.search(r'\(non.GAAP\)', qualifier, re.I):
            metric += ' (non-GAAP)'
        # Standalone footnote numbers and dates are not guidance targets.
        if not re.search(r'\$|%|\bmillion\b|\bbillion\b|\bpercent\b', value, re.I):
            continue
        if re.search(r'\b(?:currency|acquisitions?|divestitures?)\s+(?:tailwind|headwind)\b', tail[target.end():target.end()+80], re.I):
            continue  # A component effect is not the metric's total target.
        rows.append({'period': period, 'metric': metric, 'target': value, 'units': _unit(metric, value),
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
    for start in starts:
        if re.search(r'the following table summarizes our guidance', ' '.join(lines[start + 1:start + 8]), re.I):
            continue  # Plain-text extraction loses the table's column alignment.
        heading = lines[start].strip().rstrip(':')
        heading_period = re.sub(r'\s+(?:financial\s+)?(?:outlook|guidance)\s*$', '', heading, flags=re.I)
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
            if (OUTLOOK_HEADING.fullmatch(line) or re.match(r'^(?:Conference Call|Forward.Looking Statements|A reconciliation of GAAP|Notes$|(?:first|second|third|fourth) quarter.*(?:results|considerations)|full year.*considerations)', line, re.I)):
                break
            if SUBPERIOD_HEADING.fullmatch(line):
                flush(); period = line; buffer_line = index + 2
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
             (r"\bshares?\b", "share count", "test dilution of each owner's claim"))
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


def render(result: dict[str, Any]) -> str:
    history = result.get("history", [])
    disclosures = sum(bool(item.get("guidance_excerpts")) for item in history)
    action = result.get("guidance_action", "not established")
    signal = result.get("guidance_signal", "not established")
    lines = [
        "## Earnings versus filed projection",
        "",
        f"**Investment takeaway:** Management guidance was {action}; {signal}. The outlook is an operating signal, not a valuation or proof of delivery.",
        "",
        "- Result versus prior guidance is reported only when the issuer explicitly makes a comparable comparison; it is not analyst consensus.",
    ]
    comparisons = result.get("result_vs_guidance", [])
    if comparisons:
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
        "- Method: the desk saves the current Exhibit 99.1 and up to four earlier Item 2.02 Exhibit 99.1 releases. It extracts explicitly identified management targets, but does not compare historical targets with later results.",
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
        lines += ["", "Current and historical disclosures are listed separately; no historical guidance comparison is calculated. A basis marked not explicitly stated must not be assumed to be GAAP or non-GAAP. A dollar sign does not by itself establish the currency."]
    else:
        lines += ["", "- Guidance table: not established from a safely parsed outlook; review the saved release."]
    quotes = result.get("management_quotes", [])
    if quotes:
        lines += ["", "### Management on the business"]
        for quote in quotes:
            lines.append(f"- “{quote['quote']}” — {quote['speaker']} [saved Exhibit 99.1, line {quote['line']}].")
    lines += ["", "### Investor monitors"]
    monitors = investor_monitors(rows)
    lines += [f"- {item}" for item in monitors] if monitors else ["- No safely parsed metric is available. Read the saved release before setting a monitor."]
    credibility = ("not established" if not comparisons else "limited to the explicit comparison above")
    action, signal = result.get("guidance_action", "not established"), result.get("guidance_signal", "not established")
    lines += ["", f"- **Guidance conclusion: {action}.** Investor interpretation: {signal}. This is a filing-based operating signal, not a forecast or a change to the worksheet decision.",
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
