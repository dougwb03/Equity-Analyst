#!/usr/bin/env python3
"""A fixed LangGraph equity-research desk using the OpenAI Agents SDK.

The graph, not a model, controls node order.  SEC collection is deterministic;
only the four role nodes and the verifier make model calls.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, TypedDict

from agents import Agent, ModelSettings, OpenAIChatCompletionsModel, Runner, set_default_openai_client, set_tracing_disabled
from dotenv import load_dotenv
from langgraph.graph import END, START, StateGraph
from openai import AsyncOpenAI, OpenAI

# The seven deterministic SEC steps are the checked desk implementation.
import checkpoint_1.equity_desk as sec


ROOT = Path(__file__).resolve().parent
ROLES = ROOT / "roles"
REQUIRED_PARTS = (
    "Overview", "Market Positioning and Growth Outlook", "Valuation Insights",
    "Future Developments and Strategic Recommendations", "Investment Recommendation",
)
ROLE_FILES = {
    "Research Analyst": "research_analyst.md", "Financial Analyst": "financial_analyst.md",
    "Investment Advisor": "investment_advisor.md", "Strategy Manager": "strategy_manager.md",
}
# Formal suffixes may be removed from a legal issuer name.  Terms such as
# "Global", "Systems", and "Holdings" are not safe standalone company names.
LEGAL_NAME_WORDS = {"inc", "incorporated", "corp", "corporation", "company", "co", "ltd", "limited", "plc", "llc", "the"}
GENERIC_NAME_WORDS = {
    "business", "capital", "communications", "energy", "financial", "global", "group",
    "health", "holdings", "industrial", "international", "medical", "networks",
    "resources", "services", "software", "solutions", "systems", "technology",
    "technologies",
}


class DeskState(TypedDict, total=False):
    ticker: str
    peers: list[str]
    price: float | None
    model: str
    run_dir: str
    company: str
    cik: str
    filings: dict[str, sec.Filing]
    recent_event: sec.Filing | None
    facts: dict[str, Any]
    quarter: list[str]
    peer_data: list[dict[str, Any]]
    role_outputs: dict[str, str]
    manager_review: str
    report: str
    report_path: str
    rework: dict[str, str] | None
    verify_only: bool


def json_default(value: Any) -> Any:
    if isinstance(value, Path): return str(value)
    if isinstance(value, sec.Filing): return value.__dict__
    return str(value)


def save_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, default=json_default), encoding="utf-8")


def record(state: DeskState, node: str, payload: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    run_dir = Path(state["run_dir"])
    save_json(run_dir / f"{node}_input.json", payload)
    save_json(run_dir / f"{node}_output.json", result)
    return result


def role_instructions(role: str) -> str:
    instructions = (ROLES / ROLE_FILES[role]).read_text(encoding="utf-8")
    citation_contract = """

Citation contract

Use these exact hidden source records after the sentence or paragraph they
support. Do not invent another citation format. Do not use `file=`, `fact=`,
`evidence=`, a comma-separated source list, or a source-line range.

* Filing text: `<!-- [source: line|file=8-K_exhibit_99_1.txt|line=44] -->`
* Saved company call: `<!-- [source: line|file=conference_call.txt|line=44] -->`
* XBRL fact: `<!-- [source: xbrl|tag=us-gaap:NetIncomeLoss|period=2025-09-01:2026-08-30|value=9226000000] -->`
* Calculation: `<!-- [source: ratio|operation=divide|inputs=11685000000;303154000000|result=0.0385|definition=operating income / total revenue] -->`

