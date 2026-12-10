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
    from scripts.peer_suitability import SCREEN_VERSION
    return [
        peer for peer in peers
        if peer.get("validation_status", "SEC/LSEG validated") == "SEC/LSEG validated"
        and peer.get('business_suitability') == 'supported'
        and peer.get('business_screen_version') == SCREEN_VERSION
        and finite_positive(peer.get("p_e")) is not None
        and finite_positive(peer.get("price")) is not None
        and finite_positive(peer.get("eps")) is not None
        and math.isclose(peer['price']/peer['eps'],peer['p_e'],rel_tol=1e-9,abs_tol=1e-9)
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


def sec_lseg_peer(run_dir: Path, selection: dict[str, str], accepted: str, target_profile: dict | None = None) -> tuple[dict[str, Any] | None, str | None]:
    """Validate one candidate with SEC facts and an LSEG filing-time close."""
    try:
        import checkpoint_1.equity_desk as sec
        from agent_team import collect_peer
        from scripts.relative_valuation import measures, reader_output, selected_price

        client = sec.EdgarClient()
        packet, failure = collect_peer(client, selection)
        if packet is None:
            return None, (failure or {}).get("reason", "SEC facts were unavailable")
        from scripts.peer_suitability import SCREEN_VERSION, compare, comparable_evidence, sec_profile, financial_accession
        if not target_profile:
            return None, 'target principal-business evidence is unavailable'
        accession = financial_accession(packet.get('facts', []))
        profile = sec_profile(client, sec, packet['cik'], accession, accepted)
        profile['selection'] = selection.get('basis', '')
        comparable, reason = compare(target_profile, profile)
        if not comparable:
            return None, reason
        product, _, revenue = comparable_evidence(target_profile, profile)
        price_data = reader_output(run_dir, selection["ticker"], accepted)
        price, price_date = selected_price(price_data)
        item = {
            "ticker": selection["ticker"].upper(),
            "price": price,
            "price_date": price_date,
            "selection": selection["basis"],
            "business_suitability": "supported", "business_suitability_reason": reason,
            "business_screen_version": SCREEN_VERSION,
            "business_suitability_rank": len(product) * 2 + len(revenue),
            'business_evidence': {**{k:v for k,v in profile.items() if k not in ('business', 'revenue_evidence')},
                                  'business_excerpt':' '.join(profile.get('business','').split())[:450],
                                  'revenue_excerpt':' '.join(profile.get('revenue_evidence','').split())[:700]},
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
        if item is not None and item.get('business_suitability') != 'supported':
            item, reason = None, 'business comparability not established'
        if item is None:
            excluded.append({"ticker": ticker, "reason": reason or "SEC/LSEG validation unavailable"})
            fallback = dict(selection.get("yahoo_fallback") or {})
            if fallback:
                fallback["selection"] = selection.get("basis", "Yahoo Finance candidate discovery")
                fallback['validation_status'] = 'Yahoo Finance fallback; excluded from peer medians'
                fallback['business_suitability'] = 'not established'
                fallback['business_suitability_reason'] = reason or 'business comparability not established'
                combined.append(fallback)
        else:
            item["validation_status"] = "SEC/LSEG validated"
            combined.append(item)
    return combined, excluded


def calculate(target: dict[str, Any], peers: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute a median-peer-P/E implied price without estimating an input."""
    from scripts.peer_suitability import saved_mix_mismatch
    if saved_mix_mismatch(target, peers):
        return {'status': 'not computed', 'reason': 'consolidated retail and technology-infrastructure comparability is not established', 'eligible_peer_count': 0}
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
            "reason": "fewer than two business-comparable peers have a positive trailing P/E and LSEG price",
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


def render(packet: dict[str, Any], result: dict[str, Any], discovery: dict[str, Any], run_dir: Path | None = None) -> str:
    from scripts.peer_interpretation import interpretation, recent_context, result_supported
    target, peers = packet.get("target", {}), packet.get("peers", [])
    lines = ["## Relative value analysis", "", "- **Investment interpretation:** " + interpretation(target, peers, result)]
    if result_supported(peers, result, target):
        lines.append(f"- Implied relative price: ${result['implied_price']:.2f} versus filing-time price ${target['price']:.2f} ({result['difference_pct']:+.2f}%). This applies the peer median P/E to annual EPS; it is not intrinsic value or a validated price target and is separate from external analyst targets.")
    if run_dir:
        lines.extend('- ' + item for item in recent_context(run_dir))
    if any('parent includes other businesses' in str(p.get('selection', '')) for p in peers):
        lines.append('- Named competitors include business units of diversified public parents; consolidated margins and growth do not isolate the competing business.')
    lines.append('- Peer figures and sources are in Peer-relative valuation; exclusions are in the peer suitability audit. The worksheet recommendation remains authoritative.')
    return "\n".join(lines) + "\n"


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
        from scripts.peer_suitability import principal_business, revenue_evidence, announced_exits
        profile = dict(target.get('business_profile') or {})
        try:
            filing_text=(run_dir / '10-K.txt').read_text(encoding='utf-8', errors='replace')
            profile['business'] = principal_business(filing_text)
            profile['revenue_evidence'] = revenue_evidence(filing_text)
            release = run_dir / '8-K_exhibit_99_1.txt'
            if release.exists():
                profile['exited_activities'] = announced_exits(release.read_text(encoding='utf-8', errors='replace'))
            filing_selection=json.loads((run_dir / "02_step_2_output.json").read_text(encoding="utf-8"))
            accepted = filing_selection["8-K"]["accepted"]
            if profile.get('accession') != filing_selection['10-K']['accession']:
                profile = {}
        except (OSError, KeyError, ValueError, TypeError):
            profile, accepted = {}, None
        if not profile.get('business') or not profile.get('revenue_evidence') or not accepted:
            candidates, limit = [], 'target business profile or release cutoff is unavailable; peer suitability cannot be established'
        else:
            candidates, limit = yahoo_candidate_peers(str(target.get("ticker", "")))
        discovery = {
            "source": "Yahoo Finance industry candidate discovery; SEC EDGAR and LSEG validation was attempted for every candidate",
            "limit": limit,
            "excluded": [],
        }
        peers, excluded = supplement_with_candidates(
            peers,
            candidates,
            str(target.get("ticker", "")),
            lambda selection: sec_lseg_peer(run_dir, selection, accepted, profile),
        )
        discovery["excluded"] = excluded
    peers.sort(key=lambda item: (item.get('business_suitability') != 'supported',
                                 -item.get('business_suitability_rank', 0), str(item.get('ticker', ''))))
    packet = {**packet, "peers": peers}
    result = calculate(target, peers)
    from scripts.relative_valuation import classify_relative_value, render as render_peer
    valid = eligible_peers(peers)
    classified = classify_relative_value(target.get("p_e"), [p.get("p_e") for p in valid],
        target.get("revenue_growth"), [p.get("revenue_growth") for p in valid],
        target.get("operating_margin"), [p.get("operating_margin") for p in valid])
    packet.update(classified)
    packet["peer_discovery"] = discovery
    source.write_text(json.dumps(packet, indent=2) + "\n", encoding="utf-8")
    (run_dir / "peer_relative_valuation.md").write_text(render_peer(packet), encoding="utf-8")
    output_packet = {
        "financial_and_price_sources": "saved SEC EDGAR facts and saved LSEG Data Library market-data rows",
        "peer_discovery": discovery,
        "source_packet": source.name,
        "target": target,
        "peers": peers,
        "result": result,
    }
    output = run_dir / "relative_value.md"
    output.write_text(render(packet, result, discovery, run_dir), encoding="utf-8")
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
