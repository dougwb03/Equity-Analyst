#!/usr/bin/env python3
"""Synthesize saved valuation and add-on evidence without changing the worksheet action."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def valuation_review(run_dir: Path, thesis: dict) -> str:
    forecast_path = run_dir / "forecast_valuation.json"
    if forecast_path.exists():
        forecast = read(forecast_path)
        if forecast.get("status") != "computed":
            return "forecast not computed because " + str(forecast.get("reason", "required evidence is missing"))
        if forecast.get('model') == 'owner_earnings_scenarios':
            return ('an owner-earnings approximation based on operating cash flow less capital spending and stock compensation; '
                    'it is not conventional FCFE because net new borrowing is assumed to be zero. '
                    'The worksheet states growth and discount assumptions and rate sensitivity; the result is an estimate, not a price target')
        return "an assumption-driven operating-cash-flow forecast with growth, reinvestment and equity-bridge assumptions; the worksheet does not treat it as a validated valuation"
    derived = thesis.get("derived", {})
    worksheet = next(iter(sorted(run_dir.glob("worksheet_*.md"), reverse=True)), None)
    owner_cash_flow = None
    if worksheet:
        worksheet_text = worksheet.read_text(encoding="utf-8", errors="replace")
        match = re.search(r"Valuation cash-flow anchor:\s*(-?[0-9,]+)", worksheet_text)
        if match:
            owner_cash_flow = float(match.group(1).replace(",", ""))
    growth = derived.get("revenue_growth")
    if not isinstance(owner_cash_flow, (int, float)) or owner_cash_flow <= 0:
        return "a positive owner-cash-flow anchor is not established from the saved worksheet; no value is inferred here"
    if isinstance(growth, (int, float)) and growth > 0.15:
        return "a steady-state anchor only because reported revenue growth is above 15%; the desk does not substitute an unsourced forecast DCF"
    return "a steady-state cash-flow proxy under the stated capitalization assumptions; financial suitability is not established"


def conviction_context(action: str, peer: dict, relative: dict, guidance: dict) -> str:
    """Describe corroboration without converting optional signals into an action.

    Peer-multiple tests are one valuation family, so this function counts their
    conclusion once. Guidance is a separate filing-disclosure family. The
    output deliberately states evidence quality rather than a probability.
    """
    supportive: list[str] = []
    cautionary: list[str] = []
    peer_classification = str(peer.get("classification", ""))
    if "potentially undervalued" in peer_classification:
        supportive.append("quality-adjusted peer comparison")
    elif "potentially overvalued" in peer_classification:
        cautionary.append("quality-adjusted peer comparison")
    elif relative.get("status") == "computed":
        difference = relative.get("difference_pct")
        if isinstance(difference, (int, float)) and difference >= 20:
            supportive.append("relative P/E comparison")
        elif isinstance(difference, (int, float)) and difference <= -20:
            cautionary.append("relative P/E comparison")
    guidance_action = str(guidance.get("guidance_action", ""))
    if guidance_action == "raised or increased":
        supportive.append("management guidance action")
    elif guidance_action == "lowered, reduced, or withdrawn":
        cautionary.append("management guidance action")
    if supportive and cautionary:
        signal = "mixed add-on context: supportive " + " and ".join(supportive) + ", but cautionary " + " and ".join(cautionary)
    elif len(supportive) >= 2:
        signal = "corroborated supportive context from " + " and ".join(supportive)
    elif len(cautionary) >= 2:
        signal = "corroborated cautionary context from " + " and ".join(cautionary)
    elif supportive:
        signal = "limited supportive context from " + " and ".join(supportive)
    elif cautionary:
        signal = "limited cautionary context from " + " and ".join(cautionary)
    else:
        signal = "neutral add-on context because no independent filing-backed signal is established"
    if "Recommendation: Hold" in action and re.search(r'data limit|method.limit|not computed|unavailable|missing valuation input|unresolved equity.bridge', action, re.I):
        return "**Decision context: deliberate Hold pending core valuation inputs.** " + signal + ". The add-ons do not fill a missing price or owner-cash-flow value."
    if "Recommendation: Hold" in action:
        return "**Decision context: Hold within the worksheet assumptions.** " + signal + ". The worksheet remains the source of the decision."
    return "**Decision context: valuation action with add-on cross-check.** " + signal + ". The worksheet remains the only source of the Buy or Sell action."


def analyst_context_line(context: dict) -> str:
    """State external-consensus agreement without making it a decision input."""
    if context.get("status") != "available":
        return "**Analyst-consensus context:** not established; " + str(context.get("limitation", "external provider snapshot unavailable"))
    return ("**Analyst-consensus context:** " + str(context.get("alignment", "not established")) + "; provider category "
            + str(context.get("recommendation", "not established")) + ". "
            + str(context.get("reasonableness_check", "The snapshot is context only.")))


def render(run_dir: Path) -> str:
    """Summarize saved evidence without creating a second recommendation."""
    from scripts.company_position import build as company_analysis, guidance_context, strategy_section
    from scripts.peer_interpretation import interpretation, result_supported

    peer = read(run_dir / 'peer_relative_valuation.json')
    guidance = read(run_dir / 'guidance_monitor.json')
    if guidance:
        from scripts.guidance_monitor import matched_guidance_summary
        guidance['guidance_action'], guidance['guidance_signal'] = matched_guidance_summary(guidance)
    relative_packet = read(run_dir / 'relative_value.json')
    if not result_supported(relative_packet.get('peers', []), relative_packet.get('result', {}), relative_packet.get('target', {})):
        relative_packet = {**relative_packet, 'result': {'status': 'not computed', 'reason': 'business-comparable peer median is not established'}}
        peer = {**peer, 'classification': 'not established'}
    thesis = read(run_dir / 'bull_bear_thesis.json')
    consensus = read(run_dir / 'analyst_consensus.json')
    worksheets = sorted(run_dir.glob('worksheet_*.md'))
    worksheet = worksheets[-1].read_text(encoding='utf-8', errors='replace') if worksheets else ''
    action_lines = re.findall(r'(?m)^- \*\*Recommendation: (?:Buy|Hold|Sell)\.\*\* .+$', worksheet)
    decision = action_lines[-1].removeprefix('- ') if action_lines else 'Worksheet recommendation not established.'
    rationale = re.sub(r'\*', '', decision)
    limit_hold = bool(re.search(r'Recommendation: Hold', rationale) and re.search(
        r'valuation.data limit|valuation.method limit|evidence limit|not computed|unavailable|missing valuation input|unresolved equity.bridge|method is not validated', rationale, re.I))
    outlook = guidance_context(run_dir)
    overview, positioning = company_analysis(run_dir)
    reported = [line for line in overview.splitlines() if line.startswith(('Latest release, reported result:', 'Geographic result:'))]
    strengths = thesis.get('derived', {})
    annual = []
    sources = thesis.get('sources', {})
    if isinstance(strengths.get('operating_margin'), (int, float)):
        annual.append(f"annual operating margin {strengths['operating_margin']:.1%} ({sources.get('operating', 'saved annual facts')})")
    if isinstance(strengths.get('free_cash_flow_proxy'), (int, float)):
        cash = 'annual operating cash flow exceeded capital spending' if strengths['free_cash_flow_proxy'] > 0 else 'annual operating cash flow did not exceed capital spending'
        annual.append(cash + ' (' + sources.get('cash', 'saved annual facts') + ')')
    peer_packet = relative_packet or peer
    relative = relative_packet.get('result', {})
    peer_note = interpretation(peer_packet.get('target', {}), peer_packet.get('peers', []), relative)
    strategy = strategy_section(run_dir)
    highlights = [line for line in strategy.splitlines() if line.startswith(('**Expansion:**', '**Product development:**', '**Capital allocation:**', '**Operating action:**'))][:2]
    lines = ['## Cross-feature investment synthesis', '', '**Authoritative worksheet decision:** ' + rationale,
             ('This Hold reflects a valuation or evidence limit; it is not necessarily a neutral investment thesis.' if limit_hold else 'The worksheet decision remains authoritative.'), '',
             '**Valuation:** ' + valuation_review(run_dir, thesis) + '.',
             '**Peer evidence:** ' + peer_note,
             '**Annual financial evidence:** ' + ('; '.join(annual) if annual else 'not established from saved facts') + '.']
    if reported:
        lines += ['', '**Recent operations:** ' + ' '.join(reported)]
        recent = ' '.join(reported).lower()
        difference = relative.get('difference_pct')
        annual_margin = strengths.get('operating_margin')
        if isinstance(difference, (int, float)) and difference > 0 and isinstance(annual_margin, (int, float)) and annual_margin > 0 and re.search(r'\b(?:decreased|declined)\b', recent):
            lines += ['', '**Evidence in conflict:** The peer discount and positive annual profitability sit alongside deteriorating recent revenue. The discount may reflect a weaker outlook; neither evidence set establishes undervaluation.']
        elif isinstance(annual_margin, (int, float)) and annual_margin > 0 and re.search(r'\b(?:decreased|declined)\b', recent):
            lines += ['', '**Evidence in conflict:** Positive annual profitability coexists with declining recent revenue. Historical strength may not persist if the weaker operating trend continues.']
        elif isinstance(annual_margin, (int, float)) and annual_margin < 0 and re.search(r'\b(?:grew|increased|growth)\b', recent):
            lines += ['', '**Evidence in conflict:** Recent revenue growth coexists with an annual operating loss. Growth has not yet established durable profitability.']
    if outlook:
        lines += ['', outlook]
    elif guidance.get('guidance_action') in ('raised or increased', 'lowered, reduced, or withdrawn', 'reaffirmed', 'financial assumption revised'):
        lines += ['', '**Guidance:** ' + str(guidance.get('guidance_signal', 'The specific revision is not established.')) + '.']
    else:
        lines += ['', '**Guidance:** A comparable saved revenue revision is not established; see the guidance monitor for any disclosed targets.']
    if highlights:
        lines += ['', '**Strategic context:** ' + ' '.join(highlights)]
    if consensus.get('status') == 'available':
        label = str(consensus.get('recommendation') or 'not established')
        action_match = re.search(r'Recommendation: (Buy|Hold|Sell)', rationale)
        worksheet_action = action_match.group(1).lower() if action_match else ''
        provider_action = 'buy' if 'buy' in label.lower() else 'sell' if 'sell' in label.lower() else 'hold' if label.lower() in ('hold', 'neutral') else ''
        if limit_hold:
            comparison = ('The provider label matches the Hold label' if provider_action == worksheet_action else 'The provider label differs from the Hold label') + ', but the worksheet Hold reflects a valuation limit and is not necessarily a neutral investment view.'
        elif worksheet_action and provider_action:
            comparison = ('The provider label matches' if provider_action == worksheet_action else 'The provider label differs from') + ' the worksheet action; provider dates and methods may differ.'
        else:
            comparison = 'The provider label cannot be compared reliably with the worksheet action.'
        comparison += ' This snapshot cannot change the worksheet decision.'
        lines += ['', '**External analyst context:** ' + label + '. ' + comparison]
    else:
        lines += ['', '**External analyst context:** not established from the saved provider snapshot.']
    lines += ['', '**Decision priority:** The worksheet controls the action. Compare future revenue, margins and cash flow with the cited operating and guidance evidence; a change in those measures can change the valuation assessment.', '']
    return '\n'.join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    output = args.run_dir / "investment_synthesis.md"
    output.write_text(render(args.run_dir), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