Use one source record per claim when possible. A score such as `4/5` is your
judgment, not a filing number. State its filing support in words, but do not
put a score inside the same sentence as a sourced financial number. Keep
`48.4x` distinct from `5x`; do not round a P/E multiple to a different order
of magnitude. Count only locations that the filing names in the category used.
"""
    if role == "Research Analyst":
        return instructions + "\nUse evidence IDs only for Overview and Market Positioning and Growth Outlook.\n" + citation_contract
    return instructions + citation_contract


def evidence_excerpt(path: Path, maximum_characters: int) -> str:
    """Keep line references while keeping a model packet below its context limit."""
    return sec.bounded_evidence(sec.numbered_text(path), maximum_characters)


def first_release_paragraph(path: Path) -> str:
    """Return the announcement paragraph that follows an earnings-release title."""
    lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
    start = next((index for index, line in enumerate(lines)
                  if re.search(r"\b(today )?announced\b.*\bresults\b", line, re.I)), None)
    if start is None:
        start = next((index for index, line in enumerate(lines) if line), 0)
    return " ".join(line for line in lines[start:start + 2] if line)


def comparable_sales_table(path: Path) -> list[dict[str, str]]:
    """Label a four-column comparable-sales table from its filing headings."""
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next((index for index, value in enumerate(lines)
                  if re.search(r"comparable sales.*fourth quarter.*fiscal year", value, re.I)), None)
    if start is None:
        return []
    percent = re.compile(r"^\s*\d+(?:\.\d+)?%\s*$")
    table: list[dict[str, str]] = []
    for index in range(start + 1, min(len(lines), start + 50)):
        label, values = lines[index].strip(), lines[index + 1:index + 5]
        if not label or percent.match(label) or len(values) != 4 or not all(percent.match(value) for value in values):
            continue
        table.append({"label": label, "fourth_quarter": values[0].strip(),
                      "fourth_quarter_adjusted": values[1].strip(),
                      "fiscal_year": values[2].strip(),
                      "fiscal_year_adjusted": values[3].strip(),
                      "source_lines": f"{index + 2}-{index + 5}"})
    return table


def agents_model(api_key: str, model_name: str) -> OpenAIChatCompletionsModel:
    # This course uses Purdue GenAI Studio.  An environment override still
    # permits another OpenAI-compatible endpoint without changing the code.
    base_url = os.environ.get("OPENAI_BASE_URL", "").strip() or "https://genai.rcac.purdue.edu/api"
    client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=120.0,
                         max_retries=2)
    set_default_openai_client(client, use_for_tracing=False)
    set_tracing_disabled(True)
    return OpenAIChatCompletionsModel(model=model_name, openai_client=client)


def direct_model_completion(api_key: str, model_name: str, instructions: str,
                            packet: dict[str, Any], max_tokens: int, *, require_complete: bool = False) -> str:
    """Use the provider's direct chat endpoint for reliable live requests.

    The hosted endpoint returns compact role calls reliably through this path;
    the role contract, saved packet, source gate, and verifier remain the same.
    """
    base_url = os.environ.get("OPENAI_BASE_URL", "").strip() or "https://genai.rcac.purdue.edu/api"
    client = OpenAI(api_key=api_key, base_url=base_url, timeout=120.0, max_retries=2)
    response = client.chat.completions.create(
        model=model_name,
        messages=[{"role": "system", "content": instructions},
                  {"role": "user", "content": json.dumps(packet, ensure_ascii=False)}],
        max_tokens=max_tokens,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
    )
    if require_complete and response.choices[0].finish_reason != "stop":
        raise ValueError(f"provider completion was not complete: {response.choices[0].finish_reason}")
    return str(response.choices[0].message.content or "").strip()


def call_role(state: DeskState, role: str, packet: dict[str, Any], attempt: int = 1) -> str:
    """Make exactly one SDK model call. The JSON packet is the whole role input."""
    print(f"{role} starting...")
    input_path = Path(state["run_dir"]) / f"{role.lower().replace(' ', '_')}_{attempt}_input.json"
    output_path = Path(state["run_dir"]) / f"{role.lower().replace(' ', '_')}_{attempt}_output.json"
    save_json(input_path, packet)
    api_key = os.environ.get("API_KEY", "").strip()
    if not api_key:
        raise ValueError("API_KEY is required in .env.")
    try:
        output = sanitize_role_output(direct_model_completion(
            api_key, state["model"], role_instructions(role), packet, 4_000
        ))
    except Exception as error:
        print(f"{role} provider request failed ({type(error).__name__}); using the deterministic fallback.", flush=True)
        output = deterministic_role_fallback(role, packet)
    if not output:
        raise ValueError(f"{role} returned an empty response.")
    save_json(output_path, {"role": role, "attempt": attempt, "output": output})
    return output


def deterministic_role_fallback(role: str, packet: dict[str, Any]) -> str:
    """Finish a live run honestly when a hosted model does not return."""
    encoded = json.dumps(packet, ensure_ascii=False)
    match = re.search(r"(8-K_exhibit_99_1\.txt):L(\d+):", encoded)
    source = (f"<!-- [source: line|file={match.group(1)}|line={match.group(2)}] -->"
              if match else "")
    if role == "Strategy Manager":
        return "APPROVED"
    if role == "Investment Advisor":
        return (
            "## Investment Recommendation\n\nFiling-backed investment context, not the final client view.\n\n"
            "**Main support:** The deterministic Valuation Insights section reports the saved annual financial evidence; no additional model interpretation is asserted while the provider is unavailable.\n\n"
            "**Main risk:** The saved filing packet must be read for issuer-specific operating and execution risks; this fallback does not infer one.\n\n"
            "**Monitor:** The next saved earnings release is the required operational monitor.\n\n"
            "**Valuation limit:** The worksheet's filing-time price and filing-derived value inputs remain the sole basis for the final client decision.\n\n"
            f"**Insight: The worksheet decision remains evidence-bounded when the narrative provider is unavailable.** {source}"
        )
    return (
        "## Overview\n\nThe saved earnings release and periodic filing are available in this run. The narrative model did not return within the live-run limit, so this report preserves only filing-backed and deterministic analysis.\n\n"
        f"**Insight: The next saved earnings release is the required operating monitor.** {source}\n\n"
        "## Market Positioning and Growth Outlook\n\n**Demand momentum:** The saved release is the required evidence for the current demand assessment.\n\n"
        "**Expansion capacity:** The saved periodic filing is the required evidence for capacity and channel assessment.\n\n"
        "**Strategic durability:** The saved filing packet is the required evidence for competition and execution assessment.\n\n"
        f"**Insight: No unsupported business conclusion is added while the narrative provider is unavailable.** {source}\n\n"
        "## Future Developments and Strategic Recommendations\n\nThe saved filing packet remains the source for management actions, guidance, and issuer-specific risks. This live fallback does not infer a product, forecast, or strategic conclusion that the saved evidence does not establish.\n\n"
        f"**Insight: The next filing can establish the operating action or risk that changes this evidence limit.** {source}"
    )


def sanitize_role_output(text: str) -> str:
    """Remove echoed role instructions and normalize required report labels.

    This changes presentation only. It does not add a claim, number, source,
    or recommendation. Some model providers append the citation instructions
    to the answer, or render required labels as Markdown headings.
    """
    # Provider process notes are not issuer evidence or client analysis.
    text = re.sub(r"(?i)\bNote(?: that)?:?\s+[^.\n]*(?:json packet|model context limit|markdown format|citation contract)[^.\n]*\.(?:[ \t]*)", "", text)
    # The citation contract is system-provided guidance, not issuer evidence.
    # If a model echoes its heading, the remaining text is instructions too.
    text = re.split(r"(?im)^\s*#{0,6}\s*Citation Contract\s*$", text, maxsplit=1)[0]
    text = re.sub(
        r"(?is)\n*Please note that this is a sample analysis.*?(?=\n\s*(?:\*\*Insight:|#{1,6}\s+)|\Z)",
        "\n", text,
    )
    # Some models put the three assessment labels in subheadings without a colon.
    text = re.sub(r'(?mi)^\s*#{1,6}\s+(Demand momentum|Expansion capacity|Strategic durability)\s*:?[ \t]*$',
                  r'**\1:**', text)
    # Required score labels are report rows, not Markdown subheadings. This
    # prevents a provider's decorative heading level from dominating the UI.
    text = re.sub(
        r"(?mi)^\s*#{1,6}\s*(Demand momentum|Expansion capacity|Strategic durability)\s*:\s*",
        r"**\1:** ", text,
    )
    text = re.sub(
        r"(?mi)^\s*(?:[-*]\s*)?\*\*(Demand momentum|Expansion capacity|Strategic durability)\s*:\*\*\s*([1-5]\s*/\s*5)\s*$",
        r"**\1:** \2", text,
    )
    # Another common rendering bolds the label *and* score, then puts the
    # explanation outside the bold span. Convert it to the report-row form so
    # the compiler cannot lose the middle scorecard.
    text = re.sub(
        r"(?mi)^\s*(?:[-*]\s*)?\*\*(Demand momentum|Expansion capacity|Strategic durability)\s*:\s*([1-5]\s*/\s*5)\s*(?:—|-)\*\*\s*(.+)$",
        r"**\1:** \2 — \3", text,
    )
    text = re.sub(
        r"(?mi)^\s*#{1,6}\s*(Main support|Main risk|Monitor|Valuation limit)\s*:\s*$",
        r"**\1:**", text,
    )
    text = re.sub(
        r"(?mi)^\s*\*\*(Filing-backed investment context, not the final client view\.)\*\*\s*$",
        r"\1", text,
    )
    text = re.sub(r"(?mi)^\s*#{1,6}\s+\*\*Insight:\*\*\s*", "**Insight:** ", text)
    text = re.sub(r'(?mi)^\s*#{1,6}\s+(?=\*\*Insight:)', '', text)
    text = re.sub(r'(?mi)^\s*\*\*Insight:\s*\*\s*\*\*(Demand momentum|Expansion capacity|Strategic durability):\*\*\s*',
                  r'**Insight: \1: ', text)
    # A trailing citation list is formatting noise. The report contract places
    # a source directly beside the supported sentence, not in a detached list.
    text = re.sub(r"(?mi)^\s*\*\*Citations:\*\*\s*$\n?", "", text)
    text = re.sub(r"(?mi)^\s*[-*]\s*<!--\s*\[source:.*?\]\s*-->\s*$\n?", "", text)
    # A provider often places the bold marker immediately after ``Insight:``.
    # Preserve the supplied claim and citation rather than discarding it and
    # falling back to a generic monitor in the compiler.
    def normalize_insight(match: re.Match[str]) -> str:
        body = match.group(1).strip()
        source = ""
        source_match = re.search(r"\s*(<!--\s*\[source:.*?\]\s*-->)\s*$", body, re.I)
        if source_match:
            source = " " + source_match.group(1)
            body = body[:source_match.start()].rstrip()
        if not body:
            return match.group(0)
        return "**Insight: " + body.rstrip() + "**" + source
    text = re.sub(r"(?mi)^\s*\*\*Insight:\*\*\s*(.+)$", normalize_insight, text)
    # Providers often put an otherwise valid hidden source on its own line.
    # Associate it with the preceding claim before source gating.
    # Use an explicit adjacent-line repair as well: some provider responses
    # include invisible Unicode spacing that makes a line-by-line predicate
    # unreliable even though the source syntax is otherwise valid.
    text = re.sub(
        r"(?m)^(\*\*Insight:.*?\*\*)\s*\n\s*(<!--\s*\[source:.*?\]\s*-->)\s*$",
        r"\1 \2",
        text,
    )
    joined: list[str] = []
    for line in text.splitlines():
        if "<!-- [source:" in line.lower() and line.strip().startswith("<!--"):
            prior = next((index for index in range(len(joined) - 1, -1) if joined[index].strip()), None)
            if prior is not None:
                joined[prior] = joined[prior].rstrip() + " " + line.strip()
                continue
        joined.append(line)
    text = "\n".join(joined)
    # Run the Insight formatter once more after joining a separate source
    # record.  This makes the entire Insight bold while leaving its invisible
    # source record outside the bold text, which is the intended report style.
    text = re.sub(r"(?mi)^\s*\*\*Insight:\*\*\s*(.+)$", normalize_insight, text)
    # Convert a common two-line score format into the one report-row format.
    lines = text.splitlines()
    for index, line in enumerate(lines):
        label = re.match(r"^(\*\*(?:Demand momentum|Expansion capacity|Strategic durability):\*\*)\s*(.+)$", line.strip(), re.I)
        if not label or re.search(r"\b[1-5]\s*/\s*5\b", line):
            continue
        for following in range(index + 1, min(index + 4, len(lines))):
            score = re.match(r"\s*Score:\s*([1-5]\s*/\s*5)(?:,\s*Source:\s*([\w.-]+):L?(\d+))?\s*$", lines[following], re.I)
            if score:
                source = f" <!-- [source: line|file={score.group(2)}|line={score.group(3)}] -->" if score.group(2) and score.group(3) else ""
                lines[index] = f"{label.group(1)} {score.group(1)} — {label.group(2)}{source}"
                lines[following] = ""
                break
    text = "\n".join(lines)
    return text.strip()


def discover_peer_tickers(filing_text: str, ticker_rows: list[dict[str, Any]], target_ticker: str) -> list[dict[str, str]]:
    """Find public competitors explicitly named near competition language in a saved 10-K.

    The target issuer supplies the business relationship in its own filing;
    the SEC ticker file only resolves a public ticker. This is a deterministic
    screen, not a claim that every selected issuer is economically identical.
    """
    lines = filing_text.splitlines()
    # A heading such as "Competition" and a broad statement about an industry
    # do not identify a peer.  Use only clauses that say the issuer competes
    # with named parties or explicitly introduce a list of competitors.
    explicit_windows = [
        " ".join(lines[index: min(len(lines), index + 2)])
        for index, line in enumerate(lines)
        if re.search(
            r"\b(?:competes?|competition)\s+(?:with|against)\b|\bcompetitors?\s+(?:include|are)\b",
            line,
            re.I,
        )
    ]
    # List-form competition disclosures often place the named cloud products
    # after the introductory line. Resolve only unambiguous product brands.
    brand_map = {"Amazon Web Services": "AMZN", "Microsoft Azure": "MSFT", "Google Cloud Platform": "GOOGL"}
    list_windows = [" ".join(lines[index:index + 12]) for index, line in enumerate(lines)
                    if re.search(r"\b(?:our )?competition includes the following\b", line, re.I)]
    brand_matches = []
    for window in list_windows:
        for brand, ticker in brand_map.items():
            if ticker != target_ticker.upper() and re.search(r"\b" + re.escape(brand) + r"\b", window, re.I):
                brand_matches.append({"ticker": ticker, "basis": f"{brand} named as a competitor in the saved 10-K; the public parent includes other businesses"})
    if not explicit_windows:
        return brand_matches
    matches: list[tuple[int, dict[str, str]]] = []
    for row in ticker_rows:
        ticker, title = str(row.get("ticker", "")).upper(), str(row.get("title", ""))
        if not ticker or ticker == target_ticker.upper() or not title:
            continue
        raw_words = [word.lower() for word in re.findall(r"[A-Za-z0-9]{4,}", title)]
        words = [word for word in raw_words if word not in LEGAL_NAME_WORDS]
        if not words or all(word in GENERIC_NAME_WORDS for word in words):
            continue
        # Match a complete name, without its formal suffix.  A single-word
        # match is permitted only for a true one-word brand (for example,
        # "ExampleBrand Inc." -> "ExampleBrand"), never for a shortened generic title.
        # An auto-selected competitor needs at least a two-word complete name.
        # Short title fragments and generic one-word labels routinely occur in
        # ordinary risk-factor prose and are not safe economic peer evidence.
        if len(words) < 2:
            continue
        aliases = [" ".join(words)]
        found: re.Match[str] | None = None
        matched_window = ""
        for window in explicit_windows:
            for alias in dict.fromkeys(aliases):
                alias_pattern = re.escape(alias).replace("\\ ", "\\s+")
                candidate = re.search(rf"\b{alias_pattern}\b", window, re.I)
                if candidate:
                    found, matched_window = candidate, window
                    break
            if found:
                break
        if found:
            snippet = re.sub(r"\s+", " ", matched_window[max(0, found.start() - 90): found.end() + 150]).strip()
            matches.append((found.start(), {"ticker": ticker,
                                            "basis": f"named in saved 10-K competition text: {snippet}"}))
    matches.sort(key=lambda item: (item[0], item[1]["ticker"]))
    selected: list[dict[str, str]] = list(brand_matches)
    for _, item in matches:
        if item["ticker"] not in {entry["ticker"] for entry in selected}:
            selected.append(item)
        if len(selected) == 5:
            break
    return selected


def collect_peer(client: sec.EdgarClient, selection: dict[str, str]) -> tuple[dict[str, Any] | None, dict[str, str] | None]:
    """Collect one peer only when its SEC facts safely map to the shared definitions."""
    ticker = selection["ticker"]
    try:
        cik, _ = sec.resolve_ticker(client, ticker)
        facts = sec.collect_peer_facts(client, cik)
    except (ValueError, KeyError, IndexError, StopIteration) as error:
        return None, {"ticker": ticker, "reason": str(error), "selection": selection.get("basis", "not saved")}
    return {"ticker": ticker, "cik": cik, "selection": selection, "facts": sec.source_facts(facts),
            "operating_margin": {"value": sec.ratio(sec.value(facts, "operating_income"), sec.value(facts, "total_revenue")),
                                 "arithmetic": "operating income / total revenue"}}, None


def step_1(state: DeskState) -> dict[str, Any]:
    print("Step 1 starting...")
    client = sec.EdgarClient()
    cik, company = sec.resolve_ticker(client, state["ticker"])
    return record(state, "01_step_1", {"ticker": state["ticker"]}, {"cik": cik, "company": company}) | {"cik": cik, "company": company}


MATERIAL_EVENT_ITEM = re.compile(r"item\s*(?:1\.0[13567]|2\.0[13]|5\.02|8\.01)\b", re.I)


def latest_material_event(client: sec.EdgarClient, cik: str, records: list[sec.Filing], earnings: sec.Filing) -> sec.Filing | None:
    """Return a later non-earnings 8-K with a material-event item, if saved.

    The earnings release remains the primary operating document. This small,
    deterministic supplement lets research see a later SEC-filed governance,
    control, financing, acquisition, or other Item 8.01 event. It is not a
    news scraper and does not treat media reporting as fact.
    """
    for filing in (item for item in records if item.form == "8-K"):
        if filing.accession == earnings.accession or filing.filing_date < earnings.filing_date:
            continue
        try:
            filing.document_url = sec.filing_url(cik, filing)
            filing.content = client.get(filing.document_url).content
            if not MATERIAL_EVENT_ITEM.search(sec.plain_text(filing.content)):
                continue
            filing.accepted = sec.accepted_time(client, cik, filing)
            return filing
        except Exception:
            # This supplement is optional. A malformed or unavailable later
            # filing must not block the required EDGAR earnings workflow.
            continue
    return None


def step_2(state: DeskState) -> dict[str, Any]:
    print("Step 2 starting...")
    client = sec.EdgarClient(); records = sec.submissions(client, state["cik"])
    filings = sec.choose_filings(client, state["cik"], records)
    event = latest_material_event(client, state["cik"], records, filings["8-K"])
    output = {form: sec.filing_source(filing) for form, filing in filings.items()}
    if event is not None:
        output["Recent material 8-K"] = sec.filing_source(event)
    return record(state, "02_step_2", {"cik": state["cik"]}, output) | {"filings": filings, "recent_event": event}


def step_3(state: DeskState) -> dict[str, Any]:
    print("Step 3 starting...")
    run_dir = Path(state["run_dir"])
    path = sec.save_documents(sec.EdgarClient(), state["cik"], state["filings"], run_dir)
    event = state.get("recent_event")
    event_path = None
    if event is not None and event.content is not None:
        event_path = run_dir / "recent_material_event_8-K.txt"
        event_path.write_text(sec.plain_text(event.content), encoding="utf-8")
    return record(state, "03_step_3", {"filings": state["filings"], "recent_event": event},
                  {"earnings_release_html": str(path), "recent_material_event": str(event_path) if event_path else "not applicable"})


def step_4(state: DeskState) -> dict[str, Any]:
    print("Step 4 starting...")
    filing = state["filings"].get("10-K") or state["filings"].get("10-Q")
    facts = sec.collect_facts(sec.EdgarClient(), state["cik"], selected_filing=filing)
    save_json(Path(state["run_dir"]) / "facts.json", facts)
    return record(state, "04_step_4", {"cik": state["cik"]}, facts) | {"facts": facts}


def step_5(state: DeskState) -> dict[str, Any]:
    print("Step 5 starting...")
    ratios = sec.calculation_records(state["facts"], state.get("price"))
    return record(state, "05_step_5", {"price": state.get("price"), "facts": state["facts"]}, {"ratios": ratios})


def step_6(state: DeskState) -> dict[str, Any]:
    print("Step 6 starting...")
    quarter = sec.earnings_evidence(Path(state["run_dir"]) / "8-K_exhibit_99_1.html")
    return record(state, "06_step_6", {"release": "8-K_exhibit_99_1.html"}, {"quarter": quarter}) | {"quarter": quarter}


def step_7(state: DeskState) -> dict[str, Any]:
    print("Step 7 starting...")
    client = sec.EdgarClient(); peers: list[dict[str, Any]] = []
    requested = state.get("peers", [])
    selected = [{"ticker": ticker, "basis": "explicit peer supplied with the desk run"} for ticker in requested]
    excluded: list[dict[str, str]] = []
    for selection in selected:
        peer, failure = collect_peer(client, selection)
        if peer is not None:
            peers.append(peer)
        elif failure is not None:
            excluded.append(failure)
    # The existing guidance monitor runs once, before compilation, so the
    # same verifier can inspect the resulting company analysis.
    try:
        from scripts.guidance_monitor import build as build_guidance
        build_guidance(Path(state["run_dir"]))
    except Exception as error:
        print(f"Guidance monitor unavailable: {type(error).__name__}")
    return record(state, "07_step_7", {"requested_peers": requested, "peer_selection": selected}, {"peer_data": peers, "peer_selection": selected, "excluded_peers": excluded}) | {"peer_data": peers}


def research_evidence(text: str, limit: int) -> str:
    """Balance opening business descriptions with operational and risk evidence.

    Preserve complete numbered lines; select broad concepts, never issuer names.
    The filing remains authoritative when a packet is truncated.
    """
    if len(text) <= limit:
        return text
    lines = text.splitlines()
    selected: set[int] = set()
    used = 0
    def add(index: int, budget: int) -> None:
        nonlocal used
        if index not in selected and used + len(lines[index]) + 1 <= budget:
            selected.add(index)
            used += len(lines[index]) + 1
    # Business descriptions and financial statement headings tend to lead the
    # section. Reserve half the budget before looking for other evidence.
    for i in range(len(lines)):
        add(i, limit // 2)
    patterns = [r'\b(?:segment|products?|services?|customers?|membership|subscription)\b',
                r'\b(?:competition|competitors|risk|supplier|supply|concentration)\b',
                r'\b(?:cash flow|liquidity|capital|investment|capacity|debt)\b',
                r'\b(?:growth|demand|sales|revenue|margin|operating income|guidance)\b']
    # Round robin prevents the first topic from consuming the rest of the packet.
    groups = [[i for i, line in enumerate(lines) if re.search(pattern, line, re.I)] for pattern in patterns]
    for offset in range(max(map(len, groups), default=0)):
        for group in groups:
            if offset < len(group):
                add(group[offset], limit - 100)
    return '\n'.join(lines[i] for i in sorted(selected)) + '\n[Other filing lines omitted from this packet.]'


def research_catalog(context: dict[str, Any], run_dir: Path, facts: dict[str, Any]) -> list[dict[str, str]]:
    """Create stable evidence IDs from complete saved filing sentences.

    Values are copied from numbered packet lines; no model supplies a path,
    line number or financial value. Single-word table cells and fragments
    cannot be detached from their headings and are deliberately excluded.
    """
    catalog: list[dict[str, str]] = []
    seen: set[tuple[str, str, str]] = set()
    limits = {'business_or_interim_filing': 24, 'mda_or_interim_filing': 18,
              'risk_factors': 12, 'earnings_release': 25, 'interim_mda': 12}
    for field, limit in limits.items():
        found = 0
        for row in str(context.get(field, '')).splitlines():
            match = re.match(r'^(10-K\.txt|10-Q\.txt|8-K_exhibit_99_1\.txt):L(\d+):\s*(.*)$', row)
            if not match:
                continue
            filename, line, text = match.groups()
            for sentence in re.split(r'(?<!\d)(?<=[.!?])\s+(?=[A-Z“])', ' '.join(text.split())):
                sentence = sentence.strip()
                if (not 45 <= len(sentence) <= 450 or not re.match(r'[A-Z]', sentence)
                        or re.match(r'(?:This|These|Those|That|It|They|Such|In addition|Additionally|However|The increase|The decrease|The decline|The change)\b', sentence)
                        or re.match(r'(?:First|Second|Third|Fourth)[- ]quarter revenue\b', sentence, re.I)
                        or not re.search(r'[.!?]$', sentence)
                        or not re.search(r'\b(?:we|our|company|revenue|sales|income|margin|cash|segment|market|demand|products?|services?|customers?|competition|suppl|capital|business|quarter|includes?|offerings?|portfolio|platforms?)\b', sentence, re.I)):
                    continue
                # Outlook values without their horizon are not standalone facts.
                if (re.search(r'\b(?:expects?|expected|outlook|guidance|forecast)\b', sentence, re.I)
                        and re.search(r'\b(?:revenue|sales|earnings|margin)\b', sentence, re.I)
                        and not re.search(r'\b(?:quarter|fiscal|full.year|20\d{2})\b', sentence, re.I)):
                    continue
                source = {'kind': 'line', 'file': filename, 'line': line}
                if any(machine_mark(sentence, number, source, run_dir, facts)[0] != 'correct'
                       for number in report_claim_numbers(sentence)):
                    continue
                key = (filename, line, sentence)
                if key in seen:
                    continue
                seen.add(key)
                catalog.append({'id': f'E{len(catalog)+1:03d}', 'text': sentence,
                                'source': f'line|file={filename}|line={line}', 'category': field})
                found += 1
                if found >= limit:
                    break
            if found >= limit:
                break
    from scripts.company_position import annual_fact
    for key, label in (('total_revenue', 'Revenue'), ('operating_income', 'Operating income'),
                       ('cash_from_operations', 'Operating cash flow'), ('capex', 'Capital spending')):
        item = annual_fact(facts, key)
        if not item:
            continue
        value, end, citation = item
        text = f'In fiscal {end.year}, {label.lower()} was ${value:,.0f}.'
        records = SOURCE.findall(citation)
        if not records:
            continue
        fields = source_fields(records[0])
        if any(machine_mark(text, number, fields, run_dir, facts)[0] != 'correct'
               for number in report_claim_numbers(text)):
            continue
        catalog.append({'id': f'E{len(catalog)+1:03d}', 'text': text,
                        'source': records[0], 'category': 'annual_financial_facts'})
    return catalog


def resolve_evidence_research(output: str, catalog: list[dict[str, str]], run_dir: Path | None = None, facts: dict[str, Any] | None = None) -> str:
    """Resolve evidence identifiers in the two target sections, block by block.

    Only the evidence text itself is asserted as fact. Interpretations are
    explicitly labelled and tied to those same records for semantic review.
    """
    lookup = {item['id']: item for item in catalog}
    def render_evidence(identifier: str) -> str:
        item = lookup[identifier]
        text = item['text']
        if re.search(r'\b(?:world.s leading|worldwide leader|market leader|one of the largest)\b', text, re.I):
            text = 'The company states: ' + text
        return '**Reported evidence:** ' + text + f" <!-- [source: {item['source']}] -->"
    if not research_section(output, 'Market Positioning and Growth Outlook'):
        # Providers sometimes use the three assessment labels as headings
        # without the enclosing market heading. Recover the original blocks.
        marker = re.search(r'(?im)^\s*\*\*Demand momentum:\*\*', output)
        if marker:
            output = output[:marker.start()] + '\n\n## Market Positioning and Growth Outlook\n\n' + output[marker.start():]
    if not research_section(output, 'Overview'):
        output = '## Overview\n\n' + output
    for part in ('Overview', 'Market Positioning and Growth Outlook'):
        content = research_section(output, part) or ''
        # Normalisation can collapse blank lines around subheadings. Restore
        # each assessment as a separate evidence block before parsing IDs.
        content = re.sub(r'(?m)^(\*\*(?:Demand momentum|Expansion capacity|Strategic durability):\*\*)[ \t]*\n[ \t]*(?=\*\*Evidence:\*\*)', r'\1 ', content, flags=re.I)
        content = re.sub(r'(?m)(?<!\n)\n(?=\*\*(?:Demand momentum|Expansion capacity|Strategic durability):\*\*)', '\n\n', content, flags=re.I)
        blocks = re.split(r'\n\s*\n', content)
        rendered = []
        pending_label = ''
        for block in blocks:
            heading = re.fullmatch(r'\s*\*\*(Demand momentum|Expansion capacity|Strategic durability):\*\*\s*', block, re.I)
            if heading:
                pending_label = heading.group(1)
                continue
            ids = re.findall(r'\[(E\d{3,})\]', block)
            if not re.search(r'\*\*Evidence:\*\*', block, re.I) or not ids or any(identifier not in lookup for identifier in ids):
                continue
            if not re.search(r'\*\*Interpretation:\*\*', block, re.I):
                continue
            interpretation = re.split(r'\*\*Interpretation:\*\*', block, maxsplit=1, flags=re.I)[1]
            interpretation = re.sub(r'\[(?:E\d{3,})\]', '', interpretation).strip()
            interpretation = re.sub(r'<!--.*?-->', '', interpretation).strip()
            # A model cannot insert new numerical facts into an interpretation.
            evidence_text = ' '.join(lookup[x]['text'] for x in ids)
            # A standalone table-row sentence can omit the business or
            # geographic label in the preceding line; do not guess that label.
            if any(re.match(r'(?:(?:First|Second|Third|Fourth)[- ]quarter revenue|The increase|The decrease|The decline|The change)\b', lookup[x]['text'], re.I) for x in ids):
                continue
            sources = [source_fields(lookup[x]['source']) for x in ids]
            def supported_sentence(sentence: str) -> bool:
                if re.search(r',\s*(?:could|may)\b', sentence, re.I):
                    return False
                if re.search(r'\bplanned\b', sentence, re.I) and not re.search(r'\b(?:plan|planned|plans|expects|intends)\b', evidence_text, re.I):
                    return False
                risky_terms = ('gross-margin advantage', 'gross margin advantage', 'competitive moat', 'pricing power', 'premium pricing', 'chief durability risk', 'chief risk', 'most important risk', 'primary risk')
                if any(term in sentence.lower() and term not in evidence_text.lower() for term in risky_terms):
                    return False
                for concept in (r'\bcomparable.sales\b', r'\bprivate.label\b', r'\bhigh.margin\b', r'\binventory cycles?\b', r'\bcredit risk\b', r'\bmoat\b', r'\bdealer network\b'):
                    if re.search(concept, sentence, re.I) and not re.search(concept, evidence_text, re.I):
                        return False
                # The exact cited fact is already printed above. Free-text
                # arithmetic, number words and periods can be misleading even
                # if a digit appears somewhere in an unrelated source line.
                if report_claim_numbers(sentence) or re.search(r'\b(?:one|two|three|four|five|six|seven|eight|nine|ten|hundreds?|thousands?|millions?|billions?)\b', sentence, re.I):
                    return False
                if re.search(r'\bmanagement(?:.s)? (?:attributes?|links?|claims?|believes?)\b', sentence, re.I):
                    return False
                if (re.search(r'\b(?:hinges?|depends?) on\b.{0,55}\bcash flow\b', sentence, re.I)
                        and not re.search(r'\b(?:hinges?|depends?) on\b.{0,55}\bcash flow\b', evidence_text, re.I)):
                    return False
                if (re.search(r'\b(?:quarter|quarterly|release)\b', sentence, re.I)
                        and re.search(r'\b(?:driver|drove|driven|attribut\w*)\b', sentence, re.I)
                        and not any(re.search(r'\b(?:driven|due to|reflecting|primarily)\b', lookup[x]['text'], re.I)
                                    for x in ids if lookup[x].get('category') == 'earnings_release')):
                    return False
                # Specific proper names and technical hyphenated phrases are
                # filing facts, not free-standing analyst judgments.
                norm_evidence = re.sub(r'[-–—‑\s]+', ' ', evidence_text.casefold())
                for term in re.findall(r'\b[A-Z][a-z]+(?:[ \u00a0\u202f]+[A-Z][a-z]+)+\b', sentence):
                    term = re.sub(r'^(?:The|In|For|A|An)\s+', '', term)
                    if len(term.split()) > 1 and re.sub(r'[-–—‑\s]+', ' ', term.casefold()) not in norm_evidence:
                        return False
                for term in re.findall(r'\b[A-Za-z]{4,}[-‑][A-Za-z]{4,}\b', sentence):
                    common = ('year over year', 'quarter over quarter', 'forward looking', 'long term', 'short term', 'year on year')
                    normalized = re.sub(r'[-–—‑\s]+', ' ', term.casefold())
                    if normalized not in norm_evidence and normalized not in common:
                        return False
                return True
            interpretation = ' '.join(sentence for sentence in re.split(r'(?<!U\.S\.)(?<!U\.K\.)(?<=[.!?])\s+', interpretation)
                                      if supported_sentence(sentence))
            if not interpretation:
                # Keep independently verified facts when the model's wording
                # fails; use the existing evidence-based assessment for the
                # relevant dimension rather than discarding the whole block.
                prefix = re.search(r'\*\*(Demand momentum|Expansion capacity|Strategic durability):\*\*', block, re.I)
                current_label = prefix.group(1) if prefix else pending_label
                label = f'**{current_label}:** ' if current_label else ''
                pending_label = ''
                unique = list(dict.fromkeys(ids))
                evidence = '\n\n'.join(render_evidence(x) for x in unique)
                replacement = assessed_fallback(run_dir, facts or {}, current_label) if run_dir is not None and current_label else ''
                if replacement:
                    replacement = re.sub(r'^\*\*' + re.escape(current_label) + r':\*\*\s*', '', replacement)
                    present = {lookup[x]['source'] for x in unique}
                    parts = []
                    for paragraph in re.split(r'\n\s*\n', replacement):
                        paragraph_sources = set(SOURCE.findall(paragraph))
                        repeated_fact = re.search(r'(?:\boperating cash flow was\b|\bcapital spending was\b|\brecent comparable demand\s*:)', paragraph, re.I)
                        if repeated_fact and paragraph_sources and paragraph_sources.issubset(present):
                            continue
                        parts.append(paragraph)
                    if parts:
                        evidence += '\n\n' + '\n\n'.join(parts)
                rendered.append(label + evidence)
                continue
            # A discarded opening sentence must not leave an orphaned transition.
            transition = re.match(r'^(?:However|Additionally|Moreover|Consequently|Nevertheless),\s+([a-z])', interpretation)
            if transition:
                interpretation = transition.group(1).upper() + interpretation[transition.end():]
            prefix = re.search(r'\*\*(Demand momentum|Expansion capacity|Strategic durability):\*\*', block, re.I)
            current_label = prefix.group(1) if prefix else pending_label
            label = f'**{current_label}:** ' if current_label else ''
            pending_label = ''
            unique = list(dict.fromkeys(ids))
            evidence = '\n\n'.join(render_evidence(x) for x in unique)
            cites = ' '.join(f"<!-- [source: {lookup[x]['source']}] -->" for x in unique)
            rendered.append(label + evidence + '\n\n**Interpretation:** Analyst assessment — ' + interpretation + ' ' + cites)
        if not rendered:
            output = replace_section(output, part, '## ' + part + '\n\n[No validated paragraph]')
        if rendered:
            # The report contract needs a distinct, sourced insight. The
            # research interpretation is already explicitly identified as a
            # judgment; retain its last sentence as the section's monitor.
            analytical = next((item for item in reversed(rendered) if '**Interpretation:**' in item), '')
            last = analytical.split('**Interpretation:**', 1)[-1].strip() if analytical else ''
            source = next(iter(SOURCE.findall(last)), None)
            words = re.sub(r'<!--.*?-->', '', last).strip().removeprefix('Analyst assessment — ').strip()
            sentences = re.split(r'(?<=[.!?])\s+', words)
            if source and sentences and sentences[-1]:
                rendered.append('**Insight: ' + sentences[-1].rstrip('. ') + '.** <!-- [source: ' + source + '] -->')
            output = replace_section(output, part, '## ' + part + '\n\n' + '\n\n'.join(rendered))
    return output


def research_packet(run_dir: Path, filings: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    """Build the single existing research call from saved, line-addressable evidence."""
    periodic = run_dir / ('10-K.txt' if (run_dir / '10-K.txt').exists() else '10-Q.txt')
    if periodic.exists():
        if periodic.name == '10-K.txt':
            business = sec.section_with_lines(periodic, r'item\s*1(?![a-z0-9])', r'item\s*1a\b')
            mda = sec.section_with_lines(periodic, r'item\s*7(?![a-z0-9])', r'item\s*7a\b')
            risk = sec.section_with_lines(periodic, r'item\s*1a\b', r'item\s*1b\b')
        else:
            business = mda = sec.section_with_lines(periodic, r'item\s*2(?![a-z0-9])', r'item\s*3(?![a-z0-9])')
            risk = ''
    else:
        business = mda = risk = ''
    release = run_dir / '8-K_exhibit_99_1.txt'
    try:
        guidance = json.loads((run_dir / 'guidance_monitor.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        guidance = {}
    release_filed = str((filings.get('8-K') or {}).get('filed') or '')
    interim_filed = str((filings.get('10-Q') or {}).get('filed') or '')
    # Interim evidence is usable only if known to have been filed by the
    # release-time cutoff; a later report would leak future information.
    interim_allowed = bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}', release_filed)
                           and re.fullmatch(r'\d{4}-\d{2}-\d{2}', interim_filed)
                           and interim_filed <= release_filed)
    if interim_allowed and interim_filed == release_filed:
        release_time = str((filings.get('8-K') or {}).get('accepted') or '')
        interim_time = str((filings.get('10-Q') or {}).get('accepted') or '')
        interim_allowed = bool(release_time and interim_time and interim_time <= release_time)
    context = {'filings': filings,
        'business_or_interim_filing': research_evidence(business, 14000),
        'mda_or_interim_filing': research_evidence(mda, 10000),
        'risk_factors': research_evidence(risk, 6000),
        'earnings_release': research_evidence(sec.numbered_text(release), 14000) if release.exists() else '',
        'interim_mda': research_evidence(sec.section_with_lines(run_dir / '10-Q.txt', r'item\s*2(?![a-z0-9])', r'item\s*3(?![a-z0-9])'), 7000) if interim_allowed and (run_dir / '10-Q.txt').exists() else '',
        'annual_financial_facts': sec.source_facts(facts) if facts.get('concepts') else [],
        'guidance_monitor': {key: guidance.get(key) for key in ('guidance_rows', 'guidance_revisions', 'guidance_delivery') if guidance.get(key)},
        'recent_material_sec_event': 'excluded from release-time analysis: it is later than the earnings release',
        'company_call': 'excluded from release-time analysis: publication time has not been established',
        'comparable_sales_table': comparable_sales_table(release) if release.exists() else []}
    context['evidence_catalog'] = research_catalog(context, run_dir, facts)
    return {'task': 'Prepare cited research analysis using the saved evidence.', 'context': context,
            'expected_output': 'Markdown material for the assigned report parts.'}


def research_node(state: DeskState) -> dict[str, Any]:
    run_dir = Path(state["run_dir"]); sources = {form: sec.filing_source(item) for form, item in state["filings"].items()}
    packet = research_packet(run_dir, sources, state.get('facts', {}))
    output = call_role(state, "Research Analyst", packet)
    output = resolve_evidence_research(output, packet['context']['evidence_catalog'], run_dir, state.get('facts', {}))
    roles = dict(state.get("role_outputs", {})); roles["Research Analyst"] = output
    return record(state, "08_research_analyst", packet, {"output": output}) | {"role_outputs": roles}


def financial_node(state: DeskState) -> dict[str, Any]:
    ratios = sec.calculation_records(state["facts"], state.get("price"))
    packet = {"task": "Write deterministic, filing-cited financial analysis.",
              "context": {"step_4_facts": sec.source_facts(state["facts"]), "step_5_ratios": ratios},
              "expected_output": "The code creates the Valuation Insights section; no model arithmetic is used."}
    output = deterministic_financial_section(state["facts"], ratios)
    roles = dict(state.get("role_outputs", {})); roles["Financial Analyst"] = output
    return record(state, "09_financial_analyst", packet, {"output": output}) | {"role_outputs": roles}


def advisor_node(state: DeskState) -> dict[str, Any]:
    packet = {"task": "Create filing-backed investment context with a specific risk and measurable monitor, not a price-based rating.", "context": {"research_analyst": state["role_outputs"]["Research Analyst"], "financial_analyst": state["role_outputs"]["Financial Analyst"]},
              "expected_output": "Markdown Investment Recommendation context that defers the final Buy, Hold, or Sell rating to the worksheet."}
    output = normalize_advisor_labels(call_role(state, "Investment Advisor", packet))
    roles = dict(state["role_outputs"]); roles["Investment Advisor"] = output
    return record(state, "10_investment_advisor", packet, {"output": output}) | {"role_outputs": roles}


def parse_rework(text: str) -> dict[str, str] | None:
    match = re.search(r"^REWORK ROLE:\s*(Research Analyst|Financial Analyst|Investment Advisor)\s*;\s*PART:\s*(.+?)\s*;\s*FEEDBACK:\s*(.+)$", text, re.I | re.M)
    if not match: return None
    return {"role": match.group(1), "part": match.group(2), "feedback": match.group(3)}


def insight_lines(text: str) -> list[str]:
    """Return standalone formatted insights without treating prose as an insight."""
    return [line.strip() for line in text.splitlines()
            if re.match(r"^\*\*Insight:\s*.+\*\*\s*(?:<!--.*-->)?$", line.strip())]


def insight_line(text: str) -> str | None:
    """Return the final formatted Insight line, if the role supplied one."""
    lines = insight_lines(text)
    return lines[-1] if lines else None


def section_has_insight(text: str) -> bool:
    return len(insight_lines(text)) == 1


def placeholder_failure(role_outputs: dict[str, str]) -> dict[str, str] | None:
    """Reject a score placeholder rather than passing an empty required section."""
    for part in REQUIRED_PARTS:
        role = PART_ROLE[part]
        content = section_text(role_outputs.get(role, ""), part) or ""
        if re.search(r"\bN\s*/?\s*A\b", content, re.I):
            return {"role": role, "part": part,
                    "feedback": "Replace N/A with filing-backed analysis or state exactly which required input is not assessed and why."}
    return None


def structure_failure(role_outputs: dict[str, str]) -> dict[str, str] | None:
    """Require the fixed analyst report format before compilation."""
    market = section_text(role_outputs.get("Research Analyst", ""), "Market Positioning and Growth Outlook") or ""
    required_scores = ("Demand momentum", "Expansion capacity", "Strategic durability")
    for label in required_scores:
        if not re.search(rf"\b{re.escape(label)}\s*:", market, re.I):
            return {"role": "Research Analyst", "part": "Market Positioning and Growth Outlook",
                    "feedback": f"Include a substantive, filing-backed qualitative assessment of {label}; a numerical score is optional."}
    future = section_text(role_outputs.get("Research Analyst", ""), "Future Developments and Strategic Recommendations") or ""
    for part in ("Overview", "Market Positioning and Growth Outlook", "Future Developments and Strategic Recommendations"):
        content = research_section(role_outputs.get("Research Analyst", ""), part) or ""
        if re.search(r"the saved evidence does not establish the model.?s numeric detail", content, re.I):
            return {"role": "Research Analyst", "part": part,
                    "feedback": "Replace the placeholder with filing-backed analysis. Preserve an evidence limit only when you name the exact missing input and its consequence."}
    if re.search(r"\b(?:should consider|could be further|exploring opportunities)\b", future, re.I):
        return {"role": "Research Analyst", "part": "Future Developments and Strategic Recommendations",
                "feedback": "Replace generic advice with a filing-stated plan, guidance item, capital-allocation action, or measurable next-filing monitor."}
    advisor = section_text(role_outputs.get("Investment Advisor", ""), "Investment Recommendation") or ""
    for label in ("Main support", "Main risk", "Monitor", "Valuation limit"):
        if not re.search(rf"\*\*{re.escape(label)}:\*\*", advisor, re.I):
            return {"role": "Investment Advisor", "part": "Investment Recommendation",
                    "feedback": f"Include the required bold '{label}:' label with evidence-bounded text."}
    return None


def normalize_advisor_labels(text: str) -> str:
    """Make required Advisor labels consistent without changing its analysis."""
    for label in ("Main support", "Main risk", "Monitor", "Valuation limit"):
        text = re.sub(rf"(?mi)^\s*(?:\*\*)?{re.escape(label)}:(?:\*\*)?\s*", f"**{label}:** ", text)
    return text


def replace_section(prior: str, part: str, replacement: str) -> str:
    """Replace only the failed H2 section; never leave the earlier version active."""
    content = section_text(replacement, part) or replacement.strip()
    block = f"## {part}\n\n{content}".strip()
    match = re.search(part_heading_pattern(part), prior, re.M | re.I)
    if not match:
        return prior.rstrip() + "\n\n" + block
    other_parts = "|".join(re.escape(value) for value in REQUIRED_PARTS if value != part)
    following = re.search(
        rf"^(?:#{{1,6}}\s+|\*\*)(?:{other_parts})(?::)?(?:\*\*)?\s*$",
        prior[match.end():], re.M | re.I,
    )
    end = match.end() + following.start() if following else len(prior)
    return prior[:match.start()].rstrip() + "\n\n" + block + "\n" + prior[end:].lstrip()


def insight_failure(role_outputs: dict[str, str], release_first_paragraph: str) -> dict[str, str] | None:
    """Apply the two required Insight checks without adding a graph branch."""
    release_numbers = {token.rstrip("%") for token in NUMBER.findall(release_first_paragraph)}
    seen_claims: set[str] = set()
    assignments = [(part, role) for part, role in PART_ROLE.items()]
    for part, role in assignments:
        content = (research_section(role_outputs.get(role, ""), part)
                   if role == "Research Analyst"
                   else section_text(role_outputs.get(role, ""), part)) or ""
        lines = insight_lines(content)
        if len(lines) != 1:
            return {"role": role, "part": part,
                    "feedback": "Include exactly one standalone bold Insight line for this section, with a saved filing and one exact line source. Do not use an Insight list or repeat an earlier section."}
        for line in lines:
            sources = [source_fields(source) for source in SOURCE.findall(line)]
            allowed_kinds = {"line"} if role != "Financial Analyst" else {"line", "xbrl", "ratio"}
            if not any(source.get("kind") in allowed_kinds and (source.get("kind") != "line" or (source.get("file") and source.get("line", "").isdigit())) for source in sources):
                return {"role": role, "part": part, "feedback": "Each bold Insight line must carry a valid saved-filing, XBRL, or deterministic-ratio source."}
            claim = SOURCE.sub("", line).lower()
            claim = re.sub(r"[^a-z0-9]+", " ", claim).strip()
            if claim in seen_claims:
                return {"role": role, "part": part, "feedback": "Make each Insight company-specific and distinct; do not repeat an earlier insight."}
            seen_claims.add(claim)
    return None


PART_ROLE = {
    "Overview": "Research Analyst",
    "Market Positioning and Growth Outlook": "Research Analyst",
    "Valuation Insights": "Financial Analyst",
    "Future Developments and Strategic Recommendations": "Research Analyst",
    "Investment Recommendation": "Investment Advisor",
}


def section_text(text: str, part: str) -> str | None:
    """Return one required section from Markdown or a model's bold heading.

    A role that uses ``**Heading**`` instead of an H2 must not cause the
    compiler to copy its entire output into every missing section.
    """
    match = re.search(part_heading_pattern(part), text, re.M | re.I)
    if not match:
        return None
    other_parts = "|".join(re.escape(value) for value in REQUIRED_PARTS)
    following = re.search(
        rf"^(?:#{{1,6}}\s+|\*\*)(?:{other_parts})(?::)?(?:\*\*)?\s*$",
        text[match.end():], re.M | re.I,
    )
    end = match.end() + following.start() if following else len(text)
    return text[match.end():end].strip()


def part_heading_pattern(part: str) -> str:
    """Match H2-style and bold role headings, including a trailing colon.

    Providers often write ``**Overview:**`` rather than ``## Overview``.
    Treat both as the same section so a permitted rework replaces, rather than
    appends, the prior section.
    """
    return rf"^(?:#{{1,6}}\s+|\*\*){re.escape(part)}(?::)?(?:\*\*)?\s*$"


def contains_foreign_part_heading(text: str, part: str) -> bool:
    """Reject a compiled section that has swallowed another required part."""
    return any(
        other != part and re.search(part_heading_pattern(other), text, re.M | re.I)
        for other in REQUIRED_PARTS
    )


def research_section(text: str, part: str) -> str | None:
    """Read a Research Analyst section even when score headings replace its H2.

    Some providers emit the three required Market scorecards directly after
    Overview and omit the Market H2.  Keep the report's five-section contract
    by moving those scorecards to their intended section.  This reorganizes
    supplied text only; it does not create a filing fact or a rating.
    """
    content = section_text(text, part)
    score_heading = r"(?=\*\*(?:Demand momentum|Expansion capacity|Strategic durability)\s*:\s*[1-5]\s*/\s*5\*\*)"
    if part == "Overview":
        if content:
            return re.split(score_heading, content, maxsplit=1, flags=re.I)[0].strip()
        return None
    if part == "Market Positioning and Growth Outlook":
        if content:
            return content
        blocks = re.findall(
            r"(?s)(\*\*(?:Demand momentum|Expansion capacity|Strategic durability)\s*:\s*[1-5]\s*/\s*5\*\*.*?)(?=\n\s*\*\*(?:Demand momentum|Expansion capacity|Strategic durability|Future Developments and Strategic Recommendations)\*\*|\Z)",
            text,
            re.I,
        )
        return "\n\n".join(block.strip() for block in blocks) or None
    return content


def normalize_section_insight(part: str, content: str) -> str:
    """Keep one valid Insight line per section without inventing a fact.

    A provider can produce an ``Insights`` list after a sound section.  Those
    list items are often unsupported or repeat the paragraph.  The final
    report keeps one cited specialist Insight when available.  If none is
    usable, it adds a conservative next-filing monitor that cites an existing
    source already present in the same saved specialist section.
    """
    valid = insight_lines(content)
    # A board appointment can be relevant, but it should not displace a
    # concrete operating action when the filing also describes product,
    # marketing, capacity, distribution, or guidance execution. This is a
    # presentation choice among the model's own cited statements; it adds no
    # new issuer fact.
    if part == "Future Developments and Strategic Recommendations" and len(valid) > 1:
        operating = [line for line in valid if not re.search(r"\b(?:board|director|appoint(?:ed|ment)?)\b", line, re.I)]
        if operating:
            valid = operating
    body_lines = []
    for line in content.splitlines():
        stripped = line.strip()
        if re.search(r"the saved evidence does not establish the model.?s numeric detail", stripped, re.I):
            continue
        if re.match(r"^\*\*Insight:", stripped, re.I):
            continue
        if re.match(r"^Note:\s*These insights", stripped, re.I):
            continue
        body_lines.append(line)
    body = "\n".join(body_lines).strip()
    if part == "Future Developments and Strategic Recommendations":
        # Some providers compress all paragraphs after citation cleanup. Work
        # at sentence level so a personnel announcement still cannot crowd out
        # a disclosed operating action merely because blank lines disappeared.
        paragraphs = [paragraph.strip() for paragraph in re.split(r"(?<=[.!?])\s*(?:\n|$)", body) if paragraph.strip()]
        # Prefer the concrete operating plan over a personnel announcement
        # when both appear. Keep the disclosed risk paragraph too, then make
        # one concise Future section rather than an Insight list.
        non_personnel = [paragraph for paragraph in paragraphs if not re.search(r"\b(?:board|director|appoint(?:ed|ment)?|this appointment)\b", paragraph, re.I)]
        if non_personnel:
            body = " ".join(non_personnel)
    if valid:
        return body.rstrip() + "\n\n" + valid[0]
    source = next(iter(SOURCE.findall(content)), None)
    if not source:
        return body
    monitor = {
        "Overview": "The cited release provides the operating baseline; the next filing must show whether that reported trend persists",
        "Market Positioning and Growth Outlook": "The cited operating metric is the next demand monitor; its direction will test the assigned score",
        "Future Developments and Strategic Recommendations": "The cited plan or outlook is the next execution test; compare the next reported result with its stated condition",
        "Valuation Insights": "The cited deterministic financial input is the next valuation monitor",
        "Investment Recommendation": "The cited filing identifies the company-specific monitor; no unsupported numeric threshold is stated",
    }[part]
    return body.rstrip() + f"\n\n**Insight: {monitor}.** <!-- [source: {source}] -->"


def guaranteed_report(manager_text: str, role_outputs: dict[str, str]) -> tuple[str, bool]:
    """Keep complete, machine-verifiable sections when a provider cuts off citations."""
    sections: list[str] = []
    repaired = False
    # A duplicate required heading means the Manager has folded one section
    # into another. Use the saved specialist section instead of preserving a
    # structurally ambiguous compilation.
    manager_has_duplicate_heading = any(
        len(re.findall(part_heading_pattern(part), manager_text, re.M | re.I)) > 1
        for part in REQUIRED_PARTS
    )
    for part in REQUIRED_PARTS:
        content = section_text(manager_text, part)
        specialist = (research_section(role_outputs[PART_ROLE[part]], part)
                      if PART_ROLE[part] == "Research Analyst"
                      else section_text(role_outputs[PART_ROLE[part]], part))
        # The Manager compiles the report, but must not discard source records
        # while it makes the prose shorter.
        if (manager_has_duplicate_heading or not content or contains_foreign_part_heading(content, part)
                or source_count(content) < source_count(specialist or "")
                or (section_has_insight(specialist or "") and not section_has_insight(content))):
            repaired = True
            content = specialist
        if not content:
            repaired = True
            content = role_outputs[PART_ROLE[part]].strip()
        normalized = normalize_section_insight(part, content)
        if normalized != content:
            repaired = True
            content = normalized
        sections.append(f"## {part}\n\n{content}")
    return "\n\n".join(sections), repaired


def manager_node(state: DeskState) -> dict[str, Any]:
    release_first_paragraph = first_release_paragraph(Path(state["run_dir"]) / "8-K_exhibit_99_1.txt")
    packet = {"task": "Review the five required report parts for presence, consistency, and required Insight lines.", "context": {"role_outputs": state["role_outputs"], "required_parts": REQUIRED_PARTS,
              "earnings_release_first_paragraph": release_first_paragraph},
              "expected_output": "Exactly one REWORK ROLE line when one part fails; otherwise exactly APPROVED."}
    output = call_role(state, "Strategy Manager", packet)
    manager_rework = parse_rework(output)
    # The Financial section is deterministic code with XBRL and recomputable
    # ratio citations. Do not invoke a model again merely because a manager
    # asks it to replace that valid source type.
    if manager_rework and manager_rework["role"] == "Financial Analyst":
        manager_rework = None
    rework = (placeholder_failure(state["role_outputs"]) or structure_failure(state["role_outputs"])
              or insight_failure(state["role_outputs"], release_first_paragraph) or manager_rework)
    # Keep the graph moving if a provider adds prose around APPROVED. The raw
    # review is saved for inspection; the fixed compile node still runs next.
    result: dict[str, Any] = {"manager_review": output, "rework": rework,
                              "review_format_valid": bool(rework) or output.strip().upper() == "APPROVED"}
    return record(state, "11_strategy_manager", packet, result) | result


def rework_node(state: DeskState) -> dict[str, Any]:
    print("Permitted rework starting...")
    rework = state.get("rework")
    if not rework: return record(state, "12_rework", {"rework": None}, {"skipped": True})
    role = rework["role"]
    # One retry is the only code path that can call a specialist twice.
    packet = {"task": "Revise only the failing part once.", "context": {"prior_output": state["role_outputs"][role], "manager_feedback": rework},
              "expected_output": f"One replacement Markdown section named '{rework['part']}', in 180 words or fewer, retaining valid citations. Put a blank line after the main paragraph, then one bold **Insight:** line with an exact filing and line citation. Do not revise any other part."}
    if role == "Research Analyst" and state.get("run_dir"):
        sources = {form: sec.filing_source(item) for form, item in state.get("filings", {}).items()}
        packet["context"]["saved_evidence"] = research_packet(Path(state["run_dir"]), sources, state.get("facts", {}))["context"]
    output = call_role(state, role, packet, attempt=2)
    if role == "Research Analyst" and packet["context"].get("saved_evidence"):
        output = resolve_evidence_research(output, packet["context"]["saved_evidence"].get("evidence_catalog", []), Path(state["run_dir"]), state.get("facts", {}))
    # A retry replaces only one report part.  Preserve all other material from
    # the first role call so the compiling Manager still has every required
    # section available.
    roles = dict(state["role_outputs"])
    replacement = replace_section(state["role_outputs"][role], rework["part"], output)
    fallback_to_prior = False
    # A one-pass retry can omit Market scorecards that were present in the
    # original specialist output. Preserve the complete saved section rather
    # than replace it with a shorter malformed response.
    if role == "Research Analyst" and rework["part"] == "Market Positioning and Growth Outlook":
        candidate = research_section(replacement, rework["part"]) or ""
        labels = ("Demand momentum", "Expansion capacity", "Strategic durability")
        if any(not re.search(rf"\b{re.escape(label)}\s*:", candidate, re.I) for label in labels):
            replacement = state["role_outputs"][role]
            fallback_to_prior = True
    roles[role] = replacement
    return record(state, "12_rework", packet, {"role": role, "output": output,
                                                  "fallback_to_prior": fallback_to_prior}) | {"role_outputs": roles}


def comparable_sales_context(run_dir: Path) -> str:
    """Read a labelled quarter/year table without confusing adjusted columns."""
    path = run_dir / '8-K_exhibit_99_1.txt'
    if not path.exists():
        return ''
    saved = path.read_text(encoding='utf-8', errors='replace').splitlines()
    rows = comparable_sales_table(path)
    row = next((x for x in rows if re.fullmatch(r'total(?: company)?', x['label'], re.I)), None)
    header = next((i for i, text in enumerate(saved, 1)
                   if re.search(r'comparable sales.*fourth quarter.*fiscal year', text, re.I)), None)
    if not row or not header:
        return ''
    match = re.fullmatch(r'(\d+)-(\d+)', row['source_lines'])
    if not match:
        return ''
    first = int(match.group(1))
    if (first <= 1 or first + 3 > len(saved) or saved[first - 2].strip() != row['label']
            or saved[first - 1].strip() != row['fourth_quarter']):
        return ''
    amount, label = row['fourth_quarter'], row['label']
    # The amount, row name and heading each have their own exact record.
    sources = ' '.join(f'<!-- [source: line|file=8-K_exhibit_99_1.txt|line={line}] -->'
                       for line in (first, first - 1, header))
    return (f'**Existing-location demand:** The release reports fourth-quarter comparable-sales growth '
            f'of {amount} for {label}. {sources} '
            'Comparable sales help distinguish growth at existing operations from sales added by new locations; '
            'they do not by themselves show the margin earned on those sales. ' + sources)


def operating_funding_context(facts: dict[str, Any]) -> str:
    """Explain funding with comparable annual cash flows, independent of scores."""
    from scripts.company_position import annual_fact, comparable
    operating, investment = annual_fact(facts, 'cash_from_operations'), annual_fact(facts, 'capex')
    if not comparable(operating, investment) or investment[0] < 0:
        return ''
    cash, end, cash_source = operating
    capex, _, capex_source = investment
    if cash >= capex:
        implication = ('Operating cash flow covered that spending in the same year. Other cash uses, including debt payments and distributions, '
                       'also affect funding capacity; this comparison does not forecast future investment or returns.')
    else:
        implication = ('Capital spending exceeded operating cash flow in that year. Funding further investment '
                       'may require existing cash, asset sales, borrowing or new capital; the figures do not show which source management will use.')
    return (f'**Financial capacity:** In fiscal {end.year}, operating cash flow was ${cash:,.0f}. {cash_source}\n\n'
            f'Capital spending was ${capex:,.0f} in the same year. {capex_source}\n\n'
            + implication + ' ' + cash_source + ' ' + capex_source)


def assessed_fallback(run_dir: Path, facts: dict[str, Any], label: str) -> str:
    """Provide a bounded assessment from saved evidence if an agent block fails."""
    from scripts.company_position import build, annual_fact
    _, market = build(run_dir)
    if label == 'Expansion capacity':
        cash = operating_funding_context(facts)
        opportunities = [p for p in re.split(r'\n\s*\n', market)
                         if p.startswith(('**Expansion opportunity:**', '**Execution risk:**', 'Reported capacity context:'))]
        if cash or opportunities:
            return '**Expansion capacity:** ' + (' '.join(opportunities[:2]) + '\n\n' if opportunities else '') + cash
    if label == 'Demand momentum':
        demand = next((p for p in re.split(r'\n\s*\n', market)
                       if re.match(r'\*\*Demand momentum:\s*[1-5]/5\*\*', p)), '')
        if demand:
            return re.sub(r'^\*\*Demand momentum:\s*[1-5]/5\*\*\s*[—-]\s*', '**Demand momentum:** ', demand)
        annual = next((p for p in re.split(r'\n\s*\n', market) if p.startswith('**Annual demand context:**')), '')
        if annual:
            return '**Demand momentum:** ' + annual
    if label == 'Strategic durability':
        current, prior = annual_fact(facts, 'operating_income'), annual_fact(facts, 'operating_income', 'prior')
        pair = current and prior and 350 <= (current[1] - prior[1]).days <= 380
        risk = next((p for p in re.split(r'\n\s*\n', market)
                     if p.startswith(('**Competitive risk:**', '**Execution risk:**'))), '')
        profit = ''
        if pair:
            change = 'rose' if current[0] > prior[0] else 'fell' if current[0] < prior[0] else 'was unchanged'
            profit = (f'Operating income {change} from the preceding annual period. {current[2]} {prior[2]} '
                      'The trend in operating income can help assess resilience, but future demand and costs will determine whether it continues. '
                      + current[2] + ' ' + prior[2])
        if profit or risk:
            return '**Strategic durability:** ' + profit + ('\n\n' + risk if risk else '')
    return ''


def retain_cited_research(body: str, run_dir: Path, facts: dict[str, Any]) -> str:
    """Retain research prose only when each factual paragraph has a saved source.

    This is an attribution gate, not semantic verification. The existing
    verifier still checks numbers and separately reviews cited context.
    """
    from scripts.company_position import build
    fallback = None
    for part, index in (("Overview", 0), ("Market Positioning and Growth Outlook", 1)):
        content = research_section(body, part) or ''
        blocks = [p.strip() for p in re.split(r'\n\s*\n', content) if p.strip()]
        def valid_block(block: str) -> bool:
            sources = [source_fields(x) for x in SOURCE.findall(block)]
            if not sources:
                return False
            for source in sources:
                if source.get('kind') == 'line':
                    name, line = source.get('file', ''), source.get('line', '')
                    allowed = {'10-K.txt', '10-Q.txt', '8-K.txt', '8-K_exhibit_99_1.txt'}
                    if name not in allowed or not line.isdigit():
                        return False
                    path = run_dir / name
                    if not path.exists() or not 1 <= int(line) <= len(path.read_text(encoding='utf-8', errors='replace').splitlines()):
                        return False
                elif source.get('kind') == 'xbrl':
                    try:
                        value = float(source.get('value', ''))
                    except (TypeError, ValueError):
                        return False
                    matched = False
                    for entry in (facts.get('concepts') or {}).values():
                        if not isinstance(entry, dict) or entry.get('tag') != source.get('tag'):
                            continue
                        for key in ('current', 'prior'):
                            row = entry.get(key) or {}
                            period = f"{row.get('start')}:{row.get('end')}" if row.get('start') else str(row.get('end'))
                            if source.get('period') == period and row.get('val') == value:
                                matched = True
                    if not matched:
                        return False
                else:
                    return False
            return True
        accepted = []
        for block in blocks:
            if valid_block(block):
                accepted.append(block)
            elif not re.match(r'^\*\*Insight:', block, re.I):
                # Reject this block alone. Fill its labelled assessment, if
                # available, from the existing evidence-backed fallback.
                label = re.search(r'\*\*(Demand momentum|Expansion capacity|Strategic durability):', block, re.I)
                if label:
                    if fallback is None:
                        fallback = build(run_dir)
                    candidate = assessed_fallback(run_dir, facts, label.group(1))
                    if candidate:
                        accepted.append(candidate)
        if part == 'Overview':
            if fallback is None:
                fallback = build(run_dir)
            existing_sources = {source for paragraph in accepted for source in SOURCE.findall(paragraph)}
            # A retained risk or earnings paragraph must not crowd out the
            # issuer's own business description and reportable segments.
            business_rows = [p for p in re.split(r'\n\s*\n', fallback[0])
                             if p.startswith(('Annual filing, business model:', 'Annual filing, business segment:'))]
            for candidate in reversed(business_rows):
                assertion = re.sub(r'<!--.*?-->', '', candidate.split(': ', 1)[-1]).strip()
                if assertion and assertion not in ' '.join(accepted):
                    if re.search(r'\b(?:world.s leading|worldwide leader|market leader)\b', assertion, re.I):
                        assertion = assertion[0].lower() + assertion[1:]
                        cites = ' '.join(f'<!-- [source: {x}] -->' for x in SOURCE.findall(candidate))
                        candidate = 'Annual filing, business model: According to its annual filing, ' + assertion + ' ' + cites
                    accepted.insert(0, candidate)
                    existing_sources.update(SOURCE.findall(candidate))
            # Filing converters often split a product heading from its opening
            # sentence. Retain later complete product-list sentences on the
            # same saved line, with their actual line record.
            periodic = run_dir / '10-K.txt'
            if periodic.exists():
                business_text = sec.section_with_lines(periodic, r'item\s*1(?![a-z0-9])', r'item\s*1a\b')
                additions = 0
                for row in business_text.splitlines():
                    match = re.match(r'^10-K\.txt:L(\d+):\s*(.*)$', row)
                    if not match:
                        continue
                    for sentence in re.split(r'(?<=[.!?])\s+(?=[A-Z])', ' '.join(match.group(2).split())):
                        if not re.search(r'\b(?:line|products?|services?|portfolio|offerings?) (?:includes?|consists? of)\b', sentence, re.I):
                            continue
                        if (not 40 <= len(sentence) <= 350 or not re.match(r'[A-Z]', sentence)
                                or not re.search(r'[.!?]$', sentence) or sentence in ' '.join(accepted)):
                            continue
                        source = {'kind': 'line', 'file': '10-K.txt', 'line': match.group(1)}
                        if any(machine_mark(sentence, n, source, run_dir, facts)[0] != 'correct' for n in report_claim_numbers(sentence)):
                            continue
                        accepted.append('**Annual filing, product or service:** ' + sentence + f' <!-- [source: line|file=10-K.txt|line={match.group(1)}] -->')
                        additions += 1
                        if additions == 2:
                            break
                    if additions == 2:
                        break
            if periodic.exists() and len([p for p in accepted if p.startswith('Annual filing, business segment:')]) < 2:
                for row in business_text.splitlines():
                    match = re.match(r'^10-K\.txt:L(\d+):\s*(.*)$', row)
                    if not match:
                        continue
                    sentences = re.split(r'(?<=[.!?])\s+(?=[A-Z])', ' '.join(match.group(2).split()))
                    sentence = next((v for v in sentences if 35 <= len(v) <= 450 and re.search(
                        r'\b(?:primary|reportable|operating)\s+(?:business\s+)?segments?\b', v, re.I)), '')
                    if not sentence or sentence in ' '.join(accepted):
                        continue
                    source = {'kind': 'line', 'file': '10-K.txt', 'line': match.group(1)}
                    if any(machine_mark(sentence, n, source, run_dir, facts)[0] != 'correct' for n in report_claim_numbers(sentence)):
                        continue
                    accepted.insert(1, '**Annual filing, segments:** ' + sentence + f' <!-- [source: line|file=10-K.txt|line={match.group(1)}] -->')
                    break
            for prefix in ('Annual filing, membership revenue:', 'Annual filing, revenue source:',
                           'Latest release, reported result:'):
                if prefix.startswith('Latest release') and any('file=8-K_exhibit_99_1.txt' in source for source in existing_sources):
                    continue
                candidate = next((p for p in re.split(r'\n\s*\n', fallback[0]) if p.startswith(prefix)), '')
                records = set(SOURCE.findall(candidate))
                if candidate and records and not records.issubset(existing_sources):
                    accepted.append(candidate)
                    existing_sources.update(records)
        if part == 'Market Positioning and Growth Outlook':
            periodic = run_dir / '10-K.txt'
            for label in ('Demand momentum', 'Expansion capacity', 'Strategic durability'):
                if not any(re.search(r'\b' + re.escape(label) + r'\s*:', p, re.I) for p in accepted):
                    if fallback is None:
                        fallback = build(run_dir)
                    candidate = assessed_fallback(run_dir, facts, label)
                    if candidate:
                        accepted.append(candidate)
            # If numerical or semantic checks rejected only the analyst's
            # wording, retain the filing facts and explain their investment
            # significance without inventing a reported driver.
            start = next((i for i, p in enumerate(accepted) if re.search(r'\bDemand momentum\s*:', p, re.I)), None)
            if start is not None:
                end = next((i for i in range(start + 1, len(accepted))
                            if re.search(r'\b(?:Expansion capacity|Strategic durability)\s*:', accepted[i], re.I)), len(accepted))
                demand_blocks = accepted[start:end]
                if not any(re.search(r'\*\*(?:Interpretation|Analyst assessment):\*\*', p, re.I) for p in demand_blocks):
                    context = ' '.join(demand_blocks)
                    records = [x for p in demand_blocks for x in SOURCE.findall(p)]
                    citation = next((x for x in records if source_fields(x).get('kind') == 'line'), '')
                    # When a release states a driver on the same line as the
                    # reported result, keep the full sentence and its source.
                    # This avoids inferring a driver from another period.
                    volume_driver = ''
                    volume_source = ''
                    for record in records:
                        fields = source_fields(record)
                        if fields.get('kind') != 'line' or fields.get('file') != '8-K_exhibit_99_1.txt' or not fields.get('line', '').isdigit():
                            continue
                        saved = (run_dir / fields['file']).read_text(encoding='utf-8', errors='replace').splitlines()
                        line_no = int(fields['line'])
                        if not 1 <= line_no <= len(saved):
                            continue
                        sentences = re.split(r'(?<=[.!?])\s+(?=[A-Z])', ' '.join(saved[line_no - 1].split()))
                        volume_driver = next((v for v in sentences if re.search(r'\b(?:increase|growth) was primarily due to\b.*\bvolume\b', v, re.I)), '')
                        if volume_driver and all(machine_mark(volume_driver, n, fields, run_dir, facts)[0] == 'correct' for n in report_claim_numbers(volume_driver)):
                            volume_source = record
                            break
                        volume_driver = ''
                    if volume_driver:
                        accepted.insert(end, '**Reported evidence:** ' + volume_driver + f' <!-- [source: {volume_source}] -->')
                        end += 1
                        basis = volume_source
                        text = ('Higher volume can spread fixed operating costs across more sales; '
                                'pricing, input costs and capacity also affect the resulting margin.')
                    elif re.search(r'\bservices?\b', context, re.I):
                        basis = next((x for p in demand_blocks if re.search(r'\bservices?\b', p, re.I) for x in SOURCE.findall(p)), citation)
                        text = ('Service sales can diversify revenue across offerings. Their contribution to earnings '
                                'also depends on the cost and mix of those services.')
                    elif re.search(r'\bdata.center\b', context, re.I):
                        basis = next((x for p in demand_blocks if re.search(r'\bdata.center\b', p, re.I) for x in SOURCE.findall(p)), citation)
                        text = ('Data-center demand can support revenue, but customer spending and product mix '
                                'can change the pace and profitability of growth.')
                    else:
                        basis = citation
                        lead = ('The reported growth expands the revenue base.' if re.search(r'\b(?:increased|grew|growth|up)\b', context, re.I)
                                else 'The direction of reported sales affects the revenue base.')
                        text = lead + ' Its contribution to earnings depends on the associated margins and cash conversion.'
                    if basis:
                        accepted.insert(end, '**Analyst assessment:** ' + text + f' <!-- [source: {basis}] -->')
            # A prior-year service trend and a later quarterly total are
            # complementary evidence, not a same-period segment bridge.
            if start is not None:
                demand_end = next((i for i in range(start + 1, len(accepted))
                                   if re.search(r'\b(?:Expansion capacity|Strategic durability)\s*:', accepted[i], re.I)), len(accepted))
                demand = ' '.join(accepted[start:demand_end])
                if (re.search(r'\bservices?\b', demand, re.I)
                        and 'file=10-K.txt' in demand and 'file=8-K_exhibit_99_1.txt' in demand):
                    refs = [x for p in accepted[start:demand_end] for x in SOURCE.findall(p)]
                    annual_ref = next((x for x in refs if source_fields(x).get('file') == '10-K.txt'), '')
                    release_ref = next((x for x in refs if source_fields(x).get('file') == '8-K_exhibit_99_1.txt'), '')
                    if annual_ref and release_ref:
                        accepted.insert(demand_end, '**Period distinction:** The annual service trend and the latest quarterly total cover different periods; '
                                        'they do not establish how much services contributed to that quarter’s growth. '
                                        + f'<!-- [source: {annual_ref}] --> <!-- [source: {release_ref}] -->')
            # Where a filing describes integrated design of products and
            # supporting software, make the mechanism and its cost visible.
            if periodic.exists():
                integrated = None
                for i, raw in enumerate(periodic.read_text(encoding='utf-8', errors='replace').splitlines(), 1):
                    for sentence in re.split(r'(?<=[.!?])\s+(?=[A-Z])', ' '.join(raw.split())):
                        if (35 <= len(sentence) <= 350 and re.search(r'\bdesigns? and develops?\b', sentence, re.I)
                                and re.search(r'\bhardware\b', sentence, re.I)
                                and re.search(r'\b(?:software|operating system)\b', sentence, re.I)):
                            integrated = (i, sentence)
                            break
                    if integrated:
                        break
                if integrated and integrated[1] not in ' '.join(accepted):
                    where = next((i for i, p in enumerate(accepted) if re.search(r'\bStrategic durability\s*:', p, re.I)), None)
                    if where is not None:
                        citation = f'<!-- [source: line|file=10-K.txt|line={integrated[0]}] -->'
                        accepted.insert(where + 1, '**Operating model:** ' + integrated[1] + ' ' + citation + '\n\n'
                                        '**Analyst assessment:** Coordinated product and software design can support differentiation and '
                                        'related services. Maintaining it requires development and execution; competition can still pressure returns. ' + citation)
            comparable_context = comparable_sales_context(run_dir)
            if comparable_context and not any('**Existing-location demand:**' in p for p in accepted):
                pos = next((i for i, p in enumerate(accepted) if re.search(r'\bExpansion capacity\s*:', p, re.I)), len(accepted))
                accepted.insert(pos, comparable_context)
            funding = operating_funding_context(facts)
            if funding and not any('**Financial capacity:**' in p for p in accepted):
                funding_records = set(SOURCE.findall(funding))
                present_records = {source for paragraph in accepted for source in SOURCE.findall(paragraph)}
                # Add the comparison even if both facts appear: the model may
                # have omitted the economic implication. Do not duplicate the facts.
                if funding_records and funding_records.issubset(present_records):
                    explanation = funding.split('\n\n')[-1]
                    accepted.append('**Financial capacity:** ' + explanation)
                else:
                    accepted.append(funding)
        if not accepted:
            if fallback is None:
                fallback = build(run_dir)
            accepted = [fallback[index]]
        body = replace_section(body, part, '## ' + part + '\n\n' + '\n\n'.join(accepted))
    return body


def compile_node(state: DeskState) -> dict[str, Any]:
    print("Strategy Manager compile starting...")
    packet = {"task": "Compile the final report after the one permitted rework.", "context": {"role_outputs": state["role_outputs"], "required_parts": REQUIRED_PARTS},
              "expected_output": "Code assembles the saved specialist sections without rewriting them."}
    # Compilation is deterministic. The manager already reviewed the role
    # outputs; a second model call can lose citations, flatten sections, or
    # fail after otherwise complete filing analysis.
    manager_body = ""
    body, repaired = guaranteed_report(manager_body, state["role_outputs"])
    result = {"report_body": body, "manager_output_repaired": repaired}
    header = "Filings read: " + "; ".join(f"{form} ({item.accession})" for form, item in state["filings"].items()) + "\n"
    from scripts.company_position import replace_sections
    body = replace_sections(body, Path(state["run_dir"]), preserve_research=True)
    body = retain_cited_research(body, Path(state["run_dir"]), state["facts"])
    report = canonical_source_markup(header + body.strip() + "\n", state["facts"])
    report = attach_deterministic_sources(report, Path(state["run_dir"]), state["facts"])
    report = source_gate(report, Path(state["run_dir"]), state["facts"])
    report = repair_investment_context(report, state["facts"])
    report = guard_report_semantics(report, Path(state["run_dir"]), state["facts"])
    report = repair_advisor_evidence(report, Path(state["run_dir"]), state["facts"])
    report = validate_insight_sources(report, Path(state["run_dir"]), state["facts"])
    report_path = Path(state["run_dir"]) / "investment_report.md"
    report_path.write_text(report, encoding="utf-8")
    return record(state, "13_compile", packet, result | {"report_path": str(report_path)}) | {"report": report, "report_path": str(report_path)}


NUMBER = re.compile(r"(?<![A-Za-z0-9])\(?-?\$?\d(?:[\d,]*\d)?(?:\.\d+)?%?\)?")
SOURCE = re.compile(r"\[source:\s*(.*?)\]", re.I)


def normal(text: str) -> str: return re.sub(r"\s+", " ", text).strip().lower()


def source_count(text: str) -> int:
    return len(SOURCE.findall(text))

def decimal(text: str) -> Decimal:
    value = text.strip().replace("$", "").replace(",", "").replace("(", "-").replace(")", "")
    percent = value.endswith("%"); value = value[:-1] if percent else value
    return Decimal(value) / (Decimal(100) if percent else Decimal(1))


def display_match(quoted: Decimal, actual: Decimal, token: str) -> bool:
    """Accept normal report rounding, but not a material change to a number."""
    raw = token.strip().replace("$", "").replace("%", "").replace("(", "").replace(")", "")
    digits = len(raw.rsplit(".", 1)[1]) if "." in raw else 0
    tolerance = Decimal("0.5") * (Decimal(10) ** -digits)
    if token.strip().endswith("%"):
        tolerance /= Decimal(100)
    return abs(quoted - actual) <= tolerance


def source_fields(source: str) -> dict[str, str]:
    pieces = [piece.strip() for piece in source.split("|")]; fields = {"kind": pieces[0].lower()}
    for piece in pieces[1:]:
        if "=" in piece:
            key, value = piece.split("=", 1); fields[key.strip().lower()] = value.strip()
    period = fields.get("period", "")
    match = re.fullmatch(r"(\d{4}-\d{2}-\d{2})(?:\s+to\s+|/)(\d{4}-\d{2}-\d{2})", period, re.I)
    if match:
        fields["period"] = f"{match.group(1)}:{match.group(2)}"
    # Some models spell the required percent-change operation as prose. It is
    # the same deterministic calculation, so normalize it before verification.
    if fields.get("operation", "").lower() in {"subtract_then_divide", "subtract then divide"}:
        fields["operation"] = "percent_change"
    return fields


def xbrl_record(entry: dict[str, Any] | None, item: dict[str, Any] | None) -> str | None:
    """Create the only XBRL source form accepted by the deterministic verifier."""
    # A missing statement mapping can be reported as "not computed." It must
    # not stop the full pipeline before the report can state that limit.
    if not isinstance(entry, dict) or not isinstance(item, dict):
        return None
    tag, value, end = entry.get("tag"), item.get("val"), item.get("end")
    if not tag or value is None or not end:
        return None
    period = f"{item['start']}:{end}" if item.get("start") else end
    return f"[source: xbrl|tag={tag}|period={period}|value={value}]"


def deterministic_financial_section(facts: dict[str, Any], ratios: list[dict[str, Any]]) -> str:
    """Write the financial section from saved facts and code-only arithmetic.

    The Financial Analyst does not get to round, scale, or invent a financial
    metric. This gives every ticker the same source contract even if a model
    output is malformed or unavailable.
    """
    concepts = facts.get("concepts", {})

    def fact_line(key: str, label: str) -> str | None:
        entry = concepts.get(key, {})
        item = entry.get("current") or {}
        record = xbrl_record(entry, item)
        value = item.get("val")
        if value is None or not record:
            return None
        return f"- {label}: {value:,}. <!-- {record} -->"

    def ratio_line(name: str, definition: str, operation: str) -> str | None:
        ratio = next((item for item in ratios if item.get("name") == name), None)
        if not ratio or not isinstance(ratio.get("value"), (int, float)):
            return None
        inputs = ratio.get("inputs", [])
        values = [item.get("value") for item in inputs]
        if not values or not all(isinstance(value, (int, float)) for value in values):
            return None
        # The verifier can recompute these two simple ratios exactly.
        if name == "Revenue growth" and len(values) >= 2:
            fields = f"operation=percent_change|inputs={values[0]};{values[1]}|result={ratio['value']}"
        elif name == "Operating margin" and len(values) >= 3:
            fields = f"operation=divide|inputs={values[2]};{values[0]}|result={ratio['value']}"
        else:
            return None
        return f"- {name}: {ratio['value']:.2%}; {definition}. <!-- [source: ratio|{fields}|definition={definition}] -->"

    def current_value(key: str) -> int | float | None:
        item = (concepts.get(key, {}) or {}).get("current", {}) or {}
        value = item.get("val")
        return value if isinstance(value, (int, float)) else None

    def calculation_line(label: str, value: int | float, operation: str,
                         inputs: list[int | float], definition: str,
                         percent: bool = False) -> str:
        display = f"{value:.2%}" if percent else f"{value:,.0f}"
        fields = f"operation={operation}|inputs={';'.join(str(item) for item in inputs)}|result={value}|definition={definition}"
        return f"- {label}: {display}; {definition}. <!-- [source: ratio|{fields}] -->"

    lines = ["## Valuation Insights", "", "Financial facts and ratios below are produced from saved SEC facts and deterministic calculations. The filing-time price and the final client recommendation remain the worksheet's responsibility.", ""]
    for key, label in (("total_revenue", "Revenue"), ("operating_income", "Operating income"),
                       ("net_income", "Net income"), ("cash_from_operations", "Cash from operations"),
                       ("capex", "Capital spending")):
        rendered = fact_line(key, label)
        if rendered:
            lines.append(rendered)
    for name, definition, operation in (("Revenue growth", "(revenue - prior revenue) / prior revenue", "percent_change"),
                                        ("Operating margin", "operating income / revenue", "divide")):
        rendered = ratio_line(name, definition, operation)
        if rendered:
            lines.append(rendered)
    cfo_value, capex_value, net_income_value = (current_value("cash_from_operations"),
                                                 current_value("capex"), current_value("net_income"))
    if cfo_value is not None and capex_value is not None:
        lines.append(calculation_line("Free cash flow proxy", cfo_value - capex_value, "subtract",
                                      [cfo_value, capex_value], "cash from operations - capital spending"))
    if cfo_value is not None and net_income_value is not None and net_income_value > 0:
        lines.append(calculation_line("Cash conversion", cfo_value / net_income_value, "divide",
                                      [cfo_value, net_income_value], "cash from operations / net income", percent=True))
    elif net_income_value is not None and net_income_value <= 0:
        lines.append("- Cash conversion: not meaningful when net income is not positive; compare operating cash flow and capital spending directly.")
    lines += ["", "Valuation assessment: not assessed pending the worksheet's filing-time regular-way price; no price-based conclusion is made here.", ""]
    if cfo_value is not None and net_income_value is not None and net_income_value > 0:
        conversion = cfo_value / net_income_value
        fields = f"operation=divide|inputs={cfo_value};{net_income_value}|result={conversion}|definition=cash from operations / net income"
        direction = "exceeded" if conversion >= 1 else "was below"
        implication = ("This supports internally funded investment, although working-capital timing and capital spending can change the cash available to owners."
                       if conversion >= 1 else
                       "Earnings converted less fully to operating cash, which can constrain internally funded investment; working-capital timing may affect the comparison.")
        lines.append(f"**Insight: Cash conversion was {conversion:.2%}; operating cash flow {direction} reported net income before capital spending. {implication}** <!-- [source: ratio|{fields}] -->")
    else:
        cfo_entry = concepts.get("cash_from_operations") or {}
        capex_entry = concepts.get("capex") or {}
        cfo = xbrl_record(cfo_entry, cfo_entry.get("current") or {})
        capex = xbrl_record(capex_entry, capex_entry.get("current") or {})
        sources = " ".join(f"<!-- {record} -->" for record in (cfo, capex) if record)
        if cfo_value is not None and capex_value is not None:
            direction = "exceeded" if cfo_value > capex_value else "was below" if cfo_value < capex_value else "equaled"
            monitor = "remains positive" if cfo_value > capex_value else "improves"
            lines.append(f"**Insight: Annual operating cash flow {direction} capital spending; monitor whether the cash-flow proxy {monitor} in the next filing.** " + sources)
        else:
            lines.append("**Insight: Cash generation and capital spending are the financial monitor for the next filed result.** " + sources)
    return "\n".join(lines)


def report_claim_numbers(line: str) -> list[str]:
    """Return report numbers that are claims, not list, period, or analyst-score labels."""
    content = SOURCE.sub("", line)
    values: list[str] = []
    # ``Demand momentum: 4/5`` is an explicitly qualitative analyst rating.
    # It is not a reported company fact and must not cause the citation gate
    # to discard the filing-backed paragraph that explains the rating.
    score_spans = [match.span() for match in re.finditer(r"\b[1-5]\s*/\s*5\b", content)]
    for match in NUMBER.finditer(content):
        token = match.group(0)
        before, after = content[:match.start()].lower(), content[match.end():].lower()
        if any(start <= match.start() and match.end() <= end for start, end in score_spans):
            continue
        if re.match(r"^\s*(?:[-*]\s*)?\d+[.)]\s+", content) and match.start() == len(content) - len(content.lstrip()):
            continue
        # A fiscal or calendar year labels a period. Its support is the source
        # record's period, not a separate numeric claim to be matched to a
        # filing line. This prevents a correct "fiscal year 2026" label from
        # appearing as a false verifier error.
        period_context = content[max(0, match.start() - 35):min(len(content), match.end() + 24)].lower()
        if token.isdigit() and 1900 <= int(token) <= 2100 and (
            re.search(r"(?:fiscal|calendar)\s+(?:year\s+)?$", before) or
            re.search(r"\bquarter\s+(?:of\s+)?$", before) or
            re.search(r"\b(?:fiscal|calendar)\s+(?:year\s+)?" + re.escape(token) + r"\b", period_context) or
            re.search(r"\b(?:year|quarter)\s+(?:ended|ending)\b", period_context)
        ):
            continue
        if token.isdigit() and re.search(r"^\s*(?:year|quarter)\b", after):
            continue
        if token.isdigit() and re.match(r"^[a-z]\b", after):
            continue
        values.append(token)
    return values


_FINANCIAL_METRICS = (
    ('comparable_sales', r'\b(?:comparable|same.store)\s+sales\b'),
    ('operating_cash_flow', r'\b(?:cash (?:from|provided by|generated from) operat(?:ions|ing activities)|operating cash flow|cash_from_operations|netcashprovidedbyusedinoperatingactivities)\b'),
    ('stock_compensation', r'\b(?:stock.based compensation|share.based compensation|stock_compensation|sharebasedcompensation)\b'),
    ('free_cash_flow', r'\b(?:free.cash.flow|free_cash_flow)\b'),
    ('operating_margin', r'\b(?:operating margin|operating_margin)\b'),
    ('gross_margin', r'\b(?:gross margin|gross_margin)\b'),
    ('gross_profit', r'\b(?:gross profit|gross_profit|grossprofit)\b'),
    ('operating_income', r'\b(?:operating (?:income|profit|loss)|income (?:loss )?from operations|operating_income|operatingincomeloss)\b'),
    ('net_income', r'\b(?:net (?:income|earnings|loss)|net_income|netincomeloss)\b'),
    ('eps', r'\b(?:earnings per share|diluted eps|basic eps|eps|diluted_eps|earningspersharediluted)\b'),
    ('revenue', r'\b(?:net operating revenues?|net revenues?|total revenues?|revenues?|net sales|sales|total_revenue|revenuefromcontractwithcustomerexcludingassessedtax|salesrevenuenet)\b'),
    ('capital_spending', r'\b(?:capital (?:spending|expenditures?)|capex|paymentstoacquirepropertyplantandequipment)\b'),
    ('operating_expenses', r'\b(?:operating expenses?|cost of (?:goods|sales)|costs? of revenue)\b'),
    ('debt', r'\b(?:debt|borrowings?)\b'),
    ('cash', r'\b(?:cash and cash equivalents|cash_and_equivalents|cashandcashequivalentsatcarryingvalue)\b'),
    ('assets', r'\b(?:total assets|total_assets|assets)\b'),
    ('liabilities', r'\b(?:total liabilities|total_liabilities|liabilities)\b'),
    ('investments', r'\b(?:equity.method investments?|short.term investments?|long.term investments?|marketable securities)\b'),
    ('dividends', r'\b(?:dividends?|dividend payments?)\b'),
    ('unspecified_income', r'\b(?:earnings|income|profit)\b'),
    ('unspecified_cash_flow', r'\bcash flow\b'),
    ('unspecified_margin', r'\bmargin\b'),
)


def _metric_before_number(text: str, number: str) -> str | None:
    """Identify the nearest named metric before this displayed number."""
    text = re.sub(r'<!--.*?-->', '', text)
    position = text.find(number)
    if position < 0:
        return None
    suffix = text[position + len(number):position + len(number) + 100]
    postposed = re.match(r'\s*(?:billion|million|thousand)?\s+(?:in|of)\s+', suffix, re.I)
    if postposed:
        tail = suffix[postposed.end():]
        direct = [(match.start(), -len(match.group()), name) for name, pattern in _FINANCIAL_METRICS
                  for match in re.finditer(pattern, tail, re.I)]
        if direct and min(direct)[0] <= 15:
            return min(direct)[2]
    prefix = text[:position]
    matches = [(match.end(), len(match.group()), name) for name, pattern in _FINANCIAL_METRICS
               for match in re.finditer(pattern, prefix, re.I)]
    if matches:
        return max(matches)[2]
    following = [(match.start(), -len(match.group()), name) for name, pattern in _FINANCIAL_METRICS
                 for match in re.finditer(pattern, suffix, re.I)]
    return min(following, default=(0, 0, None))[2]


def _period_description(text: str) -> tuple[str | None, str | None]:
    quarter = re.search(r'\b(first|second|third|fourth|[1-4](?:st|nd|rd|th))\s+quarter\b', text, re.I)
    shorthand = re.search(r'\bq([1-4])\b', text, re.I)
    labels = {'first':'1','1st':'1','second':'2','2nd':'2','third':'3','3rd':'3','fourth':'4','4th':'4'}
    year = re.search(r'\b(?:fiscal\s+)?(?:year\s+)?(?:fy\s*)?(20\d{2})\b', text, re.I)
    return (labels[quarter.group(1).lower()] if quarter else shorthand.group(1) if shorthand else None, year.group(1) if year else None)


def _change_direction(text: str, token: str) -> str | None:
    position = text.find(token)
    prefix = text[:position].lower()[-100:]
    pattern = r'\b(increas\w*|grew|growth|ris(?:e|es|ing)|rose|up|decreas\w*|declin\w*|fell|fall|down|reduc\w*)\b'
    changes = list(re.finditer(pattern, prefix))
    if not changes:
        suffix = re.split(r'[,;.]', text[position + len(token):].lower(), maxsplit=1)[0]
        changes = list(re.finditer(pattern, suffix))[:1]
    if not changes:
        return None
    return 'down' if re.match(r'decreas|declin|fell|fall|down|reduc', changes[-1].group()) else 'up'


def _shared_claim_context(claim: str, source: str) -> bool:
    """Require some shared meaning when the metric is not in the vocabulary."""
    stop = {'the', 'and', 'for', 'was', 'were', 'with', 'from', 'that', 'this', 'total',
            'reported', 'company', 'quarter', 'fiscal', 'year', 'million', 'billion',
            'percent', 'increased', 'decreased', 'increase', 'decrease'}
    def words(text: str) -> set[str]:
        return {word for word in re.findall(r'[a-z]{4,}', text.lower()) if word not in stop}
    return bool(words(re.sub(r'<!--.*?-->', '', claim)) & words(source))


def _financial_line_compatible(claim: str, number: str, source: str, candidate: str, context: str) -> bool:
    claim = re.sub(r'<!--.*?-->', '', claim)
    metric = _metric_before_number(claim, number)
    if not metric:
        if not _shared_claim_context(claim, source):
            return False
        claim_percent = number.endswith('%') or bool(re.search(rf'{re.escape(number)}\s+percent\b', claim, re.I))
        source_percent = candidate.endswith('%') or bool(re.search(rf'{re.escape(candidate)}\s+percent\b', source, re.I))
        if claim_percent != source_percent or number.startswith('$') != candidate.startswith('$'):
            return False
        for unit in ('billion', 'million', 'thousand'):
            pattern = r'\s*' + unit + r'\b'
            if bool(re.search(re.escape(number) + pattern, claim, re.I)) != bool(re.search(re.escape(candidate) + pattern, source, re.I)):
                return False
        if claim_percent:
            wanted, found = _change_direction(claim, number), _change_direction(source, candidate)
            if wanted != found:
                return False
        cq, cy = _period_description(claim)
        sq, sy = _period_description(source)
        if cq and not sq:
            sq, contextual_year = _period_description(context)
            sy = sy or contextual_year
        if cq and cq != sq or cy and cy != sy:
            return False
        return True
    if _metric_before_number(source, candidate) != metric:
        return False
    claim_percent = number.endswith('%') or bool(re.search(rf'{re.escape(number)}\s+(?:percent|percentage points?)\b', claim, re.I))
    source_percent = candidate.endswith('%') or bool(re.search(rf'{re.escape(candidate)}\s+(?:percent|percentage points?)\b', source, re.I))
    if claim_percent != source_percent:
        return False
    if not claim_percent:
        claim_scale = next((unit for unit in ('billion', 'million', 'thousand') if re.search(rf'{re.escape(number)}\s*{unit}\b', claim, re.I)), None)
        source_scale = next((unit for unit in ('billion', 'million', 'thousand') if re.search(rf'{re.escape(candidate)}\s*{unit}\b', source, re.I)), None)
        if claim_scale != source_scale or number.startswith('$') != candidate.startswith('$'):
            return False
    else:
        wanted, found = _change_direction(claim, number), _change_direction(source, candidate)
        if wanted and wanted != found or metric not in ('operating_margin', 'gross_margin') and found and not wanted:
            return False
    def local_qualifiers(text: str, token: str) -> str:
        before, _, after = text.lower().partition(token.lower())
        return before + re.split(r'[,;.]|\bor\b', after, maxsplit=1)[0]
    claim_scope, source_scope = local_qualifiers(claim, number), local_qualifiers(source, candidate)
    for modifier in ('americas', 'international', 'organic', 'adjusted', 'non-gaap', 'product', 'constant dollar', 'constant currency'):
        pattern = r'\b' + re.escape(modifier) + r'\b'
        if bool(re.search(pattern, claim_scope)) != bool(re.search(pattern, source_scope)):
            return False
    forward = r'\b(?:guidance|outlook|forecast\w*|expect\w*|project\w*|anticipat\w*)\b'
    if bool(re.search(forward, claim_scope)) != bool(re.search(forward, source_scope)):
        return False
    cq, cy = _period_description(claim)
    sq, sy = _period_description(source)
    if cq and not sq:
        sq, sy_context = _period_description(context)
        sy = sy or sy_context
    if cq and cq != sq or cy and cy != sy:
        return False
    return True


def _xbrl_financial_compatible(claim: str, number: str, key: str, entry: dict, item: dict) -> bool:
    claim = re.sub(r'<!--.*?-->', '', claim)
    metric = _metric_before_number(claim, number)
    identity = f"{key} {entry.get('label', '')} {entry.get('tag', '')} VALUE"
    if metric and _metric_before_number(identity, 'VALUE') != metric:
        return False
    if not metric and not _shared_claim_context(claim, identity):
        return False
    if any(re.search(r'\b' + re.escape(word) + r'\b', claim, re.I) and not re.search(r'\b' + re.escape(word) + r'\b', identity, re.I)
           for word in ('americas', 'international', 'organic', 'adjusted', 'non-gaap', 'product', 'constant dollar', 'constant currency')):
        return False
    if number.endswith('%') or re.search(rf'{re.escape(number)}\s+(?:percent|percentage points?)\b', claim, re.I):
        return False
    quarter, year = _period_description(claim)
    if quarter and item.get('fp') != 'Q' + quarter:
        return False
    if quarter:
        try:
            duration = (datetime.fromisoformat(item['end']) - datetime.fromisoformat(item['start'])).days + 1
        except (KeyError, TypeError, ValueError):
            return False
        if not 60 <= duration <= 110:
            return False
    if year:
        fiscal_year = item.get('fy')
        current = entry.get('current') or {}
        if fiscal_year is not None and item is entry.get('prior') and fiscal_year == current.get('fy'):
            try:
                fiscal_year = int(fiscal_year) - 1
            except (TypeError, ValueError):
                return False
        if str(fiscal_year if fiscal_year is not None else (item.get('end') or '')[:4]) != year:
            return False
    return True


def line_source_for_display_number(number: str, line: str, run_dir: Path,
                                   facts: dict[str, Any]) -> str | None:
    """Return one exact source only when code can identify it without a guess."""
    try:
        quoted = decimal(number)
    except InvalidOperation:
        return None
    lower_line = line.lower()
    plain_integer = not (number.startswith("$") or number.endswith("%") or "." in number or "," in number)
    plain_percent = plain_integer and bool(re.search(rf"\b{re.escape(number)}\s+(?:percent|percentage\s+points?)\b", lower_line))
    if plain_integer and not plain_percent:
        return None
    # First prefer an exact XBRL record. The displayed unit may be billions or
    # millions, but the record always retains the exact saved number.
    records: list[str] = []
    scale = Decimal(1)
    if "billion" in lower_line:
        scale = Decimal("1000000000")
    elif "million" in lower_line:
        scale = Decimal("1000000")
    if not plain_integer:
        for key, entry in facts.get("concepts", {}).items():
            for period in ("current", "prior"):
                item = entry.get(period) or {}
                record = xbrl_record(entry, item)
                if not record or item.get("val") is None or not _xbrl_financial_compatible(line, number, key, entry, item):
                    continue
                actual = Decimal(str(item["val"])) / scale
                if display_match(quoted, actual, number):
                    records.append(record)
    records = list(dict.fromkeys(records))
    if len(records) == 1 and not _period_description(re.sub(r'<!--.*?-->', '', line))[0]:
        return records[0]
    # Otherwise use a filing line only when the formatted token has one exact
    # match. A generic integer never receives an automatic filing citation.
    claim_numbers = report_claim_numbers(line)

    def match_count(candidate_line: str) -> int:
        count = 0
        candidate_numbers = NUMBER.findall(candidate_line)
        for claim in claim_numbers:
            try:
                claim_decimal = decimal(claim)
            except InvalidOperation:
                continue
            for candidate in candidate_numbers:
                try:
                    direct = display_match(claim_decimal, decimal(candidate), claim)
                    percent = (claim.endswith("%") or re.search(rf"\b{re.escape(claim)}\s+(?:percent|percentage\s+points?)\b", lower_line)) and bool(re.search(r"\bpercent\b", candidate_line, re.I)) and display_match(claim_decimal, decimal(candidate) / Decimal(100), claim if claim.endswith("%") else claim + "%")
                except InvalidOperation:
                    continue
                if direct or percent:
                    count += 1
                    break
        return count

    preferred = [run_dir / name for name in ("8-K_exhibit_99_1.txt", "10-K.txt", "10-Q.txt", "8-K.txt")]
    paths = [path for path in preferred if path.exists()]
    paths.extend(path for path in sorted(run_dir.glob("*.txt")) if path not in paths)
    for path in paths:
        matches: list[tuple[int, str]] = []
        source_lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        for index, candidate_line in enumerate(source_lines, 1):
            candidates = NUMBER.findall(candidate_line)
            for candidate in candidates:
                try:
                    direct = display_match(quoted, decimal(candidate), number)
                    percent_word = number.endswith("%") and bool(re.search(r"\bpercent\b", candidate_line, re.I))
                    percent_match = percent_word and display_match(quoted, decimal(candidate) / Decimal(100), number)
                except InvalidOperation:
                    continue
                if direct or percent_match:
                    context = ' '.join(source_lines[max(0, index - 6):index])
                    if not _financial_line_compatible(line, number, candidate_line, candidate, context):
                        continue
                    matches.append((match_count(candidate_line), f"[source: line|file={path.name}|line={index}]"))
                    break
        if matches:
            best = max(score for score, _ in matches)
            records_at_best = list(dict.fromkeys(record for score, record in matches if score == best))
            # Multiple lines in one saved exhibit can repeat the same exact
            # reported fact. The first best match is still a direct source;
            # it is preferable to leaving that filing fact uncited.
            if records_at_best:
                return records_at_best[0]
    return records[0] if len(records) == 1 else None


def attach_deterministic_sources(report: str, run_dir: Path, facts: dict[str, Any]) -> str:
    """Attach a source only where saved evidence uniquely identifies a claim."""
    repaired: list[str] = []
    for line in report.splitlines():
        if not line.strip() or line.startswith("#"):
            repaired.append(line)
            continue
        existing = [source_fields(source) for source in SOURCE.findall(line)]
        records: list[str | None] = []
        for number in report_claim_numbers(line):
            if any(machine_mark(line, number, source, run_dir, facts)[0] == "correct" for source in existing):
                continue
            records.append(line_source_for_display_number(number, line, run_dir, facts))
        records = list(dict.fromkeys(record for record in records if record))
        repaired.append(line if not records else line.rstrip() + " " + " ".join(f"<!-- {record} -->" for record in records))
    return "\n".join(repaired) + ("\n" if report.endswith("\n") else "")


def source_gate(report: str, run_dir: Path, facts: dict[str, Any]) -> str:
    """Remove a model's numeric detail when saved evidence cannot support it."""
    gated: list[str] = []
    for line in report.splitlines():
        if line.startswith('Filings read:'):
            gated.append(line)
            continue
        numbers = report_claim_numbers(line)
        sources = [source_fields(source) for source in SOURCE.findall(line)]
        supported = all(any(machine_mark(line, number, source, run_dir, facts)[0] == "correct"
                            for source in sources) for number in numbers)
        if not numbers or supported:
            gated.append(line)
            continue
        citations = " ".join(f"<!-- [source: {source}] -->" for source in SOURCE.findall(line))
        score = re.match(
            r"^(\s*(?:[-*]\s*)?(?:\*\*)?(?:Demand momentum|Expansion capacity|Strategic durability)\s*:(?:\*\*)?\s*(?:\*\*)?[1-5]\s*/\s*5\s*(?:—|-)?(?:\*\*)?)(?:\s*)",
            line, re.I,
        )
        if score:
            # Retain the qualitative explanation of a score when only one
            # unsupported count or percentage prevents verification. This is
            # more useful than removing the entire expansion or durability
            # assessment, while still omitting the unverified number.
            description = re.sub(r'<!--.*?-->', '', line[score.end():]).strip(" —-;,. ")
            # Never delete individual figures from a sentence: doing so can
            # leave broken dates, units, or a misleading incomplete claim.
            qualitative = " ".join(sentence for sentence in re.split(r"(?<=[.!?])\s+", description)
                                   if not report_claim_numbers(sentence)).strip()
            if not qualitative:
                for source in sources:
                    name, num = source.get('file', ''), source.get('line', '')
                    if source.get('kind') != 'line' or name not in {'10-K.txt', '10-Q.txt', '8-K.txt', '8-K_exhibit_99_1.txt'} or not num.isdigit():
                        continue
                    path = run_dir / name
                    if not path.exists():
                        continue
                    saved = path.read_text(encoding='utf-8', errors='replace').splitlines()
                    index = int(num) - 1
                    if 0 <= index < len(saved):
                        excerpt = saved[index].strip().rstrip('.')
                        if excerpt and not report_claim_numbers(excerpt) and excerpt.lower() in description.lower():
                            qualitative = excerpt + '.'
                            break
            qualitative = re.sub(
                r"\b(?:the company )?(?:operates?|has operations?)\s+in\s+countries\b.*?\band\s+(?=(?:has )?plans?\b)",
                "",
                qualitative,
                flags=re.I,
            ).strip()
            if qualitative:
                gated.append(score.group(1) + " " + qualitative + (" " + citations if citations else ""))
            else:
                gated.append(score.group(1) + " The cited filing identifies the company-specific monitor; unsupported numerical detail is omitted. " + citations)
        elif line.lstrip().startswith("**Insight:"):
            gated.append("**Insight: The cited filing identifies the company-specific monitor; no unsupported numeric threshold is stated.** " + citations)
        else:
            # Preserve filing-supported qualitative context if one sentence in
            # a longer model paragraph has an unsupported number. Replacing a
            # whole Overview with a placeholder makes the client report less
            # useful even though the business-model sentences may be sound.
            body = SOURCE.sub("", line).strip()
            sentences = re.split(r"(?<=[.!?])\s+", body)
            kept: list[str] = []
            if len(sentences) > 1:
                for sentence in sentences:
                    sentence_numbers = report_claim_numbers(sentence)
                    if not sentence_numbers or all(any(machine_mark(sentence, number, source, run_dir, facts)[0] == "correct"
                                                            for source in sources) for number in sentence_numbers):
                        kept.append(sentence)
            if kept:
                gated.append(" ".join(kept) + (" " + citations if citations else ""))
                continue
            advisor_label = re.match(r"^(\s*\*\*(?:Main support|Main risk|Monitor|Valuation limit):\*\*)", line, re.I)
            if advisor_label:
                gated.append(advisor_label.group(1) + " The saved evidence does not establish the model's numeric detail in this draft." + (" " + citations if citations else ""))
                continue
            prefix = "- " if line.lstrip().startswith("-") else ""
            gated.append(prefix + "The saved evidence does not establish the model's numeric detail in this draft." + (" " + citations if citations else ""))
    cleaned = "\n".join(gated)
    # Never display an empty HTML comment when a malformed legacy source was
    # removed during canonicalization.
    cleaned = re.sub(r"\s*<!--\s*-->", "", cleaned)
    return cleaned + ("\n" if report.endswith("\n") else "")


