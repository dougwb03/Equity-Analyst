#!/usr/bin/env python3
"""Synthesize saved valuation and add-on evidence without changing the worksheet action."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def valuation_review(run_dir: Path, thesis: dict) -> str:
    forecast_path = run_dir / "forecast_valuation.json"
    if forecast_path.exists():
        forecast = read(forecast_path)
        if forecast.get("status") != "computed":
            return "forecast not computed because " + str(forecast.get("reason", "required evidence is missing"))
        return "an assumption-driven operating-cash-flow forecast with explicit growth, reinvestment, net cash or debt, and dilution; review the saved input packet and scenario assumptions"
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
        return "not suitable for a positive capitalization value because saved owner cash flow is not positive; the worksheet correctly leaves that value not computed"
    if isinstance(growth, (int, float)) and growth > 0.15:
        return "a steady-state anchor only because reported revenue growth is above 15%; the desk does not substitute an unsourced forecast DCF"
    return "a reasonable steady-state anchor because the lower positive filing-derived cash-flow anchor is positive and the desk applies stated capitalization rates; it is not a full forecast DCF"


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
    if "Recommendation: Hold" in action:
        return "**Decision context: deliberate Hold pending core valuation inputs.** " + signal + ". The add-ons do not fill a missing price or owner-cash-flow value."
    return "**Decision context: valuation action with add-on cross-check.** " + signal + ". The worksheet remains the only source of the Buy or Sell action."


def analyst_context_line(context: dict) -> str:
    """State external-consensus agreement without making it a decision input."""
    if context.get("status") != "available":
        return "**Analyst-consensus context:** not established; " + str(context.get("limitation", "external provider snapshot unavailable"))
    return ("**Analyst-consensus context:** " + str(context.get("alignment", "not established")) + "; provider category "
            + str(context.get("recommendation", "not established")) + ". "
            + str(context.get("reasonableness_check", "The snapshot is context only.")))


def render(run_dir: Path) -> str:
    peer = read(run_dir / "peer_relative_valuation.json")
    guidance = read(run_dir / "guidance_monitor.json")
    analyst_context = read(run_dir / "analyst_consensus.json")
    relative = read(run_dir / "relative_value.json").get("result", {})
    thesis = read(run_dir / "bull_bear_thesis.json")
    action = re.sub(r"\*", "", str(thesis.get("worksheet_recommendation", "not known"))).strip()
    relative_result = relative.get("comparison") if relative.get("status") == "computed" else "not established"
    lines = [
        "## Cross-feature investment synthesis",
        "",
        "- **Valuation method review:** " + valuation_review(run_dir, thesis) + ".",
        "- **Peer review:** " + str(peer.get("classification", "not established")) + "; " + str(peer.get("reason", "no filing-backed peer conclusion was available")) + ".",
        "- **Relative-value test:** " + str(relative_result) + ". Yahoo-discovered peers remain coverage only unless SEC and LSEG validation succeeds.",
        "- **Guidance monitor:** management guidance was " + str(guidance.get("guidance_action", "not established")) + "; " + str(guidance.get("guidance_signal", "no disclosure signal was established")) + ".",
        "- " + analyst_context_line(analyst_context),
        "- **Thesis matrix:** Bull and Bear conditions are next-filing monitors, not probabilities. The Base case retains the saved worksheet action: " + action,
        "- " + conviction_context(action, peer, relative, guidance),
        "- **Investor takeaway:** use agreement among valuation, peer context, guidance, and the next-filing monitors to test conviction. A missing or neutral add-on is an evidence limit, not a positive or negative signal.",
        "- The worksheet remains the sole source of the final Buy, Hold, or Sell decision.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    output = args.run_dir / "investment_synthesis.md"
    output.write_text(render(args.run_dir), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
