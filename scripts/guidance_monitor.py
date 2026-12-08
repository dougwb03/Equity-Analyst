#!/usr/bin/env python3
"""Save and summarize filing-disclosed guidance without estimating a beat or miss.

The monitor is additive.  It reviews the current Exhibit 99.1 and up to four
earlier Item 2.02 exhibits, then reports the disclosure evidence it can save.
It never converts unstructured language into a numerical guidance result.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import checkpoint_1.equity_desk as sec


GUIDANCE_PATTERN = re.compile(r"\b(?:guidance|outlook|forecast|expect(?:s|ed|ation)?|reaffirm(?:s|ed|ing)|rais(?:e|es|ed|ing)|lower(?:s|ed|ing)|withdraw(?:s|n|ing)?)\b", re.I)
ITEM_202 = re.compile(r"item\s*2\.02", re.I)
VERSUS_GUIDANCE_PATTERN = re.compile(r"\b(?:above|below)\s+the\s+(?:mid-?point|midpoint)\s+of\s+(?:the\s+)?(?:company(?:['’]s)?\s+)?guidance\b", re.I)


def guidance_signal(text: str) -> tuple[str, str]:
    """Classify only an explicit management guidance action in saved text."""
    compact = re.sub(r"\s+", " ", text)
    def linked(words: str) -> bool:
        return bool(re.search(rf"(?:\b{words}\b.{{0,90}}\b(?:guidance|outlook)\b|\b(?:guidance|outlook)\b.{{0,90}}\b{words}\b)", compact, re.I))
    raised = linked(r"(?:raises?|raised|increases?|increased)") or bool(re.search(r"\bup from (?:the )?previous guidance\b", compact, re.I))
    lowered = linked(r"(?:lowers?|lowered|cuts?|cut|reduces?|reduced|withdraws?|withdrawn)") or bool(re.search(r"\bdown from (?:the )?previous guidance\b", compact, re.I))
    if raised and lowered:
        return "mixed changes", "management disclosed both increases and decreases; inspect each metric and period"
    if raised:
        return "raised or increased", "supportive disclosure context: management explicitly raised or increased its outlook; confirm the next reported metric before treating it as durable"
    if lowered:
        return "lowered, reduced, or withdrawn", "cautionary disclosure context: management explicitly reduced or withdrew its outlook; monitor the cited metric in the next filing"
    if linked(r"reaffirm(?:s|ed|ing)?"):
        return "reaffirmed", "neutral disclosure context: management repeated its outlook, but the release does not by itself establish a beat or miss"
    if re.search(r"\b(?:revised|updated)\b.{0,240}\b(?:outlook|guidance)\b.{0,320}\b(?:decline|decrease|lower)\b", compact, re.I):
        return "revised outlook with stated decline", "cautionary disclosure context: management's saved outlook includes a stated decline; compare the next reported result with the disclosed range"
    if GUIDANCE_PATTERN.search(compact):
        return "disclosed without a safely classified change", "neutral disclosure context"
    return "not disclosed in the saved release", "not established"


def guidance_excerpts(text: str, limit: int = 3) -> list[str]:
    """Return short saved-filing excerpts that contain a guidance term."""
    excerpts: list[str] = []
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    for index, line in enumerate(lines):
        if not line or not GUIDANCE_PATTERN.search(line):
            continue
        excerpt = " ".join(part for part in lines[index:index + 2] if part)
        if excerpt and excerpt not in excerpts:
            excerpts.append(excerpt[:600])
        if len(excerpts) == limit:
            break
    return excerpts


def outlook_block(text: str) -> str:
    """Keep the issuer's outlook table with periods, metrics and units intact."""
    match = re.search(r"(?im)^\s*(?:financial )?(?:outlook|guidance)\s*:?\s*$", text)
    if not match:
        return ""
    tail = text[match.end():]
    end = re.search(r"(?im)^\s*(?:a reconciliation of|this release and|(?:first|second|third|fourth) quarter.*(?:results|highlights))", tail)
    block = tail[:end.start()] if end else tail[:4000]
    return re.sub(r"\n{3,}", "\n\n", block).strip()[:4000]


