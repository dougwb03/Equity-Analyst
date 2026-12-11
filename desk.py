#!/usr/bin/env python3
"""Deterministic pipeline desk: one ticker or one cited spinoff screen."""
from __future__ import annotations
import argparse, datetime as dt, html, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIVE = ROOT / "runs" / "live"
WORKSHEET = ROOT / "skills" / "filing-valuation-worksheet" / "scripts" / "worksheet.py"
MARKET = ROOT / "skills" / "filing-valuation-worksheet" / "scripts" / "market_data_reader.py"
SEEKER = ROOT / "skills" / "sec-spinoff-seeker" / "scripts" / "seeker.py"
HOOK = ROOT / ".codex" / "hooks" / "verify_worksheet.py"
RELATIVE = ROOT / "scripts" / "relative_valuation.py"
RELATIVE_VALUE = ROOT / "Relative Value Test" / "relative_value.py"
GUIDANCE = ROOT / "scripts" / "guidance_monitor.py"
BULL_BEAR = ROOT / "Thesis Matrix" / "thesis_matrix.py"
SYNTHESIS = ROOT / "scripts" / "investment_synthesis.py"
ANALYST_CONTEXT = ROOT / "scripts" / "analyst_consensus.py"
PUBLIC_DISCLOSURE = [
    "This is a learning exercise, not financial advice.",
    "",
    "AI assistance: OpenAI Agents SDK, SEC EDGAR, LSEG Data Library, and Codex. I verified the sources myself; the judgments are mine.",
    "",
    "Any remaining errors are my own.",
]

def clean_name(value: str) -> str: return re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("_")
def make_run(name: str, started: dt.datetime, live: bool) -> Path:
    path = (LIVE if live else ROOT / "runs") / f"{clean_name(name)}_{started:%Y-%m-%d_%H-%M-%S_%Z}"
    path.mkdir(parents=True, exist_ok=False); return path
def stream_command(command: list[str], label: str) -> tuple[int, str, float]:
    """Forward child output as it arrives, while retaining it for error handling."""
    print(f"Desk stage starting: {label}", flush=True)
    started = time.monotonic()
    lines = []
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    with subprocess.Popen(command, cwd=ROOT, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, bufsize=1, env=env) as process:
        assert process.stdout is not None
        for line in process.stdout:
            lines.append(line)
            print(line, end="", flush=True)
        code = process.wait()
    elapsed = time.monotonic() - started
    print(f"{label}: {elapsed:.1f} seconds", flush=True)
    return code, "".join(lines), elapsed

def execute(command: list[str], label: str) -> tuple[str, float]:
    code, output, elapsed = stream_command(command, label)
    if code: raise RuntimeError(f"{label} failed: {output.strip()}")
    return output, elapsed
def execute_add_on(command: list[str], label: str, run_dir: Path, output_name: str, heading: str,
                   required_section: bool = False) -> tuple[str, float]:
    """Run a report section without changing the completed core desk output."""
    code, result, elapsed = stream_command(command, label)
    if code:
        output = run_dir / output_name
        status = "required report section failed after the core report was saved" if required_section else "optional add-on failed after the core report was saved"
        output.write_text(f"## {heading}\n\n- not computed: {status}.\n- Limitation: {result.strip() or 'no error text returned'}.\n", encoding="utf-8")
    return result, elapsed
def add_on_placeholder(run_dir: Path, output_name: str, heading: str, required_section: bool = False) -> None:
    path = run_dir / output_name
    if not path.exists():
        status = "this required report section has not completed" if required_section else "this optional add-on has not completed"
        path.write_text(f"## {heading}\n\n- not computed: {status}.\n", encoding="utf-8")
def top_screen_ticker(run_dir: Path) -> str:
    rows=json.loads((run_dir/"registry.json").read_text())
    eligible=[r for r in rows if r.get("stage")=="in its window" and not r.get("excluded") and r.get("symbol",{}).get("value")]
    ranked=[r for r in eligible if not r.get("unranked_reason")]
    rows=ranked or eligible
    rows.sort(key=lambda r:float(r.get("total_points","-inf")),reverse=True)
    if not rows or not rows[0].get("symbol",{}).get("value"): raise RuntimeError("seeker found no ranked name with a filing-sourced ticker")
    return rows[0]["symbol"]["value"].upper()
def matching_registry_rows(ticker: str, cik: str, paths: list[Path]) -> list[dict]:
    """Return only a registry row that establishes this saved team run's spinoff facts."""
    for path in paths:
        try: rows=json.loads(path.read_text())
        except (OSError, json.JSONDecodeError): continue
        matches=[]
        for row in rows:
            symbol=(row.get("symbol") or {}).get("value", "")
            if str(row.get("new_company_cik", "")).zfill(10) == str(cik).zfill(10) or str(symbol).upper() == ticker.upper():
                matches.append(row)
        if matches: return matches
    return []
def attach_matching_registry(run_dir: Path, ticker: str) -> bool:
    manifest=json.loads((run_dir/"run_manifest.json").read_text())
    candidates=sorted((ROOT/"spinoff_runs").glob("**/registry.json"), key=lambda path:path.stat().st_mtime, reverse=True)
    rows=matching_registry_rows(ticker, str(manifest.get("cik", "")), candidates)
    if not rows: return False
    (run_dir/"registry.json").write_text(json.dumps(rows, indent=2)+"\n")
    return True
def earnings_accepted_time(run_dir: Path) -> str:
    """Return the saved Item 2.02 8-K Accepted time for price selection."""
    step = run_dir / "02_step_2_output.json"
    if not step.exists():
        raise RuntimeError("saved run lacks the filing-selection record needed for filing-time price selection")
    accepted = json.loads(step.read_text()).get("8-K", {}).get("accepted", "")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", accepted):
        raise RuntimeError("saved earnings 8-K has no valid EDGAR Accepted time")
    return accepted
def save_conference_call(run_dir: Path, source_file: Path, source_url: str) -> None:
    """Save only a user-supplied, HTTPS-sourced company call transcript."""
    if not source_file.is_file():
        raise ValueError("conference-call file does not exist")
    if not re.fullmatch(r"https://\S+", source_url):
        raise ValueError("conference-call source must be an HTTPS URL")
    shutil.copyfile(source_file, run_dir / "conference_call.txt")
    (run_dir / "conference_call_source.json").write_text(json.dumps({
        "source_url": source_url, "saved_at": dt.datetime.now().astimezone().isoformat(),
        "scope": "user-supplied company call transcript; source URL retained for audit",
    }, indent=2) + "\n")
def run_seeker(run_dir: Path, start_date: str) -> tuple[str,float]:
    reader=f"{sys.executable} {ROOT/'skills'/'sec-spinoff-seeker'/'scripts'/'closes_reader.py'} --symbol {{symbol}} --distribution-date {{date}} --regular-way-date {{regular_way_date}} --mode {{mode}}"
    return execute([sys.executable,str(SEEKER),"--start-date",start_date,"--env-file",str(ROOT/".env"),"--output-dir",str(run_dir),"--factors",str(ROOT/"spinoff_factors.json"),"--closes-reader",reader],"seeker")
