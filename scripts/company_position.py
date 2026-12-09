"""Conservative, line-cited company context and demand assessment.

Only exact saved filing excerpts are reported. A score is withheld unless a
comparable, explicitly stated recent change can be identified safely.
"""
from __future__ import annotations
import re
import json
import math
from datetime import date
from pathlib import Path


def lines(path):
    try:
        return path.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return []


def pick(data, patterns, min_len=25, max_len=330):
    for pattern in patterns:
        for index, raw in enumerate(data, 1):
            value = ' '.join(raw.split())
            if min_len <= len(value) <= max_len and re.search(pattern, value, re.I):
                return index, value
    return None


def cite(item, name):
    return f'{item[1]} <!-- [source: line|file={name}|line={item[0]}] -->'



def annual_fact(facts, key, version='current'):
    concept = facts.get('concepts', {}).get(key) or {}
    row = concept.get(version) or {}
    value = row.get('val')
    try:
        start, end = date.fromisoformat(row['start']), date.fromisoformat(row['end'])
    except (KeyError, TypeError, ValueError):
        return None
    if (not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value)
            or not 330 <= (end - start).days <= 380 or not concept.get('tag')):
        return None
    source = f"<!-- [source: xbrl|tag={concept['tag']}|period={row['start']}:{row['end']}|value={value}] -->"
    return value, end, source


def comparable(*facts):
    return all(facts) and len({item[1] for item in facts}) == 1


def packet(run_dir, name):
    try:
        result = json.loads((run_dir / name).read_text(encoding='utf-8'))
        return result if isinstance(result, dict) else {}
    except (OSError, ValueError):
        return {}


def guidance_context(run_dir):
    """Reuse matched guidance revisions; cite only saved, correctly mapped files."""
    data = packet(run_dir, 'guidance_monitor.json')
    revisions = data.get('guidance_revisions') or []
    candidates = [r for r in revisions if r.get('current', {}).get('accession') == data.get('current_accession')
                  and re.fullmatch(r'(?:net |total |product )?revenue(?: growth)?', str(r.get('metric', '')), re.I)
                  and r.get('change') in ('cut', 'raised', 'reaffirmed')]
    if not candidates:
        return ''
    candidate = next((r for r in candidates if re.search(r'full.year|^20\d{2}$', str(r.get('period', '')), re.I)), candidates[0])
    def source(row, require_target=True):
        name, line = str(row.get('source_file', '')), str(row.get('line', ''))
        if name != '8-K_exhibit_99_1.txt' and not re.fullmatch(r'guidance_history/\d{10}-\d{2}-\d{6}_99_1\.txt', name):
            return ''
        saved = lines(run_dir / name)
        if not line.isdigit() or not 1 <= int(line) <= len(saved):
            return ''
        # Require target numbers to appear in the saved line; do not promote a
        # malformed structured comparison into a narrative claim.
        target = ' '.join(str(row.get('target', '')).split())
        if require_target and (not target or target not in ' '.join(saved[int(line)-1].split())):
            return ''
        return f'<!-- [source: line|file={name}|line={line}] -->'
    prior, current = candidate['prior'], candidate['current']
    old_source, new_source = source(prior), source(current)
    if not old_source or not new_source:
        return ''
    direction = {'cut': 'lowered', 'raised': 'raised', 'reaffirmed': 'reaffirmed'}[candidate['change']]
    metric, period = candidate['metric'], candidate['period']
    horizon = 'full-year ' if re.search(r'full.year|^20\d{2}$', str(period), re.I) else 'matching-period '
    same = [r for r in revisions if r.get('change') == 'cut'
            and str(r.get('metric', '')).casefold() == str(metric).casefold()
            and str(r.get('period', '')).casefold() == str(period).casefold()
            and r.get('units') == candidate.get('units') and r.get('basis') == candidate.get('basis')]
    same.sort(key=lambda r: str(r.get('current', {}).get('filed', '')))
    chain = []
    for row in same:
        left, right = source(row.get('prior', {})), source(row.get('current', {}))
        if not left or not right or (chain and chain[-1]['current'].get('accession') != row['prior'].get('accession')):
            chain = []
        if left and right:
            chain.append(row)
    repeated = (candidate['change'] == 'cut' and len(chain) >= 2
                and chain[-1]['current'].get('accession') == candidate['current'].get('accession'))
    statement = (f"**Guidance revision:** Management {direction} its {horizon}{metric} outlook {'repeatedly across the saved releases' if repeated else 'versus the previous saved target'}. "
                 f"{' '.join(source(x['prior']) for x in chain) if repeated else old_source} {new_source} The comparison uses the same metric, period and basis; the earliest saved target may not be the original.")
    deliveries = [x for x in data.get('guidance_delivery') or []
                  if x.get('outcome') == 'exceeded' and x.get('actual', {}).get('accession') == data.get('current_accession')]
    if deliveries and candidate['change'] == 'cut':
        row = deliveries[0]
        actual, guided = source(row.get('actual', {}), require_target=False), source(row.get('guidance_source', {}))
        # Delivery sources do not necessarily carry target in the actual row;
        # retain a neutral distinction unless both source records can be checked.
        if actual and guided:
            statement += ' A recent comparable result exceeded the filed target, but the full-year cut signals a weaker outlook. ' + actual + ' ' + guided
    return statement