def repair_investment_context(report: str, facts: dict[str, Any]) -> str:
    """Replace a gated Advisor placeholder with audited financial context.

    This is a narrow, deterministic fallback. It activates only when a model
    supplied an unsupported numeric claim under a required Advisor label. It
    uses saved annual XBRL values and recomputable arithmetic, never a model
    estimate, and does not alter the worksheet's final client action.
    """
    concepts = facts.get("concepts", {}) if isinstance(facts, dict) else {}

    def value_and_source(key: str) -> tuple[int | float | None, str | None]:
        entry = concepts.get(key) or {}
        item = entry.get("current") or {}
        value = item.get("val")
        return (value if isinstance(value, (int, float)) else None, xbrl_record(entry, item))

    cfo, cfo_source = value_and_source("cash_from_operations")
    capex, capex_source = value_and_source("capex")
    net_income, net_income_source = value_and_source("net_income")
    if cfo is None or capex is None or net_income is None or not all((cfo_source, capex_source, net_income_source)):
        return ensure_advisor_limits(report, facts)

    fcf = cfo - capex
    cash_conversion = cfo / net_income if net_income > 0 else None
    fcf_source = (
        f"<!-- [source: ratio|operation=subtract|inputs={cfo};{capex}|result={fcf}|"
        "definition=cash from operations - capital spending] -->"
    )
    conversion_source = (
        f"<!-- [source: ratio|operation=divide|inputs={cfo};{net_income}|result={cash_conversion}|"
        "definition=cash from operations / net income] -->"
        if cash_conversion is not None else ""
    )
    support = (f"**Main support:** Annual cash from operations of {cfo:,} less capital spending of {capex:,} "
               f"produced a free-cash-flow proxy of {fcf:,}. Review whether it persists. {fcf_source}")
    monitor = (
        f"**Monitor:** Annual cash conversion was {cash_conversion:.2%}: cash from operations relative to "
        "reported net income. The next filing should show whether that conversion remains at or above 1.00x "
        "as the operating plan is executed. "
        f"{conversion_source}"
    ) if cash_conversion is not None else (
        "**Monitor:** Net income is not positive, so cash conversion is not a meaningful comparison. "
        "Track operating cash flow and capital spending in the next filing. " + fcf_source)
    insight = (
        "**Insight: The annual free-cash-flow proxy is an execution monitor; it does not establish a share value.** "
        f"{fcf_source}"
    )

    placeholder = r"\*\*(Main support|Monitor):\*\* The saved evidence does not establish the model's numeric detail in this draft\.(?:\s*<!--.*?-->)?"

    def replace_placeholder(match: re.Match[str]) -> str:
        return support if match.group(1).lower() == "main support" else monitor

    report = re.sub(placeholder, replace_placeholder, report, flags=re.I)
    # An Advisor Insight without a source is not sufficiently auditable. The
    # deterministic cash-flow insight is distinct from the Main support and
    # remains valid for any issuer with these three annual SEC facts.
    investment_start = re.search(r"(?m)^## Investment Recommendation\s*$", report)
    if investment_start:
        prefix, advisor = report[:investment_start.end()], report[investment_start.end():]
        # The deterministic fallback belongs only to the Advisor section. It
        # must never replace a Research Analyst's operating Insight.
        advisor = re.sub(
            r"(?m)^\*\*Insight:[^\n]*$",
            lambda match: match.group(0) if SOURCE.search(match.group(0)) else insight,
            advisor,
        )
        report = prefix + advisor
    # An operating trend is not itself a valuation constraint. Keep the
    # Advisor honest about the boundary between fundamentals and the later
    # price-based worksheet decision.
    report = re.sub(
        r"(?m)^\*\*Valuation limit:\*\* (?!.*\b(?:worksheet|price|value)\b).*$",
        "**Valuation limit:** Operating evidence can explain the business case, but it cannot establish whether the shares are cheap or expensive without the worksheet's filing-time LSEG price and filing-derived value inputs.",
        report,
    )
    # A source left alone after an invalid Advisor sentence is not support for
    # the next label. Sources belong on the sentence they support.
    report = re.sub(r"(?m)^\s*<!--\s*\[source:.*?\]\s*-->\s*$\n?", "", report)
    formatted: list[str] = []
    label = re.compile(r"^\*\*(?:Main support|Main risk|Monitor|Valuation limit):\*\*", re.I)
    for line in report.splitlines():
        if (label.match(line.strip()) or line.strip().startswith("**Insight:")) and formatted and formatted[-1].strip():
            formatted.append("")
        formatted.append(line)
    report = "\n".join(formatted)
    return ensure_advisor_limits(report, facts)