def filings_read(run_dir: Path) -> str:
    """List each accession saved or cited in this shared pipeline folder."""
    accessions: set[tuple[str, str]] = set()
    step = run_dir / "02_step_2_output.json"
    if step.exists():
        for item in json.loads(step.read_text()).values():
            if item.get("accession"):
                accessions.add((item.get("form", "filing"), item["accession"]))
    registry = run_dir / "registry.json"
    if registry.exists():
        for row in json.loads(registry.read_text()):
            registration = row.get("registration", {})
            if registration.get("accession"):
                accessions.add((registration.get("form", "Form 10"), registration["accession"]))
    # The peer module reads peer 10-K facts from EDGAR.  Include every saved
    # source accession in the client artifact's first-line filing inventory.
    peer_packets = [run_dir / "07_step_7_output.json", run_dir / "peer_relative_valuation.json"]
    for peer_packet in peer_packets:
        if not peer_packet.exists():
            continue
        payload = json.loads(peer_packet.read_text())
        for peer in payload.get("peer_data", []):
            for fact in peer.get("facts", []):
                accession = fact.get("filing")
                if accession:
                    accessions.add(("peer filing", accession))
        for peer in payload.get("peers", []):
            if peer.get("filing"):
                accessions.add(("peer filing", peer["filing"]))
    relative_value_packet = run_dir / "relative_value.json"
    if relative_value_packet.exists():
        payload = json.loads(relative_value_packet.read_text())
        for peer in payload.get("peers", []):
            if peer.get("filing"):
                accessions.add(("peer filing", peer["filing"]))
    guidance_packet = run_dir / "guidance_monitor.json"
    if guidance_packet.exists():
        for item in json.loads(guidance_packet.read_text()).get("history", []):
            if item.get("accession"):
                accessions.add(("historical earnings 8-K", item["accession"]))
    records = [f"{form} ({accession})" for form, accession in sorted(accessions)]
    call = run_dir / "conference_call_source.json"
    if call.exists():
        records.append(f"company call ({json.loads(call.read_text()).get('source_url', 'source URL unavailable')})")
    return "; ".join(records) or "none saved"

def worksheet_decision(worksheet_text: str) -> str:
    """Read, but never recompute, the worksheet's deterministic client decision."""
    matches=re.findall(r"(?m)^- \*\*Recommendation: (?:Buy|Hold|Sell)\.\*\* .+$", worksheet_text)
    if not matches:
        raise RuntimeError("worksheet did not produce a supported Buy, Hold, or Sell recommendation")
    return matches[-1]


def recommendation_opening(decision: str, worksheet_text: str = '') -> str:
    """Format the authoritative worksheet action and its unaltered reasons."""
    from dashboard_view import recommendation_reasons
    match = re.fullmatch(r'- \*\*Recommendation: (Buy|Hold|Sell)\.\*\*\s*(.*)', decision)
    if not match:
        raise ValueError('worksheet decision has an invalid format')
    reasons = recommendation_reasons(match.group(2), worksheet_text)
    conviction = re.search(r'(?im)^- Conviction:\s*([^;\n.]+)', worksheet_text)
    price = re.search(r'(?m)^- Price:\s*([\d,.]+) on (\d{4}-\d{2}-\d{2})', worksheet_text)
    details = []
    if conviction: details.append('**Conviction:** ' + conviction.group(1).strip())
    if price: details.append('**Reference price:** $' + price.group(1) + ' on ' + price.group(2))
    result = [f"**Recommendation: {match.group(1)}.**"]
    if details: result += ['', ' · '.join(details)]
    if reasons: result += ['', *[f'- {reason}' for reason in reasons]]
    return '\n'.join(result)

def append_final_decision(report_path: Path, decision: str) -> None:
    """Make the checked worksheet decision visible at the end of the verified artifact."""
    text=report_path.read_text(encoding="utf-8").rstrip()
    if "## Final client decision" in text:
        text=text.split("## Final client decision", 1)[0].rstrip()
    report_path.write_text("\n".join([text, "", "## Final client decision",
                                        "- Reproduced unchanged from the worksheet's supported valuation decision.",
                                        decision, ""]), encoding="utf-8")

def verification_summary(verified_text: str) -> list[str]:
    """Keep the client artifact readable while retaining the full audit file.

    ``verified_report.md`` remains the complete verifier record.  The desk
    report shows the deterministic result, rather than copying a model's
    lengthy semantic commentary into the client narrative.
    """
    marks = re.findall(r"\|\s*\d+\s*\|[^|]*\|\s*(correct|wrong|unsupported)\s*\|", verified_text, re.I)
    counts = {mark: sum(item.lower() == mark for item in marks) for mark in ("correct", "wrong", "unsupported")}
    if not marks:
        return ["- Verification status: no numeric claim required a deterministic mark in the team report.",
                "- Full verification record: `verified_report.md` in this saved run."]
    return [f"- Verification status: {counts['correct']} correct, {counts['wrong']} wrong, and {counts['unsupported']} unsupported numeric claims in the team report.",
            "- Full verification record: `verified_report.md` in this saved run. The worksheet hook separately checked the valuation inputs and arithmetic."]

_PROMPT_ECHO_HEADING = re.compile(
    r'^#{1,6}\s*(?:system|assistant|developer|user|identity|how i read a company|what i receive|criteria i score|what changes my view|numeric decision triggers|output(?: instructions)?|instructions|role|system prompt)\s*:?\s*$', re.I)
_PROMPT_ECHO_TEXT = re.compile(
    r'^\s*(?:\*\*)?(?:system|developer|assistant)\s*:\s*|^\s*\*\*(?:identity|how i read a company|what i receive|criteria i score|numeric decision triggers|output instructions)\*\*\s*:?[ \t]*$|^\s*you are an? (?:investment advisor|research analyst|financial analyst|strategy manager)\b|^\s*use only the json packet\b|^\s*begin with [`\'"]?filing-backed investment context\b', re.I)
_CLIENT_SECTIONS = {
    'Overview', 'Market Positioning and Growth Outlook', 'Valuation Insights',
    'Future Developments and Strategic Recommendations', 'Investment Recommendation',
    'Peer-relative valuation', 'Earnings versus filed projection', 'Guidance credibility monitor',
    'Filing-bounded Bull / Base / Bear thesis matrix', 'Relative value analysis',
    'Cross-feature investment synthesis', 'External analyst-consensus context',
    'Pipeline timing', 'Worksheet — sole authoritative client view', 'Final client decision',
}


def sanitize_client_text(text: str) -> str:
    """Remove echoed agent instructions from display copies; retain raw audit files."""
    lines = []
    rejecting = False
    for line in text.splitlines():
        if _PROMPT_ECHO_HEADING.match(line.strip()) or _PROMPT_ECHO_TEXT.search(line):
            if not rejecting:
                lines.append('\nResearch text was unavailable because the response contained internal instructions. See the worksheet and verification record.\n')
            rejecting = True
            continue
        heading = re.match(r'^##\s+(.+?)\s*$', line)
        if rejecting:
            if not heading or heading.group(1) not in _CLIENT_SECTIONS:
                continue
            rejecting = False
        # A model disclaimer is not research. Keep any preceding sentence.
        line = re.split(r'\s*(?:Please note that this is|This is) a machine.generated response\b', line, maxsplit=1, flags=re.I)[0]
        # Repair list items joined together by a model without changing their words.
        line = re.sub(r'(?<=\.)\s+\*\s{2,}(?=\S)', '\n\n* ', line)
        lines.append(line)
    return '\n'.join(lines).strip()


def client_team_report(text: str) -> str:
    """Remove failed-model boilerplate, never evidence, from the client copy.

    Source-gating has already removed the unsupported numeric assertion.  Its
    replacement sentence is useful in the saved audit artifact, but repeated
    boilerplate is not analysis.  The full source-gated report remains in the
    run folder for review.
    """
    discard = {
        "The saved evidence does not establish the model's numeric detail in this draft.",
        "Here is the revised output:",
        "[No validated paragraph]",
    }
    lines = [line for line in sanitize_client_text(text).splitlines()
             if line.strip() not in discard
             and not (re.search(r'\b(?:P/E|price.to.earnings)\b', line, re.I)
                      and re.search(r'\d', line) and not re.search(r'\[source:', line, re.I))]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r'\*\*Reported evidence:\*\*\s*', '', cleaned)
    cleaned = re.sub(r'\*\*Interpretation:\*\*\s*Analyst assessment\s*[—-]\s*', '**Analysis:** ', cleaned)
    cleaned = re.sub(r'\*\*Analyst assessment:\*\*\s*', '**Analysis:** ', cleaned)
    # Source comments are invisible in rendered Markdown. Models sometimes
    # wrap them in parentheses, which leaves an empty "()" for the reader.
    cleaned = re.sub(r"\(\s*((?:<!--\s*\[source:.*?\]\s*-->\s*)+)\)", r"\1", cleaned)
    return cleaned.strip()