def result_vs_guidance_excerpts(text: str, limit: int = 2) -> list[str]:
    """Return only an issuer's explicit reported comparison with prior guidance."""
    excerpts: list[str] = []
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    for index, line in enumerate(lines):
        if not line or not VERSUS_GUIDANCE_PATTERN.search(line):
            continue
        excerpt = " ".join(part for part in lines[max(0, index - 1):index + 2] if part)
        if excerpt and excerpt not in excerpts:
            excerpts.append(excerpt[:700])
        if len(excerpts) >= limit:
            break
    return excerpts


def historic_earnings_releases(client: sec.EdgarClient, cik: str, current_accession: str,
                                output_dir: Path, limit: int = 4) -> tuple[list[dict[str, Any]], list[str]]:
    """Save older Item 2.02 exhibits. Errors exclude one release, not the run."""
    history: list[dict[str, Any]] = []
    errors: list[str] = []
    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        candidates = [filing for filing in sec.submissions(client, cik)
                      if filing.form == "8-K" and filing.accession != current_accession]
    except Exception as error:  # The monitor is additive and must not block the desk.
        return history, [f"could not read historical SEC submissions: {error}"]
    for filing in candidates:
        if len(history) == limit:
            break
        try:
            time.sleep(0.12)  # Keep this monitor below the SEC's request-rate limit.
            filing.content = client.get(sec.filing_url(cik, filing)).content
            if not ITEM_202.search(sec.plain_text(filing.content)):
                continue
            time.sleep(0.12)
            release = client.get(sec.exhibit_99_1_url(client, cik, filing)).content
            release_path = output_dir / f"{filing.accession}_99_1.txt"
            release_path.write_text(sec.plain_text(release), encoding="utf-8")
            text = release_path.read_text(encoding="utf-8")
            history.append({
                "accession": filing.accession,
                "filed": filing.filing_date,
                "path": str(release_path.name),
                "guidance_excerpts": guidance_excerpts(text),
            })
        except Exception as error:  # A missing exhibit is not evidence and is not fatal.
            errors.append(f"{filing.accession}: {error}")
    return history, errors


