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
            statement += (' A recent comparable result exceeded the filed target, but the ' + ('full-year' if horizon == 'full-year ' else 'matching-period') + ' cut signals a weaker outlook. ') + actual + ' ' + guided
    return statement

def build(run_dir: Path):
    facts = packet(run_dir, 'facts.json')
    annual = lines(run_dir / '10-K.txt')
    release = lines(run_dir / '8-K_exhibit_99_1.txt')
    business = pick(annual, [r'^our platform is .*powers .*cloud', r'^our company operates in .*lines of business', r'^the company designs?, manufactures? and markets?\b', r'^with .{0,100}\b(?:is|are)\b.{0,100}\bmanufacturer of\b', r'^we (?:offer|provide|sell|design|develop) (?:a |an |our )?(?:comprehensive |broad |global |number of |range of )?(?:line |portfolio |platform |products|services)', r'^we sell our platform', r'^we generate (?:net )?revenue'], max_len=700)
    # Restrict issuer descriptions to Item 1. A risk disclosure elsewhere
    # can contain the same business vocabulary but does not explain the model.
    from scripts.peer_suitability import principal_business
    annual_text = '\n'.join(annual)
    sections = []
    for heading in re.finditer(r'(?im)^\s*item\s*1\.?\s+business\.?\s*$', annual_text):
        tail = annual_text[heading.end():heading.end()+35000]
        end = re.search(r'(?im)^\s*item\s*1a\.?\s+risk factors\b', tail)
        if end and end.start() >= 500:
            sections.append(tail[:end.start()])
    section = max(sections, key=len) if sections else principal_business(annual_text)
    offset = annual_text.find(section) if section else -1
    if offset >= 0:
        for index, raw in enumerate(section.splitlines(), 1):
            if business:
                break
            sentence = re.split(r'(?<!Inc\.)(?<!Corp\.)(?<=[.!?])\s+(?=[A-Z])', ' '.join(raw.split()))[0]
            if (40 <= len(sentence) <= 450 and re.search(r'\bis\s+(?:a|an)\s+.{0,100}\b(?:retailer|manufacturer|provider|distributor|operator|platform|company)\b', sentence, re.I)
                    and not re.search(r'\b(?:risk|failure|could|may|unable|uncertainty)\b', sentence, re.I)):
                business = (annual_text.count('\n', 0, offset) + index, sentence)
                break
    if not business:
        business = pick(annual, [r'^our platform is .*powers .*cloud', r'^our company operates in .*lines of business', r'^the company designs?, manufactures? and markets?\b', r'^with .{0,100}\b(?:is|are)\b.{0,100}\bmanufacturer of\b', r'^we (?:offer|provide|sell|design|develop) (?:a |an |our )?(?:comprehensive |broad |global |number of |range of )?(?:line |portfolio |platform |products|services)', r'^we sell our platform', r'^we generate (?:net )?revenue'], max_len=700)
    if not business:
        business = pick(annual, [r'^we operate membership warehouses and e.commerce'], max_len=2200)
    if not business:
        from scripts.peer_suitability import principal_business
        annual_text='\n'.join(annual)
        section=principal_business(annual_text)
        offset=annual_text.find(section) if section else -1
        if offset >= 0:
            candidate=pick(section.splitlines()[:30], [r'\bwe (?:build|develop|provide|offer|sell)\b.*\b(?:platform|software|products?|services?|tools|applications?)\b'], max_len=700)
            if candidate:
                business=(annual_text.count('\n',0,offset)+candidate[0],candidate[1])
    period = pick(release, [r'^for the (?:first|second|third|fourth) quarter of .* compared to', r'^.{1,100}announced the following results for the quarter ended .*corresponding period', r'financial results for the (?:first|second|third|fourth) quarter', r'reports (?:financial results for the )?(?:first|second|third|fourth) quarter'], min_len=20, max_len=300)
    result = pick(release, [r'^(?:net|total) revenues?\s+(?:increased|decreased|grew|declined)\s+\d', r'^revenue was \$[\d.]+ (?:million|billion) and (?:increased|decreased) \d+(?:\.\d+)?%', r'^today announced financial results.*the company posted quarterly revenue of.*(?:up|down) \d+(?:\.\d+)? percent year over year', r'^(?:product |total )?revenue of .*\b(?:year.over.year|year over year)\b.*\b(?:growth|decline)', r'^\w+ achieved (?:record )?revenue of .*\byear.over.year growth\b', r'^comparable sales (?:increased|decreased|grew|declined)'], min_len=30, max_len=450)
    if result and re.match(r'^today announced financial results', result[1], re.I):
        sentences = re.split(r'(?<=[.!?])\s+(?=[A-Z])', result[1])
        if len(sentences) >= 2:
            period, result = (result[0], 'The company ' + sentences[0]), (result[0], sentences[1])
    if (result and re.match(r'^revenue was ', result[1], re.I)
            and not re.search(r'year.over.year|year over year', result[1], re.I)
            and not (period and re.search(r'compar(?:ed|ison).*corresponding period', period[1], re.I))):
        result = None
    # Releases often put the comparison in a headline or a complete sentence,
    # with either percent or % and with a prior-year rather than a year-over-year label.
    if not result:
        for index, raw in enumerate(release, 1):
            for sentence in re.split(r'(?<=\.)\s+(?=[A-Z])', ' '.join(raw.split())):
                if (re.search(r'\b(?:net sales|total revenue|revenue)\b', sentence, re.I)
                    and re.search(r'\b(?:increased|decreased|up|down|grew|declined)\s+\d+(?:\.\d+)?\s*(?:%|percent)', sentence, re.I)
                    and re.search(r'\b(?:last year|year.over.year|year over year|a year ago|prior year)\b', sentence, re.I)
                    and not re.search(r'\bexcluding\b', sentence, re.I)
                    and len(sentence) <= 400):
                    result = (index, sentence)
                    break
            if result:
                break
    if not result:
        result = pick(release, [r'^sales and revenues for .* were .*\b\d+(?:\.\d+)?% (?:increase|decrease) compared with'], min_len=30, max_len=400)
        if result:
            result = (result[0], re.split(r'(?<=\.)\s+(?=[A-Z])', result[1])[0])
    split_measure = None
    if not result:
        for index, raw in enumerate(release[:-1]):
            label = ' '.join(raw.split())
            following = ' '.join(release[index + 1].split())
            if (re.fullmatch(r'(?:net|total) sales', label, re.I)
                    and re.match(r'^(?:increased|decreased) \d+(?:\.\d+)?% to \$[\d,.]+ (?:million|billion) in the (?:first|second|third|fourth) quarter, compared with \$[\d,.]+ (?:million|billion) in (?:first|second|third|fourth) quarter 20\d{2}', following, re.I)):
                sentence = re.split(r'\.\s+(?=[A-Z])', following, maxsplit=1)[0].rstrip('.') + '.'
                split_measure = (index + 1, label)
                result = (index + 2, 'It ' + sentence)
                break
        if split_measure and not period:
            period = pick(release, [r'^.{0,120}today announced financial results for its .*quarter ended'], max_len=400)
    channels = pick(annual, [r'^we generate net revenue .*through', r'^we sell our platform primarily through', r'^we sell (?:our |finished )?products? primarily through', r'^the company.s customers .*the company sells.*through', r'^our concentrate operations .*generate net operating revenues'], max_len=2000)
    revenue_model = pick(annual, [r'^subscription revenue (?:is|consists|primarily|includes|represented)', r'^.*(?:software.based subscription revenue|revenue associated with .* consists of)'], max_len=700)
    products = pick(annual, [r'^our (?:digital media )?products.*\b(?:include|help|consist)', r'^our products include'], max_len=2500)
    geographic = pick(release, [r'^(?:americas|international|north america|europe|asia) (?:net )?revenues? (?:increased|decreased|grew|declined)'])
    guidance = pick(release, [r'^(?:for .*?,?\s*)?(?:the )?company (?:now )?expects (?:net |total |product )?revenue'], max_len=550)
    activity = pick(release, [r'^comparable sales (?:increased|decreased|grew|declined)', r'^(?:net|total) revenues?\s+(?:increased|decreased|grew|declined)\s+\d', r'^product revenue of .*year.over.year.*growth', r'^\w+ achieved (?:record )?revenue of .*year.over.year growth'], min_len=25, max_len=450)
    if not activity and result:
        activity = result
    action = pick(release, [r'^the company plans to (?:exit|open|expand|invest|launch)', r'^grew total customers .*year.over.year'], max_len=1000)
    strength = pick(release, [r'^income from operations (?:increased|decreased|grew|declined)', r'^operating margin was', r'^net revenue retention rate'], max_len=450)
    overview = []
    if business:
        text = business[1].split(' Our apparel assortment includes:')[0]
        if re.match(r'^we operate membership warehouses', text, re.I):
            text = re.split(r'(?<!\d)\.\s+(?=[A-Z])', text, maxsplit=1)[0].rstrip('.') + '.'
        if re.match(r'^(?:the company designs?|with .{0,200}\bmanufacturer of\b)', text, re.I):
            text = re.split(r'(?<!\d)\.\s+(?=[A-Z])', text, maxsplit=1)[0].rstrip('.') + '.'
        overview.append('Annual filing, business model: ' + cite((business[0], text), '10-K.txt'))
    activities = [pick(annual, [pattern], max_len=1200) for pattern in (
        r'^we serve consumers through (?:our )?(?:online and physical )?stores',
        r'^we serve developers and enterprises .* through ',
        r'^we provide advertising services to ')]
    activities = [item for item in activities if item and (not business or item[0] != business[0])]
    if len(activities) >= 2:
        segments = pick(annual, [r'^we have organized our operations into .*segments'], max_len=700)
        if segments:
            first = re.split(r'(?<!\d)\.\s+(?=[A-Z])', segments[1], maxsplit=1)[0].rstrip('.') + '.'
            overview.append('Annual filing, operating segments: ' + cite((segments[0], first), '10-K.txt'))
        for item in activities:
            first = re.split(r'(?<!\d)\.\s+(?=[A-Z])', item[1], maxsplit=1)[0].rstrip('.') + '.'
            if len(first) <= 350:
                overview.append('Annual filing, business activity: ' + cite((item[0], first), '10-K.txt'))
    # Segment descriptions are more representative than the first product
    # sentence in a long business section. Require multiple distinct labels.
    segment_descriptions = []
    for index, raw in enumerate(annual, 1):
        text = ' '.join(raw.split())
        if (re.match(r'^the [A-Za-z][A-Za-z &/-]{1,50} segment includes\b', text, re.I)
                and 30 <= len(text) <= 350
                and all(text.casefold() != item[1].casefold() for item in segment_descriptions)):
            segment_descriptions.append((index, text))
        if len(segment_descriptions) == 3:
            break
    if len(segment_descriptions) >= 2:
        overview.extend('Annual filing, business segment: ' + cite(item, '10-K.txt')
                        for item in segment_descriptions)
    membership = pick(annual, [r'^membership fee revenue (?:increased|decreased|grew|declined).*\bin 20\d{2}\b'], max_len=1000)
    if membership:
        membership = (membership[0], re.split(r'(?<!\d)\.\s+(?=[A-Z])', membership[1], maxsplit=1)[0].rstrip('.') + '.')
    if membership and business and re.search(r'\bmembership\b', business[1], re.I):
        overview.append('Annual filing, membership revenue: ' + cite(membership, '10-K.txt'))
    if channels:
        sentences = re.split(r'(?<!\d)\.\s+(?=[A-Z])', channels[1])
        first = next((part for part in sentences if re.search(r'\b(?:sell|sells|generate|generates)\b.*\bthrough\b', part, re.I)), sentences[0]).rstrip('.') + '.'
        if len(first) <= 350:
            overview.append('Annual filing, sales channel: ' + cite((channels[0], first), '10-K.txt'))
    if products and (not business or products[0] != business[0]):
        sentence = re.split(r'(?<!\d)\.\s+', products[1], maxsplit=1)[0].rstrip('.') + '.'
        examples = re.search(r'\b(?:These offerings include|Our products include)\s+[^;.!?]{20,300}', products[1], re.I)
        if examples and examples.group(0).lower() not in sentence.lower() and len(sentence) + len(examples.group(0)) <= 550:
            sentence += ' ' + examples.group(0).rstrip(' ,') + '.'
        if len(sentence) <= 550:
            overview.append('Annual filing, products and markets: ' + cite((products[0], sentence), '10-K.txt'))
    if revenue_model and (not channels or revenue_model[0] != channels[0]):
        parts = re.split(r'(?<!\d)\.\s+', revenue_model[1])
        sentence = next((part for part in parts if re.search(r'subscription revenue|revenue associated',part,re.I)), parts[0]).rstrip('.') + '.'
        if len(sentence) <= 350:
            overview.append('Annual filing, revenue source: ' + cite((revenue_model[0], sentence), '10-K.txt'))
    if period:
        overview.append('Latest release, period: ' + cite(period, '8-K_exhibit_99_1.txt'))
    if split_measure:
        overview.append('Latest release, reported measure: ' + cite(split_measure, '8-K_exhibit_99_1.txt'))
    if result:
        overview.append('Latest release, reported result: ' + cite(result, '8-K_exhibit_99_1.txt'))
    segment_results = []
    for index, raw in enumerate(release, 1):
        text = ' '.join(raw.split())
        if re.match(r'^[A-Za-z][\w .&-]{1,60} segment (?:net )?sales (?:increased|decreased) \d+(?:\.\d+)?% year.over.year to \$[\d,.]+ (?:million|billion)', text, re.I):
            first = re.split(r'\.\s+(?=[A-Z])', text, maxsplit=1)[0].rstrip('.') + '.'
            segment_results.append((index, first))
        if len(segment_results) == 3:
            break
    if len(segment_results) >= 2:
        overview.extend('Latest release, segment sales: ' + cite(item, '8-K_exhibit_99_1.txt') for item in segment_results)
        overview.append('Investor interpretation: Different segment growth rates can change the business mix; compare segment operating income and investment needs as well as sales.')
    if geographic:
        overview.append('Geographic result: ' + cite(geographic, '8-K_exhibit_99_1.txt'))
    if action and re.search(r'plans to exit', action[1], re.I):
        first = re.split(r'(?<!\d)\.\s+', action[1], maxsplit=1)[0].rstrip('.') + '.'
        overview.append('Recent management action: ' + cite((action[0], first), '8-K_exhibit_99_1.txt'))
    if not result:
        overview.append('The saved release does not establish a safely extracted comparable revenue result.')
    if result and re.search(r'\b(?:decreased|declined|decline|down)\b', result[1], re.I):
        metric = 'Comparable-sales' if re.match(r'comparable sales', result[1], re.I) else 'Revenue'
        overview.append(f'Investor interpretation: A {metric.lower()} decline can pressure operating profit if costs do not fall with sales.')
    elif result and re.match(r'comparable sales', result[1], re.I):
        overview.append('Investor interpretation: Comparable-sales growth supports demand at existing locations; it does not by itself establish total revenue growth.')
    elif result and re.search(r'product revenue', result[1], re.I):
        overview.append('Investor interpretation: Product revenue growth supports the growth case; investors should compare it with the cost of delivering the product.')
    elif result:
        overview.append('Investor interpretation: Revenue growth supports the earnings base if margins and cash conversion hold up.')
    market = ['Analytical assessments, not issuer-reported facts. Demand: decline 2/5, flat to below ten percent growth 3/5, at least ten percent growth 4/5; an explicit forecast decline caps the score at 2/5. Expansion: latest annual operating cash flow covering capital spending plus evidence of execution gives 4/5; an announced exit and coverage gives 2/5. Durability: two comparable profitable years and non-declining recent demand give 4/5; two years of losses or declining operating income with declining demand give 2/5. Other combinations receive no score. Plans are not proof of execution; these limited signals do not establish an enduring competitive advantage.']
    change = None
    if activity:
        text = activity[1]
        match = re.search(r'\b(increased|decreased|grew|declined)\s+(\d+(?:\.\d+)?)\s*(?:%|percent)', text, re.I)
        if not match:
            signed = re.search(r'\b(up|down)\s+(\d+(?:\.\d+)?)\s*(?:%|percent)\s+(?:year.over.year|from a year ago)' , text, re.I)
            match = re.search(r'\b(\d+(?:\.\d+)?)%\s+year.over.year\s+(growth|decline)', text, re.I)
            change = ((-1 if signed.group(1).lower() == 'down' else 1) * float(signed.group(2)) if signed else
                      (-1 if match and match.group(2).lower() == 'decline' else 1) * float(match.group(1)) if match else None)
        else:
            change = (-1 if match.group(1).lower() in ('decreased', 'declined') else 1) * float(match.group(2))
        if change is None:
            reversed_change = re.search(r'\b(\d+(?:\.\d+)?)%\s+(increase|decrease) compared with', text, re.I)
            if reversed_change:
                change = float(reversed_change.group(1)) * (-1 if reversed_change.group(2).lower() == 'decrease' else 1)
        if change is not None:
            score = 2 if change < 0 else 4 if change >= 10 else 3
            if guidance and re.search(r'\brepresenting a decline of \d+(?:\.\d+)?%', guidance[1], re.I):
                score = min(score, 2)
            if split_measure:
                if period:
                    market.append('Recent comparison period: ' + cite(period, '8-K_exhibit_99_1.txt'))
                market.append('Recent reported measure: ' + cite(split_measure, '8-K_exhibit_99_1.txt'))
            if period and period[0] != activity[0] and re.match(r'^revenue was ', activity[1], re.I):
                market.append('Recent comparison period: ' + cite(period, '8-K_exhibit_99_1.txt'))
            market.append(f'**Demand momentum: {score}/5** — Recent comparable demand: ' + cite(activity, '8-K_exhibit_99_1.txt'))
        else:
            market.append('**Demand momentum: not scored** — A safely comparable change is unavailable.')
    else:
        market.append('**Demand momentum: not scored** — A safely comparable change is unavailable.')
    if facts:
        current_revenue = annual_fact(facts, 'total_revenue')
        prior_revenue = annual_fact(facts, 'total_revenue', 'prior')
        if (current_revenue and prior_revenue and prior_revenue[0] > 0
                and current_revenue[0] >= 0
                and 350 <= (current_revenue[1] - prior_revenue[1]).days <= 380):
            direction = ('increased' if current_revenue[0] > prior_revenue[0] else
                         'decreased' if current_revenue[0] < prior_revenue[0] else 'was unchanged')
            market.append(f'**Annual demand context:** Revenue {direction} in the latest annual filing compared with the preceding annual period. This historical comparison does not establish the latest quarter or future demand. ' + current_revenue[2] + ' ' + prior_revenue[2])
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
    if annual_pair and change is not None and (business or segment_descriptions):
        if current_op[0] < 0 and prior_op[0] < 0:
            score, reason = 2, 'Two annual operating losses limit evidence of durable profitability despite the recent demand trend.'
        elif current_op[0] > 0 and prior_op[0] > 0 and current_op[0] < prior_op[0] and change < 0:
            score, reason = 2, 'Annual operating income fell and recent demand declined; historical profitability does not establish resilience.'
        elif current_op[0] > 0 and prior_op[0] > 0 and change >= 0:
            score, reason = 4, 'Two profitable annual periods and non-declining recent demand support resilience, but this does not establish a lasting competitive advantage.'
        else:
            score, reason = None, ''
        if score:
            market.append(f'**Strategic durability: {score}/5** — {reason} {current_op[2]} {prior_op[2]} ' + cite(activity, '8-K_exhibit_99_1.txt'))
        else:
            market.append('**Strategic durability: not scored** — The available evidence does not satisfy a stated scoring case.')
    else:
        market.append('**Strategic durability: not scored** — Comparable annual operating income, recent demand or business-model evidence is missing.')
    if aligned and not (execution or exit_plan):
        if cash_support:
            funding = 'Annual operating cash flow covered reported capital spending; this supports funding capacity but does not establish successful expansion.'
        else:
            funding = 'Annual capital spending exceeded operating cash flow; assess other funding sources before concluding that the spending is sustainable.'
        market.append('**Funding context:** ' + funding + ' ' + cfo[2] + ' ' + capex[2])
    if annual_pair and not (change is not None and business):
        if current_op[0] > 0 and prior_op[0] > 0:
            context = 'Operating income was positive in both annual periods; this does not establish a lasting competitive advantage.'
        elif current_op[0] < 0 and prior_op[0] < 0:
            context = 'Operating losses in both annual periods limit evidence of durable profitability.'
        else:
            context = 'Operating profitability changed between the two annual periods; one transition does not establish a durable trend.'
        market.append('**Profitability context:** ' + context + ' ' + current_op[2] + ' ' + prior_op[2])
    if strength:
        market.append('Reported profitability or customer context: ' + cite(strength, '8-K_exhibit_99_1.txt'))
    # Select complete, attributable disclosures across businesses. Each interpretation
    # states a mechanism or condition, rather than treating a filing claim as proof.
    def excerpt(records, patterns, max_sentence=360):
        for pattern in patterns:
            for index, raw in enumerate(records, 1):
                for sentence in re.split(r'(?<!\d)\.\s+(?=[A-Z])', ' '.join(raw.split())):
                    sentence = sentence.strip().rstrip('.') + '.'
                    if 35 <= len(sentence) <= max_sentence and re.search(pattern, sentence, re.I):
                        return index, sentence
        return None

    model_detail = excerpt(annual, [r'\b(?:operating efficiencies|designs and develops nearly the entire solution|fabless and contracting manufacturing strategy)\b'])
    if model_detail:
        overview.append('**Business economics:** ' + cite(model_detail, '10-K.txt') +
                        ' This operating model affects costs, margins and the investment needed to grow.')
    service_detail = excerpt(annual, [r"\b(?:advertising services include|subscription revenue consists|membership fee revenue increased)\b"])
    if service_detail and not any(service_detail[1] in line for line in overview):
        overview.append('**Revenue driver:** ' + cite(service_detail, '10-K.txt'))
    driver = excerpt(release, [r'\b(?:data center|cloud|services|comparable sales) revenue (?:was|of) .*(?:year ago|year.over.year)',
                               r'\b(?:data center|cloud|services) revenue of .*from a year ago'])
    if driver and (not result or driver[0] != result[0]):
        market.append('**Growth driver:** ' + cite(driver, '8-K_exhibit_99_1.txt') +
                      ' Continued growth in this activity can support revenue, but its mix and costs will also affect profit.')
    capacity = excerpt(release, [r'\b(?:plans? with .{0,100}supply chain partners|plans? to open|plans? to expand)\b'], 400)
    if capacity:
        market.append('**Expansion opportunity:** ' + cite(capacity, '8-K_exhibit_99_1.txt') +
                      ' This is a plan; revenue and returns depend on execution and demand.')
    competition = excerpt(annual, [r'\bmarkets? for the company.s products and services are highly competitive\b',
                                    r'\bwe face strong competition from\b',
                                    r'\b(?:intense|strong|highly) competition\b'], 400)
    supply = excerpt(annual, [r'\bfabless and contracting manufacturing strategy\b',
                               r'\brely on single.source partners\b',
                               r'\bgrowth is dependent, in part, on our ability to acquire property\b'], 400)
    if competition:
        market.append('**Competitive risk:** ' + cite(competition, '10-K.txt') +
                      ' Pricing pressure or a loss of customers can reduce growth and margins.')
    if supply:
        market.append('**Execution risk:** ' + cite(supply, '10-K.txt') +
                      ' Constraints or delays can limit growth even when funding is available.')
    return '\n\n'.join(overview), '\n\n'.join(market)