def organized_team_sections(report: str) -> tuple[str, str]:
    """Merge repeated section headings while retaining source-gated text."""
    parts = re.split(r'(?m)^(## [^\n]+)\s*$', report)
    preamble = parts[0].strip()
    groups = {}
    order = []
    for heading, content in zip(parts[1::2], parts[2::2]):
        title = heading.removeprefix('## ').strip()
        if title not in groups:
            groups[title] = []
            order.append(title)
        content = content.strip()
        if content and content not in groups[title]:
            groups[title].append(content)
    main_titles = ('Overview', 'Market Positioning and Growth Outlook', 'Valuation Insights',
                   'Future Developments and Strategic Recommendations')
    def unique_blocks(items):
        seen = set(); result = []
        for item in items:
            for block in re.split(r'\n\s*\n', item):
                block = block.strip()
                if block and block not in seen:
                    seen.add(block); result.append(block)
        return '\n\n'.join(result)
    main = '\n\n'.join('## ' + title + '\n\n'
                       + ('Cited company statements are from the saved filings; analysis is identified separately.\n\n' if title == 'Overview' else '')
                       + unique_blocks(groups.pop(title)) for title in main_titles if title in groups)
    appendix = [preamble] if preamble else []
    for title in order:
        if title in groups:
            appendix.append('### ' + ('Research team investment context' if title == 'Investment Recommendation' else title)
                            + '\n\n' + '\n\n'.join(groups[title]))
    return main, '\n\n'.join(appendix)

def verifier_evidence(verified_text: str) -> str:
    """Return the verifier record that precedes the report narrative.

    The saved verifier file contains both the deterministic marks and the
    source-gated narrative.  The final client report must show the marks and
    semantic review before the Overview, without copying the narrative a
    second time.
    """
    evidence = re.split(r"(?m)^## Overview\s*$", verified_text, maxsplit=1)[0]
    discard = {
        "The saved evidence does not establish the model's numeric detail in this draft.",
        "Here is the revised output:",
    }
    lines = [line for line in evidence.splitlines() if line.strip() not in discard]
    # These are sections inside the final report's Verification record.
    rendered = sanitize_client_text("\n".join(lines)).strip()
    rendered = re.sub(r"(?m)^## (Verification Marks|Verifier Semantic Check)\s*$", r"### \1", rendered)
    return rendered

def add_current_decision(team_report: str, decision: str) -> str:
    """Place the code-derived worksheet action in the recommendation section.

    The worksheet remains the sole authoritative decision source.  This
    display copy lets a reader see the exact Buy, Hold, or Sell action while
    reading the team recommendation, and does not ask a model to restate it.
    """
    match = re.search(r"(?m)^## Investment Recommendation\s*$", team_report)
    if not match:
        return team_report.rstrip() + "\n\n## Investment Recommendation\n\n### Current worksheet decision\n- This is the worksheet's sole authoritative client action.\n" + decision
    following = re.search(r"(?m)^## (?!Investment Recommendation\s*$)", team_report[match.end():])
    end = match.end() + following.start() if following else len(team_report)
    section = team_report[match.end():end].rstrip()
    decision_block = "\n\n### Current worksheet decision\n- This is the worksheet's sole authoritative client action.\n" + decision
    if "### Current worksheet decision" not in section:
        section += decision_block
    # Keep the following report section separate even when the model emitted
    # an empty recommendation body. This is presentation-only; it does not
    # alter the saved source-gated report or worksheet decision.
    suffix = team_report[end:]
    separator = "\n\n" if suffix and not suffix.startswith("\n\n") else ""
    return team_report[:match.end()] + section + separator + suffix


def add_worksheet_valuation(team_report: str, worksheet_text: str) -> str:
    """Copy checked valuation statements into the existing financial section."""
    heading = re.search(r'(?m)^## Valuation Insights\s*$', team_report)
    if not heading:
        return team_report
    next_heading = re.search(r'(?m)^## (?!Valuation Insights\s*$)', team_report[heading.end():])
    end = heading.end() + next_heading.start() if next_heading else len(team_report)
    match = re.search(r'(?ms)^## Price, value, and liquidity\s*\n(.*?)(?=^## |\Z)', worksheet_text)
    if not match:
        return team_report
    prefixes = ('- Component forecast:', '- Forecast model:', '- Low value per share:',
                '- Scenario assumptions ', '- Automatic scenario basis:', '- Terminal value is ',
                '- Discount-rate sensitivity,', '- Implied upside or downside ', '- Price:',
                '- Forecast inputs,', '- not computed:')
    selected = list(dict.fromkeys(line for line in match.group(1).splitlines() if line.startswith(prefixes)))
    if not selected:
        return team_report
    price_value = re.search(r'(?m)^- Price:\s*([\d,.]+) on (\d{4}-\d{2}-\d{2})', match.group(1))
    values = re.search(r'Low value per share:\s*([\d,]+(?:\.\d+)?); mid value per share:\s*([\d,]+(?:\.\d+)?); high value per share:\s*([\d,]+(?:\.\d+)?)', match.group(1))
    if price_value:
        team_report = re.sub(r'(?m)^Valuation assessment: not assessed pending the worksheet[^\n]*\n?', '', team_report)
        team_report = re.sub(r'(?m)^\*\*Valuation limit:\*\*[^\n]*(?:\bpending\b[^\n]*worksheet|worksheet[^\n]*\bwill provide\b)[^\n]*$',
                             '**Valuation limit:** The worksheet reports the filing-time price and any limits on the value estimate.', team_report, flags=re.I)
        if values:
            team_report = re.sub(r'(?m)^\*\*Valuation limit:\*\* Operating evidence can explain the business case, but it cannot establish whether the shares are cheap or expensive without the worksheet[^\n]*\n?', '', team_report)
        # Recompute section boundaries after removing the pre-worksheet warnings.
        heading = re.search(r'(?m)^## Valuation Insights\s*$', team_report)
        following = re.search(r'(?m)^## (?!Valuation Insights\s*$)', team_report[heading.end():])
        end = heading.end() + following.start() if following else len(team_report)
    if values and 'Owner-earnings forecast:' in match.group(1):
        low, mid, high = (float(x.replace(',', '')) for x in values.groups())
        explanation = (f'The worksheet estimates a low, base and high value of ${low:,.2f}, ${mid:,.2f} and ${high:,.2f} per share. '
                       'It forecasts operating cash flow after capital spending and stock compensation. This owner-earnings approximation assumes no net new borrowing; it is not conventional free cash flow to equity. ')
        if price_value:
            explanation += f"The filing-time close was ${float(price_value.group(1).replace(',', '')):,.2f} on {price_value.group(2)}. "
        upside = re.search(r'(?m)^- Implied upside or downside versus the reference price: (.+)$', match.group(1))
        if upside:
            explanation += 'Compared with that price, the scenarios imply ' + upside.group(1) + ' '
        details = re.search(r'(?m)^- Base operating assumptions: (.+)$', match.group(1))
        if details:
            explanation += 'Base operating assumptions: ' + details.group(1) + ' '
        terminal = re.search(r'(?m)^- Long-term capital spending: (.+)$', match.group(1))
        if terminal:
            explanation += 'Long-term capital spending: ' + terminal.group(1) + ' '
        assumptions = re.search(r'(?m)^- Initial base growth assumption: ([^;]+); base equity discount rate: ([^;]+); terminal growth assumption: ([^.]+(?:\.\d+)?%).', match.group(1))
        if assumptions:
            explanation += f'Base assumptions are {assumptions.group(1)} initial growth, a {assumptions.group(2)} discount rate and {assumptions.group(3)} terminal growth. '
        growth_basis = re.search(r'(?m)^- Growth basis: (.+)$', match.group(1))
        if growth_basis:
            explanation += 'Growth basis: ' + growth_basis.group(1) + ' '
        sensitivity = re.search(r'(?m)^- Discount-rate sensitivity[^:]*: ([\d.]+)% gives ([\d,.]+) per share; ([\d.]+)% gives ([\d,.]+) per share', match.group(1))
        if sensitivity:
            a, b, c, d = sensitivity.groups()
            explanation += f'With other base assumptions unchanged, {float(a):g}% and {float(c):g}% discount rates give ${float(b.replace(",", "")):,.2f} and ${float(d.replace(",", "")):,.2f} per share. '
        stress = re.search(r'(?m)^- Favorable reinvestment stress: ([\d,.]+) per share\.', match.group(1))
        if stress:
            explanation += (f"A favorable stress using lower investment intensity and stronger growth gives ${float(stress.group(1).replace(',', '')):,.2f} per share. "
                            'This is an assumption, not a value ceiling. ')
        explanation += 'These estimates depend on future cash generation and assumptions; they are not validated price targets. The full calculations and limitations appear in the worksheet appendix.'
        return team_report[:end].rstrip() + '\n\n**Checked worksheet valuation**\n\n' + explanation + '\n\n' + team_report[end:].lstrip('\n')
    insertion = ('\n\n**Checked worksheet valuation**\n\n'
                 'The worksheet scenarios are illustrative and are not a validated investment target. '
                 'The worksheet is the source for these figures and the final decision.\n\n'
                 + '\n'.join(selected) + '\n\n')
    return team_report[:end].rstrip() + insertion + team_report[end:].lstrip('\n')


