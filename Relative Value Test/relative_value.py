#!/usr/bin/env python3
"""Current-snapshot relative value analysis with four same-industry peers."""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean


def positive(row, key):
    value = row.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{row.get('ticker', 'company')}: {key} must be positive and available")
    return float(value)


def multiples(row):
    equity = positive(row, "price") * positive(row, "shares")
    for key in ("debt", "cash"):
        v = row.get(key)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
            raise ValueError(f"{row.get('ticker')}: {key} must be nonnegative and available")
    ev = equity + row["debt"] - row["cash"]
    if ev <= 0:
        raise ValueError(f"{row.get('ticker')}: enterprise value must be positive")
    return {"ev_ebitda": ev / positive(row, "ebitda"), "pe": equity / positive(row, "net_income"),
            "ev_revenue": ev / positive(row, "revenue")}


def calculate(target, peers):
    if len(peers) != 4:
        raise ValueError("exactly four eligible peers are required")
    names = [str(r.get("ticker", "")).upper() for r in [target, *peers]]
    if not all(names) or len(set(names)) != 5:
        raise ValueError("target and peer tickers must be distinct and nonempty")
    target_multiples = multiples(target)
    peer_multiples = [multiples(row) for row in peers]
    avg = {k: mean(row[k] for row in peer_multiples) for k in target_multiples}
    shares = positive(target, "shares")
    net_debt = target["debt"] - target["cash"]
    prices = {"ev_ebitda": (avg["ev_ebitda"] * target["ebitda"] - net_debt) / shares,
              "pe": avg["pe"] * target["net_income"] / shares,
              "ev_revenue": (avg["ev_revenue"] * target["revenue"] - net_debt) / shares}
    relative = mean(prices.values())
    price = target["price"]
    return {"target_multiples": target_multiples, "peer_multiples": peer_multiples,
            "peer_average": avg, "implied_prices": prices, "relative_price": relative,
            "difference_pct": 100 * (relative / price - 1),
            "view": "undervalued" if relative > price else "overvalued" if relative < price else "fairly valued"}


def snapshot(ticker, info):
    return {"ticker": ticker, "name": info.get("shortName"), "industry_key": info.get("industryKey"),
            "currency": info.get("currency"), "financial_currency": info.get("financialCurrency"),
            "price": info.get("currentPrice") or info.get("regularMarketPrice"),
            "shares": info.get("sharesOutstanding"), "debt": info.get("totalDebt"),
            "cash": info.get("totalCash"), "ebitda": info.get("ebitda"),
            "net_income": info.get("netIncomeToCommon"), "revenue": info.get("totalRevenue"),
            "financial_period_end": info.get("mostRecentQuarter"), "quote_time": info.get("regularMarketTime")}


def collect(ticker):
    import yfinance as yf
    target = snapshot(ticker, yf.Ticker(ticker).info)
    multiples(target)
    industry = target.get("industry_key")
    if not industry or not target.get("currency") or target.get("financial_currency") != target["currency"]:
        raise ValueError("target industry and matching quote/financial currencies are required")
    table = yf.Industry(industry).top_companies
    if table is None or table.empty:
        raise ValueError("industry peer list is unavailable")
    if "market weight" in table.columns:
        table = table.sort_values("market weight", ascending=False)
    peers, rejected = [], []
    for symbol in table.index:
        symbol = str(symbol).upper()
        if symbol == ticker.upper() or any(p["ticker"] == symbol for p in peers):
            continue
        try:
            row = snapshot(symbol, yf.Ticker(symbol).info)
            if row["industry_key"] != industry or row["currency"] != target["currency"] or row["financial_currency"] != target["currency"]:
                raise ValueError("industry or currency mismatch")
            multiples(row)
            peers.append(row)
        except Exception as error:
            rejected.append({"ticker": symbol, "reason": str(error)})
        if len(peers) == 4:
            break
    if len(peers) != 4:
        raise ValueError(f"only {len(peers)} eligible same-industry peers with complete positive inputs were found")
    return {"retrieved_at_utc": datetime.now(timezone.utc).isoformat(), "source": "Yahoo Finance via yfinance",
            "selection": "First four eligible companies in Yahoo Finance industry top-companies list; sorted by market weight when supplied",
            "industry_key": industry, "target": target, "peers": peers, "rejected": rejected}


def render(data, result):
    keys = ("ev_ebitda", "pe", "ev_revenue")
    lines = ["## Relative value analysis", "", f"Data: {data['source']}; retrieved {data['retrieved_at_utc']}. Industry: {data['industry_key']}.",
             data["selection"] + ". Each peer has 25% weight in each multiple; the three implied prices each have one-third weight.",
             "", "| Company | EV/EBITDA | P/E | EV/Revenue |", "|---|---:|---:|---:|"]
    for row, vals in zip([data["target"], *data["peers"]], [result["target_multiples"], *result["peer_multiples"]]):
        lines.append(f"| {row['ticker']} | " + " | ".join(f"{vals[k]:.2f}x" for k in keys) + " |")
    lines.append("| Peer mean | " + " | ".join(f"{result['peer_average'][k]:.2f}x" for k in keys) + " |")
    lines += ["", "| Method | Implied share price |", "|---|---:|"]
    for label, key in zip(("EV/EBITDA", "P/E", "EV/Revenue"), keys):
        lines.append(f"| {label} | {result['implied_prices'][key]:.2f} |")
    lines += ["", f"Relative share price: {result['relative_price']:.2f} {data['target']['currency']}; reference price: {data['target']['price']:.2f}.",
              f"Relative-value view: **{result['view'].upper()}** ({result['difference_pct']:+.2f}% versus the reference price).",
              "", "EV = price × shares + total debt − cash. EV-based implied equity = peer multiple × target metric − debt + cash. P/E uses net income attributable to common shareholders.",
              "This is a current provider snapshot, not a valuation at the filing's Accepted time. Provider fundamentals and fiscal periods can differ across companies; multiples exclude missing or nonpositive denominators. It is a separate relative-value view and does not replace the worksheet decision.",
              "Raw inputs, retrieval time, period-end metadata, and rejected candidates are saved in relative_value.json."]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ticker")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    data = collect(args.ticker.upper())
    result = calculate(data["target"], data["peers"])
    (args.output_dir / "relative_value.json").write_text(json.dumps({**data, "result": result}, indent=2) + "\n", encoding="utf-8")
    (args.output_dir / "relative_value.md").write_text(render(data, result), encoding="utf-8")


if __name__ == "__main__":
    main()
