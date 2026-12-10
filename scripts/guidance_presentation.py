"""Source-checked, read-only guidance and management-commentary presentation."""
from __future__ import annotations

import json
import math
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from scripts.guidance_monitor import (
    _currency_evidence, _range, compare_delivery, format_guidance_actual,
    guidance_revisions, reported_quarterly_actuals, structured_guidance,
)


def _load(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _compact(text: str) -> str:
    return ' '.join(str(text).split())


def _documents(run: Path, packet: dict) -> dict[str, dict]:
    selection = _load(run / '02_step_2_output.json')
    current = selection.get('8-K') or {}
    docs = {}
    candidates = [('8-K_exhibit_99_1.txt', current.get('accession'), current.get('filed') or str(current.get('accepted', ''))[:10])]
    for item in packet.get('history') or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get('path', ''))
        if name and Path(name).name == name and name == str(item.get('accession', '')) + '_99_1.txt':
            candidates.append(('guidance_history/' + name, item.get('accession'), item.get('filed')))
    cutoff = str(current.get('accepted', ''))[:10]
    for name, accession, filed in candidates:
        try:
            day = date.fromisoformat(str(filed)).isoformat()
            if not accession or not cutoff or day > cutoff or (name != '8-K_exhibit_99_1.txt' and day >= cutoff):
                continue
            path = run / name
            text = path.read_text(encoding='utf-8', errors='replace')
            docs[name] = {'text': text, 'accession': str(accession), 'filed': day, 'path': path}
        except (OSError, TypeError, ValueError):
            continue
    return docs


def guidance_presentation(run: Path) -> dict:
    """Recheck saved guidance comparisons against the referenced filing text."""
    packet = _load(run / 'guidance_monitor.json')
    docs = _documents(run, packet)
    selection = _load(run / '02_step_2_output.json')
    annual = selection.get('10-K') or {}
    annual_filed = str(annual.get('accepted', ''))[:10]
    cutoff = str((selection.get('8-K') or {}).get('accepted', ''))[:10]
    if not annual_filed or not cutoff or annual_filed > cutoff:
        annual_filed = ''
    try:
        currency_line = _currency_evidence((run / '10-K.txt').read_text(encoding='utf-8', errors='replace')) if annual_filed else None
    except OSError:
        currency_line = None
    parsed = {}
    actuals = {}
    for name, doc in docs.items():
        parsed[name] = structured_guidance(doc['text'], doc['accession'], name)
        actuals[name] = reported_quarterly_actuals(doc['text'], doc['accession'], name, doc['filed'])
    fields = ('period', 'metric', 'target', 'units', 'basis', 'line')

    def valid(row):
        if not isinstance(row, dict):
            return False
        name = row.get('source_file'); doc = docs.get(name)
        return bool(doc and row.get('accession') == doc['accession'] and row.get('filed') == doc['filed']
                    and any(all(str(candidate.get(key, '')).lower() == str(row.get(key, '')).lower() for key in fields)
                            for candidate in parsed.get(name, [])))

    rows = []
    for source in [packet.get('guidance_rows') or [], *[item.get('guidance_rows') or [] for item in packet.get('history') or [] if isinstance(item, dict)]]:
        for row in source:
            if valid(row):
                rows.append(row)
    # Older saved packets may contain only raw disclosure excerpts. Reparse
    # their already-saved releases with the current deterministic extractor.
    for name, candidates in parsed.items():
        for candidate in candidates:
            row = {**candidate, 'filed':docs[name]['filed']}
            if valid(row):
                rows.append(row)
    unique = {}
    for row in rows:
        identity = tuple(str(row.get(k, '')).lower() for k in ('source_file','accession','period','metric','target','units','basis','line'))
        unique[identity] = row
    rows = list(unique.values())
    # The existing comparator enforces metric, period, accounting basis,
    # currency evidence, source dates, and unambiguous ranges.
    revisions = guidance_revisions(rows, currency_line, annual_filed)
    saved_actuals = []
    for item in packet.get('actuals') or []:
        if not isinstance(item, dict):
            continue
        name = item.get('source_file'); doc = docs.get(name)
        if not doc or item.get('accession') != doc['accession'] or item.get('filed') != doc['filed']:
            continue
        keys = ('metric', 'year', 'quarter', 'value', 'rounding', 'units', 'basis', 'line')
        if any(all(str(x.get(k)) == str(item.get(k)) for k in keys) for x in actuals.get(name, [])):
            saved_actuals.append(item)
    for name, candidates in actuals.items():
        saved_actuals.extend(candidates)
    unique_actuals = {}
    for item in saved_actuals:
        identity = tuple(str(item.get(k, '')) for k in ('source_file','accession','metric','year','quarter','value','basis','line'))
        unique_actuals[identity] = item
    saved_actuals = list(unique_actuals.values())
    delivery = compare_delivery(rows, saved_actuals, currency_line, annual_filed)
    return {'rows': rows, 'revisions': revisions, 'delivery': delivery, 'documents': docs,
            'current_accession': (selection.get('8-K') or {}).get('accession')}