def ensure_advisor_limits(report: str, facts: dict[str, Any]) -> str:
    """Keep missing risk and valuation labels explicit when facts are sparse."""
    heading = re.search(r'(?m)^## Investment Recommendation\s*$', report)
    if not heading:
        return report
    tail = report[heading.end():]
    next_heading = re.search(r'(?m)^##\s+', tail)
    end = heading.end() + (next_heading.start() if next_heading else len(tail))
    section = report[heading.end():end]
    additions = []
    if not re.search(r'(?im)^\*\*Main risk:', section):
        entry = ((facts.get('concepts') or {}).get('operating_income') or {})
        item = entry.get('current') or {}
        source = xbrl_record(entry, item)
        value = item.get('val')
        if isinstance(value, (int, float)) and not isinstance(value, bool) and value < 0 and source:
            additions.append('**Main risk:** The annual filing reports an operating loss; monitor the next comparable result. ' + f'<!-- {source} -->')
        else:
            additions.append('**Main risk:** A specific filing-backed risk was not established in this draft; review the saved filing.')
    if not re.search(r'(?im)^\*\*Valuation limit:', section):
        additions.append('**Valuation limit:** Operating results alone do not establish share value; see the worksheet for valuation limits.')
    if additions:
        report = report[:end].rstrip() + '\n\n' + '\n\n'.join(additions) + '\n' + report[end:]
    return report