def readable_overview(report: str) -> str:
    """Join source-cited business and operating excerpts into short paragraphs."""
    match = re.search(r'(?ms)^## Overview\s*\n(.*?)(?=^## |\Z)', report)
    if not match:
        return report
    text = match.group(1)
    text = re.sub(r'(?m)^(?:Annual filing, (?:business model|sales channel|products and markets|revenue source)|Latest release, reported result|Geographic result|Recent management action):\s*', '', text)
    text = re.sub(r'(?m)^Investor interpretation:\s*', '', text)
    text = re.sub(r'(?m)^Latest release, period:\s*', '', text)
    text = re.sub(r'(?m)^\*\*Insight: Not established from the saved source records\.\*\*\s*', '', text)
    text = re.sub(r'\n\s*\n(?=(?:We |Our |Net revenue |Americas net revenue ))', ' ', text)
    return report[:match.start(1)] + text + report[match.end(1):]


def checked_saved_judgment(body: str, run_dir: Path) -> str:
    """Remove a contradictory old cash-flow claim from the display copy only."""
    from scripts.company_position import annual_fact, comparable
    facts = read_packet(run_dir / 'facts.json')
    cash, capex = annual_fact(facts, 'cash_from_operations'), annual_fact(facts, 'capex')
    if not comparable(cash, capex):
        return body
    concepts = facts.get('concepts', {})
    cash_fact = (concepts.get('cash_from_operations') or {}).get('current') or {}
    capex_fact = (concepts.get('capex') or {}).get('current') or {}
    accession = cash_fact.get('accn')
    selected = (read_packet(run_dir / '02_step_2_output.json').get('10-K') or {}).get('accession')
    if (not accession or accession != capex_fact.get('accn') or accession != selected
            or str(cash[1]) != facts.get('fiscal_year_end') or capex[0] < 0):
        return body
    match = re.search(r'(?ms)^## Judgment\s*\n(.*?)(?=^## |\Z)', body)
    if not match:
        return body
    if cash[0] > capex[0]:
        pattern = r'(?im)^\s*[*-]\s*(?:the company.s\s+)?capital (?:spending|expenditures?|capex)\s+(?:exceeds?|exceeded|outstrips?|outstripped|is greater than|was greater than)\s+(?:its\s+)?(?:cash generation|cash (?:flow|from operations)|operating cash flow)\.?\s*$'
        replacement = '* Annual operating cash flow exceeded capital spending; other cash needs can reduce the amount available to investors.'
        section = re.sub(pattern, replacement, match.group(1))
        return body[:match.start(1)] + section + body[match.end(1):]
    return body


def readable_financial_facts(report: str, run_dir: Path) -> str:
    """Format source-matched annual amount lines without altering the audit."""
    from scripts.company_position import annual_fact
    facts = read_packet(run_dir / 'facts.json')
    labels = {'Revenue': 'total_revenue', 'Operating income': 'operating_income',
              'Net income': 'net_income', 'Cash from operations': 'cash_from_operations',
              'Capital spending': 'capex'}
    def format_line(match):
        label, raw, suffix = match.groups()
        item = annual_fact(facts, labels[label])
        if not item or float(raw.replace(',', '')) != item[0] or item[2] not in suffix:
            return match.group(0)
        value = item[0]
        scale, unit = (1e9, 'B') if abs(value) >= 1e9 else (1e6, 'M')
        if abs(value) < 1e6:
            return match.group(0)
        return f'- {label}: ${value / scale:,.2f}{unit} (year ended {item[1]}).{suffix}'
    result = re.sub(r'(?m)^- (Revenue|Operating income|Net income|Cash from operations|Capital spending): ([\d,]+)\.(.*)$', format_line, report)
    if result != report:
        result = result.replace('Financial facts and ratios below are produced from saved SEC facts and deterministic calculations.',
                                'Annual amounts below use the filing’s reporting currency; ratios use saved SEC facts.')
    return re.sub(r'(?m)^\*\*Insight: Not established from the saved source records\.\*\*\s*\n?', '', result)

def add_on_investment_discussion(run_dir: Path) -> list[str]:
    """State what the two optional add-ons add without changing the rating."""
    peer_path, guidance_path = run_dir / "peer_relative_valuation.json", run_dir / "guidance_monitor.json"
    peer = json.loads(peer_path.read_text(encoding="utf-8")) if peer_path.exists() else {}
    guidance = json.loads(guidance_path.read_text(encoding="utf-8")) if guidance_path.exists() else {}
    peer_conclusion = peer.get("classification", "not established")
    peer_reason = peer.get("reason", "the peer comparison was not available")
    projection = "established" if guidance.get("result_vs_guidance") else "not established"
    projection_detail = (
        "The saved earnings release explicitly compares a reported result with the issuer's prior guidance midpoint."
        if projection == "established" else
        "The saved earnings release does not establish a comparable reported result versus the issuer's prior guidance midpoint."
    )
    return [
        "## Add-on investment discussion",
        f"- **Peer comparison:** {peer_conclusion}. {peer_reason}.",
        f"- **Earnings versus filed projection:** {projection}. {projection_detail}",
        "- **Pricing-in monitor:** not established from filings alone. Compare the first regular-session close after the filing with the saved pre-filing close before treating the result as priced in.",
        "- The worksheet's final Buy, Hold, or Sell decision remains unchanged because these add-ons do not replace its filing-sourced valuation inputs and declared assumptions.",
    ]


def read_packet(path: Path) -> dict:
    """Read one optional add-on packet without letting presentation fail a run."""
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def format_money(value: object) -> str:
    if not isinstance(value, (int, float)):
        return "Not established"
    absolute = abs(float(value))
    if absolute >= 1_000_000_000:
        return f"${float(value) / 1_000_000_000:.2f}B"
    if absolute >= 1_000_000:
        return f"${float(value) / 1_000_000:.1f}M"
    return f"${float(value):,.0f}"