def revision_table(data: dict) -> list[dict]:
    """One latest revision per matching metric, period, units and basis."""
    latest = {}
    for row in data.get('revisions') or []:
        key = tuple(str(row.get(k, '')).lower() for k in ('metric', 'period', 'units', 'basis'))
        if key not in latest or str(row['current'].get('filed', '')) > str(latest[key]['current'].get('filed', '')):
            latest[key] = row
    labels = {'raised':'Raised', 'cut':'Lowered', 'reaffirmed':'Unchanged', 'mixed':'Mixed'}
    result=[]
    for row in sorted(latest.values(), key=lambda x: (str(x['current'].get('filed', '')), x['metric']), reverse=True):
        result.append({'Metric': row['metric'], 'Forecast period': row['period'],
                       'Previous guidance': row['prior']['target'], 'Latest guidance': row['current']['target'],
                       'Revision': labels.get(row['change'], row['change']), 'Basis': row['basis'], 'Units': row['units'],
                       'Previous source': f"{row['prior']['source_file']}:{row['prior']['line']}",
                       'Latest source': f"{row['current']['source_file']}:{row['current']['line']}"})
    return result


def guidance_interpretation(row: dict) -> str:
    """Explain the direction without assuming that a higher number is favorable."""
    metric = str(row.get('metric', 'the metric'))
    period = str(row.get('period', 'the forecast period'))
    change = row.get('change')
    direction = {'raised':'raised', 'cut':'lowered', 'reaffirmed':'kept unchanged', 'mixed':'changed the bounds of'}.get(change, 'updated')
    text = f'Management {direction} its {metric} outlook for {period}.'
    if re.search(r'\b(?:revenue|sales)\b', metric, re.I) and change in ('raised', 'cut'):
        text += (' The new range implies stronger expected sales than the previous range.' if change == 'raised'
                 else ' The new range implies weaker expected sales than the previous range.')
        text += ' Profit and cash flow may respond differently.'
    else:
        text += ' Compare the actual result with the same metric and accounting basis; a numerical change alone does not establish its effect on value.'
    return text


def summary_guidance(data: dict, limit: int = 8) -> list[dict]:
    current = data.get('current_accession')
    revisions = [r for r in (data.get('revisions') or []) if r.get('current', {}).get('accession') == current]
    latest = revision_table({'revisions': revisions})
    keys = {(r['Metric'].lower(), r['Forecast period'].lower(), r['Basis'].lower(), r['Units'].lower()) for r in latest}
    grouped = {}
    for row in data.get('rows') or []:
        if row.get('accession') != current:
            continue
        key = (str(row.get('metric', '')).lower(), str(row.get('period', '')).lower(), str(row.get('basis', '')).lower(), str(row.get('units', '')).lower())
        grouped.setdefault(key, []).append(row)
    for key, candidates in grouped.items():
        if key in keys:
            continue
        if len({str(row.get('target', '')) for row in candidates}) != 1:
            continue
        row = candidates[0]
        keys.add(key)
        latest.append({'Metric':row['metric'], 'Forecast period':row['period'], 'Previous guidance':'—',
                       'Latest guidance':row['target'], 'Revision':'Not compared', 'Basis':row['basis'], 'Units':row['units'],
                       'Previous source':'', 'Latest source':f"{row['source_file']}:{row['line']}"})
    return latest[:limit]