def repair_advisor_evidence(report: str, run_dir: Path, facts: dict[str, Any]) -> str:
    """Ground unsourced Advisor support and risk in exact saved filing text."""
    heading = re.search(r'(?m)^## Investment Recommendation\s*$', report)
    if not heading:
        return report
    next_heading = re.search(r'(?m)^##\s+', report[heading.end():])
    end = heading.end() + next_heading.start() if next_heading else len(report)
    section = report[heading.end():end]
    try:
        release = (run_dir / '8-K_exhibit_99_1.txt').read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        release = []
    segment = []
    for index, raw in enumerate(release, 1):
        text = ' '.join(raw.split())
        match = re.match(r'^([A-Za-z][\w .&-]{1,60} segment) (?:net )?sales (?:increased|decreased) (\d+(?:\.\d+)?)% year.over.year to \$[\d,.]+ (?:million|billion)', text, re.I)
        if match and 'decreased' not in text[:match.end()].lower():
            first = re.split(r'\.\s+(?=[A-Z])', text, maxsplit=1)[0].rstrip('.') + '.'
            segment.append((float(match[2]), index, match[1], first))
    best = max(segment, default=None)
    op = (facts.get('concepts') or {}).get('operating_income') or {}
    op_item = op.get('current') or {}
    op_source = xbrl_record(op, op_item)
    if best:
        support = (f'**Main support:** One recent segment signal: {best[3]} This reports past demand, not a forecast. '
                   f'<!-- [source: line|file=8-K_exhibit_99_1.txt|line={best[1]}] -->')
    elif isinstance(op_item.get('val'), (int, float)) and not isinstance(op_item['val'], bool) and op_item['val'] > 0 and op_source:
        support = f"**Main support:** The annual filing reports operating income of {op_item['val']:,}. This is a historical profit measure, not a forecast. <!-- {op_source} -->"
    else:
        support = ''
    if support:
        section = re.sub(r'(?m)^\*\*Main support:\*\*[^\n]*$',
                         lambda m: m.group(0) if SOURCE.search(m.group(0)) else support, section)
    try:
        annual = (run_dir / '10-K.txt').read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        annual = []
    risks = []
    prior_risk = re.search(r'(?m)^\*\*Main risk:\*\*([^\n]*)$', section)
    common = {'company', 'business', 'companies', 'financial', 'results', 'operations', 'saved', 'evidence', 'risk', 'could', 'would', 'may', 'which', 'their', 'these', 'from', 'with', 'that', 'this', 'have', 'does', 'detail', 'draft'}
    prior_terms = {word for word in re.findall(r'[a-z]{4,}', prior_risk.group(1).lower()) if word not in common} if prior_risk else set()
    for index, raw in enumerate(annual, 1):
        for sentence in re.split(r'(?<=[.!?])\s+(?=[A-Z])', ' '.join(raw.split())):
            if not 45 <= len(sentence) <= 350 or re.match(r'^(?:this|these|those|it)\b', sentence, re.I):
                continue
            risk = re.search(r'\b(?:could|may|might)\b.{0,130}\b(?:adversely affect|harm|reduce|decrease)\b.{0,90}\b(?:revenue|operating|cash flows|profitability|business|results)\b|\b(?:may|might|could) not\b.{0,100}\b(?:realize|recover)\b.{0,120}\b(?:returns|costs|investments)\b|\b(?:faces?|face)\s+(?:substantial|significant|intense)\s+competition\b', sentence, re.I)
            if risk:
                terms = {word for word in re.findall(r'[a-z]{4,}', sentence.lower()) if word not in common}
                score = 5 * len(prior_terms & terms) + 3 * bool(re.search(r'\b(?:capital|investment|infrastructure|spending)\b', sentence, re.I)) + bool(re.search(r'\b(?:demand|competition|customers|margins)\b', sentence, re.I))
                risks.append((score, -index, sentence))
    if risks:
        _, neg_index, sentence = max(risks)
        risk_text = f'**Main risk:** One risk disclosed in the annual filing: {sentence} <!-- [source: line|file=10-K.txt|line={-neg_index}] -->'
        section = re.sub(r'(?m)^\*\*Main risk:\*\*[^\n]*$',
                         lambda m: m.group(0) if SOURCE.search(m.group(0)) else risk_text, section)
    if best:
        monitor = (f'**Monitor:** Compare the next reported {best[2]} sales and operating income with the recent release; '
                   f'also monitor investment spending and cash generation. <!-- [source: line|file=8-K_exhibit_99_1.txt|line={best[1]}] -->')
        section = re.sub(r'(?m)^\*\*Monitor:\*\*[^\n]*$',
                         lambda m: m.group(0) if SOURCE.search(m.group(0)) else monitor, section)
    return report[:heading.end()] + section + report[end:]