def format_percent(value: object) -> str:
    return f"{float(value):.1%}" if isinstance(value, (int, float)) else "Not established"


def write_client_brief(run_dir: Path, ticker: str, worksheet_text: str, verified_text: str) -> Path:
    """Write a concise, read-only HTML companion to the audit-grade Markdown.

    The HTML uses only saved worksheet, verifier, and add-on artifacts. It
    never recalculates an input or changes the worksheet's client action.
    """
    decision_line = worksheet_decision(worksheet_text)
    decision_match = re.search(r"Recommendation: (Buy|Hold|Sell)\.\*\*\s*(.*)$", decision_line)
    action = decision_match.group(1) if decision_match else "Hold"
    rationale = decision_match.group(2) if decision_match else "See the saved worksheet for the supported decision."
    if decision_match:
        from dashboard_view import recommendation_reasons
        rationale = ' '.join(recommendation_reasons(rationale, worksheet_text))
    value_section = re.search(r'(?ms)^## Price, value, and liquidity\s*\n(.*?)(?=^## |\Z)', worksheet_text)
    value_lines = value_section.group(1).splitlines() if value_section else []
    valuation_summary = [line[2:] for line in value_lines if line.startswith(('- Low value per share:', '- Implied upside or downside', '- Initial base growth assumption:', '- Growth basis:', '- Base operating assumptions:', '- Long-term capital spending:', '- Growth horizon:', '- not computed:', '- Discount-rate sensitivity,', '- Favorable reinvestment stress:', '- Latest trailing cash flow,'))]
    valuation_summary = ' '.join(valuation_summary) if valuation_summary else 'The worksheet does not provide a valuation range.'
    decision_class = {"Buy": "buy", "Hold": "hold", "Sell": "sell"}.get(action, "hold")
    thesis = read_packet(run_dir / "bull_bear_thesis.json")
    guidance = read_packet(run_dir / "guidance_monitor.json")
    if guidance:
        from scripts.guidance_monitor import matched_guidance_summary
        guidance['guidance_action'], guidance['guidance_signal'] = matched_guidance_summary(guidance)
    relative_packet = read_packet(run_dir / "relative_value.json")
    analyst_context = read_packet(run_dir / "analyst_consensus.json")
    relative = relative_packet.get("result", {}) if isinstance(relative_packet.get("result"), dict) else {}
    derived = thesis.get("derived", {}) if isinstance(thesis.get("derived"), dict) else {}
    metrics = thesis.get("metrics", {}) if isinstance(thesis.get("metrics"), dict) else {}
    revenue = metrics.get("total_revenue", {}) if isinstance(metrics.get("total_revenue"), dict) else {}
    net_income = metrics.get("net_income", {}) if isinstance(metrics.get("net_income"), dict) else {}
    marks = re.findall(r"\|\s*\d+\s*\|[^|]*\|\s*(correct|wrong|unsupported)\s*\|", verified_text, re.I)
    counts = {mark: sum(item.lower() == mark for item in marks) for mark in ("correct", "wrong", "unsupported")}
    semantic_packet = read_packet(run_dir / "semantic_verification.json")
    semantic_status = str(semantic_packet.get("status", "not established")).capitalize()
    from scripts.peer_interpretation import interpretation, recent_context
    relative_summary = interpretation(relative_packet.get("target", {}), relative_packet.get("peers", []), relative)
    relative_summary += " " + " ".join(recent_context(run_dir))
    guidance_action = str(guidance.get("guidance_action", "not established")).capitalize()
    guidance_signal = str(guidance.get("guidance_signal", "No filing-based guidance signal was established."))
    guidance_state = "Explicit result-versus-guidance comparison established" if guidance.get("result_vs_guidance") else "No comparable result-versus-guidance calculation established"
    analyst_alignment = str(analyst_context.get("alignment", "not established")).capitalize()
    analyst_recommendation = str(analyst_context.get("recommendation") or "Not established")
    analyst_reason = str(analyst_context.get("reasonableness_check") or analyst_context.get("limitation") or "No external analyst context was available.")
    company_context = ''
    team_path = run_dir / 'investment_report.md'
    if team_path.exists():
        from dashboard_view import section
        team = team_path.read_text(encoding='utf-8')
        overview = section(team, 'Overview')
        position = section(team, 'Market Positioning and Growth Outlook')
        if overview or position:
            selected = [line for line in position.splitlines() if line.startswith(('**Demand momentum:', '**Expansion capacity:', '**Strategic durability:', '**Guidance revision:', 'Management outlook:')) and 'not scored' not in line]
            content = overview + '\n\n' + '\n\n'.join(selected)
            content = sanitize_client_text(content)
            content = re.sub(r'<!--\s*\[source: line\|file=([^|]+)\|line=(\d+)\]\s*-->', r'(Source: \1, line \2)', content)
            content = re.sub(r'<!--.*?-->', '', content).replace('**', '')
            company_context = '<section class="section"><h2>Company overview and demand</h2>' + ''.join('<p>' + html.escape(line.strip()) + '</p>' for line in content.splitlines() if line.strip()) + '</section>'
        from dashboard_view import strategy_highlights
        strategy = strategy_highlights(section(team, 'Future Developments and Strategic Recommendations'))
        if strategy:
            strategy = sanitize_client_text(strategy)
            strategy = re.sub(r'<!--\s*\[source: line\|file=([^|]+)\|line=(\d+)\]\s*-->', r'(Source: \1, line \2)', strategy)
            strategy = re.sub(r'<!--.*?-->', '', strategy).replace('**', '')
            company_context += '<section class="section"><h2>Strategic developments</h2>' + ''.join('<p>' + html.escape(line.strip()) + '</p>' for line in strategy.splitlines() if line.strip()) + '</section>'

    synthesis_conflict = ''
    synthesis_file = run_dir / 'investment_synthesis.md'
    if synthesis_file.exists():
        synthesis_text = synthesis_file.read_text(encoding='utf-8', errors='replace')
        conflict = re.search(r'(?m)^\*\*Evidence in conflict:\*\* (.+)$', synthesis_text)
        if conflict:
            synthesis_conflict = '<p><strong>Evidence in conflict:</strong> ' + html.escape(sanitize_client_text(conflict.group(1))) + '</p>'
    created = read_packet(run_dir / "run_manifest.json").get("created_at", "Saved run")
    growth_baseline = format_percent(derived.get("revenue_growth"))
    margin_baseline = format_percent(derived.get("operating_margin"))
    net_value = net_income.get("current")
    cash_monitor = ("Net income is not positive, so review operating cash flow and capital spending rather than a cash-conversion ratio."
                    if isinstance(net_value, (int, float)) and net_value <= 0
                    else "Compare cash from operations with positive net income in the next filing.")

    def text(value: object) -> str:
        cleaned = sanitize_client_text(str(value))
        if 'Research text was unavailable because the response contained internal instructions.' in cleaned:
            cleaned = 'Research context is unavailable; see the worksheet and verification record.'
        return html.escape(cleaned, quote=True)

    metric_cards = [
        ("Annual revenue", format_money(revenue.get("current"))),
        ("Revenue growth", format_percent(derived.get("revenue_growth"))),
        ("Operating margin", format_percent(derived.get("operating_margin"))),
        ("Free-cash-flow proxy", format_money(derived.get("free_cash_flow_proxy"))),
        ("Cash conversion", format_percent(derived.get("cash_conversion"))),
    ]
    cards = "".join(f"<article class='metric'><span>{text(label)}</span><strong>{text(value)}</strong></article>" for label, value in metric_cards)
    report = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{text(ticker)} | Team Ledger client brief</title>
