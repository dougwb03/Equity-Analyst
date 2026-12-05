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
    for key in ("total_revenue", "operating_income", "net_income", "cash_from_operations", "capex", "long_term_debt", "current_debt"):
        current, source = fact(facts, key)
        prior, _ = fact(facts, key, "prior")
        metrics[key] = {"current": current, "prior": prior, "source": source}
    revenue = metrics["total_revenue"]
    operating = metrics["operating_income"]
    net_income = metrics["net_income"]
    cfo = metrics["cash_from_operations"]
    capex = metrics["capex"]
    debt = sum(value for value in (metrics["long_term_debt"]["current"], metrics["current_debt"]["current"]) if value is not None)
    debt_known = any(value is not None for value in (metrics["long_term_debt"]["current"], metrics["current_debt"]["current"]))
    fcf = None if cfo["current"] is None or capex["current"] is None else cfo["current"] - capex["current"]
    prior_fcf = None if cfo["prior"] is None or capex["prior"] is None else cfo["prior"] - capex["prior"]
    metrics["derived"] = {
        "revenue_growth": pct_change(revenue["current"], revenue["prior"]),
        "operating_margin": ratio(operating["current"], revenue["current"]),
        "prior_operating_margin": ratio(operating["prior"], revenue["prior"]),
        "cash_conversion": ratio(cfo["current"], net_income["current"]),
        "free_cash_flow_proxy": fcf,
        "free_cash_flow_proxy_growth": pct_change(fcf, prior_fcf),
        "total_debt": debt if debt_known else None,
        "debt_to_free_cash_flow": ratio(debt if debt_known else None, fcf),
    }
    return metrics


def guidance_status(run_dir: Path) -> dict[str, Any]:
    """Read the existing monitor; lack of a packet is an explicit limitation."""
    path = run_dir / "guidance_monitor.json"
    if not path.exists():
        return {"status": "not established", "reason": "saved guidance monitor is unavailable"}
    packet = json.loads(path.read_text(encoding="utf-8"))
    comparisons = packet.get("result_vs_guidance", [])
    excerpts = packet.get("current_guidance_excerpts", [])
    if comparisons:
        return {"status": "explicit result-versus-guidance comparison established", "reason": "saved issuer Exhibit 99.1 comparison"}
    if excerpts:
        return {"status": "guidance language disclosed; comparable result-versus-guidance check not established", "reason": "saved issuer Exhibit 99.1"}
    return {"status": "not established", "reason": "no comparable saved guidance disclosure"}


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
    lines = [
        "## Filing-bounded Bull / Base / Bear thesis matrix",
        "",
        "- Method: this deterministic matrix uses saved annual SEC facts, the saved worksheet decision, and the saved issuer guidance monitor. It does not forecast results, set a price target, or change the worksheet's Buy, Hold, or Sell action.",
        "- Reading rule: Bull, Base, and Bear are conditions to monitor in the next filing. They are not probabilities or investment recommendations.",
        "",
        "| Monitor | Current filing-backed baseline | Next-filing Bull condition | Next-filing Bear condition | Source |",
        "|---|---|---|---|---|",
        f"| Revenue trend | {fmt_money(revenue_current)}; growth {fmt_pct(growth)} | Comparable revenue growth is at or above the current {fmt_pct(growth)} baseline. | Comparable revenue growth falls below 0.0%. Missing data leaves this monitor not established. | {sources['revenue']} |",
        f"| Operating margin | {fmt_pct(margin)}; change {fmt_pct(margin_change)} | Operating margin is at or above {fmt_pct(margin)}. | Margin declines more than {abs(float(settings['operating_margin_warning_change'])) * 100:.1f} percentage points from the current level. Missing data leaves this monitor not established. | {sources['operating']} |",
        f"| Cash conversion | Cash from operations {fmt_money(cash_current)}; CFO / net income {fmt_x(conversion)} | Cash conversion is at or above the stated {float(settings['cash_conversion_floor']):.2f}x floor. | Cash conversion is below {float(settings['cash_conversion_floor']):.2f}x. Missing data leaves this monitor not established. | {sources['cash']} |",
        f"| Free-cash-flow proxy and debt | FCF proxy {fmt_money(fcf)}; total debt {fmt_money(debt_current)}; debt / FCF {fmt_x(debt_fcf)} | FCF proxy remains positive and debt / FCF is at or below {float(settings['debt_to_free_cash_flow_warning']):.2f}x when both are established. | FCF proxy is negative, or debt / FCF is above {float(settings['debt_to_free_cash_flow_warning']):.2f}x when both are established. | {sources['cash']}; {sources['debt']} |",
        "",
        "### Bull case",
        f"- The filing-supported upside condition is sustained or improved operating evidence: revenue growth {fmt_pct(growth)}, operating margin {fmt_pct(margin)}, and cash conversion {fmt_x(conversion)}. The next filing must establish the comparable metrics before this condition is confirmed.",
        f"- Guidance monitor: {packet['guidance_status']['status']} ({packet['guidance_status']['reason']}). This monitor does not convert guidance language into a forecast.",
        "",
        "### Base case",
        f"- The base case is the existing worksheet action, reproduced without change: {packet['worksheet_recommendation']}",
        "- The desk keeps that action until a later filing changes a required valuation input or a stated operating monitor. The matrix does not create a second valuation method.",
        "",
        "### Bear case",
        f"- The filing-based downside condition is a deterioration in comparable growth, a margin decline greater than {abs(float(settings['operating_margin_warning_change'])) * 100:.1f} percentage points, cash conversion below {float(settings['cash_conversion_floor']):.2f}x, or negative free-cash-flow proxy. These are monitor rules, not predictions.",
        "- A missing metric is an evidence limit. It is not proof of a negative outcome.",
        "",
        "### Investor use and limits",
        "- Read this matrix with the verified report, the worksheet, the peer comparison, and the earnings-versus-filed-projection monitor. The worksheet remains the sole authoritative source of the final client decision.",
        "- Fiscal periods, accounting definitions, acquisitions, and divestitures can limit period comparisons. A human reader must check comparability before relying on a trend.",
    ]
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