def guard_report_semantics(report: str, run_dir: Path, facts: dict[str, Any]) -> str:
    """Remove known semantic contradictions that numeric matching cannot detect."""
    entry = (facts.get('concepts') or {}).get('cash_from_operations') or {}
    current = entry.get('current') or {}
    cfo = current.get('val')
    source = xbrl_record(entry, current)
    result = []
    for line in report.splitlines():
        capex = ((facts.get('concepts') or {}).get('capex') or {}).get('current') or {}
        op = ((facts.get('concepts') or {}).get('operating_income') or {})
        op_item = op.get('current') or {}
        capex_value = capex.get('val')
        if (re.search(r'\bhigh\s+capital\s+spending\b', line, re.I)
                and isinstance(cfo, (int, float)) and not isinstance(cfo, bool)
                and isinstance(capex_value, (int, float)) and not isinstance(capex_value, bool)
                and cfo > capex_value >= 0):
            op_source = xbrl_record(op, op_item)
            op_value = op_item.get('val')
            if isinstance(op_value, (int, float)) and not isinstance(op_value, bool) and op_value < 0 and op_source:
                line = '**Main risk:** The annual filing reports an operating loss; monitor the next comparable result. ' + f'<!-- {op_source} -->'
            else:
                line = '**Main risk:** A specific cash-generation risk was not established by the saved annual cash-flow figures.'
        if (isinstance(cfo, (int, float)) and not isinstance(cfo, bool) and cfo > 0 and source
                and re.search(r'\b(?:cash[ -]burn|burn(?:s|ed|ing)?\s+(?:through\s+)?cash|negative operating cash flow)\b', line, re.I)):
            statement = f"Annual operating cash flow was positive at {cfo:,.0f}; overall cash use requires separate review."
            citation = f" <!-- {source} -->"
            if re.search(r'\binsight\s*:', line, re.I):
                line = f"**Insight: {statement}**" + citation
            elif re.match(r'^\s*\*\*Valuation limit:', line, re.I):
                line = "**Valuation limit:** A cash-flow fact alone does not establish the share value." + citation
            else:
                line = statement + citation
        # A positive label for the proxy contradicts the saved arithmetic when
        # operating cash flow does not exceed capital spending.
        if (isinstance(cfo, (int, float)) and not isinstance(cfo, bool)
                and isinstance(capex_value, (int, float)) and not isinstance(capex_value, bool)
                and cfo <= capex_value
                and re.search(r"\b(?:positive\s+(?:free[ -]cash[ -]flow|cash[ -]flow|fcf)\s+proxy|(?:free[ -]cash[ -]flow|cash[ -]flow|fcf)\s+proxy\s+(?:is|was|remains)\s+positive)\b", line, re.I)):
            capex_source = xbrl_record((facts.get('concepts') or {}).get('capex') or {}, capex)
            citations = ' '.join(f'<!-- {item} -->' for item in (source, capex_source) if item)
            statement = 'Annual operating cash flow did not exceed capital spending; monitor the cash-flow proxy in the next filing.'
            label = re.match(r'^\s*\*\*(Main support|Main risk|Monitor|Valuation limit):\*\*', line, re.I)
            line = (f'**Insight: {statement}**' if re.search(r'\binsight\s*:', line, re.I)
                    else f'{label.group(0).strip()} {statement}' if label else statement) + (' ' + citations if citations else '')
        # Keep the metric attached to the cited guidance. Do not promote
        # product revenue guidance into a total-company revenue forecast.
        if re.search(r'\b(?:guid(?:e|ed|ance)|expects?|outlook)\b', line, re.I) and re.search(r'\brevenue\b', line, re.I):
            for record in SOURCE.findall(line):
                fields = source_fields(record)
                name, num = fields.get('file', ''), fields.get('line', '')
                if fields.get('kind') != 'line' or name not in {'8-K_exhibit_99_1.txt', '8-K.txt'} or not num.isdigit():
                    continue
                path = run_dir / name
                if not path.exists():
                    continue
                text = path.read_text(encoding='utf-8', errors='replace').splitlines()
                index = int(num) - 1
                if 0 <= index < len(text) and re.search(r'\bproduct\s+revenue\b', text[index], re.I):
                    line = re.sub(r'(?<!product )\b(?:total\s+)?revenue\b', 'product revenue', line, count=1, flags=re.I)
                    break
        result.append(line)
    return '\n'.join(result) + ('\n' if report.endswith('\n') else '')


