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
    derived = thesis.get("derived", {})
    worksheet = next(iter(sorted(run_dir.glob("worksheet_*.md"), reverse=True)), None)
    owner_cash_flow = None
    if worksheet:
        match = re.search(r"=\s*(-?[0-9,]+)\.", worksheet.read_text(encoding="utf-8", errors="replace"))
        if match:
            owner_cash_flow = float(match.group(1).replace(",", ""))
    growth = derived.get("revenue_growth")
    if not isinstance(owner_cash_flow, (int, float)) or owner_cash_flow <= 0:
        return "not suitable for a positive capitalization value because saved owner cash flow is not positive; the worksheet correctly leaves that value not computed"
    if isinstance(growth, (int, float)) and growth > 0.15:
        return "a steady-state anchor only because reported revenue growth is above 15%; the desk does not substitute an unsourced forecast DCF"
    return "a reasonable steady-state anchor because saved owner cash flow is positive and the desk applies stated capitalization rates; it is not a full forecast DCF"


def render(run_dir: Path) -> str:
    peer = read(run_dir / "peer_relative_valuation.json")
    guidance = read(run_dir / "guidance_monitor.json")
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
        "- **Thesis matrix:** Bull and Bear conditions are next-filing monitors, not probabilities. The Base case retains the saved worksheet action: " + action,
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