def strategy_section(run_dir: Path) -> str:
    """Select distinct filing-stated actions and explain conditional investment effects."""
    release = lines(run_dir / '8-K_exhibit_99_1.txt')
    annual = lines(run_dir / '10-K.txt')
    # Patterns select reported actions, not hypothetical risk-factor language.
    # Each class is independent, so an exit cannot crowd out other initiatives.
    categories = [
        ('Investment priorities', [(annual, '10-K.txt', r'\b(?:continue to (?:heavily )?invest|investing in technology|investing in automation)\b')],
         'The investment may support growth or lower costs, but the return depends on adoption, execution and spending discipline. Monitor the related revenue, operating margin and capital spending.'),
        ('Acquisition', [(release, '8-K_exhibit_99_1.txt', r'\b(?:announced|signed)\b.{0,100}\b(?:agreement to acquire|acquisition of)\b')],
         'The transaction may add products or customers, but its benefits depend on closing and integration. Monitor completion, revenue contribution and acquisition costs.'),
        ('Expansion', [(release, '8-K_exhibit_99_1.txt', r'\b(?:plans? to open|plans? to expand|expanded collaboration)\b'),
                       (annual, '10-K.txt', r'\b(?:we plan to open|we continue to seek opportunities to refranchise)\b')],
         'Expansion or channel changes may broaden distribution or revenue, but depend on execution and can require investment. Monitor the affected market or channel and its margins.'),
        ('Product development', [(release, '8-K_exhibit_99_1.txt', r'\b(?:launched|introduced)\b.{0,100}\b(?:product capabilities|product|platform|service)\b'),
                                 (annual, '10-K.txt', r'\b(?:we are committed to expanding our platform.s product features)\b')],
         'New capabilities may attract usage and revenue; development and delivery costs can delay profit. Monitor adoption and the associated operating margin.'),
        ('Capital allocation', [(release, '8-K_exhibit_99_1.txt', r'\brepurchased\b.{0,80}\b(?:shares|common stock)\b')],
         'Repurchases use cash that could fund investment or strengthen the balance sheet; the effect per share depends on the price paid and subsequent share count. Monitor cash flow and diluted shares.'),
        ('Operating action', [(release, '8-K_exhibit_99_1.txt', r'\b(?:cost management|simplify our operations|marketing investments)\b')],
         'Cost discipline or marketing investment can affect operating margin and demand in different ways. Monitor revenue and operating expenses together.'),
    ]
    selected = []
    for label, sources, implication in categories:
        found = None
        for records, filename, pattern in sources:
            for index, raw in enumerate(records, 1):
                text = ' '.join(raw.split())
                for sentence in re.split(r'(?<=\.)\s+(?=[A-Z“])', text):
                    sentence = sentence.strip(' “”).')
                    if 25 <= len(sentence) <= 400 and re.search(pattern, sentence, re.I):
                        found = (filename, index, sentence.rstrip('.') + '.')
                        break
                if found:
                    break
            if found:
                break
        if found:
            filename, index, sentence = found
            if re.search(r'\brefranchis', sentence, re.I):
                implication = 'Refranchising may reduce consolidated bottling revenue and capital needs; transaction terms and bottler execution affect the economics. Monitor completed transactions, cash proceeds and margins.'
            elif re.search(r'\bnew retail locations\b', sentence, re.I):
                implication = 'New stores can diversify revenue across markets, but require investment and local demand. Monitor international revenue, store productivity and returns on capital.'
            elif re.search(r'\bexpanded collaboration\b', sentence, re.I):
                implication = 'A cloud partnership can broaden distribution and usage, while spending commitments create execution and cash-flow risk. Monitor product revenue, customer usage and cash generation.'
            elif re.search(r'\bsofter sales trends\b', sentence, re.I):
                implication = 'Softer sales can pressure margins while management adjusts costs; savings depend on execution. Monitor comparable sales and operating expenses together.'
            context = 'Annual filing' if filename == '10-K.txt' else 'Latest release'
            selected.append(f'**{label}:** {context}, management reported or stated: {sentence} <!-- [source: line|file={filename}|line={index}] -->\n\n**Investment implication:** {implication}')
        if len(selected) == 3:
            break
    # Reuse the existing structured guidance rows only when both the period
    # and disclosure map directly to saved release lines. Skip an outlook
    # already presented in the market-positioning section.
    _, market_context = build(run_dir)
    for row in packet(run_dir, 'guidance_monitor.json').get('guidance_rows') or []:
        period = ' '.join(str(row.get('period', '')).split())
        disclosure = ' '.join(str(row.get('disclosure', '')).split())
        if (not period or period == 'period not established' or not disclosure or disclosure in market_context
                or not re.search(r'\b(?:product|net|total) revenue\b', disclosure, re.I)):
            continue
        period_lines = [i for i, value in enumerate(release, 1) if period in ' '.join(value.split())]
        detail_lines = [i for i, value in enumerate(release, 1) if disclosure in ' '.join(value.split())]
        if len(period_lines) != 1 or len(detail_lines) != 1 or not period_lines[0] < detail_lines[0] <= period_lines[0] + 12:
            continue
        if len(disclosure) > 240:
            continue
        selected.append(f'**Forward outlook:** {period} <!-- [source: line|file=8-K_exhibit_99_1.txt|line={period_lines[0]}] -->\n\n'
                        f'{disclosure} <!-- [source: line|file=8-K_exhibit_99_1.txt|line={detail_lines[0]}] -->\n\n'
                        '**Investment implication:** The forecast is a management expectation, not a delivered result. Compare the same revenue measure and period with the next reported result.')
        break
    if not selected:
        return ('The saved filings do not contain a safely identified, distinct strategic action in the supported categories. '
                'The existing guidance and financial sections provide the available operating evidence.')
    return ('Management statements below describe reported actions or plans; the investment implications are desk assessments, not management forecasts.\n\n'
            + '\n\n'.join(selected))

def replace_sections(report: str, run_dir: Path, *, preserve_research: bool = False) -> str:
    strategy = strategy_section(run_dir)
    if preserve_research:
        match = re.search(r'(?ms)^## Future Developments and Strategic Recommendations\s*\n(.*?)(?=^## |\Z)', report)
        existing = match.group(1).strip() if match else ''
        # Keep the specialist's cited analysis for the normal source and
        # semantic gates. Deterministic excerpts remain supplemental evidence;
        # a citation here is not itself a verification of any claim.
        if existing and re.search(r'\[source:\s*[^\]]+\]', existing, re.I):
            if 'do not contain a safely identified' in strategy:
                strategy = existing
            else:
                strategy = existing + '\n\n' + strategy
    sections = [('Future Developments and Strategic Recommendations', strategy)]
    if not preserve_research:
        overview, market = build(run_dir)
        sections = [('Overview', overview), ('Market Positioning and Growth Outlook', market)] + sections
    for name, text in sections:
        pattern = r'(?ms)(^## ' + re.escape(name) + r'\s*\n).*?(?=^## |\Z)'
        report = re.sub(pattern, lambda match: match.group(1) + '\n' + text + '\n\n', report, count=1)
    return report