<style>
:root{{--navy:#071f3d;--blue:#0b4f8a;--ice:#f3f7fb;--line:#d5e1ed;--ink:#14283d;--muted:#5c6c7e;--green:#147a58;--amber:#9a6400;--red:#a73c42}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--ice);color:var(--ink);font:16px/1.55 Arial,sans-serif}}
main{{max-width:1120px;margin:auto;padding:28px 22px 44px}} header{{background:linear-gradient(115deg,var(--navy),var(--blue));color:#fff;padding:30px;border-radius:16px;box-shadow:0 9px 25px #071f3d28}}
header p{{margin:5px 0 0;color:#dcecff}} h1{{margin:0;font-size:2rem}} h2{{font-size:1.05rem;margin:0 0 13px;color:var(--navy)}}
.decision,.section{{background:#fff;border:1px solid var(--line);border-radius:12px;margin-top:18px;padding:20px 22px}}
.decision{{border-left:7px solid var(--amber)}} .decision.buy{{border-color:var(--green)}} .decision.sell{{border-color:var(--red)}}
.eyebrow{{color:var(--muted);font-size:.78rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase}} .action{{font-size:2rem;font-weight:800;margin:2px 0 6px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(185px,1fr));gap:12px}} .metric{{background:#f8fbff;border:1px solid var(--line);border-radius:9px;padding:13px}}
.metric span{{display:block;color:var(--muted);font-size:.84rem}} .metric strong{{font-size:1.2rem}} .signal{{padding:13px 0;border-top:1px solid var(--line)}} .signal:first-of-type{{border-top:0;padding-top:0}}
.label{{display:inline-block;background:#e9f2fb;color:var(--blue);border-radius:999px;font-size:.78rem;font-weight:700;padding:2px 8px;margin-right:7px}}
.note{{color:var(--muted);font-size:.92rem}} footer{{color:var(--muted);font-size:.82rem;margin-top:20px}} code{{background:#edf3f9;padding:2px 5px;border-radius:4px}} @media(max-width:600px){{main{{padding:14px}}header{{padding:22px}}}}
</style></head><body><main>
<header><div class="eyebrow">Team Ledger · client brief</div><h1>{text(ticker)} investment brief</h1><p>Readable companion to the saved, verified Markdown report · {text(created)}</p></header>
<section class="decision {decision_class}"><div class="eyebrow">Worksheet decision — authoritative</div><div class="action">{text(action)}</div><p>{text(rationale)}</p><p class="note">This model-based research conclusion does not guarantee the estimated value or future return.</p>{synthesis_conflict}<p>{text(valuation_summary)}</p><p class="note">Forecast values are illustrative unless the worksheet says otherwise. This brief does not change the worksheet recommendation. Read <code>final_desk_report.md</code> and <code>verified_report.md</code> for the complete evidence and verification record.</p></section>
{company_context}
<section class="section"><h2>Operating snapshot</h2><div class="grid">{cards}</div></section>
<section class="section"><h2>Special-feature investor signals</h2>
<div class="signal"><span class="label">Relative value</span><strong>{text(relative_summary)}</strong><br><span class="note">A relative P/E comparison is context only. It does not replace the filing-sourced worksheet action.</span></div>
<div class="signal"><span class="label">Guidance monitor</span><strong>{text(guidance_action)}</strong> — {text(guidance_signal)}<br><span class="note">{text(guidance_state)}. The desk does not treat a general outlook statement as a quantified beat or miss.</span></div>
<div class="signal"><span class="label">Bull / Base / Bear matrix</span><strong>Next-filing monitor set</strong><br><span class="note">Annual growth baseline: {text(growth_baseline)}; operating margin: {text(margin_baseline)}. {text(cash_monitor)} See the matrix for the full thresholds and sources.</span></div>
<div class="signal"><span class="label">Analyst consensus</span><strong>{text(analyst_alignment)}: {text(analyst_recommendation)}</strong><br><span class="note">{text(analyst_reason)} The external snapshot does not change the worksheet action.</span></div>
</section>
<section class="section"><h2>Evidence and review status</h2><div class="grid"><article class="metric"><span>Numeric marks correct</span><strong>{counts['correct']}</strong></article><article class="metric"><span>Numeric marks wrong</span><strong>{counts['wrong']}</strong></article><article class="metric"><span>Numeric marks unsupported</span><strong>{counts['unsupported']}</strong></article><article class="metric"><span>Semantic review</span><strong>{text(semantic_status)}</strong></article></div><p class="note">Numeric marks and semantic review are separate. A completed model review may identify unresolved issues; a human reader must assess business interpretation and accounting comparability.</p></section>
<footer>This is a learning exercise, not financial advice.<br><br>AI assistance: OpenAI Agents SDK, SEC EDGAR, LSEG Data Library, and Codex. We verified the sources ourselves; the judgments are ours.<br><br>Any remaining errors are our own.</footer>
</main></body></html>"""
    output = run_dir / "client_brief.html"
    output.write_text(report, encoding="utf-8")
    return output

def final_report(run_dir: Path,ticker:str,timings:dict[str,float]) -> Path:
    verified=run_dir/"verified_report.md"; worksheet=sorted(run_dir.glob("worksheet_*.md"))[-1]
    investment=run_dir/"investment_report.md"
    body=worksheet.read_text(encoding="utf-8")
    def saved_section(filename: str, heading: str) -> str:
        path = run_dir / filename
        if path.exists():
            return path.read_text(encoding="utf-8")
        return f"## {heading}\n\n- not computed: this saved run did not finish this add-on. The checked core report and worksheet remain available.\n"

    peer_relative=saved_section("peer_relative_valuation.md", "Peer-relative valuation")
    peer_audit = ''
    if '\n## Peer suitability audit\n' in peer_relative:
        peer_relative, peer_audit = peer_relative.split('\n## Peer suitability audit\n', 1)
    guidance=saved_section("guidance_credibility.md", "Guidance credibility monitor")
    guidance_data = read_packet(run_dir / 'guidance_monitor.json')
    if guidance_data.get('guidance_revisions'):
        from scripts.guidance_monitor import render as render_guidance
        guidance = render_guidance(guidance_data)
    thesis_path = run_dir / "bull_bear_thesis.md"
    thesis = thesis_path.read_text(encoding="utf-8") if thesis_path.exists() else (
        "## Filing-bounded Bull / Base / Bear thesis matrix\n\n"
        "- not computed: this saved run predates the thesis-matrix feature. "
        "A replay preserves the original evidence packet and does not infer a new matrix.\n"
    )
    decision=worksheet_decision(body)
    team_report = investment.read_text(encoding="utf-8") if investment.exists() else verified.read_text(encoding="utf-8")
    team_report = readable_financial_facts(readable_overview(client_team_report(team_report)), run_dir)
    team_report = add_worksheet_valuation(team_report, body)
    team_report, team_appendix = organized_team_sections(team_report)
    evidence = verifier_evidence(verified.read_text(encoding="utf-8"))
    relative = run_dir / "relative_value.md"
    relative_text = relative.read_text(encoding="utf-8") if relative.exists() else (
        "## Relative value analysis\n\n"
        "- not computed: required report section is missing from this saved run.\n"
    )
    synthesis_path = run_dir / "investment_synthesis.md"
    synthesis = synthesis_path.read_text(encoding="utf-8") if synthesis_path.exists() else "## Cross-feature investment synthesis\n\n- not computed: this saved run predates the synthesis feature.\n"
    from dashboard_view import withhold_legacy_peer_conclusions
    saved_relative = read_packet(run_dir / 'relative_value.json')
    saved_peers, saved_target = saved_relative.get('peers', []), saved_relative.get('target', {})
    peer_relative = withhold_legacy_peer_conclusions(peer_relative, saved_peers, saved_target)
    relative_text = withhold_legacy_peer_conclusions(relative_text, saved_peers, saved_target)
    relative_text = re.sub(r'(?m)^## Relative value analysis\s*$', '### Relative value analysis', relative_text, count=1)
    synthesis = withhold_legacy_peer_conclusions(synthesis, saved_peers, saved_target)
    analyst_context = saved_section("analyst_consensus.md", "External analyst-consensus context")
    monitor = ''
    thesis_packet = read_packet(run_dir / 'bull_bear_thesis.json')
    outlook = thesis_packet.get('annual_guidance_scenario') or thesis_packet.get('guidance_scenario') or {}
    try:
        source_name = outlook['source_file']
        source_line = int(outlook['line'])
        target = str(outlook['target'])
        metric = str(outlook['metric'])
        period = str(outlook['period'])
        saved_lines = (run_dir / '8-K_exhibit_99_1.txt').read_text(encoding='utf-8').splitlines()
        period_words = re.findall(r'(?:first|second|third|fourth|full.year|20\d{2})', period.lower())
        nearby = ' '.join(saved_lines[max(0, source_line-13):source_line]).lower()
        if (source_name == '8-K_exhibit_99_1.txt' and 1 <= source_line <= len(saved_lines)
                and re.fullmatch(r'(?:net |total |product )?revenue',metric,re.I)
                and re.fullmatch(r'[\w\s$.,%–—+\-]{1,180}',target)
                and re.fullmatch(r'[\w\s,.:\-]{1,100}',period)
                and period_words and all(word in nearby for word in period_words)
                and target in ' '.join(saved_lines[source_line-1].split())):
            monitor = (f"- What could change the view: compare reported {metric} for {period} with management's {target} range. "
                       f"A result above or below that range, together with a change in margins or cash flow, could change the worksheet assessment. "
                       f"[Source: {source_name}, line {source_line}]")
    except (KeyError, OSError, TypeError, ValueError):
        pass
    if not monitor:
        from scripts.company_position import annual_fact, comparable
        facts = read_packet(run_dir / 'facts.json')
        revenue, operating = annual_fact(facts, 'total_revenue'), annual_fact(facts, 'operating_income')
        if comparable(revenue, operating) and revenue[0] > 0:
            from dashboard_view import money
            monitor = (f"- What could change the view: compare the next annual revenue and operating margin with "
                       f"the year ended {revenue[1]} baseline of {money(revenue[0])} and {operating[0]/revenue[0]:.1%}. "
                       f"A sustained improvement or deterioration in both could change the worksheet assessment. {revenue[2]} {operating[2]}")
    text=[f"# Final desk report: {ticker}","", "## Investment Recommendation", recommendation_opening(decision, body), "",
          "This model-based research conclusion does not guarantee the estimated value or future return.", monitor, "",
          team_report.rstrip(), "", peer_relative.rstrip(), "", relative_text.rstrip(), "", guidance.rstrip(),
          "", thesis.rstrip(), "", synthesis.rstrip(), "", analyst_context.rstrip(),
          "", "## Appendix — verification and methodology", "", f"Filings read: {filings_read(run_dir)}", "",
          team_appendix, "",
          *( ["## Peer suitability audit", peer_audit.strip(), ""] if peer_audit else [] ),
          "## Verification record", evidence or "- No verifier evidence was saved for this run.", "", "## Pipeline timing"]
    text += [f"- {part}: {seconds:.1f} seconds" for part,seconds in timings.items()]
    text += ["", "## Worksheet — sole authoritative client view", checked_saved_judgment(body, run_dir).rstrip()]
    text += [""] + PUBLIC_DISCLOSURE
    from dashboard_view import financial_markdown
    path=run_dir/"final_desk_report.md"; path.write_text(financial_markdown("\n".join(text)+"\n"),encoding="utf-8")
    write_client_brief(run_dir, ticker, body, verified.read_text(encoding="utf-8"))
    return path
def save_discount_inputs(run_dir: Path, accepted: str) -> None:
    """Save optional dated benchmark and Treasury inputs; absence is not fatal."""
    import csv
    import io
    import requests
    output = run_dir / 'discount_inputs.json'
    benchmark_path = run_dir / 'discount_benchmark.json'
    try:
        market = read_packet(run_dir / 'market_data.json')
        as_of = dt.date.fromisoformat(str(market['valuation_price']['date']))
        moment = dt.datetime.fromisoformat(accepted.replace('Z', '+00:00'))
        if moment.tzinfo is not None:
            from zoneinfo import ZoneInfo
            moment = moment.astimezone(ZoneInfo('America/New_York')).replace(tzinfo=None)
        vintage = (moment.date() - dt.timedelta(days=1)).isoformat()
        process = subprocess.run([sys.executable, str(MARKET), '--symbol', 'SPY', '--output', str(benchmark_path), '--period', '1y', '--accepted', accepted],
                                 cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        benchmark = read_packet(benchmark_path)
        if process.returncode or not benchmark.get('rows'):
            raise ValueError('benchmark unavailable')
        response = requests.get('https://alfred.stlouisfed.org/graph/alfredgraph.csv',
                                params={'id': 'DGS10', 'vintage_date': vintage, 'cosd': (as_of-dt.timedelta(days=14)).isoformat(), 'coed': as_of.isoformat()}, timeout=10)
        response.raise_for_status()
        observations = []
        reader = csv.DictReader(io.StringIO(response.text))
        column = 'DGS10_' + vintage.replace('-', '')
        if reader.fieldnames != ['observation_date', column]:
            raise ValueError('Treasury vintage does not match')
        for row in reader:
            try:
                day = dt.date.fromisoformat(row['observation_date'])
                value = float(row[column])
                if as_of-dt.timedelta(days=7) <= day <= as_of and 0 < value < 20:
                    observations.append({'date': day.isoformat(), 'yield_percent': value})
            except (KeyError, TypeError, ValueError):
                continue
        if not observations:
            raise ValueError('Treasury rate unavailable')
        data = {'status': 'available', 'benchmark': {'symbol': 'SPY', 'source': benchmark.get('source', ''), 'rows': benchmark['rows']},
                'treasury': {'series': 'DGS10', 'source': 'Federal Reserve via ALFRED', 'vintage_date': vintage, 'observations': observations}}
        output.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError, requests.RequestException):
        # Reuse a saved point-in-time benchmark only for the same issuer and
        # earnings release, and only when it passes the normal dated-input
        # checks against this run's own market history.
        from scripts.cost_of_equity import estimate
        selection = read_packet(run_dir / '02_step_2_output.json')
        release = selection.get('8-K') or {}
        ticker = str(read_packet(run_dir / 'run_manifest.json').get('ticker') or '').upper()
        if re.fullmatch(r'[A-Z][A-Z0-9.\-]{0,14}', ticker):
            for previous in sorted(run_dir.parent.glob(ticker + '_*'), reverse=True):
                if previous == run_dir:
                    continue
                old_release = (read_packet(previous / '02_step_2_output.json').get('8-K') or {})
                if not release.get('accession') or old_release.get('accession') != release.get('accession') or old_release.get('accepted') != release.get('accepted'):
                    continue
                saved = read_packet(previous / 'discount_inputs.json')
                try:
                    own_market = read_packet(run_dir / 'market_data.json')
                    day = own_market['valuation_price']['date']
                    if estimate(own_market, saved, .05, day, accepted):
                        output.write_text(json.dumps(saved, indent=2) + '\n', encoding='utf-8')
                        return
                except (OSError, KeyError, TypeError, ValueError):
                    continue
        output.write_text(json.dumps({'status': 'unavailable', 'reason': 'dated benchmark or Treasury evidence is unavailable'}) + '\n', encoding='utf-8')


def pipeline(ticker:str,run_dir:Path,timings:dict[str,float],peers:list[str]) -> Path:
    agent_command=[sys.executable,str(ROOT/"agent_team.py"),ticker,"--run-dir",str(run_dir)]
    if peers: agent_command += ["--peers", *peers]
    _,timings["agent team"]=execute(agent_command,"agent team")
    registry_started=time.monotonic(); attached=attach_matching_registry(run_dir,ticker); timings["registry match"]=time.monotonic()-registry_started
    print(f"registry match: {timings['registry match']:.1f} seconds ({'matched' if attached else 'not applicable'})")
    market=run_dir/"market_data.json"
    accepted = earnings_accepted_time(run_dir)
    _,timings["market data"]=execute([sys.executable,str(MARKET),"--symbol",ticker,"--output",str(market),"--period","1y","--accepted",accepted],"market data")
    started = time.monotonic()
    save_discount_inputs(run_dir, accepted)
    timings['discount inputs'] = time.monotonic() - started
    command=[sys.executable,str(WORKSHEET),"--run-dir",str(run_dir),"--settings",str(ROOT/"worksheet_settings.json"),"--persona",str(ROOT/"worksheet_persona.md"),"--market-data",str(market),"--env-file",str(ROOT/".env")]
    if (run_dir/"registry.json").exists(): command += ["--registry",str(run_dir/"registry.json")]
    _,timings["worksheet"]=execute(command,"worksheet")
    sheet=sorted(run_dir.glob("worksheet_*.md"))[-1]
    _,timings["worksheet hook"]=execute([sys.executable,str(HOOK),"--worksheet",str(sheet),"--settings",str(ROOT/"worksheet_settings.json"),"--market-data",str(market)],"worksheet hook")
    append_final_decision(run_dir/"verified_report.md", worksheet_decision(sheet.read_text(encoding="utf-8")))
    # Save the normal desk artifact before the report-enrichment sections.
    # A section failure writes its limitation and cannot erase the checked core report.
    add_on_placeholder(run_dir,"peer_relative_valuation.md","Peer-relative valuation")
    add_on_placeholder(run_dir,"guidance_credibility.md","Guidance credibility monitor")
    add_on_placeholder(run_dir,"relative_value.md","Relative value analysis",required_section=True)
    add_on_placeholder(run_dir,"bull_bear_thesis.md","Filing-bounded Bull / Base / Bear thesis matrix",required_section=True)
    add_on_placeholder(run_dir,"investment_synthesis.md","Cross-feature investment synthesis",required_section=True)
    add_on_placeholder(run_dir,"analyst_consensus.md","External analyst-consensus context",required_section=True)
    started=time.monotonic(); report=final_report(run_dir,ticker,timings); timings["final report"]=time.monotonic()-started
    print(f"final report: {timings['final report']:.1f} seconds")
    # The checked core report is available before optional enrichments finish.
    # Print its path now so the UI can show it even if a later add-on records
    # an honest limitation or the external provider becomes unavailable.
    print(f"Final desk report: {report}")
    _,timings["peer-relative valuation"]=execute_add_on([sys.executable,str(RELATIVE),"--run-dir",str(run_dir)],"peer-relative valuation",run_dir,"peer_relative_valuation.md","Peer-relative valuation")
    _,timings["relative value test"]=execute_add_on([sys.executable,str(RELATIVE_VALUE),"--run-dir",str(run_dir)],"relative value test",run_dir,"relative_value.md","Relative value analysis",required_section=True)
    _,timings["bull/base/bear thesis matrix"]=execute_add_on([sys.executable,str(BULL_BEAR),"--run-dir",str(run_dir)],"bull/base/bear thesis matrix",run_dir,"bull_bear_thesis.md","Filing-bounded Bull / Base / Bear thesis matrix",required_section=True)
    _,timings["analyst-consensus context"]=execute_add_on([sys.executable,str(ANALYST_CONTEXT),"--run-dir",str(run_dir)],"analyst-consensus context",run_dir,"analyst_consensus.md","External analyst-consensus context",required_section=True)
    _,timings["cross-feature synthesis"]=execute_add_on([sys.executable,str(SYNTHESIS),"--run-dir",str(run_dir)],"cross-feature synthesis",run_dir,"investment_synthesis.md","Cross-feature investment synthesis",required_section=True)
    report=final_report(run_dir,ticker,timings)
    _,timings["final report hook"]=execute([sys.executable,str(HOOK),"--worksheet",str(sheet),"--final-report",str(report),"--settings",str(ROOT/"worksheet_settings.json"),"--market-data",str(market)],"final report hook")
    return report
def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument("input",nargs="?",help="Ticker symbol or the word screen"); parser.add_argument("--start-date",default=(dt.date.today()-dt.timedelta(days=365)).isoformat()); parser.add_argument("--live",action="store_true"); parser.add_argument("--replay",type=Path); parser.add_argument("--conference-call-file",type=Path); parser.add_argument("--conference-call-source"); parser.add_argument("--peers",nargs="*",default=[],help="Optional peer ticker overrides; otherwise the desk detects competitors named in the target 10-K")
    args=parser.parse_args()
    if args.replay:
        manifest = args.replay / "run_manifest.json"
        ticker = json.loads(manifest.read_text(encoding="utf-8")).get("ticker", args.replay.name.split("_", 1)[0]) if manifest.exists() else args.replay.name.split("_", 1)[0]
        # Reassemble only from saved artifacts.  This updates presentation
        # changes without a model, network request, or a re-run of any part.
        if (args.replay / "verified_report.md").exists() and list(args.replay.glob("worksheet_*.md")):
            final_report(args.replay, str(ticker), {})
        report=args.replay/"final_desk_report.md"
        if not report.exists():
            report=args.replay/"desk_report.md"
        if not report.exists(): raise RuntimeError("saved folder lacks final_desk_report.md or legacy desk_report.md")
        sheets=sorted(args.replay.glob("worksheet_*.md")); market=args.replay/"market_data.json"
        if not sheets or not market.exists(): raise RuntimeError("saved folder lacks the worksheet or market-data artifact")
        execute([sys.executable,str(HOOK),"--worksheet",str(sheets[-1]),"--final-report",str(report),"--settings",str(ROOT/"worksheet_settings.json"),"--market-data",str(market)],"replay hook")
        print(f"Final desk report: {report}"); return
    if not args.input:
        parser.error("input is required unless --replay is used")
    if bool(args.conference_call_file) != bool(args.conference_call_source):
        parser.error("--conference-call-file and --conference-call-source must be supplied together")
    started=dt.datetime.now().astimezone(); timings={}; run_dir: Path | None = None
    try:
        selection_started=time.monotonic()
        if args.input.lower()=="screen":
            staged=make_run("SCREEN",started,args.live)
            _,timings["seeker"]=run_seeker(staged,args.start_date)
            ticker=top_screen_ticker(staged)
            run_dir=staged.with_name(f"{clean_name(ticker)}_{started:%Y-%m-%d_%H-%M-%S_%Z}")
            staged.rename(run_dir)
        else:
            ticker=args.input.upper()
            run_dir=make_run(ticker,started,args.live)
        if args.conference_call_file:
            save_conference_call(run_dir, args.conference_call_file, args.conference_call_source)
        timings["ticker selection"]=time.monotonic()-selection_started
        print(f"ticker selection: {timings['ticker selection']:.1f} seconds")
        report=pipeline(ticker,run_dir,timings,[peer.upper() for peer in args.peers])
        print(f"Final desk report: {report}")
    except Exception as error: print(f"Desk failed in {run_dir.name if run_dir else 'new run'}: {error}",file=sys.stderr); raise SystemExit(1)
if __name__=="__main__": main()