def build(run_dir: Path):
    facts = packet(run_dir, 'facts.json')
    annual = lines(run_dir / '10-K.txt')
    release = lines(run_dir / '8-K_exhibit_99_1.txt')
    business = pick(annual, [r'^our platform is .*powers .*cloud', r'^our company operates in .*lines of business', r'^we (?:offer|provide|sell|design|develop) (?:a |an |our )?(?:comprehensive |broad |global |number of |range of )?(?:line |portfolio |platform |products|services)', r'^we sell our platform', r'^we generate (?:net )?revenue'], max_len=500)
    period = pick(release, [r'^for the (?:first|second|third|fourth) quarter of .* compared to', r'financial results for the (?:first|second|third|fourth) quarter', r'reports (?:financial results for the )?(?:first|second|third|fourth) quarter'], min_len=20, max_len=300)
    result = pick(release, [r'^(?:net|total) revenues?\s+(?:increased|decreased|grew|declined)\s+\d', r'^(?:product |total )?revenue of .*\b(?:year.over.year|year over year)\b.*\b(?:growth|decline)', r'^comparable sales (?:increased|decreased|grew|declined)'], min_len=30)
    channels = pick(annual, [r'^we generate net revenue .*through', r'^we sell our platform primarily through', r'^our concentrate operations .*generate net operating revenues'], max_len=2000)
    geographic = pick(release, [r'^(?:americas|international|north america|europe|asia) (?:net )?revenues? (?:increased|decreased|grew|declined)'])
    guidance = pick(release, [r'^(?:for .*?,?\s*)?(?:the )?company (?:now )?expects (?:net |total |product )?revenue'], max_len=550)
    activity = pick(release, [r'^comparable sales (?:increased|decreased|grew|declined)', r'^(?:net|total) revenues?\s+(?:increased|decreased|grew|declined)\s+\d', r'^product revenue of .*year.over.year.*growth'], min_len=25)
    action = pick(release, [r'^the company plans to (?:exit|open|expand|invest|launch)', r'^grew total customers .*year.over.year'], max_len=1000)
    strength = pick(release, [r'^income from operations (?:increased|decreased|grew|declined)', r'^operating margin was', r'^net revenue retention rate'], max_len=450)
    overview = []
    if business:
        text = business[1].split(' Our apparel assortment includes:')[0]
        overview.append('Annual filing, business model: ' + cite((business[0], text), '10-K.txt'))
    if channels:
        first = re.split(r'(?<!\d)\.\s+', channels[1], maxsplit=1)[0].rstrip('.') + '.'
        if len(first) <= 350:
            overview.append('Annual filing, sales channel: ' + cite((channels[0], first), '10-K.txt'))
    if period:
        overview.append('Latest release, period: ' + cite(period, '8-K_exhibit_99_1.txt'))
    if result:
        overview.append('Latest release, reported result: ' + cite(result, '8-K_exhibit_99_1.txt'))
    if geographic:
        overview.append('Geographic result: ' + cite(geographic, '8-K_exhibit_99_1.txt'))
    if action and re.search(r'plans to exit', action[1], re.I):
        first = re.split(r'(?<!\d)\.\s+', action[1], maxsplit=1)[0].rstrip('.') + '.'
        overview.append('Recent management action: ' + cite((action[0], first), '8-K_exhibit_99_1.txt'))
    if not result:
        overview.append('The saved release does not establish a safely extracted comparable revenue result.')
    if result and re.search(r'decreased|declined|decline', result[1], re.I):
        overview.append('Investor interpretation: Recent deterioration can pressure the earnings base if it continues.')
    elif result:
        overview.append('Investor interpretation: The reported change is evidence of recent demand, but does not establish that the same pace will continue.')
    market = ['Analytical assessments, not issuer-reported facts. Demand: decline 2/5, flat to below ten percent growth 3/5, at least ten percent growth 4/5; an explicit forecast decline caps the score at 2/5. Expansion: latest annual operating cash flow covering capital spending plus evidence of execution gives 4/5; an announced exit and coverage gives 2/5. Durability: two comparable profitable years and non-declining recent demand give 4/5; two years of losses or declining operating income with declining demand give 2/5. Other combinations receive no score. Plans are not proof of execution; these limited signals do not establish an enduring competitive advantage.']
    change = None
    if activity:
        text = activity[1]
        match = re.search(r'\b(increased|decreased|grew|declined)\s+(\d+(?:\.\d+)?)%', text, re.I)
        if not match:
            match = re.search(r'\b(\d+(?:\.\d+)?)%\s+year.over.year\s+(growth|decline)', text, re.I)
            change = (-1 if match and match.group(2).lower() == 'decline' else 1) * float(match.group(1)) if match else None
        else:
            change = (-1 if match.group(1).lower() in ('decreased', 'declined') else 1) * float(match.group(2))
        if change is not None:
            score = 2 if change < 0 else 4 if change >= 10 else 3
            if guidance and re.search(r'\brepresenting a decline of \d+(?:\.\d+)?%', guidance[1], re.I):
                score = min(score, 2)
            market.append(f'**Demand momentum: {score}/5** — Recent comparable demand: ' + cite(activity, '8-K_exhibit_99_1.txt'))
        else:
            market.append('**Demand momentum: not scored** — A safely comparable change is unavailable.')
    else:
        market.append('**Demand momentum: not scored** — A safely comparable change is unavailable.')
    if guidance:
        sentence = re.split(r'(?<!\d)\.\s+', guidance[1], maxsplit=1)[0].rstrip('.') + '.'
        market.append('Management outlook: ' + cite((guidance[0], sentence), '8-K_exhibit_99_1.txt'))
    revision = guidance_context(run_dir)
    if revision:
        market.append(revision)
    cfo, capex = annual_fact(facts, 'cash_from_operations'), annual_fact(facts, 'capex')
    current_op, prior_op = annual_fact(facts, 'operating_income'), annual_fact(facts, 'operating_income', 'prior')
    aligned = comparable(cfo, capex)
    cash_support = aligned and cfo[0] >= capex[0] >= 0
    execution = action and re.search(r'^grew total customers .*year.over.year', action[1], re.I)
    exit_plan = action and re.search(r'^the company plans to exit', action[1], re.I)
    if cash_support and (execution or exit_plan):
        score = 4 if execution else 2
        why = ('Recent customer growth demonstrates execution; annual operating cash flow covered capital spending. The comparison does not establish future growth.' if execution else
               'The announced exit reduces product scope; annual operating cash flow covered capital spending. An exit is a plan, not proof of successful restructuring.')
        market.append(f'**Expansion capacity: {score}/5** — {why} {cfo[2]} {capex[2]} <!-- [source: line|file=8-K_exhibit_99_1.txt|line={action[0]}] -->')
    else:
        market.append('**Expansion capacity: not scored** — Comparable funding and execution or exit evidence is insufficient under the stated rule.')
        if action:
            market.append('Reported capacity context: ' + cite(action, '8-K_exhibit_99_1.txt'))
    # Require adjacent annual periods; never interpret non-comparable periods as a trend.
    annual_pair = (current_op and prior_op and 350 <= (current_op[1] - prior_op[1]).days <= 380)
    if annual_pair and change is not None and business:
        if current_op[0] < 0 and prior_op[0] < 0:
            score, reason = 2, 'Two annual operating losses limit evidence of durable profitability despite the recent demand trend.'
        elif current_op[0] > 0 and prior_op[0] > 0 and current_op[0] < prior_op[0] and change < 0:
            score, reason = 2, 'Annual operating income fell and recent demand declined; historical profitability does not establish resilience.'
        elif current_op[0] > 0 and prior_op[0] > 0 and change >= 0:
            score, reason = 4, 'Two profitable annual periods and non-declining recent demand support resilience, but do not establish a competitive moat.'
        else:
            score, reason = None, ''
        if score:
            market.append(f'**Strategic durability: {score}/5** — {reason} {current_op[2]} {prior_op[2]} ' + cite(activity, '8-K_exhibit_99_1.txt'))
        else:
            market.append('**Strategic durability: not scored** — The available evidence does not satisfy a stated scoring case.')
    else:
        market.append('**Strategic durability: not scored** — Comparable annual operating income, recent demand or business-model evidence is missing.')
    if strength:
        market.append('Reported profitability or customer context: ' + cite(strength, '8-K_exhibit_99_1.txt'))
    return '\n\n'.join(overview), '\n\n'.join(market)


def replace_sections(report: str, run_dir: Path) -> str:
    overview, market = build(run_dir)
    for name, text in [('Overview', overview), ('Market Positioning and Growth Outlook', market)]:
        pattern = r'(?ms)(^## ' + re.escape(name) + r'\s*\n).*?(?=^## |\Z)'
        report = re.sub(pattern, lambda match: match.group(1) + '\n' + text + '\n\n', report, count=1)
    return report
