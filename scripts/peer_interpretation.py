"""Evidence-bounded presentation of the saved relative valuation packet."""
from __future__ import annotations

import math
import json
import re
import statistics
from pathlib import Path


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def eligible(peers):
    from scripts.peer_suitability import SCREEN_VERSION
    return [p for p in peers if p.get('validation_status', 'SEC/LSEG validated') == 'SEC/LSEG validated'
            and p.get('business_suitability') == 'supported'
            and p.get('business_screen_version') == SCREEN_VERSION
            and number(p.get('p_e')) and p['p_e'] > 0 and number(p.get('price')) and p['price'] > 0
            and number(p.get('eps')) and p['eps'] > 0
            and math.isclose(p['price']/p['eps'],p['p_e'],rel_tol=1e-9,abs_tol=1e-9)]


def result_supported(peers, result, target=None):
    from scripts.peer_suitability import saved_mix_mismatch
    if target is not None and saved_mix_mismatch(target, peers):
        return False
    rows=eligible(peers)
    if len(rows)<2 or result.get('status')!='computed' or not number(result.get('peer_median_p_e')):
        return False
    expected=statistics.median(p['p_e'] for p in rows)
    if not math.isclose(result['peer_median_p_e'], expected, rel_tol=1e-9, abs_tol=1e-9):
        return False
    if target is not None:
        eps,price=target.get('eps'),target.get('price')
        implied,difference=result.get('implied_price'),result.get('difference_pct')
        if not all(number(v) for v in (eps,price,implied,difference)) or eps<=0 or price<=0:
            return False
        if not math.isclose(implied,expected*eps,rel_tol=1e-9,abs_tol=1e-9): return False
        if not math.isclose(difference,(implied/price-1)*100,rel_tol=1e-9,abs_tol=1e-9): return False
    return True


def analysis(target, peers):
    priced = eligible(peers)
    lines = []
    names = ', '.join(str(p.get('ticker', '?')) for p in priced) or 'none'
    lines.append(f"P/E eligible peers: {names} ({len(priced)}); SEC annual EPS and LSEG filing-time prices.")
    for key, label in [('revenue_growth', 'Annual revenue growth'), ('operating_margin', 'Annual operating margin')]:
        subset = [p for p in priced if number(p.get(key))]
        members = ', '.join(str(p.get('ticker', '?')) for p in subset) or 'none'
        if len(subset) >= 2 and number(target.get(key)):
            med = statistics.median(p[key] for p in subset)
            gap = (target[key] - med) * 100
            lines.append(f"{label}: {target[key]:.1%} versus {med:.1%} median ({members}); {abs(gap):.1f} percentage points {'above' if gap > 0 else 'below' if gap < 0 else 'equal to'} the median.")
        else:
            lines.append(f"{label}: a peer median is not established; available P/E-eligible peers: {members}. At least two and a target figure are required.")
    return lines


def interpretation(target, peers, result):
    from scripts.peer_suitability import saved_mix_mismatch
    if saved_mix_mismatch(target, peers):
        return ('A consolidated peer valuation is not established: the saved peer evidence does not establish comparable retail and technology-infrastructure activities. Segment-level comparisons would need separate evidence.')
    rows = analysis(target, peers)
    if len(eligible(peers)) < 2:
        return ('A relative P/E price is not established: fewer than two peers have supported business comparability and eligible financial data. '
                + ' '.join(rows[1:]))
    if result.get('status') != 'computed':
        return 'A relative P/E price is not established: ' + result.get('reason', 'required evidence is unavailable') + '. ' + ' '.join(rows[1:])
    if not result_supported(peers,result,target):
        return 'A relative P/E price is not established: the saved median does not match the business-comparable peer set. ' + ' '.join(rows[1:])
    pe = target.get('p_e')
    if number(target.get('price')) and target['price'] > 0 and number(target.get('eps')) and target['eps'] > 0:
        pe = target['price'] / target['eps']
    if not number(pe):
        return 'A target P/E is not established from the saved evidence. ' + ' '.join(rows[1:])
    med = result['peer_median_p_e']
    direction = 'discount' if number(pe) and pe < med else 'premium' if number(pe) and pe > med else 'in line'
    comparisons = []
    for key in ('revenue_growth', 'operating_margin'):
        subset = [p[key] for p in eligible(peers) if number(p.get(key))]
        comparisons.append((target[key] - statistics.median(subset)) if len(subset) >= 2 and number(target.get(key)) else None)
    if None in comparisons:
        implication = 'The available operating evidence is incomplete, so it does not establish whether the multiple is justified.'
    elif comparisons[0] * comparisons[1] < 0:
        implication = 'The mixed growth and profitability evidence provides a reason for caution in interpreting the multiple.'
    elif direction == 'discount' and all(x >= 0 for x in comparisons):
        implication = 'Stronger historical growth and profitability make the discount more attractive on these measures, but do not establish undervaluation.'
    elif direction == 'premium' and all(x <= 0 for x in comparisons):
        implication = 'Weaker historical growth and profitability make the premium harder to justify on these measures.'
    else:
        implication = 'Historical operating comparisons alone do not establish whether the multiple is justified.'
    return (f"The target trades at a P/E {direction}: {pe:.2f}x versus {med:.2f}x for the eligible peers. "
            + ' '.join(rows[1:]) + ' ' + implication + ' Recent results and guidance can change the outlook.')


def recent_context(run_dir: Path):
    """Use short, exact release excerpts; avoid inferring comparable periods or a revision."""
    try:
        lines = (run_dir / '8-K_exhibit_99_1.txt').read_text(encoding='utf-8').splitlines()
    except OSError:
        return []
    found = []
    for kind, pattern in [('Recent result', r'\b(?:net|total|product) revenues?\s+(?:increased|decreased|grew|declined)\b|^(?:product |total )?revenue of .{1,100}\b(?:growth|decline)\b'),
                          ('Management outlook', r'\b(?:expects|expected)\s+(?:net|total|product) revenue\b')]:
        for i, line in enumerate(lines, 1):
            text = ' '.join(line.split())
            if re.search(pattern, text, re.I) and 30 <= len(text) <= 400 and not re.search(r'non-gaap reconciliation', text, re.I):
                found.append(f"{kind} (saved Exhibit 99.1, line {i}): {text}")
                break
    if not any(item.startswith('Management outlook') for item in found):
        try:
            guidance = json.loads((run_dir / 'guidance_monitor.json').read_text(encoding='utf-8'))
            rows = guidance.get('guidance_rows') or []
            for row in rows:
                disclosure = ' '.join(str(row.get('disclosure', '')).split())
                period = ' '.join(str(row.get('period', '')).split())
                if period and period != 'period not established' and re.search(r'revenue', disclosure, re.I) and len(disclosure) <= 250:
                    found.append(f"Management outlook (saved Exhibit 99.1, line {row.get('line', 'not established')}): {period} {disclosure}")
                    break
        except (OSError, ValueError, AttributeError):
            pass
    return found