def chart_groups(data: dict) -> dict:
    """Group matching revisions and matched actuals without combining bases."""
    groups = {}
    def key(row):
        return tuple(str(row.get(k, '')).strip().lower() for k in ('metric', 'period', 'units', 'basis'))
    def add_point(group, row, interval):
        if not all(math.isfinite(float(value)) for value in interval):
            return
        point_key = (row['filed'], row['accession'])
        ambiguous = group.setdefault('_ambiguous', set())
        if point_key in ambiguous:
            return
        point = {'date':row['filed'],'low':float(interval[0]),'high':float(interval[1]),'target':row['target'],'source':f"{row['source_file']}:{row['line']} · {row['accession']}"}
        previous = group['points'].get(point_key)
        if previous and (previous['low'], previous['high']) != (point['low'], point['high']):
            group['points'].pop(point_key)
            ambiguous.add(point_key)
        else:
            group['points'][point_key] = point
    for row in data.get('rows') or []:
        interval = display_range(row)
        if interval and None not in interval:
            k=key(row)
            group=groups.setdefault(k, {'metric':row['metric'],'period':row['period'],'units':row['units'],'basis':row['basis'],'points':{},'actuals':[]})
            add_point(group,row,interval)
    for revision in data.get('revisions') or []:
        k = key(revision); group = groups.setdefault(k, {'metric': revision['metric'], 'period':revision['period'], 'units':revision['units'], 'basis':revision['basis'], 'points':{}, 'actuals':[]})
        for row in (revision['prior'], revision['current']):
            interval = _range(row)
            if interval and None not in interval:
                add_point(group,row,interval)
    for delivery in data.get('delivery') or []:
        source=delivery['guidance_source']; k=key(source)
        group=groups.setdefault(k, {'metric':source['metric'], 'period':source['period'], 'units':source['units'], 'basis':source['basis'], 'points':{}, 'actuals':[]})
        interval=_range(source)
        if interval and None not in interval:
            add_point(group,source,interval)
        actual=delivery['actual']
        value=float(actual['value'])
        if math.isfinite(value):
            group['actuals'].append({'date':actual['filed'], 'value':value, 'outcome':delivery['outcome'], 'display':format_guidance_actual(actual), 'source':f"{actual['source_file']}:{actual['line']} · {actual['accession']}"})
    return {k:v for k,v in groups.items() if v['points']}


def display_range(row: dict):
    """Parse a disclosed symmetric tolerance for display, not accuracy scoring."""
    interval = _range(row)
    if interval is not None:
        return interval
    target = str(row.get('target', ''))
    hit = re.fullmatch(r'\$\s*([\d,.]+)\s*(billion|million),?\s+plus or minus\s+([\d.]+)\s*%', target, re.I)
    if not hit:
        return None
    try:
        unit = '$ ' + hit[2].lower()
        if row.get('units') != unit:
            return None
        midpoint = Decimal(hit[1].replace(',', '')) * (Decimal(1_000_000_000) if unit == '$ billion' else Decimal(1_000_000))
        tolerance = Decimal(hit[3]) / 100
        if midpoint <= 0 or not 0 <= tolerance < 1:
            return None
        return midpoint * (1-tolerance), midpoint * (1+tolerance)
    except (InvalidOperation, ValueError):
        return None


