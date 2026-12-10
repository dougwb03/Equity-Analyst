#!/usr/bin/env python3
"""Compare one issuer's trailing P/E and operating quality with selected peers.

Peer companies come from an explicit desk input or from companies named in the
target's saved 10-K competition discussion.  This module never treats a lower
multiple alone as proof of undervaluation.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
READER = ROOT / "skills" / "filing-valuation-worksheet" / "scripts" / "market_data_reader.py"
CATALOG = ROOT / "peer_catalog.json"


def catalog_peer_selection(filing_text: str, target_ticker: str) -> list[dict[str, str]]:
    """Select filing-relevant catalog peers without a model or price inference.

    The target's saved 10-K supplies the industry terms.  The catalog is a
    transparent, reviewable mapping, not a claim that two issuers are exact
    substitutes.  No match is safer than an unrelated forced comparison.
    """
    try:
        catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    from scripts.peer_suitability import principal_business
    normalized = " ".join(principal_business(filing_text).lower().split())
    if not normalized:
        return []
    scored: list[tuple[int, str, str, dict[str, str]]] = []
    for item in catalog:
        ticker = str(item.get("ticker", "")).upper()
        if not ticker or ticker == target_ticker.upper():
            continue
        # Broad terms such as "data center" and "cloud" occur in many
        # unrelated issuers' risk and supplier disclosures.  A catalog row
        # therefore needs an industry anchor before it can select a peer.
        # Older catalog entries fall back to their complete keyword set.
        anchors = item.get("anchors") or item.get("keywords", [])
        anchor_hits = [term for term in anchors if re.search(r"\b" + re.escape(term.lower()) + r"\b", normalized)]
        keyword_hits = [term for term in item.get("keywords", []) if re.search(r"\b" + re.escape(term.lower()) + r"\b", normalized)]
        if anchor_hits:
            scored.append((len(anchor_hits) * 10 + len(keyword_hits), str(item.get("category", ticker)), ticker, {
                "ticker": ticker,
                "basis": f"catalog peer for {item.get('industry', 'industry not named')}; target saved 10-K industry anchors matched: {', '.join(anchor_hits[:3])}",
            }))
    # Prefer the category with the broadest independent support. This avoids
    # mixing a single broad keyword match (for example, "data center") with a
    # peer group supported by several industry-specific matches.
    category_counts: dict[str, int] = {}
    category_scores: dict[str, int] = {}
    category_anchors: dict[str, set[str]] = {}
    for score, category, ticker, _item in scored:
        category_counts[category] = category_counts.get(category, 0) + 1
        category_scores[category] = category_scores.get(category, 0) + score
        catalog_entry = next((row for row in catalog if str(row.get('ticker','')).upper()==ticker), {})
        category_anchors.setdefault(category,set()).update(term for term in (catalog_entry.get('anchors') or catalog_entry.get('keywords', [])) if re.search(r'\b'+re.escape(term.lower())+r'\b',normalized))
    if not category_counts:
        return []
    grouped = [key for key in category_counts if category_counts[key] >= 2]
    if not grouped:
        return []
    category = max(grouped, key=lambda key: (len(category_anchors[key]), category_scores[key], category_counts[key], key))
    chosen = [item for item in scored if item[1] == category]
    chosen.sort(key=lambda item: (-item[0], item[2]))
    return [item[3] for item in chosen[:3]]


def automatic_peer_packet(run_dir: Path, packet: dict[str, Any]) -> dict[str, Any]:
    """Collect filing-named peers after, never during, the core team report.

    The peer feature is optional. A failed lookup returns an empty peer packet
    and cannot alter the already-saved agent-team report.
    """
    if packet.get("peer_data") or packet.get("peer_selection"):
        return packet
    try:
        from dotenv import load_dotenv
        import checkpoint_1.equity_desk as sec
        from agent_team import collect_peer, discover_peer_tickers

        load_dotenv(ROOT / ".env")
        manifest = json.loads((run_dir / "run_manifest.json").read_text(encoding="utf-8"))
        client = sec.EdgarClient()
        ticker_rows = list(client.get_json("https://www.sec.gov/files/company_tickers.json").values())
        filing_text = (run_dir / "10-K.txt").read_text(encoding="utf-8", errors="replace")
        selected = discover_peer_tickers(filing_text, ticker_rows, manifest["ticker"])
        if not selected:
            selected = catalog_peer_selection(filing_text, manifest["ticker"])
        peers, excluded = [], []
        for selection in selected:
            peer, failure = collect_peer(client, selection)
            if peer is not None:
                peers.append(peer)
            elif failure is not None:
                excluded.append(failure)
        return {"peer_data": peers, "peer_selection": selected, "excluded_peers": excluded}
    except Exception as error:
        return {"peer_data": [], "peer_selection": [], "excluded_peers": [],
                "feature_limit": f"automatic peer lookup unavailable: {type(error).__name__}"}


def fact_value(facts: list[dict[str, Any]], key: str, period: str = "current") -> float | None:
    item = next((entry for entry in facts if entry.get("key") == key and entry.get("period") == period), None)
    value = item.get("value") if item else None
    return float(value) if isinstance(value, (int, float)) else None


def measures(facts: list[dict[str, Any]], price: float | None) -> dict[str, float | None]:
    revenue, prior_revenue = fact_value(facts, "total_revenue"), fact_value(facts, "total_revenue", "prior")
    operating_income, eps = fact_value(facts, "operating_income"), fact_value(facts, "diluted_eps")
    return {
        "p_e": price / eps if price is not None and eps not in (None, 0) and eps > 0 else None,
        "revenue_growth": (revenue - prior_revenue) / prior_revenue if revenue is not None and prior_revenue not in (None, 0) else None,
        "operating_margin": operating_income / revenue if operating_income is not None and revenue not in (None, 0) else None,
        "eps": eps,
        "fiscal_year_end": next((entry.get("end") for entry in facts if entry.get("key") == "diluted_eps" and entry.get("period") == "current"), None),
        "filing": next((entry.get("filing") for entry in facts if entry.get("key") == "diluted_eps" and entry.get("period") == "current"), None),
    }


def median(values: list[float | None]) -> float | None:
    usable = [value for value in values if value is not None]
    return statistics.median(usable) if usable else None


def classify_relative_value(target_pe: float | None, peer_pes: list[float | None],
                            target_growth: float | None, peer_growth: list[float | None],
                            target_margin: float | None, peer_margins: list[float | None]) -> dict[str, str | float | None]:
    """Apply a stated quality-adjusted P/E rule; no missing input is estimated."""
    median_pe = median(peer_pes)
    # Quality comparisons must use the same peers as the multiple comparison.
    # A growth or margin from a peer with no comparable P/E cannot support a
    # quality-adjusted valuation conclusion.
    eligible_indices = [i for i, value in enumerate(peer_pes) if value is not None]
    comparable_growth = [peer_growth[i] for i in eligible_indices if i < len(peer_growth) and peer_growth[i] is not None]
    comparable_margin = [peer_margins[i] for i in eligible_indices if i < len(peer_margins) and peer_margins[i] is not None]
    median_growth = median(comparable_growth) if len(comparable_growth) >= 2 else None
    median_margin = median(comparable_margin) if len(comparable_margin) >= 2 else None
    if target_pe is None or median_pe is None:
        return {"classification": "not established", "reason": "target or peer trailing P/E is not available", "peer_median_p_e": median_pe}
    eligible_peer_count = sum(value is not None for value in peer_pes)
    if eligible_peer_count < 2:
        return {"classification": "not established", "reason": "fewer than two selected peers have a filing-time trailing P/E", "peer_median_p_e": median_pe}
    growth_support = target_growth is not None and median_growth is not None and target_growth >= median_growth
    margin_support = target_margin is not None and median_margin is not None and target_margin >= median_margin
    weaker_growth = target_growth is not None and median_growth is not None and target_growth <= median_growth
    weaker_margin = target_margin is not None and median_margin is not None and target_margin <= median_margin
    if target_pe < median_pe and growth_support and margin_support:
        classification = "potentially undervalued versus the selected peer set"
        reason = "trailing P/E is below the peer median while both reported revenue growth and operating margin meet or exceed their peer medians"
    elif target_pe > median_pe and weaker_growth and weaker_margin:
        classification = "potentially overvalued versus the selected peer set"
        reason = "trailing P/E is above the peer median while both reported revenue growth and operating margin are at or below their peer medians"
    elif target_pe < median_pe:
        classification = "trades at a peer P/E discount; undervaluation is not established"
        reason = "the lower P/E is not supported by both reported growth and margin versus the peer medians"
    elif target_pe > median_pe:
        classification = "trades at a peer P/E premium; overvaluation is not established"
        reason = "the higher P/E may reflect reported growth or margin differences, so the premium alone is not a conclusion"
    else:
        classification = "near the selected peer median P/E"
        reason = "the target trailing P/E equals the selected peer median"
    return {"classification": classification, "reason": reason, "peer_median_p_e": median_pe,
            "peer_median_growth": median_growth, "peer_median_margin": median_margin}


def reader_output(run_dir: Path, ticker: str, accepted: str) -> dict[str, Any]:
    output = run_dir / f"peer_market_data_{ticker}.json"
    command = [sys.executable, str(READER), "--symbol", ticker, "--output", str(output), "--period", "1y", "--accepted", accepted]
    subprocess.run(command, cwd=ROOT, check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return json.loads(output.read_text(encoding="utf-8"))


def selected_price(data: dict[str, Any]) -> tuple[float | None, str | None]:
    choice = data.get("valuation_price")
    if not isinstance(choice, dict) or not isinstance(choice.get("close"), (int, float)):
        return None, None
    return float(choice["close"]), str(choice.get("date") or "not known")


def render(result: dict[str, Any]) -> str:
    from scripts.peer_suitability import SCREEN_VERSION, saved_mix_mismatch
    relevant = [item for item in result['peers'] if item.get('business_suitability') == 'supported' and item.get('business_screen_version') == SCREEN_VERSION]
    mixed_business_limit = saved_mix_mismatch(result['target'], result['peers'])
    if mixed_business_limit:
        relevant = []
    lines = ["## Peer-relative valuation", "",
             "- Method: trailing P/E is filing-time regular-way close divided by filing-sourced annual diluted EPS. Revenue growth and operating margin are quality checks, not price targets.",
             "- Peer selection: annual filing evidence must support comparable principal products and revenue activities. SEC classification provides context, and financial inputs require SEC/LSEG validation. Yahoo fallback rows are excluded from medians."]
    if not result["peers"]:
        excluded = result.get("excluded_peers", [])
        exclusion_line = ("- Excluded peers: " + "; ".join(f"{item['ticker']} — {item['reason']}" for item in excluded) + ".") if excluded else "- Excluded peers: none."
        limit_line = ["- Feature limitation: " + result["feature_limit"] + "."] if result.get("feature_limit") else []
        return "\n".join(lines + ["- not computed: no selected peer has a safely mapped SEC fact set.",
                                    "- Relative valuation conclusion: not established.",
                                    "- Limitation: the absence of selected peers is not evidence that the target has no competitors.",
                                    "", "## Peer suitability audit", "", exclusion_line, *limit_line, ""])
    lines += ["", "| Issuer | Price / date | Fiscal-year end | Trailing P/E | Revenue growth | Operating margin | Source / status |",
              "|---|---:|---|---:|---:|---:|---|"]
    for item in [result["target"], *relevant]:
        value = lambda key, percent=False: ("not computed" if item.get(key) is None else f"{item[key]:.2%}" if percent else f"{item[key]:.2f}")
        price = "not available" if item.get("price") is None else f"{item['price']:.2f} / {item.get('price_date', 'not known')}"
        status = item.get('validation_status', 'SEC/LSEG sources')
        if item is not result['target']:
            status += '; business ' + item.get('business_suitability', 'not established')
        if status == 'SEC/LSEG sources' and (item.get('p_e') is None or item.get('price') is None):
            status += '; P/E unavailable'
        lines.append(f"| {item['ticker']} | {price} | {item.get('fiscal_year_end') or 'not known'} | {value('p_e')} | {value('revenue_growth', True)} | {value('operating_margin', True)} | {status} |")
    from scripts.peer_interpretation import analysis
    lines += ["", *["- " + line for line in analysis(result["target"], [] if mixed_business_limit else result["peers"])]]
    verdict = 'not established' if mixed_business_limit else result["classification"]
    interpretation = (
        "supportive valuation context only; the worksheet decision remains unchanged"
        if verdict == "potentially undervalued versus the selected peer set" else
        "cautionary valuation context only; the worksheet decision remains unchanged"
        if verdict == "potentially overvalued versus the selected peer set" else
        "the comparison shows a P/E premium or discount, but does not establish overvaluation or undervaluation; the worksheet decision remains unchanged"
        if verdict != "not established" else
        "a comparable P/E conclusion is not established; the worksheet decision remains unchanged"
    )
    reason = 'The saved peers do not establish comparable retail and technology-infrastructure activities.' if mixed_business_limit else result['reason']
    lines += ["", f"- **Relative valuation conclusion: {verdict}.** {reason}",
              f"- **Investor interpretation: {interpretation}.**",
              "- **Sources and selection:** " + "; ".join(f"{item['ticker']}: {item.get('filing') or 'filing not established'} ({item.get('selection', 'target issuer')})" for item in [result['target'], *relevant]) + ".",
              "- Interpretation rule: a lower P/E alone is a discount, not proof of undervaluation; a higher P/E alone is a premium, not proof of overvaluation.",
              "- Limits: fiscal-year end dates can differ. This module compares reported trailing figures and does not estimate forward earnings, enterprise value, or a price target.", ""]
    lines += ['', '## Peer suitability audit', '']
    for item in result['peers']:
        evidence=item.get('business_evidence') or {}
        source=evidence.get('filing_url') or 'peer business filing unavailable'
        version_note = ' Screen version predates the current evidence rules and is excluded.' if item.get('business_screen_version') != SCREEN_VERSION else ''
        lines.append(f"- Business suitability, {item['ticker']}: {item.get('business_suitability_reason', 'not established')}. Source: {source}; SIC: {evidence.get('sic', 'not established')}. The SEC classification is current metadata; consolidated revenue mixes can differ.{version_note}")
    discovery = result.get("peer_discovery", {})
    if discovery.get("excluded"):
        lines.append("- Excluded from SEC/LSEG calculation: " + "; ".join(f"{x['ticker']} — {x['reason']}" for x in discovery["excluded"]) + ".")
    if discovery.get("limit"):
        lines.append("- Discovery limitation: " + discovery["limit"] + ".")
    return "\n".join(lines)


def build(run_dir: Path) -> tuple[dict[str, Any], Path]:
    facts = json.loads((run_dir / "facts.json").read_text(encoding="utf-8"))
    peer_packet = automatic_peer_packet(
        run_dir, json.loads((run_dir / "07_step_7_output.json").read_text(encoding="utf-8"))
    )
    selected = json.loads((run_dir / "market_data.json").read_text(encoding="utf-8"))
    accepted = json.loads((run_dir / "02_step_2_output.json").read_text(encoding="utf-8"))["8-K"]["accepted"]
    manifest = json.loads((run_dir / "run_manifest.json").read_text(encoding="utf-8"))
    from scripts.peer_suitability import SCREEN_VERSION, compare, comparable_evidence, announced_exits, sec_profile, financial_accession, mixed_retail_and_infrastructure
    target_profile = {}
    client = None
    try:
        import checkpoint_1.equity_desk as sec
        from dotenv import load_dotenv
        load_dotenv(ROOT / '.env')
        client = sec.EdgarClient()
        selected_filings = json.loads((run_dir / '02_step_2_output.json').read_text(encoding='utf-8'))
        from datetime import datetime
        if datetime.fromisoformat(selected_filings['10-K']['accepted'].replace('Z', '+00:00')) > datetime.fromisoformat(accepted.replace('Z', '+00:00')):
            raise ValueError('target annual filing was accepted after the release')
        target_filing = selected_filings['10-K']['accession']
        target_profile = sec_profile(client, sec, str(manifest['cik']).zfill(10), target_filing, accepted,
                                     (run_dir / '10-K.txt').read_text(encoding='utf-8', errors='replace'))
        release = run_dir / '8-K_exhibit_99_1.txt'
        if release.exists():
            target_profile['exited_activities'] = announced_exits(release.read_text(encoding='utf-8', errors='replace'))
    except Exception:
        target_profile = {}
    target_price, target_price_date = selected_price(selected)
    target_facts = []
    for key, entry in facts.get("concepts", {}).items():
        for period in ("current", "prior"):
            item = entry.get(period)
            if item:
                target_facts.append({"key": key, "period": period, "value": item.get("val"), "filing": item.get("accn"), "end": item.get("end")})
    target = {"ticker": manifest["ticker"], "price": target_price, "price_date": target_price_date,
              "selection": "target filing-time regular-way close", **measures(target_facts, target_price),
              'business_profile': {k:v for k,v in target_profile.items() if k != 'business'}}
    peers = []
    for entry in peer_packet.get("peer_data", []):
        ticker = entry["ticker"].upper()
        try:
            peer_price, peer_date = selected_price(reader_output(run_dir, ticker, accepted))
        except (OSError, subprocess.CalledProcessError, json.JSONDecodeError):
            peer_price, peer_date = None, None
        suitability, suitability_reason = 'not established', 'business comparability evidence is unavailable'
        suitability_rank = 0
        peer_evidence = {}
        try:
            if client is not None and target_profile:
                accession = financial_accession(entry.get('facts', []))
                cik = str(entry.get('cik') or sec.resolve_ticker(client, ticker)[0]).zfill(10)
                peer_profile = sec_profile(client, sec, cik, accession, accepted)
                peer_profile['selection'] = entry.get('selection', {}).get('basis', '')
                peer_evidence = {k:v for k,v in peer_profile.items() if k not in ('business', 'revenue_evidence')}
                peer_evidence['business_excerpt'] = ' '.join(peer_profile.get('business','').split())[:450]
                peer_evidence['revenue_excerpt'] = ' '.join(peer_profile.get('revenue_evidence','').split())[:700]
                if mixed_retail_and_infrastructure(peer_profile):
                    peer_evidence['mix_revenue_evidence'] = ' '.join(peer_profile.get('revenue_evidence','').split())[:6000]
                comparable, suitability_reason = compare(target_profile, peer_profile)
                if comparable:
                    suitability='supported'
                    product, _, revenue = comparable_evidence(target_profile, peer_profile)
                    suitability_rank = len(product) * 2 + len(revenue)
        except Exception as exc:
            suitability_reason = 'business comparability could not be checked: ' + type(exc).__name__
        peers.append({"ticker": ticker, "price": peer_price, "price_date": peer_date,
                      "selection": entry.get("selection", {}).get("basis", "selection basis not saved"),
                      'business_suitability': suitability, 'business_suitability_reason': suitability_reason,
                      'business_screen_version': SCREEN_VERSION,
                      'business_suitability_rank': suitability_rank,
                      'business_evidence': peer_evidence,
                      **measures(entry.get("facts", []), peer_price)})
    peers.sort(key=lambda item: (item.get('business_suitability') != 'supported', -item.get('business_suitability_rank', 0), item['ticker']))
    comparable = [item for item in peers if item.get('business_suitability') == 'supported']
    classification = classify_relative_value(target["p_e"], [item["p_e"] for item in comparable],
                                             target["revenue_growth"], [item["revenue_growth"] for item in comparable],
                                             target["operating_margin"], [item["operating_margin"] for item in comparable])
    result = {"target": target, "peers": peers, "excluded_peers": peer_packet.get("excluded_peers", []),
              "peer_selection": peer_packet.get("peer_selection", []),
              "feature_limit": peer_packet.get("feature_limit"), **classification}
    output = run_dir / "peer_relative_valuation.md"
    output.write_text(render(result), encoding="utf-8")
    (run_dir / "peer_relative_valuation.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result, output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    _, output = build(args.run_dir)
    print(output)


if __name__ == "__main__":
    main()
