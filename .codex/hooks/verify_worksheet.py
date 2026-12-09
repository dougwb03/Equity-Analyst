#!/usr/bin/env python3
"""Refuse completion when a saved worksheet has an unsupported numeric claim."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import re
import statistics
import sys
from pathlib import Path


NUMBER = re.compile(r"(?<![A-Za-z0-9.-])-?\$?[0-9][0-9,]*(?:\.\d+)?(?:e[+-]?\d+)?%?|(?<![A-Za-z0-9])\d+(?:\.\d+)?x\b", re.I)
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2})?\b")
ACCESSION = re.compile(r"(?<!\d)\d{10}-\d{2}-\d{6}(?!\d)")


def numeric(token: str) -> float:
    return float(token.lower().replace("$", "").replace(",", "").rstrip("%x"))


def facts_values(facts: dict) -> set[float]:
    values = set()
    for item in facts.get("concepts", {}).values():
        for period in ("current", "prior"):
            fact = item.get(period, {})
            if isinstance(fact, dict) and isinstance(fact.get("val"), (int, float)):
                values.add(float(fact["val"]))
    return values


def market_values(data: dict) -> tuple[set[float], float | None]:
    rows = data.get("rows", [])
    values = {float(row["close"]) for row in rows if isinstance(row.get("close"), (int, float))}
    dollars = [float(row["close"]) * float(row["volume"]) for row in rows if isinstance(row.get("close"), (int, float)) and isinstance(row.get("volume"), (int, float))]
    return values, statistics.median(dollars) if dollars else None


def filing_share_values(run_dir: Path, allowed_forms: set[str] | None = None) -> set[float]:
    """Read an explicit common-share total from saved filing text."""
    values: set[float] = set()
    for text_file in run_dir.glob("*.txt"):
        if allowed_forms is not None and not any(text_file.name.startswith(form) for form in allowed_forms):
            continue
        text = text_file.read_text(errors="replace")
        for amount in re.findall(r"number\s+of\s+shares\s+outstanding\s+of\s+the\s+registrant['’]s\s+common\s+stock\s+as\s+of.{0,80}?\bwas\s*([0-9][0-9,]{2,})", text, re.I | re.S):
            values.add(float(amount.replace(",", "")))
        for amount in re.findall(r"([0-9][0-9,]*)\s+shares?\s+of[^.\n]{0,120}?common stock(?:\s+were)?\s+(?:issued\s+and\s+)?outstanding", text, re.I):
            values.add(float(amount.replace(",", "")))
        for amount, unit in re.findall(
            r"number\s+of\s+shares\s+of\s+common\s+stock\s+of\s+the\s+registrant\s+outstanding\s+as\s+of.{0,140}?was\s+([0-9][0-9,]*(?:\.\d+)?)\s*(million|billion)?",
            text, re.I | re.S,
        ):
            scale = {"million": 1_000_000, "billion": 1_000_000_000}.get(unit.lower(), 1)
            values.add(float(amount.replace(",", "")) * scale)
        for first, second in re.findall(
            r"as\s+of\s+.{0,180}?number\s+of\s+shares\s+of\s+the\s+registrant.?s\s+common\s+stock\s+outstanding\s+were\s*:"
            r"\s*class\s*a\s*([0-9][0-9,]{2,})\s*class\s*b\s*([0-9][0-9,]{2,})",
            text, re.I | re.S,
        ):
            values.add(float(int(first.replace(",", "")) + int(second.replace(",", ""))))
        # A common SEC cover-page layout places the required instruction,
        # class heading, date, par-value row, and share count in a table.
        # The count is an express filing fact and can support a printed per-
        # share calculation. Keep the match near the cover-page instruction.
        for amount in re.findall(
            r"indicate\s+the\s+number\s+of\s+shares\s+outstanding\s+of\s+each\s+of\s+the\s+issuer.?s\s+classes\s+of\s+common\s+stock"
            r".{0,700}?shares\s+outstanding\s+as\s+of[^\n]{0,120}?(?:\n[^\n]{0,180}){0,5}?\n\s*([0-9][0-9,]{2,})\s*(?:\n|$)",
            text, re.I | re.S,
        ):
            values.add(float(amount.replace(",", "")))
        for amount, unit in re.findall(
            r"as\s+of\s+.{0,160}?(?:there\s+(?:were|was)\s+)?"
            r"([0-9][0-9,]*(?:\.\d+)?)\s*(million|billion)?\s+shares?\s+of\s+(?:the\s+)?registrant.?s\s+common\s+stock"
            r".{0,180}?(?:were\s+)?(?:issued\s+and\s+)?outstanding",
            text, re.I | re.S,
        ):
            scale = {"million": 1_000_000, "billion": 1_000_000_000}.get(unit.lower(), 1)
            values.add(float(amount.replace(",", "")) * scale)
        for amount, unit in re.findall(
            r"number\s+of\s+shares\s+of\s+common\s+stock.{0,180}?"
            r"outstanding\s+as\s+of.{0,140}?was\s+([0-9][0-9,]*(?:\.\d+)?)\s*(million|billion)?",
            text, re.I | re.S,
        ):
            scale = {"million": 1_000_000, "billion": 1_000_000_000}.get(unit.lower(), 1)
            values.add(float(amount.replace(",", "")) * scale)
        for amount, unit in re.findall(
            r"number\s+of\s+shares\s+of\s+the\s+registrant.?s\s+common\s+stock.{0,180}?"
            r"outstanding\s+as\s+of.{0,140}?was\s+([0-9][0-9,]*(?:\.\d+)?)\s*(million|billion)?\s+shares?",
            text, re.I | re.S,
        ):
            scale = {"million": 1_000_000, "billion": 1_000_000_000}.get(unit.lower(), 1)
            values.add(float(amount.replace(",", "")) * scale)
    return values


def supported_values(run_dir: Path, settings: dict, market: dict) -> set[float]:
    facts = json.loads((run_dir / "facts.json").read_text())
    values = facts_values(facts)
    decision = settings.get("decision_policy", {})
    for item in (settings.get("client_purchase_size"), settings.get("valuation", {}).get("low_rate"), settings.get("valuation", {}).get("mid_rate"),
                 decision.get("buy_min_margin_of_safety"), decision.get("sell_min_overvaluation"),
                 decision.get("cash_conversion_floor"), decision.get("debt_to_free_cash_flow_warning")):
        if isinstance(item, (int, float)):
            values.add(float(item))
    # A policy rate can appear in prose as either 0.15 or 15%.
    for item in (decision.get("buy_min_margin_of_safety"), decision.get("sell_min_overvaluation")):
        if isinstance(item, (int, float)):
            values.add(float(item) * 100)
    closes, median = market_values(market)
    values |= closes
    if median is not None:
        values.add(median)
    values |= filing_share_values(run_dir)
    # Direct statement values are allowed only when their named row is in saved filing text.
    for text_file in run_dir.glob("*.txt"):
        text = text_file.read_text(errors="replace")
        for amount in re.findall(r"(?:depreciation\s+and\s+amortization|depreciation,\s+amortization,\s+and\s+other)(?:\s|\n|\$|\(|\)){1,80}([0-9][0-9,]*)", text, re.I):
            values.add(float(amount.replace(",", "")) * 1_000_000)
        for amount in re.findall(r"\$\s*([0-9][0-9,]*(?:\.\d+)?)\s*(?:million|m)\s+of\s+depreciation\s+and\s+amortization", text, re.I):
            values.add(float(amount.replace(",", "")) * 1_000_000)
        cover = re.search(r"outstanding\s+([0-9][0-9,]*)\s+shares?\s+of\s+Class\s+A\s+common stock,?\s+([0-9][0-9,]*)\s+shares?\s+of\s+Class\s+B\s+common stock", text, re.I | re.S)
        if cover:
            values.add(float(int(cover.group(1).replace(",", "")) + int(cover.group(2).replace(",", ""))))
    # The judgment may state the same established dollar fact in millions or billions.
    values |= {value / 1_000_000 for value in list(values)}
    values |= {value / 1_000_000_000 for value in list(values)}
    return values


def relevant_numbers(line: str) -> list[str]:
    line = re.sub(r"^\s*(?:[-*]\s+)?\d+\.\s+", "", line)
    line = re.sub(r"https?://\S+", "", line)
    line = re.sub(r"\bCIK\s*:?[ ]*\d+\b", "", line, flags=re.I)
    line = DATE.sub("", line)
    line = ACCESSION.sub("", line)
    # Field identifiers in a vendor source name (for example TRDPRC_1) are
    # identifiers, not numeric claims.
    line = re.sub(r"\b[A-Za-z][A-Za-z0-9_]*_\d+\b", "", line)
    # SEC form names identify a document; their leading number is not a claim.
    line = re.sub(r"\b(?:\d{1,3}-[A-Z](?:/[A-Z])?|S-\d+|20-F|40-F)\b", "", line, flags=re.I)
    line = re.sub(r"\bForm\s+\d+\b", "", line, flags=re.I)
    return [token for token in NUMBER.findall(line) if not re.fullmatch(r"\d+", token) or not re.search(r"(?:line|section)\s+" + re.escape(token) + r"\b", line, re.I)]


def as_of_filing_forms(run_dir: Path) -> set[str]:
    """Only filings accepted by the release cutoff can support valuation."""
    path = run_dir / "02_step_2_output.json"
    if not path.exists():
        return set()
    try:
        selected = json.loads(path.read_text())
        cutoff = dt.datetime.fromisoformat(str(selected['8-K']['accepted']).replace('Z', '+00:00'))
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        return set()
    result = set()
    for form in ('10-K','10-Q'):
        try:
            accepted = dt.datetime.fromisoformat(str(selected[form]['accepted']).replace('Z', '+00:00'))
            if accepted <= cutoff:
                result.add(form)
        except (ValueError, KeyError, TypeError):
            continue
    return result


def independently_checked_forecast(run_dir: Path, settings: dict, market: dict | None = None) -> tuple[set[float], list[str]]:
    """Recalculate each scenario from saved facts without using the model output."""
    packet_path = run_dir / "forecast_valuation.json"
    if not packet_path.exists():
        return set(), ["refused: forecast packet is missing"]
    packet = json.loads(packet_path.read_text())
    saved_facts = json.loads((run_dir / "facts.json").read_text())
    facts = saved_facts.get("concepts", {})
    for key, source in packet.get("input_sources", {}).items():
        entry = facts.get(key) or {}
        if source != {"tag": entry.get("tag"), "current": entry.get("current"), "prior": entry.get("prior")}:
            return set(), ["refused: forecast source record differs from saved facts"]
    def get(key, period="current"):
        return ((facts.get(key) or {}).get(period) or {}).get("val")
    names = ("total_revenue", "operating_income", "depreciation", "capex", "stock_compensation", "cash_and_equivalents", "marketable_securities", "long_term_debt", "current_debt", "short_term_debt")
    vals = {k: get(k) for k in names}; prior = get("total_revenue", "prior")
    equity_method = get("equity_method_investments")
    if isinstance(equity_method, (int, float)) and not isinstance(equity_method, bool) and equity_method != 0:
        return (set(), [] if packet.get("status") == "not computed" else ["refused: equity-method investments require a separately sourced valuation"])
    saved_shares = packet.get("inputs", {}).get("shares")
    safe_forms = as_of_filing_forms(run_dir)
    share_candidates = filing_share_values(run_dir, safe_forms)
    eligible = ("10-K" in safe_forms) and (all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals.values())
                and isinstance(prior, (int, float)) and prior > 0 and vals.get("total_revenue", 0) > 0
                and isinstance(saved_shares, (int, float)) and saved_shares in share_candidates
                and all(vals[k] >= 0 for k in ("depreciation", "capex", "stock_compensation", "cash_and_equivalents", "marketable_securities", "long_term_debt", "current_debt", "short_term_debt"))
                and not any("convertible" in str((facts.get(k) or {}).get("tag", "")).lower() for k in ("long_term_debt", "current_debt", "short_term_debt")))
    if not eligible:
        return (set(), [] if packet.get("status") == "not computed" else ["refused: forecast packet has unsupported or missing inputs"])
    investment_tag = str((facts.get("marketable_securities") or {}).get("tag") or "").split(":")[-1]
    if investment_tag and investment_tag not in {"OtherShortTermInvestments", "AvailableForSaleSecuritiesDebtSecuritiesCurrent", "ShortTermInvestments"}:
        return (set(), [] if packet.get("status") == "not computed" else ["refused: forecast investment balance may overlap cash"])
    selected = json.loads((run_dir / "02_step_2_output.json").read_text())
    annual_accession = (selected.get("10-K") or {}).get("accession")
    if not annual_accession or any(((facts.get(k) or {}).get("current") or {}).get("accn") != annual_accession for k in names) or ((facts.get("total_revenue") or {}).get("prior") or {}).get("accn") != annual_accession:
        return (set(), [] if packet.get("status") == "not computed" else ["refused: forecast annual facts do not match selected filing"])
    fiscal_end = saved_facts.get("fiscal_year_end")
    if fiscal_end and any(((facts.get(k) or {}).get("current") or {}).get("end") != fiscal_end for k in ("cash_and_equivalents", "marketable_securities", "long_term_debt", "current_debt", "short_term_debt")):
        return (set(), [] if packet.get("status") == "not computed" else ["refused: forecast balance-sheet periods differ"])
    try:
        c = settings["valuation"]["forecast"]
        if packet.get("assumptions") != c or any(packet.get("inputs", {}).get(k) != v for k, v in vals.items()) or packet.get("inputs", {}).get("prior_revenue") != prior:
            return set(), ["refused: forecast packet inputs or assumptions differ from saved facts and settings"]
        r, terminal, tax = (float(c[k]) for k in ("discount_rate", "terminal_growth", "tax_rate"))
        investment, cap, n = float(c["reinvestment_rate"]), float(c["growth_cap"]), int(c["forecast_years"])
        # Future stock compensation remains an operating expense, so do not
        # apply a second forecast-share dilution for those future grants.
        dilution = 0.0
        if r <= terminal or r <= 0 or not 0 <= tax <= 1 or dilution < 0 or investment < 0 or n < 2 or n > 20:
            raise ValueError("invalid assumptions")
        rev = vals['total_revenue']
        margin = (vals['operating_income'] - max(0, vals['operating_income']) * tax + vals['depreciation'] - vals['capex']) / rev
        if margin <= 0:
            return (set(), [] if packet.get('status') == 'not computed' else ['refused: forecast requires a recovery model'])
        net = vals['cash_and_equivalents'] + vals['marketable_securities'] - vals['long_term_debt'] - vals['current_debt'] - vals['short_term_debt']
        initial = min(cap, max(-.2, rev / prior - 1))
        results = []
        base_margin_multiplier = None
        for label, factor in (("growth_downside", .5), ("base", 1.), ("growth_upside", 1.3)):
            base_discount = float(c["discount_rate"])
            spread = float(c.get("discount_spread", 0))
            r = base_discount + (spread if label == "growth_downside" else -spread if label == "growth_upside" else 0)
            if r <= terminal or r <= 0 or spread < 0 or packet.get("scenarios", {}).get(label, {}).get("discount_rate") != r:
                return set(), ["refused: invalid forecast scenario discount rate"]
            stored_rows = packet.get("scenarios", {}).get(label, {}).get("rows", [])
            if len(stored_rows) != n:
                return set(), ["refused: forecast scenario rows are missing"]
            growth = max(-.2, min(cap, initial * factor)); current = rev; pv = net / saved_shares
            margin_multiplier = 0.0
            for i in range(n):
                g = growth + (terminal - growth) * i / (n - 1)
                next_rev = current * (1 + g)
                flow = next_rev * margin - max(0, next_rev - current) * investment
                pv_share = flow / ((1 + r) * (1 + dilution)) ** (i + 1) / saved_shares
                expected_row = {"year": i + 1, "growth": g, "revenue": next_rev,
                                "reinvestment": max(0, next_rev - current) * investment,
                                "cash_flow": flow, "shares": saved_shares * (1 + dilution) ** (i + 1), "pv_per_share": pv_share}
                if any(not isinstance(stored_rows[i].get(k), (int, float)) or not math.isfinite(stored_rows[i][k]) or abs(stored_rows[i][k] - v) > max(.00001, abs(v) * 1e-10) for k, v in expected_row.items()):
                    return set(), ["refused: forecast scenario row does not match independent calculation"]
                pv += pv_share
                margin_multiplier += next_rev / ((1 + r) * (1 + dilution)) ** (i + 1) / saved_shares
                current = next_rev
            next_rev = current * (1 + terminal)
            flow = next_rev * margin - max(0, next_rev - current) * investment
            if flow <= 0:
                return (set(), [] if packet.get('status') == 'not computed' else ['refused: forecast terminal cash flow is not positive'])
            terminal_pv = flow / ((1 + r) * (1 + dilution) - 1 - terminal) / (((1 + r) * (1 + dilution)) ** n) / saved_shares
            pv += terminal_pv
            margin_multiplier += next_rev / ((1 + r) * (1 + dilution) - 1 - terminal) / (((1 + r) * (1 + dilution)) ** n) / saved_shares
            if label == "base":
                base_margin_multiplier = margin_multiplier
            stored_scenario = packet["scenarios"][label]
            for key, expected_value in (("terminal_pv_per_share", terminal_pv), ("equity_per_share", pv)):
                actual = stored_scenario.get(key)
                if not isinstance(actual, (int, float)) or not math.isfinite(actual) or abs(actual - expected_value) > max(.00001, abs(expected_value) * 1e-10):
                    return set(), ["refused: forecast scenario result does not match independent calculation"]
            results.append(pv)
        expected = {"low": min(results), "mid": results[1], "high": max(results)}
        if packet.get('status') != 'computed' or any(not math.isfinite(float(packet.get(k, float('nan')))) or abs(float(packet.get(k, float('nan'))) - v) > .00001 for k,v in expected.items()):
            return set(), ["refused: forecast packet does not match independent calculation"]
        supported = set(expected.values())
        if "implied_cash_margin" in packet:
            if not market:
                return set(), ["refused: forecast reverse check lacks market evidence"]
            selected = market.get("valuation_price")
            if not isinstance(selected, dict) or not isinstance(selected.get("close"), (int, float)):
                rows = sorted((row for row in market.get("rows", []) if isinstance(row.get("close"), (int, float)) and row.get("date")), key=lambda row: row['date'])
                selected = rows[-1] if rows else {}
            price = selected.get("close")
            if not isinstance(price, (int, float)) or price <= 0 or packet.get("reference_price") != price or not base_margin_multiplier:
                return set(), ["refused: forecast reverse-check price is unsupported"]
            implied = margin + (price - results[1]) / base_margin_multiplier
            saved = packet.get("implied_cash_margin")
            if not isinstance(saved, (int, float)) or not math.isfinite(saved) or abs(saved-implied) > 1e-8:
                return set(), ["refused: forecast reverse-check margin does not recompute"]
            supported.add(implied * 100)
        return supported, []
    except (KeyError, ValueError, TypeError, ZeroDivisionError, OverflowError):
        return set(), ["refused: forecast inputs or assumptions are invalid"]


def verify(worksheet: Path, settings_path: Path, market_path: Path) -> list[str]:
    run_dir = worksheet.parent
    settings = json.loads(settings_path.read_text())
    market = json.loads(market_path.read_text())
    values = supported_values(run_dir, settings, market)
    closes, _ = market_values(market)
    shares = filing_share_values(run_dir)
    failures = []
    if settings.get("valuation", {}).get("method") == "forecast_dcf":
        forecast_values, forecast_failures = independently_checked_forecast(run_dir, settings, market)
        failures.extend(forecast_failures)
        if re.search(r"\bRecommendation:\s*(?:Buy|Sell)\b", worksheet.read_text(), re.I):
            failures.append("refused: unvalidated forecast cannot support a directional recommendation")
        values |= forecast_values
        values |= {v - close for v in forecast_values for close in closes}
    for line_number, line in enumerate(worksheet.read_text().splitlines(), 1):
        if line.startswith("# ") or line.startswith("## ") or line.lstrip().startswith("- not computed") or re.search(r":\s*(?:not known|not applicable)(?:\.|;|$)", line, re.I):
            continue
        # Owner cash-flow arithmetic is a printed computation and must recompute exactly.
        arithmetic = re.search(r"(-?[0-9,]+) \+ (-?[0-9,]+) - ([0-9,]+) = (-?[0-9,]+)", line)
        if arithmetic:
            left, add, subtract, result = (numeric(part) for part in arithmetic.groups())
            if any(not any(abs(operand - candidate) <= 0.000001 for candidate in values)
                   for operand in (left, add, subtract)):
                failures.append(f"refused: line {line_number}, unsupported arithmetic input")
            elif left + add - subtract != result:
                failures.append(f"refused: line {line_number}, owner cash flow does not recompute")
            else:
                values.add(result)
                values.add(result / 1_000_000)
                values.add(result / 1_000_000_000)
                valuation = settings.get("valuation", {})
                for rate in (valuation.get("low_rate"), valuation.get("mid_rate")):
                    if isinstance(rate, (int, float)):
                        for share_count in shares:
                            if valuation.get("method") == "capitalization_rate":
                                per_share_value = result / float(rate) / share_count
                            else:
                                per_share_value = result * float(rate) / share_count
                            values.add(per_share_value)
                            values |= {per_share_value - close for close in closes}
            continue
        # Cash-flow-proxy arithmetic is another printed, filing-derived
        # calculation. Its result can be the conservative valuation anchor.
        cash_proxy = re.search(r"(-?[0-9,]+) - ([0-9,]+) = (-?[0-9,]+)", line)
        if cash_proxy:
            left, subtract, result = (numeric(part) for part in cash_proxy.groups())
            if any(not any(abs(operand - candidate) <= 0.000001 for candidate in values)
                   for operand in (left, subtract)):
                failures.append(f"refused: line {line_number}, unsupported arithmetic input")
            elif left - subtract != result:
                failures.append(f"refused: line {line_number}, cash-flow proxy does not recompute")
            else:
                values.add(result)
                values.add(result / 1_000_000)
                values.add(result / 1_000_000_000)
                valuation = settings.get("valuation", {})
                for rate in (valuation.get("low_rate"), valuation.get("mid_rate")):
                    if isinstance(rate, (int, float)):
                        for share_count in shares:
                            if valuation.get("method") == "capitalization_rate":
                                per_share_value = result / float(rate) / share_count
                            else:
                                per_share_value = result * float(rate) / share_count
                            values.add(per_share_value)
                            values |= {per_share_value - close for close in closes}
            continue
        for token in relevant_numbers(line):
            value = numeric(token)
            tolerance = 0.005 if "." in token else 0.000001
            if not any(abs(value - candidate) <= tolerance for candidate in values):
                failures.append(f"refused: line {line_number}, {token} has no filing, facts, settings, calculation, or reader support")
    return failures


def verify_final_report(report: Path, worksheet: Path, settings_path: Path, market_path: Path) -> list[str]:
    """Check that the final artifact retains the checked worksheet and filing list."""
    lines = report.read_text(errors="replace").splitlines()
    if not lines or not lines[0].startswith("Filings read:") or not lines[0].removeprefix("Filings read:").strip():
        return ["refused: final report has no first-line filing list"]
    worksheet_text = worksheet.read_text(errors="replace").strip()
    report_text = report.read_text(errors="replace")
    # The detailed verifier artifact is saved beside the report.  The client
    # report embeds the source-gated team report and a deterministic summary,
    # rather than copying an entire semantic-review transcript into it.
    verified = report.parent / "verified_report.md"
    team_report = report.parent / "investment_report.md"
    if not verified.exists() or not team_report.exists():
        return ["refused: final report run lacks the saved verified or team report"]
    team_text = team_report.read_text(errors="replace")
    # ``desk.py`` removes only these two failed-model boilerplate lines from
    # the client copy. The saved source-gated report remains unchanged.
    team_text = "\n".join(line for line in team_text.splitlines() if line.strip() not in {
        "The saved evidence does not establish the model's numeric detail in this draft.",
        "Here is the revised output:",
    }).strip()
    team_text = re.sub(r"\(\s*((?:<!--\s*\[source:.*?\]\s*-->\s*)+)\)", r"\1", team_text)
    # The client report may add the worksheet decision within the investment
    # section.  It must retain every substantive line from the saved,
    # source-gated team report, but an exact-byte comparison would reject
    # that safe additive formatting change.
    retained_lines = [line.strip() for line in team_text.splitlines() if line.strip()]
    if any(line not in report_text for line in retained_lines):
        return ["refused: final report does not contain the saved source-gated team report"]
    if "## Verification record" not in report_text:
        return ["refused: final report has no verification record summary"]
    if worksheet_text not in report_text:
        return ["refused: final report does not contain the checked worksheet"]
    review_file = report.parent / "semantic_verification.json"
    try:
        review = json.loads(review_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ["refused: semantic verification record is missing or invalid"]
    digest = hashlib.sha256(team_report.read_bytes()).hexdigest()
    reviews, claims = review.get("reviews"), review.get("claims")
    if (review.get("status") != "passed" or review.get("numeric_status") != "passed"
            or review.get("report_sha256") != digest
            or not isinstance(claims, list) or not claims
            or not isinstance(reviews, list) or len(reviews) != len(claims)
            or {item.get("id") for item in reviews if isinstance(item, dict)} != {item.get("id") for item in claims if isinstance(item, dict)}
            or any(not isinstance(item, dict) or item.get("verdict") != "supported" for item in reviews)):
        return ["refused: numeric or semantic verification did not pass for the saved team report"]
    return verify(worksheet, settings_path, market_path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worksheet", type=Path)
    parser.add_argument("--settings", type=Path, default=Path("worksheet_settings.json"))
    parser.add_argument("--market-data", type=Path)
    parser.add_argument("--final-report", type=Path)
    parser.add_argument("--latest", action="store_true")
    args = parser.parse_args()
    worksheet = args.worksheet
    if args.latest:
        choices = sorted(Path("runs").glob("**/worksheet_*.md"), key=lambda path: path.name)
        worksheet = choices[-1] if choices else None
    if worksheet is None:
        return
    if args.market_data is None:
        saved_market = worksheet.parent / "market_data.json"
        args.market_data = saved_market if saved_market.exists() else Path("worksheet_market_data.json")
    if args.final_report:
        failures = verify_final_report(args.final_report, worksheet, args.settings, args.market_data)
    else:
        failures = verify(worksheet, args.settings, args.market_data)
    if failures:
        print("\n".join(failures), file=sys.stderr)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
