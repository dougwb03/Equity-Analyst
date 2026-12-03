#!/usr/bin/env python3
"""Write a reproducible relative P/E comparison from saved SEC and LSEG data.

This optional add-on reads ``peer_relative_valuation.json`` after the core
peer module has saved it. It never calls Yahoo Finance or another price
provider. Prices are the LSEG filing-time regular-way closes already saved by
the peer module. EPS, revenue growth, and operating margin are the SEC facts
already saved by that module.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from pathlib import Path
from typing import Any


def finite_positive(value: Any) -> float | None:
    """Return a positive finite number; leave missing or unsuitable data blank."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) and number > 0 else None


def eligible_peers(peers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep peers with the two values needed for a trailing-P/E comparison."""
    return [peer for peer in peers if finite_positive(peer.get("p_e")) is not None
            and finite_positive(peer.get("price")) is not None]


def calculate(target: dict[str, Any], peers: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute a median-peer-P/E implied price without estimating an input.

    Two peers are the minimum. A single peer would make the result depend on
    one issuer's accounting period and capital structure.
    """
    price = finite_positive(target.get("price"))
    eps = finite_positive(target.get("eps"))
    usable = eligible_peers(peers)
    if price is None or eps is None:
        return {"status": "not computed", "reason": "target filing-time price or annual diluted EPS is unavailable",
                "eligible_peer_count": len(usable)}
    if len(usable) < 2:
        return {"status": "not computed", "reason": "fewer than two selected peers have a positive trailing P/E and LSEG price",
                "eligible_peer_count": len(usable)}
    peer_pes = [float(peer["p_e"]) for peer in usable]
    median_pe = statistics.median(peer_pes)
    implied = median_pe * eps
    difference = (implied / price - 1) * 100
    return {
        "status": "computed",
        "eligible_peer_count": len(usable),
        "peer_median_p_e": median_pe,
        "implied_price": implied,
        "difference_pct": difference,
        "comparison": "indicated above the filing-time price" if implied > price else "indicated below the filing-time price" if implied < price else "equal to the filing-time price",
    }


def value(item: dict[str, Any], key: str, percent: bool = False) -> str:
    raw = item.get(key)
    if not isinstance(raw, (int, float)):
        return "not computed"
    return f"{raw:.2%}" if percent else f"{raw:.2f}"


def render(packet: dict[str, Any], result: dict[str, Any]) -> str:
    target = packet.get("target", {})
    peers = packet.get("peers", [])
    lines = [
        "## Relative value analysis",
        "",
        "- Sources: saved SEC EDGAR annual facts and saved LSEG Data Library filing-time regular-way closes from `peer_relative_valuation.json`.",
        "- Method: median eligible peer trailing P/E × target annual diluted EPS. This is a relative P/E comparison, not an owner-cash-flow value range or a price target.",
        "- Eligibility: a peer needs a positive filing-time LSEG price and a positive SEC annual diluted EPS. The calculation requires at least two eligible selected peers.",
        "",
        "| Issuer | LSEG price / date | Annual diluted EPS | Trailing P/E | Revenue growth | Operating margin | SEC filing / selection |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for item in [target, *peers]:
        price = "not computed" if item.get("price") is None else f"{float(item['price']):.2f} / {item.get('price_date') or 'not known'}"
        lines.append(
            f"| {item.get('ticker', 'not known')} | {price} | {value(item, 'eps')} | "
            f"{value(item, 'p_e')} | {value(item, 'revenue_growth', percent=True)} | "
            f"{value(item, 'operating_margin', percent=True)} | "
            f"{item.get('filing') or 'not known'}; {item.get('selection', 'target issuer')} |"
        )
    lines.append("")
    if result["status"] == "computed":
        lines += [
            f"- Eligible peers: {result['eligible_peer_count']}; median trailing P/E: {result['peer_median_p_e']:.2f}x.",
            f"- Implied relative price: {result['implied_price']:.2f}; filing-time reference price: {float(target['price']):.2f}.",
            f"- **Relative P/E comparison: {result['comparison']} ({result['difference_pct']:+.2f}%).**",
        ]
    else:
        lines += [
            f"- not computed: {result['reason']}.",
            f"- Eligible peers: {result['eligible_peer_count']}.",
        ]
    lines += [
        "- Quality context remains in the filing-backed peer-relative valuation section. A P/E difference alone does not establish undervaluation or overvaluation.",
        "- Limitation: fiscal year ends and accounting definitions can differ across issuers. This add-on does not change the worksheet's final Buy, Hold, or Sell decision.",
        "",
    ]
    return "\n".join(lines)


def build(run_dir: Path) -> tuple[dict[str, Any], Path]:
    """Read only the peer packet written in this run folder."""
    source = run_dir / "peer_relative_valuation.json"
    if not source.exists():
        raise ValueError("saved peer-relative valuation packet is unavailable")
    packet = json.loads(source.read_text(encoding="utf-8"))
    result = calculate(packet.get("target", {}), packet.get("peers", []))
    output_packet = {
        "source": "saved SEC EDGAR facts and saved LSEG Data Library market-data rows",
        "source_packet": source.name,
        "target": packet.get("target", {}),
        "peers": packet.get("peers", []),
        "result": result,
    }
    output = run_dir / "relative_value.md"
    output.write_text(render(packet, result), encoding="utf-8")
    (run_dir / "relative_value.json").write_text(json.dumps(output_packet, indent=2) + "\n", encoding="utf-8")
    return output_packet, output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    _, output = build(args.run_dir)
    print(output)


if __name__ == "__main__":
    main()