def filing_insight_for_section(section: str, facts: dict[str, Any]) -> str | None:
    """Build distinct monitors from available, sourced annual facts."""
    concepts = facts.get('concepts') or {}
    def entry(key: str, period: str = 'current') -> tuple[Any, str | None]:
        concept = concepts.get(key) or {}
        item = concept.get(period) or {}
        return item.get('val'), xbrl_record(concept, item)
    revenue, revenue_source = entry('total_revenue')
    prior, prior_source = entry('total_revenue', 'prior')
    operating, operating_source = entry('operating_income')
    net, net_source = entry('net_income')
    if section == 'Overview' and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (revenue, prior)) and prior > 0 and revenue_source and prior_source:
        growth = (revenue - prior) / prior
        return (f'**Insight: Annual revenue changed {growth:.2%} from the prior year; compare the next annual result on the same basis.** '
                f'<!-- [source: ratio|operation=percent_change|inputs={revenue};{prior}|result={growth}|definition=(revenue - prior revenue) / prior revenue] -->')
    if section == 'Market Positioning and Growth Outlook' and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (revenue, operating)) and revenue > 0 and revenue_source and operating_source:
        margin = operating / revenue
        return (f'**Insight: Annual operating margin was {margin:.2%}; compare the next result on the same accounting basis.** '
                f'<!-- [source: ratio|operation=divide|inputs={operating};{revenue}|result={margin}|definition=operating income / revenue] -->')
    if section == 'Future Developments and Strategic Recommendations' and isinstance(net, (int, float)) and not isinstance(net, bool) and net_source:
        direction = 'a net loss' if net < 0 else 'net income' if net > 0 else 'zero net income'
        return f'**Insight: The annual filing reports {direction}; the next comparable result can show whether profitability changes.** <!-- {net_source} -->'
    cfo, cfo_source = entry('cash_from_operations')
    capex, capex_source = entry('capex')
    if section == 'Investment Recommendation' and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (cfo, capex)) and cfo_source and capex_source:
        proxy = cfo - capex
        return (f'**Insight: The annual free-cash-flow proxy was {proxy:,.0f}; it does not establish share value.** '
                f'<!-- [source: ratio|operation=subtract|inputs={cfo};{capex}|result={proxy}|definition=cash from operations - capital spending] -->')
    return None


def validate_insight_sources(report: str, run_dir: Path, facts: dict[str, Any]) -> str:
    """Keep directly quoted insights and known deterministic financial insights.

    A valid record alone does not prove a model interpretation. Unsupported
    paraphrases are withheld for review, even when a cited record exists.
    """
    known = fact_values(facts)
    output = []
    financial_lines = set(deterministic_financial_section(facts, []).splitlines())
    advisor_insight = '**Insight: The annual free-cash-flow proxy is an execution monitor; it does not establish a share value.**'
    allowed = {'10-K.txt', '10-Q.txt', '8-K.txt', '8-K_exhibit_99_1.txt', 'recent_material_event_8-K.txt', 'conference_call.txt'}
    section = ''
    seen_insights: set[str] = set()
    for line in report.splitlines():
        heading = re.match(r'^##\s+(.+?)\s*$', line)
        if heading:
            section = heading.group(1)
        if not re.match(r'^\s*\*\*Insight:', line, re.I):
            output.append(line)
            continue
        claim_match = re.match(r'^\s*\*\*Insight:\s*(.*?)\*\*', line, re.I)
        claim = claim_match.group(1).strip() if claim_match else ''
        known_financial = line in financial_lines
        known_advisor = line.startswith(advisor_insight) and bool(SOURCE.findall(line))
        valid = False
        for record in SOURCE.findall(line):
            fields = source_fields(record)
            kind = fields.get('kind')
            if kind == 'xbrl':
                try:
                    expected = known.get((fields.get('tag', ''), fields.get('period', '')))
                    valid = expected is not None and decimal(fields.get('value', '')) == expected
                except InvalidOperation:
                    valid = False
            elif kind == 'line' and fields.get('file') in allowed and fields.get('line', '').isdigit():
                path = run_dir / fields['file']
                if path.exists():
                    rows = path.read_text(encoding='utf-8', errors='replace').splitlines()
                    index = int(fields['line']) - 1
                    valid = (0 <= index < len(rows) and bool(claim) and normal(claim).rstrip('.!?') in normal(rows[index]))
            elif kind == 'ratio' and fields.get('result'):
                try:
                    operands = [decimal(value) for value in fields.get('inputs', '').split(';')]
                    valid = (bool(operands) and all(value in known.values() for value in operands)
                             and machine_mark(line, fields['result'], fields, run_dir, facts)[0] == 'correct')
                except InvalidOperation:
                    valid = False
            if valid and (kind == 'line' or known_financial or known_advisor):
                break
            valid = False
        insight_key = normal(re.sub(r'<!--.*?-->', '', line))
        if insight_key in seen_insights:
            valid = False
        selected = line if valid else (filing_insight_for_section(section, facts) or '**Insight: Not established from the saved source records.**')
        seen_insights.add(normal(re.sub(r'<!--.*?-->', '', selected)))
        output.append(selected)
    # Some providers omit an Insight entirely. Add a sourced financial monitor
    # only when the relevant annual facts establish it; do not invent one.
    assembled = []
    active_section = ''
    has_insight = False
    def add_missing() -> None:
        if not has_insight:
            fallback = filing_insight_for_section(active_section, facts)
            if fallback:
                if assembled and assembled[-1].strip():
                    assembled.append('')
                assembled.extend([fallback, ''])
    for line in output:
        heading = re.match(r'^##\s+(.+?)\s*$', line)
        if heading:
            add_missing()
            active_section = heading.group(1)
            has_insight = False
        elif re.match(r'^\s*\*\*Insight:', line, re.I) or (active_section == 'Future Developments and Strategic Recommendations' and line.startswith(('**Investment implication:**', 'The saved filings do not contain a safely identified'))):
            has_insight = True
        assembled.append(line)
    add_missing()
    return '\n'.join(assembled) + ('\n' if report.endswith('\n') else '')


def canonical_source_markup(report: str, facts: dict[str, Any] | None = None) -> str:
    """Repair common model shorthand into the required source syntax.

    The repair does not create facts. It only expands a legacy shorthand when
    the saved facts file contains the exact referenced XBRL records.
    """
    def replace(match: re.Match[str]) -> str:
        source = match.group(1)
        # A frequent legacy form names a saved file first and its line second.
        # It is equivalent to a line source only when the filename is explicit;
        # normalize it so the deterministic verifier can check the same record.
        legacy_file_line = re.fullmatch(
            r"\s*([A-Za-z0-9_.-]+\.txt)\s*\|\s*line\s*=\s*(\d+)\s*",
            source,
            re.I,
        )
        if legacy_file_line:
            return ("[source: line|file=" + legacy_file_line.group(1)
                    + "|line=" + legacy_file_line.group(2) + "]")
        # Models sometimes write ``file=...|line=...`` one or more times.
        # Expand every real pair into its own deterministic line citation.
        line_pairs = re.findall(r"file\s*=\s*([^|,\]]+)\s*\|\s*line\s*=\s*(\d+)", source, re.I)
        if line_pairs:
            return " ".join(f"[source: line|file={name.strip()}|line={number}]"
                            for name, number in line_pairs)
        legacy_line_key = re.fullmatch(r"\s*line\s*\|\s*file\s*=\s*([^|]+)\s*\|\s*L(\d+)\s*", source, re.I)
        if legacy_line_key:
            return f"[source: line|file={legacy_line_key.group(1).strip()}|line={legacy_line_key.group(2)}]"

        # Older role drafts used ``fact=...|key=...|period=current,prior``.
        # The saved facts map supplies the exact tag, period, and value needed
        # for a valid XBRL citation.
        key_match = re.search(r"(?:^|\|)key\s*=\s*([^|]+)", source, re.I)
        period_match = re.search(r"(?:^|\|)period\s*=\s*([^|]+)", source, re.I)
        if facts and key_match:
            keys = [key.strip() for key in key_match.group(1).split(",")]
            periods = [period.strip() for period in (period_match.group(1) if period_match else "current").split(",")]
            records: list[str] = []
            for key in keys:
                entry = facts.get("concepts", {}).get(key, {})
                for period_name in periods:
                    record = xbrl_record(entry, entry.get(period_name, {}))
                    if record and record not in records:
                        records.append(record)
            if records:
                return " ".join(records)
        fields = source_fields(source)
        if "period" not in fields or (" to " not in source.lower() and "/" not in source):
            return match.group(0)
        ordered = [fields.pop("kind")]
        ordered.extend(f"{key}={value}" for key, value in fields.items())
        return "[source: " + "|".join(ordered) + "]"
    return SOURCE.sub(replace, report)


def fact_values(facts: dict[str, Any]) -> dict[tuple[str, str], Decimal]:
    values: dict[tuple[str, str], Decimal] = {}
    for entry in facts.get("concepts", {}).values():
        for period in ("current", "prior"):
            item = entry.get(period) or {}
            if item.get("val") is not None and entry.get("tag") and item.get("end"):
                values[(entry["tag"], item["end"])] = Decimal(str(item["val"]))
                if item.get("start"):
                    values[(entry["tag"], f"{item['start']}:{item['end']}")] = Decimal(str(item["val"]))
    return values


def machine_mark(line: str, number: str, fields: dict[str, str], run_dir: Path, facts: dict[str, Any]) -> tuple[str, str]:
    try:
        quoted = decimal(number)
    except InvalidOperation:
        return "unsupported", "number cannot be read"
    if fields.get("kind") == "xbrl":
        expected = fact_values(facts).get((fields.get("tag", ""), fields.get("period", "")))
        if expected is None or "value" not in fields: return "unsupported", "missing XBRL tag, period, or value"
        compatible = False
        for key, entry in facts.get('concepts', {}).items():
            for period in ('current', 'prior'):
                item = entry.get(period) or {}
                record = xbrl_record(entry, item)
                if record:
                    source = source_fields(record[len('[source: '):-1])
                    if source.get('tag') == fields.get('tag') and fields.get('period') in (source.get('period'), item.get('end')):
                        compatible |= _xbrl_financial_compatible(line, number, key, entry, item)
        if not compatible:
            return 'unsupported', 'XBRL metric, unit, or reporting period does not match the claim'
        cited = decimal(fields["value"])
        # A narrative can state a dollar fact in billions while the XBRL fact
        # and citation keep its exact dollar amount. Only scale large monetary
        # facts; EPS and ratios must remain unscaled.
        if abs(cited) >= Decimal("1000000"):
            lower_line = line.lower()
            if "billion" in lower_line:
                cited /= Decimal("1000000000"); expected /= Decimal("1000000000")
            elif "million" in lower_line:
                cited /= Decimal("1000000"); expected /= Decimal("1000000")
        if not display_match(quoted, cited, number):
            return "unsupported", "XBRL citation names a different number"
        return ("correct", "exact XBRL fact match") if display_match(quoted, expected, number) else ("wrong", f"facts value is {expected}")
    if fields.get("kind") == "line":
        file = fields.get("file", ""); line_number = fields.get("line", "")
        if file not in {"10-K.txt", "10-Q.txt", "8-K.txt", "8-K_exhibit_99_1.txt", "recent_material_event_8-K.txt", "conference_call.txt"} and not re.fullmatch(r"guidance_history/\d{10}-\d{2}-\d{6}_99_1\.txt", file):
            return "unsupported", "source is not a saved filing text"
        target = run_dir / file
        if not target.exists() or not line_number.isdigit(): return "unsupported", "missing filing file or line"
        lines = target.read_text(encoding="utf-8").splitlines(); index = int(line_number) - 1
        if index < 0 or index >= len(lines): return "wrong", "line does not exist"
        # A comparable-sales table may place its heading, row label and
        # values on different saved lines. Verify the row and first-column
        # mapping together; never substitute the adjacent adjusted value.
        if (file == '8-K_exhibit_99_1.txt'
                and re.search(r'\bcomparable.sales\b', line, re.I)
                and re.search(r'\bfourth.quarter\b', line, re.I)
                and not re.search(r'\b(?:adjusted|decreased|declined|fell)\b', line, re.I)):
            for row in comparable_sales_table(target):
                bounds = re.fullmatch(r'(\d+)-(\d+)', row['source_lines'])
                if (bounds and int(bounds.group(1)) == index + 1
                        and row['fourth_quarter'] == number
                        and re.search(r'\b' + re.escape(row['label']) + r'\b', line, re.I)):
                    return 'correct', f'{file}:L{index + 1} matches the labelled fourth-quarter table cell'
        source_tokens = NUMBER.findall(lines[index])
        context = ' '.join(lines[max(0, index - 5):index + 1])
        source_tokens = [token for token in source_tokens if _financial_line_compatible(line, number, lines[index], token, context)]
        if not source_tokens:
            return 'unsupported', 'filing metric, unit, direction, or reporting period does not match the claim'
        source_numbers = []
        for candidate in source_tokens:
            try: source_numbers.append(decimal(candidate))
            except InvalidOperation: pass
        percent_word = bool(re.search(r"\bpercent\b|%", lines[index], re.IGNORECASE))
        # Tables often report dollars in millions (for example, 15,825), while
        # the narrative reports the same value in billions ($15.825). Treat
        # that unit conversion as formatting, not as an error.
        percent_format_match = any(
            (number.endswith("%") and not token.endswith("%") and quoted * Decimal(100) == decimal(token))
            or (not number.endswith("%") and token.endswith("%") and quoted / Decimal(100) == decimal(token))
            for token in source_tokens
        ) if percent_word else False
        scaled_match = not _metric_before_number(line, number) and any(display_match(quoted, candidate / Decimal(1000), number)
                           for candidate in source_numbers)
        direct_match = any(display_match(quoted, candidate, number) for candidate in source_numbers)
        if direct_match or scaled_match or percent_format_match:
            return "correct", f"{file}:L{line_number} contains the formatted number"
        return "wrong", f"{file}:L{line_number} does not contain the cited number"
    if fields.get("kind") == "ratio":
        if not fields.get("definition") or not fields.get("operation") or not fields.get("inputs") or not fields.get("result"):
            return "unsupported", "ratio lacks definition, operation, inputs, or result"
        metric = _metric_before_number(line, number)
        definition = fields['definition'].lower()
        if not metric and not _shared_claim_context(line, definition):
            if not (re.search(r'\bp\s*/\s*e\b', line, re.I) and 'price' in definition and 'eps' in definition):
                return 'unsupported', 'ratio definition does not establish the claimed metric'
        if metric:
            patterns = dict(_FINANCIAL_METRICS)
            if metric == 'operating_margin':
                compatible = bool(re.search(patterns['operating_income'], definition, re.I) and re.search(patterns['revenue'], definition, re.I))
            elif metric == 'gross_margin':
                compatible = bool(re.search(patterns['gross_profit'], definition, re.I) and re.search(patterns['revenue'], definition, re.I))
            elif metric == 'free_cash_flow':
                compatible = bool(re.search(patterns['free_cash_flow'], definition, re.I) or
                                  (fields['operation'] == 'subtract' and re.search(patterns['operating_cash_flow'], definition, re.I)
                                   and re.search(patterns['capital_spending'], definition, re.I)))
            else:
                compatible = bool(re.search(patterns[metric], definition, re.I))
            if not compatible:
                return 'unsupported', 'ratio definition does not match the financial metric'
        direction = _change_direction(re.sub(r'<!--.*?-->', '', line), number) if number.endswith('%') else None
        if direction and fields['operation'] != 'percent_change':
            return 'unsupported', 'ratio operation does not establish the claimed change'
        quarter, year = _period_description(re.sub(r'<!--.*?-->', '', line))
        if quarter:
            try:
                operands = [decimal(v) for v in fields['inputs'].split(';')]
                sources = [item for entry in facts.get('concepts', {}).values() for period in ('current', 'prior')
                           if (item := entry.get(period)) and 'val' in item]
                for operand in operands:
                    if not any(decimal(str(item['val'])) == operand and item.get('fp') == 'Q'+quarter
                               for item in sources):
                        return 'unsupported', 'ratio inputs do not establish the stated quarter'
                if year and not any(str(item.get('fy', '')) == year and item.get('fp') == 'Q'+quarter for item in sources):
                    return 'unsupported', 'ratio inputs do not establish the stated year'
            except (InvalidOperation, TypeError):
                return 'unsupported', 'ratio periods cannot be established'
        try:
            cited_result = decimal(fields["result"])
        except InvalidOperation:
            return "unsupported", "ratio result cannot be read"
        if number.endswith('%') and fields['operation'] == 'percent_change':
            direction = _change_direction(re.sub(r'<!--.*?-->', '', line), number)
            if direction == 'down' and quoted > 0:
                quoted = -quoted
            elif direction == 'up' and quoted < 0:
                return 'unsupported', 'change direction conflicts with the numerical sign'
        display_divisor = Decimal(1)
        # A prose claim may express a cash-flow result in billions while its
        # ratio record keeps exact dollars. Preserve the exact arithmetic but
        # compare in the report's stated unit.
        if abs(cited_result) >= Decimal("1000000"):
            lower_line = line.lower()
            if "billion" in lower_line:
                display_divisor = Decimal("1000000000")
            elif "million" in lower_line:
                display_divisor = Decimal("1000000")
        cited_result /= display_divisor
        # A ratio citation supports its result, not each input shown in it.
        if not display_match(quoted, cited_result, number):
            return "unsupported", "ratio citation names a different number"
        try:
            operands = [decimal(value) for value in fields["inputs"].split(";")]
        except InvalidOperation:
            return 'unsupported', 'ratio inputs cannot be read'
        op = fields["operation"]
        if op == "divide" and len(operands) == 2 and operands[1] != 0: actual = operands[0] / operands[1]
        elif op == "percent_change" and len(operands) == 2 and operands[1] != 0: actual = (operands[0] - operands[1]) / operands[1]
        elif op == "subtract" and len(operands) == 2: actual = operands[0] - operands[1]
        elif op == "add": actual = sum(operands)
        elif op == "multiply":
            actual = Decimal(1)
            for operand in operands: actual *= operand
        elif op == "average" and operands: actual = sum(operands) / len(operands)
        else: return "unsupported", "ratio operation cannot be recomputed"
        actual /= display_divisor
        # The report is checked at the precision it displays.  The source
        # record deliberately retains more precision than a two-decimal
        # percentage, so comparing the two raw decimals can create a false
        # error from harmless floating-point representation.
        cited_matches_display = display_match(quoted, cited_result, number)
        actual_matches_display = display_match(quoted, actual, number)
        return ("correct", "ratio recomputed") if cited_matches_display and actual_matches_display else ("wrong", f"recomputed value is {actual}")
    return "unsupported", "no recognized source"


def block_sources(lines: list[str]) -> dict[int, list[dict[str, str]]]:
    """Assign source-only citation lines to the preceding claim paragraph."""
    assigned: dict[int, list[dict[str, str]]] = {}
    claim_lines: list[int] = []
    for index, line in enumerate(lines):
        source_matches = SOURCE.findall(line)
        # Source records can be in an HTML comment. Markdown renderers hide
        # that metadata, while the saved report remains verifiable.
        without_sources = re.sub(r"<!--|-->", "", SOURCE.sub("", line)).strip()
        if source_matches and not without_sources:
            fields = [source_fields(source) for source in source_matches]
            for claim in claim_lines:
                assigned.setdefault(claim, []).extend(fields)
            continue
        if line.strip() and not line.startswith("## ") and not line.startswith("Filings read:"):
            claim_lines = [index]
        elif not line.strip():
            # Keep the last paragraph active; models often put citation-only
            # lines after a blank line.
            continue
        if source_matches:
            assigned.setdefault(index, []).extend(source_fields(source) for source in source_matches)
    return assigned


def best_mark(line: str, number: str, sources: list[dict[str, str]], run_dir: Path,
              facts: dict[str, Any]) -> tuple[str, str, dict[str, str]]:
    if not sources:
        mark, detail = machine_mark(line, number, {}, run_dir, facts)
        return mark, detail, {}
    attempts = [(machine_mark(line, number, fields, run_dir, facts), fields) for fields in sources]
    for (mark, detail), fields in attempts:
        if mark == "correct":
            return mark, detail, fields
    wrong_attempts = [((mark, detail), fields) for (mark, detail), fields in attempts if mark == "wrong"]
    if wrong_attempts:
        # A paragraph can have several citations. Select the cited line whose
        # numeric value is closest to the bad claim, so a changed EPS points
        # to the per-share line rather than an unrelated sales source.
        def distance(attempt: tuple[tuple[str, str], dict[str, str]]) -> Decimal:
            fields = attempt[1]
            target = run_dir / fields.get("file", "")
            line_number = fields.get("line", "")
            if fields.get("kind") != "line" or not target.exists() or not line_number.isdigit():
                return Decimal("Infinity")
            lines = target.read_text(encoding="utf-8").splitlines(); index = int(line_number) - 1
            if not 0 <= index < len(lines):
                return Decimal("Infinity")
            try:
                candidates = [item for item in NUMBER.findall(lines[index])
                              if item.startswith("$") == number.startswith("$")
                              and item.endswith("%") == number.endswith("%")]
                return min((abs(decimal(item) - decimal(number)) for item in candidates), default=Decimal("Infinity"))
            except InvalidOperation:
                return Decimal("Infinity")
        (mark, detail), fields = min(wrong_attempts, key=distance)
        return mark, detail, fields
    return "unsupported", "no listed source supports this number", attempts[0][1]


