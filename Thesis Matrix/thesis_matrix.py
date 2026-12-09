#!/usr/bin/env python3
"""Write a filing-bounded Bull / Base / Bear matrix from one saved desk run.

This module is intentionally deterministic.  It turns saved annual SEC facts
into transparent operating monitors and never predicts a result, fetches a new
source, or changes the worksheet recommendation.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SETTINGS_PATH = Path(__file__).with_name("thesis_settings.json")


def number(value: Any) -> float | None:
    """Return a finite numeric input, leaving absent values unknown."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def fact(facts: dict[str, Any], key: str, period: str = "current") -> tuple[float | None, str | None]:
    """Read one saved SEC fact and its accession without inferring a value."""
    item = facts.get("concepts", {}).get(key, {})
    entry = item.get(period) if isinstance(item, dict) else None
    if not isinstance(entry, dict):
        return None, None
    return number(entry.get("val")), entry.get("accn") or item.get("filing")


def pct_change(current: float | None, prior: float | None) -> float | None:
    if current is None or prior is None or prior == 0:
        return None
    return (current - prior) / abs(prior)


def ratio(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator in (None, 0):
        return None
    return numerator / denominator


def fmt_money(value: float | None) -> str:
    if value is None:
        return "not established"
    magnitude = abs(value)
    if magnitude >= 1_000_000_000:
        return f"${value / 1_000_000_000:.2f} billion"
    if magnitude >= 1_000_000:
        return f"${value / 1_000_000:.1f} million"
    return f"${value:,.0f}"


def fmt_pct(value: float | None) -> str:
    return "not established" if value is None else f"{value:.1%}"


def fmt_x(value: float | None) -> str:
    return "not established" if value is None else f"{value:.2f}x"


def source_label(accession: str | None) -> str:
    return f"10-K {accession}" if accession else "saved SEC facts; accession not established"


def worksheet_recommendation(run_dir: Path) -> str:
    """Copy the existing worksheet action; never derive a second action."""
    worksheets = sorted(run_dir.glob("worksheet_*.md"))
    if not worksheets:
        return "not established: saved worksheet is unavailable"
    matches = re.findall(
        r"(?m)^- \*\*Recommendation: (?:Buy|Hold|Sell)\.\*\* .+$",
        worksheets[-1].read_text(encoding="utf-8", errors="replace"),
    )
    return matches[-1].removeprefix("- ") if matches else "not established: worksheet has no supported Buy, Hold, or Sell action"


def metrics_from_run(run_dir: Path) -> dict[str, Any]:
    """Create only recomputable metrics from the saved annual facts packet."""
    facts_path = run_dir / "facts.json"
    if not facts_path.exists():
        raise ValueError("saved facts.json is unavailable")
    facts = json.loads(facts_path.read_text(encoding="utf-8"))
    metrics: dict[str, Any] = {}
    for key in ("total_revenue", "operating_income", "net_income", "cash_from_operations", "capex", "long_term_debt", "current_debt", "short_term_debt"):
        current, source = fact(facts, key)
        prior, _ = fact(facts, key, "prior")
        metrics[key] = {"current": current, "prior": prior, "source": source}
    revenue = metrics["total_revenue"]
    operating = metrics["operating_income"]
    net_income = metrics["net_income"]
    cfo = metrics["cash_from_operations"]
    capex = metrics["capex"]
    debt_parts = [metrics[key]["current"] for key in ("long_term_debt", "current_debt", "short_term_debt")]
    debt = sum(debt_parts) if all(value is not None for value in debt_parts) else None
    fcf = None if cfo["current"] is None or capex["current"] is None else cfo["current"] - capex["current"]
    prior_fcf = None if cfo["prior"] is None or capex["prior"] is None else cfo["prior"] - capex["prior"]
    metrics["derived"] = {
        "revenue_growth": pct_change(revenue["current"], revenue["prior"]),
        "operating_margin": ratio(operating["current"], revenue["current"]),
        "prior_operating_margin": ratio(operating["prior"], revenue["prior"]),
        "cash_conversion": ratio(cfo["current"], net_income["current"]) if net_income["current"] is not None and net_income["current"] > 0 else None,
        "free_cash_flow_proxy": fcf,
        "free_cash_flow_proxy_growth": pct_change(fcf, prior_fcf),
        "total_debt": debt,
        "debt_to_free_cash_flow": ratio(debt, fcf) if fcf is not None and fcf > 0 else None,
    }
    return metrics


def guidance_status(run_dir: Path) -> dict[str, Any]:
    """Read the existing monitor; lack of a packet is an explicit limitation."""
    path = run_dir / "guidance_monitor.json"
    if not path.exists():
        return {"status": "not established", "reason": "saved guidance monitor is unavailable"}
    packet = json.loads(path.read_text(encoding="utf-8"))
    comparisons = packet.get("result_vs_guidance", [])
    delivery = [item for item in packet.get('guidance_delivery') or []
                if item.get('actual', {}).get('accession') == packet.get('current_accession')
                and item.get('outcome') in ('exceeded', 'met', 'missed')]
    if delivery:
        item = delivery[0]
        return {'status': f"the latest comparable {item.get('metric', 'reported result')} {item['outcome']} its saved guidance for {item.get('period', 'the stated period')}",
                'reason': 'matched saved management guidance and reported result; guidance revisions are assessed separately'}
    excerpts = packet.get("current_guidance_excerpts", [])
    action = packet.get('guidance_action')
    if comparisons:
        return {"status": "explicit result-versus-guidance comparison established", "reason": "saved issuer Exhibit 99.1 comparison"}
    if action in ('raised or increased', 'lowered, reduced, or withdrawn'):
        return {'status': 'management guidance was ' + action, 'reason': 'saved issuer Exhibit 99.1; delivery is not established'}
    if excerpts:
        return {"status": "guidance language disclosed; comparable result-versus-guidance check not established", "reason": "saved issuer Exhibit 99.1"}
    return {"status": "not established", "reason": "no comparable saved guidance disclosure"}



def guidance_scenario(run_dir: Path, prefer_full_year: bool = False) -> dict[str, str] | None:
    """Use an existing current-period revenue target only when its saved line matches."""
    path = run_dir / 'guidance_monitor.json'
    release_path = run_dir / '8-K_exhibit_99_1.txt'
    if not path.exists() or not release_path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        release = [' '.join(x.split()) for x in release_path.read_text(encoding='utf-8').splitlines()]
    except (OSError, ValueError):
        return None
    rows=list(data.get('guidance_rows') or [])
    if prefer_full_year:
        rows=[row for row in rows if re.search(r'full.year|^20\d{2}$',str(row.get('period','')),re.I)]
    for row in rows:
        period = ' '.join(str(row.get('period', '')).split())
        metric = str(row.get('metric') or '')
        target = str(row.get('target') or '')
        disclosure = ' '.join(str(row.get('disclosure', '')).split())
        if not period or period == 'period not established':
            continue
        if not metric and re.match(r'(?i)^product revenue of ', disclosure):
            metric, target = 'product revenue', disclosure
        if not re.fullmatch(r'(?:net |total |product )?revenue', metric, re.I) or not re.search(r'\d[\d,.]*\s*(?:million|billion|%)?\s+to\s+\$?\d', target, re.I):
            continue
        if row.get('accession') and row['accession'] != data.get('current_accession'):
            continue
        matches = [i for i, text in enumerate(release, 1) if target in text]
        if len(matches) != 1:
            continue
        # A period stated in a nearby outlook heading or in the target line is required.
        index = matches[0] - 1
        nearby = ' '.join(release[max(0, index-12):index+1]).lower()
        period_words = re.findall(r'(?:first|second|third|fourth|full.year|20\d{2})', period.lower())
        if not period_words or any(word not in nearby for word in period_words):
            continue
        return {'period': period, 'metric': metric, 'target': target,
                'basis': str(row.get('basis') or 'not established'),
                'line': str(matches[0]), 'source_file': '8-K_exhibit_99_1.txt'}
    return None

def build_packet(run_dir: Path, settings: dict[str, Any]) -> dict[str, Any]:
    metrics = metrics_from_run(run_dir)
    derived = metrics["derived"]
    revenue_source = metrics["total_revenue"]["source"]
    operating_source = metrics["operating_income"]["source"]
    cash_source = metrics["cash_from_operations"]["source"]
    debt_source = metrics["long_term_debt"]["source"] or metrics["current_debt"]["source"]
    margin_change = None
    if derived["operating_margin"] is not None and derived["prior_operating_margin"] is not None:
        margin_change = derived["operating_margin"] - derived["prior_operating_margin"]
    return {
        "method": "saved annual SEC facts plus saved worksheet and guidance-monitor artifacts; no forecast or valuation calculation",
        "settings": settings,
        "worksheet_recommendation": worksheet_recommendation(run_dir),
        "guidance_status": guidance_status(run_dir),
        "guidance_scenario": guidance_scenario(run_dir),
        "annual_guidance_scenario": guidance_scenario(run_dir, prefer_full_year=True),
        "metrics": metrics,
        "derived": {**derived, "operating_margin_change": margin_change},
        "sources": {
            "revenue": source_label(revenue_source),
            "operating": source_label(operating_source),
            "cash": source_label(cash_source),
            "debt": source_label(debt_source),
        },
    }


def render(packet: dict[str, Any]) -> str:
    """Render a readable, evidence-bounded investor monitor."""
    metrics = packet["metrics"]
    derived = packet["derived"]
    settings = packet["settings"]
    sources = packet["sources"]
    growth = derived["revenue_growth"]
    margin = derived["operating_margin"]
    margin_change = derived["operating_margin_change"]
    conversion = derived["cash_conversion"]
    fcf = derived["free_cash_flow_proxy"]
    debt_fcf = derived["debt_to_free_cash_flow"]
    revenue_current = metrics["total_revenue"]["current"]
    operating_current = metrics["operating_income"]["current"]
    cash_current = metrics["cash_from_operations"]["current"]
    debt_current = derived["total_debt"]
    net_income = metrics["net_income"]["current"]
    conversion_base = ("not meaningful: net income is not positive" if net_income is not None and net_income <= 0
                       else fmt_x(conversion))
    conversion_bull = (f"Above {fmt_x(conversion)} on a comparable annual basis" if conversion is not None
                       else "Not established: cash flow missing" if net_income is not None and net_income > 0 else "Not established: net income missing" if net_income is None else "Reassess when net income is positive")
    conversion_bear = (f"Below {fmt_x(conversion)} on a comparable annual basis" if conversion is not None
                       else "Not established: cash flow missing" if net_income is not None and net_income > 0 else "Not established: net income missing" if net_income is None else "Watch operating cash flow and the cash-flow proxy instead")
    debt_base = (f"Debt {fmt_money(debt_current)}; debt / FCF {fmt_x(debt_fcf)}" if debt_current is not None
                 else "Total debt not established; one or more debt components are missing")
    action_match = re.search(r'Recommendation:\s*(Buy|Hold|Sell)', packet['worksheet_recommendation'])
    action = action_match.group(1) if action_match else 'not established'
    growth_bull = f"Above {fmt_pct(growth)} annual growth" if growth is not None else "Not established: prior revenue missing"
    margin_bull = f"Above {fmt_pct(margin)} annual margin" if margin is not None else "Not established: operating margin missing"
    margin_change_display = "not established" if margin_change is None else f"{margin_change * 100:.1f} percentage points"
    cash_debt_sources = "; ".join(dict.fromkeys((sources["cash"], sources["debt"])))
    lines = [
        "## Filing-bounded Bull / Base / Bear thesis matrix",
        "",
        (f"**Recommendation: {action}.** The worksheet gives the full reason. " if action != 'not established' else "**Worksheet action: not established.** ") + "The conditions below are next-filing monitors, not predictions or recommendations.",
        "",
        "| Monitor | Latest annual baseline | Bull: next filing | Bear: next filing | Source |",
        "|---|---|---|---|---|",
        f"| Revenue trend | {fmt_money(revenue_current)}; growth {fmt_pct(growth)} | {growth_bull} | {('Below ' + fmt_pct(growth) + ' annual growth') if growth is not None else 'Not established: prior revenue missing'} | {sources['revenue']} |",
        f"| Operating margin | {fmt_pct(margin)}; change {margin_change_display} | {margin_bull} | {('Below ' + fmt_pct(margin) + ' annual margin') if margin is not None else 'Not established: operating margin missing'} | {sources['operating']} |",
        f"| Cash conversion | Operating cash flow {fmt_money(cash_current)}; conversion {conversion_base} | {conversion_bull} | {conversion_bear} | {sources['cash']} |",
        f"| Cash flow and debt | FCF proxy {fmt_money(fcf)}; {debt_base} | {('FCF proxy above ' + fmt_money(fcf)) if fcf is not None else 'Not established: cash flow or capital spending missing'} | {('FCF proxy below ' + fmt_money(fcf)) if fcf is not None else 'Not established: cash flow or capital spending missing'} | {cash_debt_sources} |",
        "",
        f"**Guidance:** {packet['guidance_status']['status']}. See the guidance table for the specific metric and period.",
        "The base case is the stated annual baseline; bull and bear conditions are above and below it on the same annual basis. These are conditions, not forecasts. Compare like periods and accounting definitions. A missing component is not zero; incomplete debt is not total debt.",
    ]
    outlook = packet.get('guidance_scenario')
    if outlook:
        period = re.sub(r'(?i)^for the |, the company expects:?$', '', outlook['period']).strip()
        lines += ['', f"**Guided operating scenario — {outlook['metric']}, {period}:** {outlook['target']} (basis: {outlook['basis']}; {outlook['source_file']} line {outlook['line']}).",
                  'Bull: reported result above the disclosed range. Base: result within the disclosed range. Bear: result below the disclosed range. Compare the same metric, period, units and accounting basis; these are conditions, not predictions.']
    case_outlook = packet.get('annual_guidance_scenario') or outlook
    if case_outlook:
        period = re.sub(r'(?i)^for the |, the company expects:?$', '', case_outlook['period']).strip()
        lines += ['', f"**Investment cases — {case_outlook['metric']}, {period}:** Management's saved range is {case_outlook['target']} ({case_outlook['source_file']} line {case_outlook['line']}).",
                  f"- Bull: revenue exceeds that range and the next annual operating margin exceeds the last reported {fmt_pct(margin)}. Stronger sales with better margins would support cash generation." if margin is not None else '- Bull: revenue exceeds the range and operating profitability improves.',
                  '- Base: revenue falls within the range. Compare the next annual margin and cash flow with the baselines above.',
                  f"- Bear: revenue falls below the range and the next annual operating margin falls below {fmt_pct(margin)}. Lower sales and margin would pressure cash generation." if margin is not None else '- Bear: revenue falls below the range and operating profitability weakens.',
                  'The revenue condition uses the guided period; the margin condition uses the next annual filing. These are conditions, not predictions.']
    elif growth is not None and margin is not None:
        lines += ['', '**Investment cases — annual operating evidence:**',
                  f'- Bull: annual revenue growth exceeds {fmt_pct(growth)} and operating margin exceeds {fmt_pct(margin)}, supporting cash generation.',
                  f'- Base: revenue growth and margin remain near the reported {fmt_pct(growth)} and {fmt_pct(margin)} baselines.',
                  f'- Bear: revenue growth falls below {fmt_pct(growth)} and margin falls below {fmt_pct(margin)}, putting pressure on cash generation.',
                  'These are annual conditions to monitor, not predictions; recent guidance may point to a different outlook.']
    return "\n".join(lines) + "\n"


def build(run_dir: Path) -> tuple[dict[str, Any], Path]:
    """Always write a matrix when the saved facts packet is present."""
    settings = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    packet = build_packet(run_dir, settings)
    report = run_dir / "bull_bear_thesis.md"
    report.write_text(render(packet), encoding="utf-8")
    (run_dir / "bull_bear_thesis.json").write_text(json.dumps(packet, indent=2) + "\n", encoding="utf-8")
    return packet, report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path)
    args = parser.parse_args()
    _, report = build(args.run_dir)
    print(report)


if __name__ == "__main__":
    main()