_QUOTE_AFTER = re.compile(r'[“"](?P<quote>[^”"\n]{15,1500})[”"]\s*,?\s*(?:said|stated|commented)\s+(?P<speaker>[^\n.]{5,150})(?:\.|$)', re.I)
_QUOTE_BEFORE = re.compile(r'^(?P<speaker>[^\n:]{5,150}?),?\s*(?:said|stated|commented)\s*:\s*[“"](?P<quote>[^”"\n]{15,1500})[”"]', re.I)
_TOPICS = ((r'\b(?:demand|customer|revenue|sales|growth|subscription|cloud|momentum)\b', 'Demand and growth', 'Watch subsequent revenue and customer activity to see whether the stated trend continues.'),
           (r'\b(?:margin|profit|earnings|cost|efficien|productivity)\w*\b', 'Profitability', 'Compare later financial results with management’s stated priorities.'),
           (r'\b(?:invest|infrastructure|capital|expand|capacity|strateg|product|launch|roadmap)\w*\b', 'Investment and strategy', 'Track execution and cash needs to assess whether the initiative supports future growth.'),
           (r'\b(?:risk|challenge|weak|declin|uncertain|tariff|softer)\w*\b', 'Risk', 'Monitor whether the stated risk changes future demand, costs or cash flow.'))


def management_commentary(data: dict, limit: int = 4) -> list[dict]:
    """Extract only quotations with an adjacent named speaker and saved source."""
    found=[]; seen=set()
    documents=sorted(data.get('documents', {}).items(), key=lambda x: (x[1]['filed'], x[0] == '8-K_exhibit_99_1.txt'), reverse=True)
    for name, doc in documents:
        for number, line in enumerate(doc['text'].splitlines(), 1):
            for pattern in (_QUOTE_BEFORE, _QUOTE_AFTER):
                for match in pattern.finditer(line):
                    quote=_compact(match['quote']); speaker=_compact(match['speaker']).strip(' ,')
                    if pattern is _QUOTE_AFTER:
                        # A quotation immediately after the named speaker on
                        # the same line continues that attribution.
                        continuation = re.match(r'\s*[“"]([^”"\n]{15,1500})[”"]', line[match.end():])
                        if continuation and any(re.search(expression, continuation[1], re.I) for expression,_,_ in _TOPICS):
                            quote = _compact(continuation[1])
                    # Keep the first complete sentence when the full quote is
                    # long; the wording remains a contiguous source excerpt.
                    sentences=re.split(r'(?<=[.!?])\s+', quote)
                    if len(quote)>350 and len(sentences)>1:
                        quote=next((sentence for sentence in sentences if len(sentence)<=350 and any(re.search(expression,sentence,re.I) for expression,_,_ in _TOPICS)), sentences[0])
                    if not 15 <= len(quote) <= 500 or len(speaker)>140 or not re.search(r'\b(?:chief|ceo|cfo|president|chair|officer|director|executive)\b', speaker, re.I):
                        continue
                    topic=next(((title, implication) for expression,title,implication in _TOPICS if re.search(expression,quote,re.I)),None)
                    if not topic or (quote.lower(),speaker.lower()) in seen:
                        continue
                    seen.add((quote.lower(),speaker.lower()))
                    score = (3 * bool(re.search(r'\b(?:outlook|guidance|demand|revenue|sales|margin|profit)\b', quote, re.I))
                             + 2 * bool(re.search(r'\d', quote))
                             + bool(re.search(r'\b(?:risk|challenge|soft|weak|declin)\w*\b', quote, re.I)))
                    found.append({'quote':quote,'speaker':speaker,'date':doc['filed'],'source_file':name,'line':number,'accession':doc['accession'],'topic':topic[0],'implication':topic[1], '_score':score})
    found.sort(key=lambda item: (item['date'],item['_score']), reverse=True)
    for item in found:
        item.pop('_score')
    return found[:limit]
