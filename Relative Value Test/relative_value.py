#!/usr/bin/env python3
"""Write a relative P/E comparison with Yahoo peer discovery and SEC/LSEG facts.

Yahoo Finance can identify same-industry candidate tickers when the saved
filing text and desk catalog produce too few peers. It supplies no price,
financial, earnings, or valuation input. Every value used in the calculation
comes from saved SEC EDGAR facts or LSEG filing-time market data.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def finite_positive(value: Any) -> float | None:
    """Return a positive finite number; leave missing or unsuitable data blank."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) and number > 0 else None


def eligible_peers(peers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep peers with the two values needed for a trailing-P/E comparison."""
    return [
        peer for peer in peers
        if peer.get("validation_status", "SEC/LSEG validated") == "SEC/LSEG validated"
        and finite_positive(peer.get("p_e")) is not None
        and finite_positive(peer.get("price")) is not None
    ]


def yahoo_snapshot(ticker: str, info: dict[str, Any]) -> dict[str, Any]:
    """Keep Yahoo fields separate and visibly unvalidated."""
    price = info.get("currentPrice") or info.get("regularMarketPrice")
    eps = info.get("trailingEps")
    pe = info.get("trailingPE")
    if finite_positive(pe) is None and finite_positive(price) is not None and finite_positive(eps) is not None:
        pe = float(price) / float(eps)
    return {
        "ticker": ticker,
        "price": price,
        "price_date": "current provider snapshot",
        "eps": eps,
        "p_e": pe,
        "revenue_growth": info.get("revenueGrowth"),
        "operating_margin": info.get("operatingMargins"),
        "filing": None,
        "validation_status": "Yahoo Finance fallback; SEC/LSEG validation unavailable",
    }


def yahoo_candidate_peers(target_ticker: str, limit: int = 12) -> tuple[list[dict[str, str]], str | None]:
    """Return same-industry candidates and clearly separate Yahoo fallback data."""
    try:
        import yfinance as yf

        info = yf.Ticker(target_ticker).info
        industry = str(info.get("industryKey") or "").strip()
        if not industry:
            return [], "Yahoo Finance did not supply an industry key for the target"
        table = yf.Industry(industry).top_companies
        if table is None or table.empty:
            return [], f"Yahoo Finance returned no companies for industry {industry!r}"
        if "market weight" in table.columns:
            table = table.sort_values("market weight", ascending=False)
        selected: list[dict[str, str]] = []
        for symbol in table.index:
            ticker = str(symbol).upper().strip()
            if not ticker or ticker == target_ticker.upper() or ticker in {item["ticker"] for item in selected}:
                continue
            candidate = {
                "ticker": ticker,
                "basis": f"Yahoo Finance industry discovery: {industry}. SEC EDGAR and LSEG validation attempted.",
            }
            try:
                candidate["yahoo_fallback"] = yahoo_snapshot(ticker, yf.Ticker(ticker).info)
            except Exception:
                candidate["yahoo_fallback"] = {
                    "ticker": ticker,
                    "price": None,
                    "price_date": "not available",
                    "eps": None,
                    "p_e": None,
                    "revenue_growth": None,
                    "operating_margin": None,
                    "filing": None,
                    "validation_status": "Yahoo Finance fallback; provider fields unavailable and SEC/LSEG validation unavailable",
                }
            selected.append(candidate)
            if len(selected) == limit:
                break
        return selected, None
    except Exception as error:
        return [], f"Yahoo Finance candidate discovery unavailable: {type(error).__name__}"


def sec_lseg_peer(run_dir: Path, selection: dict[str, str], accepted: str) -> tuple[dict[str, Any] | None, str | None]:
    """Validate one candidate with SEC facts and an LSEG filing-time close."""
    try:
        import checkpoint_1.equity_desk as sec
        from agent_team import collect_peer
        from scripts.relative_valuation import measures, reader_output, selected_price

        client = sec.EdgarClient()
        packet, failure = collect_peer(client, selection)
        if packet is None:
            return None, (failure or {}).get("reason", "SEC facts were unavailable")
        price_data = reader_output(run_dir, selection["ticker"], accepted)
        price, price_date = selected_price(price_data)
        item = {
            "ticker": selection["ticker"].upper(),
            "price": price,
            "price_date": price_date,
            "selection": selection["basis"],
            **measures(packet.get("facts", []), price),
        }
        if finite_positive(item.get("price")) is None or finite_positive(item.get("p_e")) is None:
            return None, "SEC annual diluted EPS or LSEG filing-time price was unavailable"
        return item, None
    except Exception as error:
        return None, f"SEC/LSEG validation failed: {type(error).__name__}"


def supplement_with_candidates(
    peers: list[dict[str, Any]],
    candidates: list[dict[str, str]],
    target_ticker: str,
    fetcher: Callable[[dict[str, str]], tuple[dict[str, Any] | None, str | None]],
    maximum: int = 4,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Add validated peers or clearly labeled Yahoo fallback candidates."""
    combined = list(peers)
    excluded: list[dict[str, str]] = []
    known = {target_ticker.upper(), *(str(item.get("ticker", "")).upper() for item in combined)}
    for selection in candidates:
        if len(eligible_peers(combined)) >= maximum:
            break
        ticker = str(selection.get("ticker", "")).upper()
        if not ticker or ticker in known:
            continue
        known.add(ticker)
        item, reason = fetcher({"ticker": ticker, "basis": selection.get("basis", "selection basis not saved")})
        if item is None:
            excluded.append({"ticker": ticker, "reason": reason or "SEC/LSEG validation unavailable"})
            fallback = dict(selection.get("yahoo_fallback") or {})
            if fallback:
                fallback["selection"] = selection.get("basis", "Yahoo Finance candidate discovery")
                combined.append(fallback)
        else:
            item["validation_status"] = "SEC/LSEG validated"
            combined.append(item)
    return combined, excluded


def calculate(target: dict[str, Any], peers: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute a median-peer-P/E implied price without estimating an input."""
    price = finite_positive(target.get("price"))
    eps = finite_positive(target.get("eps"))
    usable = eligible_peers(peers)
    if price is None or eps is None:
        return {
            "status": "not computed",
            "reason": "target filing-time price is unavailable or annual diluted EPS is missing or non-positive; trailing P/E is not meaningful for a loss",
            "eligible_peer_count": len(usable),
        }
    if len(usable) < 2:
        return {
            "status": "not computed",
            "reason": "fewer than two selected peers have a positive trailing P/E and LSEG price",
            "eligible_peer_count": len(usable),
        }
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
        "comparison": (
            "indicated above the filing-time price" if implied > price
            else "indicated below the filing-time price" if implied < price
            else "equal to the filing-time price"
        ),
    }


def value(item: dict[str, Any], key: str, percent: bool = False) -> str:
    raw = item.get(key)
    if not isinstance(raw, (int, float)):
        return "not computed"
    return f"{raw:.2%}" if percent else f"{raw:.2f}"


def render(packet: dict[str, Any], result: dict[str, Any], discovery: dict[str, Any]) -> str:
    target = packet.get("target", {})
    peers = packet.get("peers", [])
    lines = [
        "## Relative value analysis",
        "",
        "- Financial and price sources: SEC/LSEG-validated rows use saved SEC EDGAR annual facts and saved LSEG Data Library filing-time regular-way closes.",
        "- Peer selection: filing-named or catalog peers are used first. Yahoo Finance identifies same-industry candidate tickers only when fewer than two validated peers remain. A Yahoo fallback row is explicitly labeled and is not included in the SEC/LSEG relative P/E calculation.",
        "- Method: median eligible peer trailing P/E × target annual diluted EPS. This is a relative P/E comparison, not an owner-cash-flow value range or a price target.",
        "- Eligibility: a peer needs a positive SEC annual diluted EPS and a positive LSEG filing-time price. The calculation requires at least two eligible selected peers.",
        "",
        "| Issuer | Price / date | Annual diluted EPS | Trailing P/E | Revenue growth | Operating margin | Source / validation |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for item in [target, *peers]:
        price = "not computed" if item.get("price") is None else f"{float(item['price']):.2f} / {item.get('price_date') or 'not known'}"
        lines.append(
            f"| {item.get('ticker', 'not known')} | {price} | {value(item, 'eps')} | "
            f"{value(item, 'p_e')} | {value(item, 'revenue_growth', percent=True)} | "
            f"{value(item, 'operating_margin', percent=True)} | "
            f"{item.get('filing') or 'Yahoo Finance fallback'}; {item.get('selection', 'target issuer')}; "
            f"{item.get('validation_status', 'SEC/LSEG validated')} |"
        )
    lines.append("")
    if result["status"] == "computed":
        difference = float(result["difference_pct"])
        interpretation = (
            "supportive relative-value context only; the worksheet decision remains unchanged"
            if difference >= 20.0 else
            "cautionary relative-value context only; the worksheet decision remains unchanged"
            if difference <= -20.0 else
            "neutral relative-value context; the worksheet decision remains unchanged"
        )
        lines += [
            f"- Eligible peers: {result['eligible_peer_count']}; median trailing P/E: {result['peer_median_p_e']:.2f}x.",
            f"- Implied relative price: {result['implied_price']:.2f}; filing-time reference price: {float(target['price']):.2f}.",
            f"- **Relative P/E comparison: {result['comparison']} ({result['difference_pct']:+.2f}%).**",
            f"- **Investor interpretation: {interpretation}.**",
        ]
    else:
        lines += [
            f"- not computed: {result['reason']}.",
            f"- Eligible peers: {result['eligible_peer_count']}.",
            "- **Investor interpretation: neutral.** The evidence does not establish a SEC/LSEG relative-P/E result, so this add-on does not change the worksheet decision.",
        ]
    if any("parent includes other businesses" in str(peer.get("selection", "")) for peer in peers):
        lines.append("- Comparability limit: some named competitors are business units of diversified parents. Their consolidated growth and margins cover other businesses, so the figures below are not a like-for-like ranking of the competing products.")
    # Compare operating measures independently of P/E, including loss-making targets.
    validated = [peer for peer in peers if peer.get("validation_status", "SEC/LSEG validated") == "SEC/LSEG validated"]
    for key, label in (("revenue_growth", "revenue growth"), ("operating_margin", "operating margin")):
        target_metric = target.get(key)
        peer_metrics = [p[key] for p in validated if isinstance(p.get(key), (int, float)) and not isinstance(p.get(key), bool) and math.isfinite(p[key])]
        if isinstance(target_metric, (int, float)) and not isinstance(target_metric, bool) and math.isfinite(target_metric) and len(peer_metrics) >= 2:
            median = statistics.median(peer_metrics)
            gap = (target_metric - median) * 100
            direction = "above" if gap > 0 else "below" if gap < 0 else "equal to"
            lines.append(f"- **Operating comparison — {label}:** {target_metric:.1%} versus peer median {median:.1%} ({abs(gap):.1f} percentage points {direction}; {len(peer_metrics)} peers). Check whether the gap is durable and whether the price already reflects it before investing.")
        else:
            lines.append(f"- **Operating comparison — {label}:** not established; the target and at least two validated peers need comparable data.")
    lines.append("- Investor action: investigate the drivers of any growth and margin gaps in the cited filings; a cheaper multiple alone is not a margin of safety. Fiscal periods and business mixes may differ.")
    source = discovery.get("source", "saved filing and catalog selection")
    lines.append(f"- Discovery record: {source}.")
    if discovery.get("limit"):
        lines.append(f"- Discovery limitation: {discovery['limit']}.")
    if discovery.get("excluded"):
        lines.append("- Excluded candidate peers: " + "; ".join(
            f"{item['ticker']} — {item['reason']}" for item in discovery["excluded"]
        ) + ".")
    lines += [
        "- Quality context remains in the filing-backed peer-relative valuation section. A P/E difference alone does not establish undervaluation or overvaluation.",
        "- Yahoo fallback figures are provider data, not SEC/LSEG-validated facts. They are shown for peer coverage only and cannot change the worksheet decision or the SEC/LSEG relative P/E calculation.",
        "- Limitation: fiscal year ends and accounting definitions can differ across issuers. This add-on does not change the worksheet's final Buy, Hold, or Sell decision.",
        "",
    ]
    return "\n".join(lines)


def build(run_dir: Path) -> tuple[dict[str, Any], Path]:
    """Read the core peer packet and supplement candidates only when required."""
    source = run_dir / "peer_relative_valuation.json"
    if not source.exists():
        raise ValueError("saved peer-relative valuation packet is unavailable")
    packet = json.loads(source.read_text(encoding="utf-8"))
    target = packet.get("target", {})
    peers = list(packet.get("peers", []))
    discovery: dict[str, Any] = {"source": "saved filing-named or catalog peer selection", "excluded": []}
    if len(eligible_peers(peers)) < 2:
        candidates, limit = yahoo_candidate_peers(str(target.get("ticker", "")))
        discovery = {
            "source": "Yahoo Finance industry candidate discovery; SEC EDGAR and LSEG validation was attempted for every candidate",
            "limit": limit,
            "excluded": [],
        }
        accepted = json.loads((run_dir / "02_step_2_output.json").read_text(encoding="utf-8"))["8-K"]["accepted"]
        peers, excluded = supplement_with_candidates(
            peers,
            candidates,
            str(target.get("ticker", "")),
            lambda selection: sec_lseg_peer(run_dir, selection, accepted),
        )
        discovery["excluded"] = excluded
    packet = {**packet, "peers": peers}
    result = calculate(target, peers)
    output_packet = {
        "financial_and_price_sources": "saved SEC EDGAR facts and saved LSEG Data Library market-data rows",
        "peer_discovery": discovery,
        "source_packet": source.name,
        "target": target,
        "peers": peers,
        "result": result,
    }
    output = run_dir / "relative_value.md"
    output.write_text(render(packet, result, discovery), encoding="utf-8")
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
