#!/usr/bin/env python3
"""Save a clearly labeled external analyst-consensus context snapshot.

The snapshot helps a reader compare the desk's independent, filing-based action
with a broader market view. It is never an input to valuation, the financial-
strength gate, or the Buy/Hold/Sell rule. Yahoo Finance is used only because it
is a public provider snapshot already used by the desk for peer discovery.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path
from typing import Any


def worksheet_action(run_dir: Path) -> str:
    worksheets = sorted(run_dir.glob("worksheet_*.md"))
    if not worksheets:
        return "not established"
    text = worksheets[-1].read_text(encoding="utf-8", errors="replace")
    for action in ("Buy", "Hold", "Sell"):
        if f"**Recommendation: {action}.**" in text:
            return action
    return "not established"


def worksheet_basis(run_dir: Path) -> dict[str, str]:
    """Copy printed worksheet inputs for an explanation, never recalculate them."""
    worksheets = sorted(run_dir.glob("worksheet_*.md"))
    if not worksheets:
        return {}
    text = worksheets[-1].read_text(encoding="utf-8", errors="replace")
    basis: dict[str, str] = {}
    for key, pattern in {
        "cash_flow_anchor": r"Valuation cash-flow anchor:\s*([^;]+)",
        "low_value": r"Low value per share:\s*([0-9.,-]+)",
        "price": r"Price:\s*([0-9.,-]+)\s+on",
        "strength": r"Financial-strength review:\s*([^\n]+)",
    }.items():
        match = re.search(pattern, text)
        if match:
            basis[key] = match.group(1).strip()
    return basis


def normalize_recommendation(value: Any) -> str:
    return str(value or "").strip().lower().replace("-", "_").replace(" ", "_")


def alignment(action: str, recommendation: str) -> tuple[str, str]:
    """Describe agreement without treating consensus as a desk input."""
    key = normalize_recommendation(recommendation)
    positive = {"strong_buy", "buy", "outperform", "overweight"}
    negative = {"sell", "strong_sell", "underperform", "underweight"}
    neutral = {"hold", "neutral", "equal_weight", "market_perform"}
    if not key:
        return "not established", "The provider snapshot did not return an analyst-consensus category."
    if action == "Buy" and key in positive:
        return "broadly aligned", "The external snapshot is positive while the desk independently reaches Buy from saved filings and the fixed worksheet policy."
    if action == "Sell" and key in negative:
        return "broadly aligned", "The external snapshot is negative while the desk independently reaches Sell from saved filings and the fixed worksheet policy."
    if action == "Hold" and key in neutral:
        return "broadly aligned", "The external snapshot is neutral and the desk preserves Hold under its independent policy."
    if key in positive | negative | neutral:
        return "different", "The external snapshot differs from the desk action. The report should compare the stated valuation and financial-strength assumptions rather than treat either view as proof."
    return "not established", "The provider category does not map cleanly to Buy, Hold, or Sell."


def number(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def snapshot(ticker: str, action: str, basis: dict[str, str] | None = None) -> dict[str, Any]:
    packet: dict[str, Any] = {
        "ticker": ticker.upper(),
        "worksheet_action": action,
        "provider": "Yahoo Finance public provider snapshot",
        "observed_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "status": "not established",
        "limitation": "This external snapshot is context only. It is not SEC/LSEG filing evidence and cannot change the worksheet action.",
        "worksheet_basis": basis or {},
    }
    try:
        import yfinance as yf
        info = yf.Ticker(ticker).info
        recommendation = normalize_recommendation(info.get("recommendationKey"))
        state, reason = alignment(action, recommendation)
        packet.update({
            "status": "available" if recommendation else "not established",
            "recommendation": recommendation or None,
            "mean_recommendation": number(info.get("recommendationMean")),
            "analyst_opinions": number(info.get("numberOfAnalystOpinions")),
            "mean_target_price": number(info.get("targetMeanPrice")),
            "alignment": state,
            "reasonableness_check": reason,
        })
    except Exception as error:
        packet["limitation"] = ("Analyst-consensus snapshot was unavailable: " + type(error).__name__ + ". "
                                "The desk action remains independent of this external context.")
    return packet


def fmt(value: Any, digits: int = 2) -> str:
    number_value = number(value)
    return "not established" if number_value is None else f"{number_value:.{digits}f}"


def render(packet: dict[str, Any]) -> str:
    lines = [
        "## External analyst-consensus context",
        "",
        f"- Source: {packet['provider']}; observed {packet['observed_at_utc']}. This is an external provider snapshot, not SEC/LSEG filing evidence.",
        "- Rule: analyst consensus is a reasonableness check for the reader. It does not enter the valuation calculation, financial-strength gate, or final Buy, Hold, or Sell rule.",
    ]
    if packet.get("status") == "available":
        lines += [
            f"- Provider consensus category: {packet.get('recommendation')}; mean recommendation: {fmt(packet.get('mean_recommendation'))}; analyst opinions: {fmt(packet.get('analyst_opinions'), 0)}; mean target price: {fmt(packet.get('mean_target_price'))}.",
            f"- **Reasonableness check: {packet.get('alignment')}.** {packet.get('reasonableness_check')}",
        ]
        if packet.get("alignment") == "different":
            basis = packet.get("worksheet_basis") or {}
            detail = []
            if basis.get("cash_flow_anchor"):
                detail.append("conservative cash-flow anchor " + basis["cash_flow_anchor"])
            if basis.get("low_value") and basis.get("price"):
                detail.append("low value per share " + basis["low_value"] + " versus filing-time price " + basis["price"])
            if basis.get("strength"):
                detail.append("financial-strength review: " + basis["strength"].rstrip("."))
            if detail:
                lines.append("- **Why the desk differs:** the independent action follows " + "; ".join(detail) + ". The provider snapshot has its own timing, inputs, and assumptions and remains context only.")
    else:
        lines.append(f"- **Reasonableness check: not established.** {packet.get('limitation')}")
    lines += [
        "- If the desk and consensus differ, the report must explain the difference through saved filing facts, the declared cash-flow anchor, the financial-strength gate, and stated evidence limits. Neither a consensus target nor a rating is a desk price target.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads((args.run_dir / "run_manifest.json").read_text(encoding="utf-8"))
    packet = snapshot(str(manifest.get("ticker", "")), worksheet_action(args.run_dir), worksheet_basis(args.run_dir))
    (args.run_dir / "analyst_consensus.json").write_text(json.dumps(packet, indent=2) + "\n", encoding="utf-8")
    output = args.run_dir / "analyst_consensus.md"
    output.write_text(render(packet), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