def render(result: dict[str, Any]) -> str:
    history = result.get("history", [])
    disclosures = sum(bool(item.get("guidance_excerpts")) for item in history)
    lines = [
        "## Earnings versus filed projection",
        "",
        "- Method: the desk reports an earnings-versus-projection result only when the issuer's saved Exhibit 99.1 explicitly compares reported performance with its own prior guidance. It does not treat a filing disclosure as an analyst-consensus estimate.",
    ]
    comparisons = result.get("result_vs_guidance", [])
    if comparisons:
        lines += ["- **Result versus filed projection: established.** The issuer explicitly states the comparison below; the desk does not recalculate a beat or miss."]
        lines += [f"- {excerpt} [Exhibit 99.1, {result.get('current_accession', 'not known')}]" for excerpt in comparisons]
        directions = {m.lower() for excerpt in comparisons for m in re.findall(r"\b(above|below)\s+the\s+(?:mid-?point|midpoint)\b", excerpt, re.I)}
        interpretation = ("supportive" if directions == {"above"} else "cautionary" if directions == {"below"} else "mixed or unclear")
        lines += [f"- **Investor interpretation: {interpretation} operating context.** Check the metric and period in each cited comparison and monitor the next reported result against the new outlook."]
    else:
        lines += ["- **Result versus filed projection: not established.** The saved release does not contain an explicit, comparable reported result versus the issuer's stated guidance midpoint."]
        lines += ["- **Investor interpretation: neutral.** Guidance language alone does not establish a comparable beat, miss, raise, or cut. The worksheet valuation decision remains unchanged."]
    lines += ["- **Pricing-in monitor:** not established from the filing alone. The desk records the filing-time regular-way close; it treats the first regular close after the filing as the future reaction check, not as proof that guidance was already priced in.", "",
        "## Guidance credibility monitor",
        "",
        "- Method: the desk saves the current Exhibit 99.1 and up to four earlier Item 2.02 Exhibit 99.1 releases. It identifies guidance-language excerpts, but does not estimate a beat, miss, raise, or cut from unstructured prose.",
        f"- Current release: {result.get('current_accession', 'not known')}. Guidance-language excerpts found: {len(result.get('current_guidance_excerpts', []))}.",
        f"- Historical releases reviewed: {len(history)}. Releases with guidance-language excerpts: {disclosures}.",
    ]
    if result.get("outlook_block"):
        lines += ["", "### Management outlook: metrics and periods", "", result["outlook_block"], "", f"[Exhibit 99.1, {result.get('current_accession', 'not known')}]", "", "Investor monitor: compare each target with the next reported result using the same period, metric, and GAAP or non-GAAP basis. Check whether revenue growth converts into cash after reinvestment, and whether stock compensation and share issuance dilute owners."]
    if result.get("current_guidance_excerpts"):
        lines += ["", "### Current filing disclosure"]
        lines += [f"- {excerpt} [Exhibit 99.1, {result.get('current_accession', 'not known')}]" for excerpt in result["current_guidance_excerpts"]]
    if history:
        lines += ["", "### Historical filing disclosures"]
        for item in history:
            excerpts = item.get("guidance_excerpts", [])
            if excerpts:
                lines += [f"- {excerpt} [Exhibit 99.1, {item['accession']}; filed {item['filed']}]" for excerpt in excerpts]
            else:
                lines.append(f"- No guidance-language excerpt located in saved Exhibit 99.1 [{item['accession']}; filed {item['filed']}].")
    credibility = ("not established" if not comparisons else "limited to the explicit comparison above")
    action, signal = result.get("guidance_action", "not established"), result.get("guidance_signal", "not established")
    lines += ["", f"- **Guidance conclusion: {action}.** Investor interpretation: {signal}. This is a filing-based operating signal, not a forecast or a change to the worksheet decision.",
              f"- **Credibility conclusion: {credibility}.** A disclosure is not a comparable management target unless the desk can match its metric, period, units, and range to a later reported result without estimation.",
              "- Investor checklist: identify the guided metric, period and range in the current disclosure; compare the next reported result on the same basis, and watch the operating decisions management links to that outlook. A target alone does not establish execution.",
              "- What would establish a score: an explicit prior target for revenue, EPS, margin, or cash flow with a stated period and units, plus the matching later reported metric from an SEC filing.",
              "- Limitation: no guidance language is not evidence that management gave no guidance; it can appear in a presentation, call, or another company document that this run did not save."]
    if result.get("errors"):
        lines += ["", "- Historical-source limitations: " + "; ".join(result["errors"])]
    return "\n".join(lines) + "\n"


def build(run_dir: Path) -> tuple[dict[str, Any], Path]:
    """Always write a monitor report, even when historical documents are unavailable."""
    current_text = (run_dir / "8-K_exhibit_99_1.txt").read_text(encoding="utf-8", errors="replace")
    step = json.loads((run_dir / "02_step_2_output.json").read_text(encoding="utf-8"))
    manifest = json.loads((run_dir / "run_manifest.json").read_text(encoding="utf-8"))
    current_accession = step.get("8-K", {}).get("accession", "not known")
    result: dict[str, Any] = {
        "current_accession": current_accession,
        "current_guidance_excerpts": guidance_excerpts(current_text),
        "outlook_block": outlook_block(current_text),
        "result_vs_guidance": result_vs_guidance_excerpts(current_text),
        "history": [],
        "errors": [],
    }
    result["guidance_action"], result["guidance_signal"] = guidance_signal(result["outlook_block"] or current_text)
    try:
        load_dotenv(ROOT / ".env")
        client = sec.EdgarClient()
        result["history"], result["errors"] = historic_earnings_releases(
            client, str(manifest["cik"]).zfill(10), current_accession, run_dir / "guidance_history"
        )
    except Exception as error:  # Preserve the primary desk output if the add-on cannot fetch history.
        result["errors"].append(f"historical guidance review unavailable: {error}")
    report = run_dir / "guidance_credibility.md"
    report.write_text(render(result), encoding="utf-8")
    (run_dir / "guidance_monitor.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result, report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    _, report = build(args.run_dir)
    print(report)


if __name__ == "__main__":
    main()