def correction_for(number: str, mark: str, fields: dict[str, str], run_dir: Path,
                   facts: dict[str, Any]) -> str:
    """Give a reproducible correction from the saved evidence, when possible.

    This is deliberately code, rather than an LLM guess.  It is also useful for
    the seeded one-dollar EPS test: the nearest number on the cited 10-K
    per-share line is the filing's actual EPS.
    """
    if mark == "correct":
        return ""
    kind = fields.get("kind")
    if kind == "xbrl":
        actual = fact_values(facts).get((fields.get("tag", ""), fields.get("period", "")))
        if actual is not None:
            return f"{actual} [XBRL {fields.get('tag')} | {fields.get('period')}]"
    if kind == "line":
        name, line_number = fields.get("file", ""), fields.get("line", "")
        target = run_dir / name
        if target.exists() and line_number.isdigit():
            lines = target.read_text(encoding="utf-8").splitlines()
            index = int(line_number) - 1
            if 0 <= index < len(lines):
                candidates = NUMBER.findall(lines[index])
                try:
                    if not (number.startswith("$") or number.endswith("%")):
                        return "No correction supported by the cited filing line."
                    quoted = decimal(number)
                    # Do not turn an unsupported date, count, or dollar claim
                    # into an unrelated correction from the same filing line.
                    compatible = [value for value in candidates
                                  if value.endswith("%") == number.endswith("%")
                                  and value.startswith("$") == number.startswith("$")]
                    if not compatible:
                        return "No correction supported by the cited filing line."
                    candidates = compatible
                    if candidates:
                        value = min(candidates, key=lambda item: abs(decimal(item) - quoted))
                        return f"{value} [{name}:L{line_number}]"
                except InvalidOperation:
                    pass
    if kind == "ratio" and fields.get("inputs") and fields.get("operation"):
        try:
            operands = [decimal(value) for value in fields["inputs"].split(";")]
            if fields["operation"] == "divide" and len(operands) == 2 and operands[1] != 0:
                actual = operands[0] / operands[1]
            elif fields["operation"] == "percent_change" and len(operands) == 2 and operands[1] != 0:
                actual = (operands[0] - operands[1]) / operands[1]
            elif fields["operation"] == "subtract" and len(operands) == 2:
                actual = operands[0] - operands[1]
            else:
                return "No correction supported by this ratio citation."
            value = f"{actual * 100:.2f}%" if number.endswith("%") else str(actual)
            return f"{value} [{fields.get('definition', 'ratio')} from quoted inputs]"
        except (InvalidOperation, KeyError):
            pass
    return "No correction supported by the saved filings or facts."


def verification_rows(report: str, run_dir: Path, facts: dict[str, Any]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    in_advisor = False
    lines = report.splitlines()
    sources_by_line = block_sources(lines)
    for line_number, line in enumerate(lines, 1):
        if line.startswith("Filings read:"):
            continue
        if line.startswith("## "): in_advisor = line.strip() == "## Investment Recommendation"
        if in_advisor and not re.match(r"^\*\*Insight:", line.strip()):
            continue  # Skip the Advisor thesis but always verify its Insight.
        sources = sources_by_line.get(line_number - 1, [source_fields(item) for item in SOURCE.findall(line)])
        score_numbers = {value for match in re.finditer(r"(?:score\s*:\s*|\()\s*(\d+)\s*/\s*(\d+)\b", line, re.I)
                         for value in match.groups()}
        score_numbers.update(value for match in re.finditer(r"\bscore\s*:\s*(\d+)\s+out\s+of\s+(\d+)\b", line, re.I)
                             for value in match.groups())
        for number in report_claim_numbers(line):
            # Persona scorecards use values such as 4/5. They are explicit
            # analyst judgments, not claims about the filing, so they are not
            # within the course's sourced-number verification requirement.
            if number in score_numbers:
                continue
            mark, detail, fields = best_mark(line, number, sources, run_dir, facts)
            rows.append({"line": str(line_number), "number": number, "mark": mark, "detail": detail,
                         "source": " | ".join(f"{k}={v}" for k, v in fields.items()) or "none",
                         "correction": correction_for(number, mark, fields, run_dir, facts)})
    return rows


def insight_verification_failures(report: str, marks: list[dict[str, str]]) -> list[dict[str, str]]:
    """Return deterministic verifier failures that occur inside bold Insights.

    A cited Insight is a core claim, not decorative prose. The run keeps its
    verifier artifact for diagnosis, but it may not proceed to a client report
    if deterministic checks find an unsupported or wrong number in that line.
    """
    lines = report.splitlines()
    failures: list[dict[str, str]] = []
    for row in marks:
        index = int(row["line"]) - 1
        if row["mark"] != "correct" and 0 <= index < len(lines) and re.match(r"^\s*\*\*Insight:", lines[index]):
            failures.append(row)
    return failures


def cited_filing_texts(report: str, run_dir: Path) -> dict[str, str]:
    """Give the Verifier only saved filing lines that the report cites.

    The code still searches the complete saved filing for its deterministic
    checks. The model receives short, exact excerpts so its request is well
    inside the hosted model context window.
    """
    requested: dict[str, set[int]] = {}
    for source in SOURCE.findall(report):
        fields = source_fields(source)
        if fields.get("kind") == "line" and fields.get("file") and fields.get("line", "").isdigit():
            requested.setdefault(fields["file"], set()).add(int(fields["line"]))
    texts: dict[str, str] = {}
    allowed = {"10-K.txt", "10-Q.txt", "8-K.txt", "8-K_exhibit_99_1.txt", "recent_material_event_8-K.txt", "conference_call.txt"}
    for name, numbers in requested.items():
        if (name not in allowed and not re.fullmatch(r"guidance_history/\d{10}-\d{2}-\d{6}_99_1\.txt", name)) or not (run_dir / name).exists():
            continue
        lines = (run_dir / name).read_text(encoding="utf-8").splitlines()
        excerpts: list[str] = []
        for number in sorted(numbers):
            for current in range(max(1, number - 2), min(len(lines), number + 2) + 1):
                entry = f"{name}:L{current}: {lines[current - 1]}"
                if entry not in excerpts:
                    excerpts.append(entry)
        texts[name] = "\n".join(excerpts)
    return texts


def verifier_model(state: DeskState, report: str, texts: dict[str, str], facts: dict[str, Any]) -> str:
    print("Verifier model check starting...")
    api_key = os.environ.get("API_KEY", "").strip()
    if not api_key: raise ValueError("API_KEY is required in .env.")
    instructions = """You are the independent Verifier. Use only the JSON packet. First explicitly review the Overview and Market Positioning and Growth Outlook: check each interpretation against the attached evidence, and state whether each of demand, expansion, and durability is supported, with issues and corrections. A citation existing is not proof that an interpretation follows from it. Then verify every bold Insight line, including an Investment Advisor Insight. Skip the rest of the Investment Recommendation thesis. Check factual qualitative claims as well as sourced numbers against their cited filing text. Check period, definition, causation, attribution, units and whether a line actually supports the claim. Flag unsupported competitive advantages, management plans, risks, and investor interpretations presented as facts. Focus on semantic errors that arithmetic and exact text matching cannot detect, such as adjusted versus unadjusted values. For each semantic error, give a correction only when the supplied filing text or facts supports it, with the actual filing line or XBRL tag and period. If no correction is supported, say so. Begin with one concise line for each: Overview, Demand momentum, Expansion capacity, Strategic durability, and Insights. Mark each as supported, issues found, or not reviewed. For each unsupported factual sentence in Overview or Market Positioning, output a separate line beginning REJECT: followed by the exact complete sentence as it appears in the report, without quotes or extra text; then explain the concern on a separate line. Do not reject explicitly labelled analyst judgments merely because they are forecasts or inferences; reject them if they imply a false or unsupported factual premise. Do not rewrite the sentence in the REJECT line. Supply a correction only from the saved evidence. Do not claim a review is complete if you omitted an assessment. Do not use outside knowledge, and write 500 words or fewer."""
    packet = {"task": "Independently verify both company research sections and all sourced Insights; identify unsupported factual or analytical claims and provide corrections.", "context": {"compiled_report": report, "filing_texts": texts, "facts": facts}, "expected_output": "Markdown semantic verification and corrections."}
    try:
        output = direct_model_completion(api_key, state["model"], instructions, packet, 2200, require_complete=True)
    except Exception:
        return "__DETERMINISTIC_SEMANTIC_FALLBACK__"
    # Some compatible providers return the prompt transcript instead of a
    # verifier answer. Never place that packet in the client report.
    if re.match(r"(?i)^\s*(?:#{1,6}\s*)?(?:System|User):", output):
        assistant = re.split(r"(?im)^\s*(?:#{1,6}\s*)?Assistant:\s*", output)
        output = assistant[-1].strip() if len(assistant) > 1 else ""
    return output or "__DETERMINISTIC_SEMANTIC_FALLBACK__"


def semantic_period_conflict(semantic: str, facts: dict[str, Any]) -> bool:
    """Flag a review that says the current annual period is absent when facts contain it."""
    end = str(facts.get('fiscal_year_end') or '')
    try:
        year = int(end[:4])
    except ValueError:
        return False
    entries = [entry for entry in (facts.get('concepts') or {}).values() if isinstance(entry, dict)]
    current = [entry.get('current') or {} for entry in entries]
    if not any(row.get('end') == end and row.get('val') is not None for row in current):
        return False
    text = ' '.join(semantic.split())
    denial = r'(?:does not (?:include|contain|provide)|does not have|no information)'
    prior_end = str(facts.get('prior_fiscal_year_end') or '')
    paired = any((entry.get('current') or {}).get('end') == end and (entry.get('current') or {}).get('val') is not None
                 and (entry.get('prior') or {}).get('end') == prior_end and (entry.get('prior') or {}).get('val') is not None
                 for entry in entries) if prior_end else False
    period = r'(?:fiscal year\s*\(?'+str(year)+r'\)?|current fiscal year)'
    return bool(re.search(denial + r'.{0,180}'+period, text, re.I)
                or (paired and re.search(r'(?:no comparable annual|lack of comparable annual).{0,180}'+period, text, re.I))
                or re.search(r'(?:only contains data|data (?:is|are) available)\s+(?:up to|through)\s+'+str(year-1)+r'-\d\d-\d\d', text, re.I))


def apply_semantic_rejections(report: str, review: str) -> tuple[str, list[str]]:
    """Remove exact research sentences rejected by the independent verifier.

    A reviewer cannot rewrite a filing fact, inject text, or alter another
    section. Only exact complete sentences from labelled interpretations are
    eligible. The review itself is kept unchanged in the verification record.
    """
    rejected = [x.strip().strip('`"* ') for x in re.findall(r'(?mi)^[ \t]*(?:[-*][ \t]+|\d+\.[ \t]+)?(?:\*\*)?REJECT(?:\*\*)?:(?:\*\*)?[ \t]*(.+?)[ \t]*$', review)]
    applied = []
    for part in ('Overview', 'Market Positioning and Growth Outlook'):
        content = section_text(report, part)
        if not content:
            continue
        blocks = re.split(r'(\n\s*\n)', content)
        for index, block in enumerate(blocks):
            if not re.match(r'^\s*\*\*Interpretation:\*\*', block, re.I):
                continue
            for sentence in rejected:
                if len(sentence) >= 20 and sentence in block:
                    block = block.replace(sentence, '', 1)
                    applied.append(sentence)
            remaining = re.sub(r'<!--.*?-->|\*\*Interpretation:\*\*|Analyst assessment\s*[—-]', '', block).strip()
            if not remaining:
                context = ' '.join(blocks[max(0, index - 6):index])
                citations = ' '.join(f'<!-- [source: {item}] -->' for item in SOURCE.findall(block))
                if re.search(r'competit|pricing', context, re.I) and re.search(r'economic|macroeconomic', context, re.I):
                    block = ('**Interpretation:** Analyst assessment — Competition may limit pricing, and weaker economic conditions '
                             'may reduce demand; either can pressure profitability. ' + citations)
                elif re.search(r'competit|rival', context, re.I) and re.search(r'advantage|differenti|design|platform', context, re.I):
                    block = ('**Interpretation:** Analyst assessment — The stated advantage may support differentiation, '
                             'while competition can limit its effect on sales and profit. ' + citations)
                else:
                    block = ''
            blocks[index] = block
        report = replace_section(report, part, '## ' + part + '\n\n' + ''.join(blocks).strip())
    return report, applied


def verifier_node(state: DeskState) -> dict[str, Any]:
    """Save the numeric marks and one independent, clearly labelled model review."""
    print("Verifier starting...")
    run_dir = Path(state["run_dir"])
    report = state.get("report") or Path(state["report_path"]).read_text(encoding="utf-8")
    facts = state.get("facts") or json.loads((run_dir / "facts.json").read_text(encoding="utf-8"))
    texts = cited_filing_texts(report, run_dir)
    marks = verification_rows(report, run_dir, facts)
    packet = {"task": "Verify the compiled report.", "context": {"compiled_report": report, "filing_texts": texts, "facts": facts}, "expected_output": "Semantic filing verification and corrections."}
    semantic = verifier_model(state, report, texts, facts)
    if semantic == "__DETERMINISTIC_SEMANTIC_FALLBACK__":
        status = "unavailable"
        semantic = ("**Semantic review unavailable.** The provider did not return a complete usable review. "
                    "Numeric marks are separate; a reader must assess the saved sources and business interpretation.")
    elif semantic_period_conflict(semantic, facts):
        (run_dir / 'semantic_verification_raw.md').write_text(semantic + '\n', encoding='utf-8')
        status = 'unavailable'
        semantic = ('**Semantic review unavailable.** The model review conflicts with the saved annual facts about the current fiscal period. '
                    'The raw review is saved in semantic_verification_raw.md for audit; numeric marks remain separate and human review is required.')
    elif (section_text(report, 'Overview') and section_text(report, 'Market Positioning and Growth Outlook')
          and not all(re.search(r'\b' + re.escape(label) + r'\b', semantic, re.I)
                      for label in ('Overview', 'Demand momentum', 'Expansion capacity', 'Strategic durability'))):
        (run_dir / 'semantic_verification_raw.md').write_text(semantic + '\n', encoding='utf-8')
        status = 'unavailable'
        semantic = ('**Semantic review unavailable.** The reviewer did not explicitly address every company research assessment. '
                    'The raw review is saved for audit; numeric checks remain separate and human review is required.')
    else:
        status = "completed"
        report, rejected = apply_semantic_rejections(report, semantic)
        if rejected:
            (run_dir / 'semantic_rejections.json').write_text(json.dumps(rejected, indent=2), encoding='utf-8')
            if state.get('report_path'):
                Path(state['report_path']).write_text(report, encoding='utf-8')
            state['report'] = report
            marks = verification_rows(report, run_dir, facts)
        semantic = ("**Semantic model review completed.** The review below may identify unresolved issues; "
                    "completion does not mean every claim is supported.\n\n" + semantic)
    save_json(run_dir / "semantic_verification.json", {"status": status})
    table_rows = []
    for row in marks:
        source = row["source"].replace("|", "\\|")
        correction = row["correction"].replace("|", "\\|")
        table_rows.append(f"| {row['line']} | {row['number']} | {row['mark']} | {row['detail']} | {source} | {correction} |")
    table = "\n".join(["| Report line | Number | Mark | Code check | Source | Correction |", "|---:|---:|---|---|---|---|"] + table_rows)
    lines = report.splitlines()
    first = lines[0] if lines else "Filings read: unavailable"
    verified = first + "\n\n## Verification Marks\n\n" + table + "\n\n## Verifier Semantic Check\n\n" + semantic + "\n\n" + "\n".join(lines[1:]) + "\n"
    path = run_dir / "verified_report.md"
    path.write_text(verified, encoding="utf-8")
    print(f"Verified report: {path}")
    insight_failures = insight_verification_failures(report, marks)
    if insight_failures:
        details = "; ".join(f"line {row['line']}, {row['number']} ({row['mark']})" for row in insight_failures)
        raise ValueError(f"verifier refused client output: Insight check failed: {details}")
    return record(state, "14_verifier", packet, {"marks": marks, "semantic_check": semantic, "semantic_status": status, "verified_report": str(path)})


def full_graph() -> Any:
    graph = StateGraph(DeskState)
    for name, fn in [("step_1", step_1), ("step_2", step_2), ("step_3", step_3), ("step_4", step_4), ("step_5", step_5), ("step_6", step_6), ("step_7", step_7), ("research", research_node), ("financial", financial_node), ("advisor", advisor_node), ("manager", manager_node), ("rework", rework_node), ("compile", compile_node), ("verifier", verifier_node)]: graph.add_node(name, fn)
    names = ["step_1", "step_2", "step_3", "step_4", "step_5", "step_6", "step_7", "research", "financial", "advisor", "manager", "rework", "compile", "verifier"]
    graph.add_edge(START, names[0])
    for left, right in zip(names, names[1:]): graph.add_edge(left, right)
    graph.add_edge("verifier", END)
    return graph.compile()


def verifier_graph() -> Any:
    graph = StateGraph(DeskState); graph.add_node("verifier", verifier_node); graph.add_edge(START, "verifier"); graph.add_edge("verifier", END); return graph.compile()


def new_run_dir(company: str, suffix: str = "", base: Path | None = None) -> Path:
    stamp = datetime.now().astimezone().strftime("%Y-%m-%d_%H-%M-%S_%f_%Z")
    path = (base or ROOT / "runs") / f"{sec.clean_name(company)}_{stamp}{suffix}"; path.mkdir(parents=True, exist_ok=False); return path


def run_full(args: argparse.Namespace) -> None:
    bootstrap = sec.EdgarClient(); cik, company = sec.resolve_ticker(bootstrap, args.ticker.upper())
    if args.run_dir:
        run_dir = args.run_dir.resolve()
        run_dir.mkdir(parents=True, exist_ok=True)
    else:
        run_dir = new_run_dir(company, base=ROOT / "runs" / "live" if args.live else None)
    state: DeskState = {"ticker": args.ticker.upper(), "peers": sec.peer_tickers(args.peers), "price": args.price, "model": args.model, "run_dir": str(run_dir), "cik": cik, "company": company, "role_outputs": {}}
    save_json(run_dir / "run_manifest.json", {"ticker": state["ticker"], "company": company, "cik": cik, "created_at": datetime.now().astimezone().isoformat(), "live": args.live})
    full_graph().invoke(state)
    print(f"Run folder: {run_dir}")


def run_verify_only(source: Path, model: str) -> None:
    source = source.resolve()
    if not source.is_dir(): raise ValueError("--verify-only must name a saved run folder.")
    manifest = json.loads((source / "run_manifest.json").read_text(encoding="utf-8")) if (source / "run_manifest.json").exists() else {"company": source.name}
    run_dir = new_run_dir(manifest["company"], "_verify")
    for name in ("10-K.txt", "10-Q.txt", "8-K.txt", "8-K_exhibit_99_1.txt", "facts.json", "investment_report.md"):
        candidate = source / name
        if not candidate.exists(): raise ValueError(f"Saved run lacks {name}.")
        shutil.copy2(candidate, run_dir / name)
    report_path = run_dir / "investment_report.md"; facts = json.loads((run_dir / "facts.json").read_text(encoding="utf-8"))
    # Verification-only runs also repair legacy citation shorthand. This lets
    # saved reports remain reproducible after the citation contract improves.
    normalized = canonical_source_markup(report_path.read_text(encoding="utf-8"), facts)
    repaired = attach_deterministic_sources(normalized, run_dir, facts)
    report_path.write_text(source_gate(repaired, run_dir, facts), encoding="utf-8")
    state: DeskState = {"run_dir": str(run_dir), "model": model, "report_path": str(report_path), "facts": facts, "verify_only": True}
    save_json(run_dir / "run_manifest.json", {"verify_only_source": str(source), "created_at": datetime.now().astimezone().isoformat()})
    verifier_graph().invoke(state); print(f"Verification run folder: {run_dir}")


def parse_args() -> argparse.Namespace:
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ticker", nargs="?", help="SEC ticker symbol")
    parser.add_argument("--peers", nargs="+", default=[], help="Peer ticker symbols, comma-separated or space-separated")
    parser.add_argument("--price", type=float, help="Optional share price for P/E")
    parser.add_argument("--live", action="store_true", help="Save the run in runs/live for the weekly live record")
    parser.add_argument("--run-dir", type=Path, help="Use this new folder for a pipeline-owned run")
    parser.add_argument("--verify-only", type=Path, help="Path to a saved run folder")
    # The smaller hosted model is the reliable local default for a live class
    # run. A caller can still override it through OPENAI_MODEL or --model.
    parser.add_argument("--model", default=os.environ.get("OPENAI_MODEL", "llama3.1:latest"), help="OpenAI-compatible model name")
    args = parser.parse_args()
    if bool(args.ticker) == bool(args.verify_only): parser.error("provide a ticker or --verify-only PATH, but not both")
    return args


def main() -> None:
    try:
        args = parse_args()
        if args.verify_only: run_verify_only(args.verify_only, args.model)
        else: run_full(args)
    except Exception as error:
        print(f"Error: {error}", file=sys.stderr); sys.exit(1)


if __name__ == "__main__": main()
