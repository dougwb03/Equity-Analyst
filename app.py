#!/usr/bin/env python3
"""Local browser interface for the fixed-order equity research desk."""
from __future__ import annotations

import re
import json
import html
import tempfile
import logging
from datetime import date, timedelta

import altair as alt
import pandas as pd
from bs4 import BeautifulSoup
from dashboard_view import dashboard_data, price_rows, price_window, money, percent, safe_error, section, financial_statement, latest_release_profile, quarterly_income, quarterly_value, financial_markdown, packet, strategy_highlights, report_summary, investment_factsheet, verification_rows_for_display, withhold_legacy_peer_conclusions, scenario_cards, investment_snapshot, recommendation_reasons
from desk import sanitize_client_text
import os
import shlex
import subprocess
import sys
import queue
import threading
import time
from datetime import datetime
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components


ROOT = Path(__file__).resolve().parent
NODE_PATTERN = re.compile(r"^(?:Step [1-7]|Research Analyst|Financial Analyst|Investment Advisor|Strategy Manager(?: compile)?|Permitted rework|Verifier(?: model check)?) starting")
STALL_SECONDS = max(1, int(os.environ.get("DESK_STALL_SECONDS", "120")))


def peers_from_text(value: str) -> list[str]:
    """Accept comma- or space-separated peer ticker symbols."""
    peers = [item.upper() for item in re.split(r"[\s,]+", value.strip()) if item]
    invalid = [item for item in peers if not re.fullmatch(r"[A-Z.]{1,10}", item)]
    if invalid:
        raise ValueError("Use ticker symbols of up to 10 letters, with an optional period.")
    return peers


def report_for_page(report: str) -> str:
    """Hide verifier metadata that a browser Markdown renderer can misread.

    The saved report keeps the HTML comments for machine verification. The
    page already shows each citation in the Verification Marks table, so the
    reader does not need those hidden records in the rendered prose.
    """
    return financial_markdown(re.sub(r"\s*<!--\s*\[source:.*?\]\s*-->", "", report, flags=re.I))


def run_desk(input_value: str, live: bool, peers: list[str]) -> tuple[int, str, Path | None]:
    """Run the fixed pipeline command and return its assembled desk report."""
    command = [sys.executable, "-u", str(ROOT / "desk.py"), input_value]
    if live:
        command.append("--live")
    if peers:
        command.extend(["--peers", *peers])

    log: list[str] = []
    report_path: Path | None = None
    status = st.empty()
    provider_notice = st.empty()
    with st.expander("Technical run log", expanded=False):
        terminal = st.empty()
    active = "Starting desk"

    with subprocess.Popen(
        command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, bufsize=1,
    ) as process:
        assert process.stdout is not None
        events: queue.Queue[str | None] = queue.Queue()

        def collect_output() -> None:
            assert process.stdout is not None
            for raw_line in process.stdout:
                events.put(raw_line)
            events.put(None)

        reader = threading.Thread(target=collect_output, daemon=True)
        reader.start()
        started = time.monotonic()
        step_started = last_progress = started
        stream_closed = False
        while not stream_closed:
            try:
                raw_line = events.get(timeout=0.4)
            except queue.Empty:
                now = time.monotonic()
                elapsed, step_elapsed, quiet = (int(now - value) for value in (started, step_started, last_progress))
                detail = f"{active} · run {elapsed}s · step {step_elapsed}s · no progress update for {quiet}s"
                if quiet >= STALL_SECONDS:
                    status.warning(f"Possible stall: {detail}. The process is still running; the cause is unknown. Check the log below and allow more time.")
                else:
                    status.info(f"Running: {detail}")
                terminal.code("\n".join(log[-80:]) or "Waiting for desk output…", language="text")
                continue
            if raw_line is None:
                stream_closed = True
                continue
            line = raw_line.rstrip()
            log.append(line)
            if "provider request failed (" in line and "deterministic fallback" in line:
                provider_notice.warning("A model request failed. The desk used a deterministic fallback for that role. Review the run log and report.")
            if line:
                last_progress = time.monotonic()
            if NODE_PATTERN.match(line):
                active = line.removesuffix(" starting...")
                step_started = time.monotonic()
            elif line.startswith("Desk stage starting: "):
                active = line.removeprefix("Desk stage starting: ")
                step_started = time.monotonic()
            if line.startswith("Final desk report:"):
                report_path = Path(line.removeprefix("Final desk report:").strip())
            elif line.startswith("Desk report:"):
                report_path = Path(line.removeprefix("Desk report:").strip())
            terminal.code("\n".join(log[-80:]), language="text")
        reader.join(timeout=1)
        exit_code = process.wait()

    if report_path and report_path.exists():
        if exit_code == 0:
            status.success("The fixed pipeline completed.")
        else:
            status.warning("A partial report exists, but the run did not complete every required stage. Review the technical log before using it.")
    else:
        status.error(safe_error(active))
    return exit_code, "\n".join(log), report_path


def run_spinoff_seeker(start_date: str) -> tuple[int, str, Path | None]:
    """Run the EDGAR screen and return its saved Markdown report."""
    output_dir = ROOT / "spinoff_runs" / f"page_{datetime.now():%Y-%m-%d_%H-%M-%S}"
    seeker_dir = ROOT / "skills" / "sec-spinoff-seeker" / "scripts"
    close_command = (
        f"{shlex.quote(sys.executable)} {shlex.quote(str(seeker_dir / 'closes_reader.py'))} "
        "--symbol {symbol} --distribution-date {date} --regular-way-date {regular_way_date} --mode {mode}"
    )
    command = [
        sys.executable, "-u", str(seeker_dir / "seeker.py"),
        "--start-date", start_date, "--env-file", str(ROOT / ".env"),
        "--output-dir", str(output_dir), "--factors", str(ROOT / "spinoff_factors.json"),
        "--closes-reader", close_command,
    ]
    process = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
    log = process.stdout + process.stderr
    reports = sorted(output_dir.glob("report_*.md"))
    return process.returncode, log, reports[-1] if reports else None


st.set_page_config(page_title="Team Ledger | Equity Research Desk", page_icon="📈", layout="wide")

# Presentation styling only. The inputs, commands, saved artifacts, and desk
# pipeline below remain unchanged.
st.markdown("""
<style>
    :root {
        --ledger-navy: #101d2e;
        --ledger-blue: #213b57;
        --ledger-sky: #3e7776;
        --ledger-ice: #f4f6f7;
        --ledger-line: #dce4e7;
        --ledger-ink: #172b3d;
    }
    .stApp { background: var(--ledger-ice); color: var(--ledger-ink); }
    [data-testid="stHeader"] { background: rgba(244, 246, 247, 0.96); }
    [data-testid="stMainBlockContainer"] { max-width: 1440px; padding-top: 4.5rem; }
    [data-testid="stSidebar"] { background: var(--ledger-navy); }
    .ledger-masthead { display: flex; justify-content: space-between; align-items: center;
        padding: 0 0 1.15rem; gap: 1rem; }
    .ledger-brand { display: flex; align-items: center; gap: 0.75rem; }
    .ledger-mark { display: grid; place-items: center; width: 38px; height: 38px;
        border: 1px solid #42655f; border-radius: 9px; color: #315f59;
        font-size: 0.92rem; font-weight: 800; letter-spacing: 0.02em; }
    .ledger-brand-name { color: #16283a; font-size: 0.94rem; font-weight: 750;
        letter-spacing: 0.025em; line-height: 1.1; }
    .ledger-brand-sub { color: #70828e; font-size: 0.65rem; font-weight: 700;
        letter-spacing: 0.15em; text-transform: uppercase; margin-top: 0.3rem; }
    .ledger-masthead-note { color: #6b7f89; font-size: 0.72rem; font-weight: 650;
        letter-spacing: 0.11em; text-transform: uppercase; }
    .ledger-hero { position: relative; overflow: hidden; background: #102339;
        border: 1px solid #263c4e; border-radius: 16px; color: #ffffff;
        display: grid; grid-template-columns: minmax(0, 1.45fr) minmax(240px, 0.65fr);
        gap: 2.5rem; margin: 0 0 1.35rem; padding: 2.35rem 2.65rem;
        box-shadow: 0 12px 30px rgba(15, 32, 48, 0.12); }
    .ledger-hero:before { content: ""; position: absolute; inset: 0;
        background: radial-gradient(ellipse at 82% 8%, rgba(99, 157, 146, 0.16), transparent 43%);
        pointer-events: none; }
    .ledger-hero-copy, .ledger-hero-aside { position: relative; }
    .ledger-kicker { color: #a8d0c5; font-size: 0.68rem; font-weight: 800;
        letter-spacing: 0.16em; text-transform: uppercase; margin-bottom: 0.85rem; }
    .ledger-hero h1 { color: #ffffff; font-family: Georgia, 'Times New Roman', serif;
        font-size: clamp(2rem, 3.5vw, 3.1rem); font-weight: 500; letter-spacing: -0.025em;
        line-height: 1.1; margin: 0; }
    .ledger-hero p { color: #c4d2da; font-size: 0.99rem; line-height: 1.6;
        margin: 0.95rem 0 0; max-width: 620px; }
    .ledger-hero-aside { align-self: center; border-left: 1px solid rgba(214,232,226,.2);
        padding-left: 1.6rem; }
    .ledger-aside-label { color: #a8d0c5; font-size: 0.66rem; font-weight: 800;
        letter-spacing: 0.14em; text-transform: uppercase; margin-bottom: 1rem; }
    .ledger-aside-row { display: flex; justify-content: space-between; gap: 1rem;
        border-top: 1px solid rgba(214,232,226,.15); padding: 0.7rem 0;
        color: #ecf3f2; font-size: 0.83rem; }
    .ledger-aside-row span { color: #b9cacd; }
    .ledger-section-kicker { color: #55766f; font-size: 0.68rem; font-weight: 800;
        letter-spacing: 0.14em; text-transform: uppercase; margin: 1.15rem 0 0.3rem; }
    .ledger-empty { background: #fff; border: 1px solid var(--ledger-line); border-radius: 12px;
        padding: 1.4rem 1.5rem; margin: 1rem 0; }
    .ledger-empty h3 { color: var(--ledger-navy); font-size: 1.08rem; margin: 0 0 0.45rem; }
    .ledger-empty p { color: #607482; font-size: 0.9rem; line-height: 1.55; margin: 0; }
    .ledger-features { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 0.9rem; margin: 0.9rem 0 0.5rem; }
    .ledger-feature { background: #fff; border: 1px solid var(--ledger-line); border-radius: 12px;
        padding: 1.1rem 1.2rem; min-height: 132px; }
    .ledger-feature-number { color: #5a8b80; font-size: 0.68rem; font-weight: 800;
        letter-spacing: 0.1em; margin-bottom: 0.55rem; }
    .ledger-feature h4 { color: #203647; font-size: 0.94rem; margin: 0 0 0.4rem; }
    .ledger-feature p { color: #657b88; font-size: 0.83rem; line-height: 1.5; margin: 0; }
    .stTabs [data-baseweb="tab-list"] { gap: 0.35rem; border-bottom: 1px solid var(--ledger-line); }
    .stTabs [data-baseweb="tab"] { background: transparent; border: 0; border-radius: 6px 6px 0 0;
        color: #536a78; font-weight: 650; padding: 0.7rem 1rem; }
    .stTabs [aria-selected="true"] { background: #e4eeeb; color: #163f3b; }
    .stButton > button, .stFormSubmitButton > button { background: #173e3b; border: 1px solid #173e3b;
        border-radius: 7px; color: #fff; font-weight: 700; }
    .stButton > button:hover, .stFormSubmitButton > button:hover { background: #285b55;
        border-color: #285b55; color: #fff; }
    [data-testid="stTextInput"] input { background: #fff; border-color: #b8c9cd; border-radius: 7px; }
    [data-testid="stExpander"] { background: #fff; border: 1px solid var(--ledger-line); border-radius: 10px; }
    [data-testid="stMetric"] { background: #fff; border: 1px solid var(--ledger-line);
        border-left: 4px solid #50877c; border-radius: 9px; padding: 0.75rem 0.9rem; }
    [data-testid="stMetricValue"] { color: #173e4c; }
    .decision-copy { background: #edf5f3; border-left: 4px solid #33766b;
        border-radius: 8px; padding: 1rem 1.15rem; color: #173b3b; line-height: 1.55; }
    .decision-copy p { margin: 0; }
    .scenario-card { height: 100%; min-height: 220px; border: 1px solid #d4e1df;
        border-top: 4px solid #418970; border-radius: 10px; background: #f0f8f3;
        padding: 1rem 1.1rem; color: #173b32; }
    .scenario-card.base { background: #f0f5fa; border-color: #d6e2ec; border-top-color: #537ca4; color: #203b55; }
    .scenario-card.bear { background: #fcf3f2; border-color: #eedcda; border-top-color: #b9645d; color: #59332f; }
    .scenario-title { font-size: 1.05rem; font-weight: 750; margin-bottom: .35rem; }
    .scenario-card p { margin: .35rem 0; line-height: 1.45; font-size: .9rem; }
    .scenario-value { font-size: 1.3rem; font-weight: 750; margin-top: .65rem; }
    .scenario-label { font-size: .76rem; color: #536b71; }
    .stProgress > div > div > div > div { background: var(--ledger-sky); }
    [data-testid="stMarkdownContainer"] table { display: block; width: 100%; max-width: 100%; overflow-x: auto; }
    [data-testid="stMarkdownContainer"] th, [data-testid="stMarkdownContainer"] td {
        vertical-align: top; word-break: normal; overflow-wrap: normal; }
    [data-testid="stMarkdownContainer"] td:last-child { overflow-wrap: anywhere; }
    h2, h3 { color: var(--ledger-navy); }
    @media (max-width: 700px) {
        .ledger-masthead-note { display: none; }
        .ledger-hero { grid-template-columns: 1fr; gap: 1.5rem; padding: 1.65rem; }
        .ledger-hero-aside { border-left: 0; border-top: 1px solid rgba(214,232,226,.2);
            padding: 1rem 0 0; }
        .ledger-features { grid-template-columns: 1fr; }
        .ledger-feature { min-height: 0; }
        .scenario-card { height: auto; min-height: 0; margin-bottom: .75rem; }
    }
</style>
<div class="ledger-masthead">
  <div class="ledger-brand"><div class="ledger-mark">TL</div><div>
    <div class="ledger-brand-name">TEAM LEDGER</div><div class="ledger-brand-sub">Equity Research Desk</div>
  </div></div>
  <div class="ledger-masthead-note">Independent research workspace</div>
</div>
<div class="ledger-hero">
  <div class="ledger-hero-copy">
    <div class="ledger-kicker">Equity research · Filing first</div>
    <h1>Research with<br>the evidence in view.</h1>
    <p>Explore a company through its filings, financials, and market context. Bring the research together in one decision-focused workspace.</p>
  </div>
  <div class="ledger-hero-aside">
    <div class="ledger-aside-label">Inside the desk</div>
    <div class="ledger-aside-row"><span>Company evidence</span><strong>SEC filings</strong></div>
    <div class="ledger-aside-row"><span>Market context</span><strong>LSEG data</strong></div>
    <div class="ledger-aside-row"><span>Client view</span><strong>Worksheet led</strong></div>
  </div>
</div>
""", unsafe_allow_html=True)

@st.cache_data(ttl=900, show_spinner=False)
def refresh_market(symbol: str) -> dict:
    """Use the existing LSEG reader only when the user asks for a refresh."""
    reader = ROOT / "skills" / "filing-valuation-worksheet" / "scripts" / "market_data_reader.py"
    with tempfile.TemporaryDirectory() as temporary:
        output = Path(temporary) / "market.json"
        try:
            result = subprocess.run([sys.executable, str(reader), "--symbol", symbol, "--output", str(output), "--period", "1y"], cwd=ROOT, capture_output=True, text=True, timeout=90)
            if result.returncode or not output.exists():
                logging.error("LSEG refresh failed: %s", result.stderr or result.stdout)
                return {}
            data = json.loads(output.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError, subprocess.TimeoutExpired):
            logging.exception("LSEG refresh failed")
            return {}


def selected_report() -> Path | None:
    value = st.session_state.get("last_report")
    path = Path(value) if value else None
    return path if path and path.exists() else None


def metric(label: str, value: str, help_text: str | None = None) -> None:
    st.metric(label, value, help=help_text)


st.markdown('<div class="ledger-section-kicker">Research workspace</div>', unsafe_allow_html=True)
saved_reports = sorted([*(ROOT / "runs").glob("**/final_desk_report.md"), *(ROOT / "runs").glob("**/desk_report.md")], reverse=True)
saved_options = {str(path.relative_to(ROOT)): path for path in saved_reports}
with st.expander("Run the desk or open saved research", expanded=not bool(selected_report())):
    if saved_options:
        selected_run = st.selectbox("Open a saved run", options=[""] + list(saved_options), format_func=lambda value: "Select a saved run" if not value else value)
        if selected_run and st.session_state.get("selected_run") != selected_run:
            st.session_state["last_report"] = str(saved_options[selected_run])
            st.session_state["selected_run"] = selected_run
            st.session_state.pop("market_refresh", None)
    with st.form("run_desk"):
        desk_input = st.text_input("Ticker or screen", placeholder="TICKER or screen", max_chars=10).strip().upper()
        peers_text = st.text_input("Peer override (optional)", placeholder="TICKER1, TICKER2")
        live = st.checkbox("Save as a live run", value=False)
        submitted = st.form_submit_button("Run desk", type="primary")
    if submitted:
        try:
            if desk_input != "SCREEN" and not re.fullmatch(r"[A-Z.]{1,10}", desk_input):
                raise ValueError("Enter one valid ticker symbol or screen.")
            peers = peers_from_text(peers_text)
        except ValueError as error:
            st.error(str(error))
        else:
            st.subheader("Run progress")
            try:
                exit_code, log, report_path = run_desk(desk_input.lower(), live, peers)
                st.session_state["last_log"] = log
                if exit_code == 0 and report_path:
                    st.session_state["last_report"] = str(report_path)
                    st.session_state.pop("market_refresh", None)
                else:
                    st.error("The new run did not complete all required checks. It has not replaced the selected report.")
            except (OSError, subprocess.SubprocessError):
                logging.exception("Unable to start desk")
                st.error(safe_error("startup"))

report = selected_report()
if report:
    st.caption(f"Selected saved run: {report.parent.name}")
dashboard_tab, summary_tab, report_tab, brief_tab, features_tab, statements_tab = st.tabs(["Dashboard", "Report Summary", "Final Desk Report", "Client Brief", "Unique Features", "Financial Statements"])

with dashboard_tab:
    if not report:
        st.markdown("""
        <div class="ledger-empty"><h3>Your research starts here</h3>
        <p>Enter a ticker or open a saved run above to see its investment dashboard, research report, and financial statements.</p></div>
        <div class="ledger-features">
          <div class="ledger-feature"><div class="ledger-feature-number">01 / COMPANY</div><h4>Understand the business</h4><p>Read reported results, operating trends, and management guidance in context.</p></div>
          <div class="ledger-feature"><div class="ledger-feature-number">02 / VALUATION</div><h4>Examine the evidence</h4><p>Review the worksheet, peer comparisons, and the assumptions behind the analysis.</p></div>
          <div class="ledger-feature"><div class="ledger-feature-number">03 / DECISION</div><h4>Follow the investment view</h4><p>See the desk’s recommendation, its supporting reasons, and the risks to monitor.</p></div>
        </div>
        """, unsafe_allow_html=True)
    else:
        data = dashboard_data(report.parent, report)
        recommendation = data['recommendation']
        manifest, annual, forecast, peer = data['manifest'], data['annual'], data['forecast'], data['peer']
        semantic = report.parent / 'semantic_verification.json'
        try:
            semantic_status = json.loads(semantic.read_text(encoding='utf-8')).get('status')
        except (OSError, ValueError, AttributeError):
            semantic_status = None
        st.subheader('Investment Recommendation')
        if not recommendation:
            st.warning("The worksheet recommendation is unavailable. Open the technical report and verify the run before using it.")
        else:
            name = manifest.get('company') or manifest.get('ticker') or report.parent.name
            st.subheader(f"{name} · {manifest.get('ticker', '')}")
            current_market = st.session_state.get('market_refresh', {})
            shown_market = current_market.get('data') if current_market.get('run') == str(report) else data['market']
            shown_rows = price_rows(shown_market or {})
            if shown_rows:
                st.markdown(report_for_page(f"**{money(shown_rows[-1]['close'])}** · daily close {shown_rows[-1]['date']}"))
            cols = st.columns([1, 3])
            cols[0].metric("Worksheet recommendation", recommendation.upper())
            points = recommendation_reasons(data['rationale'].replace('\\$', '$'), data['worksheet'])
            cols[1].markdown('<div class="decision-copy"><p><strong>Why this view:</strong></p><ul>'
                             + ''.join('<li>' + html.escape(point) + '</li>' for point in points) + '</ul></div>', unsafe_allow_html=True)
            reference = re.search(r'(?m)^- Price:\s*([\d,.]+) on (\d{4}-\d{2}-\d{2})', data['worksheet'])
            if reference:
                st.caption(f"Worksheet reference price: ${reference.group(1)} on {reference.group(2)}.")
            st.caption("This model-based research conclusion does not guarantee the estimated value or future return.")
            st.caption("Conviction: " + data['conviction'].split(';', 1)[0].rstrip('.'))
            if recommendation == 'Hold' and re.search(r'valuation.data limit|valuation.method limit|evidence limit|not computed|unavailable|unresolved equity.bridge|method is not validated', data['rationale'], re.I):
                st.info("This Hold reflects a valuation or evidence limitation. It is not necessarily an affirmative investment view.")
        if report.name != 'final_desk_report.md' or not (report.parent / 'verified_report.md').exists():
            st.warning('This saved report may be incomplete. Check the verification records before relying on it.')
        if semantic_status != 'completed':
            st.warning('Some research checks are incomplete. Review the Final Desk Report before relying on this result.')
        synthesis_path = report.parent / 'investment_synthesis.md'
        if synthesis_path.exists():
            synthesis_text = synthesis_path.read_text(encoding='utf-8', errors='replace')
            conflict = re.search(r'(?m)^\*\*Evidence in conflict:\*\* .+$', synthesis_text)
            if conflict:
                st.markdown(report_for_page(sanitize_client_text(conflict.group(0))), unsafe_allow_html=False)
        from scripts.peer_interpretation import interpretation, result_supported
        relative_packet = packet(report.parent / 'relative_value.json')
        if result_supported(relative_packet.get('peers', []), relative_packet.get('result', {}), relative_packet.get('target', {})):
            st.markdown(report_for_page('**Relative valuation:** ' + interpretation(relative_packet.get('target', {}), relative_packet.get('peers', []), relative_packet.get('result', {}))))
        report_body = report.read_text(encoding='utf-8')
        positioning = section(report_body, 'Market Positioning and Growth Outlook')
        overview_text = section(report_body, 'Overview')
        if 'Analytical assessments, not issuer-reported facts.' in positioning:
            with st.expander('Company overview and demand', expanded=False):
                st.markdown(report_for_page(sanitize_client_text(overview_text)), unsafe_allow_html=False)
                for line in positioning.splitlines():
                    if line.startswith(('**Demand momentum:', '**Expansion capacity:', '**Strategic durability:', '**Guidance revision:', 'Management outlook:')) and 'not scored' not in line:
                        st.markdown(report_for_page(sanitize_client_text(line)), unsafe_allow_html=False)
        if 'Analytical assessments, not issuer-reported facts.' in positioning:
            assessments = []
            for label in ('Demand momentum', 'Expansion capacity', 'Strategic durability'):
                match = re.search(r'(?im)^\*\*' + re.escape(label) + r':\s*([1-5]/5)\*\*', positioning)
                if match:
                    assessments.append((label, match.group(1)))
            if assessments:
                st.markdown('### Strategic positioning')
                score_columns = st.columns(len(assessments))
                for column, (label, score) in zip(score_columns, assessments):
                    column.metric(label, score, help='Analytical assessment from the saved research report; not a reported company fact.')
        strategy = strategy_highlights(section(report_body, 'Future Developments and Strategic Recommendations'))
        if strategy:
            with st.expander('Strategic developments'):
                st.markdown(report_for_page(sanitize_client_text(strategy)), unsafe_allow_html=False)
        snapshot = investment_snapshot(data, report.parent)
        populated = [(title, snapshot[key]) for title,key in (('Strengths','strengths'),('Risks','risks'),('Investor monitors','monitors')) if snapshot[key]]
        if populated:
            st.markdown("### Investment snapshot")
            for column, (title, items) in zip(st.columns(len(populated)), populated):
                with column:
                    st.markdown('**' + title + '**')
                    for item in items:
                        st.write(report_for_page(item))
        st.markdown("### Company snapshot")
        latest = latest_release_profile(report.parent)
        if latest:
            st.caption(f"Latest annual earnings release · year ended {latest['period']}.")
            latest_values = [('Revenue', money(latest['revenue'])), ('Net income', money(latest['net_income'])), ('Cash after capital spending', money(latest['free_cash_flow_proxy']))]
            for col, (label, value) in zip(st.columns(len(latest_values)), latest_values):
                col.metric(label, value)
        fperiod = data['filings'].get('10-K', {}).get('report_period') or peer.get('target', {}).get('fiscal_year_end')
        st.caption((f"Annual filing figures · year ended {fperiod}." if fperiod else 'Annual filing figures.') + ' Ratios are not current-quarter measures.')
        metrics = annual.get('metrics', {}); derived = annual.get('derived', {})
        values = [('Revenue', money(metrics.get('total_revenue', {}).get('current'))), ('Revenue growth', percent(derived.get('revenue_growth'))), ('Operating margin', percent(derived.get('operating_margin'))), ('Net income', money(metrics.get('net_income', {}).get('current'))), ('Free cash flow proxy', money(derived.get('free_cash_flow_proxy'))), ('Cash conversion', f"{derived['cash_conversion']:.2f}x" if isinstance(derived.get('cash_conversion'), (int,float)) else 'Not available')]
        values = [(label, value) for label, value in values if value != 'Not available']
        for start in range(0, len(values), 3):
            cols = st.columns(3)
            for col, (label, value) in zip(cols, values[start:start+3]):
                col.metric(label, value)
        quarter_rows = quarterly_income(report.parent)
        if quarter_rows:
            def quarter_order(row):
                match = re.fullmatch(r'Q([1-4]) FY(\d{4})', row.get('Fiscal period', ''))
                return (int(match.group(2)), int(match.group(1))) if match else (0, 0)
            latest_quarter = max(quarter_order(row) for row in quarter_rows)
            latest_rows = [row for row in quarter_rows if quarter_order(row) == latest_quarter]
            if latest_rows:
                st.markdown('### Recent reported quarter')
                quarter_columns = st.columns(min(len(latest_rows), 3))
                for column, row in zip(quarter_columns, latest_rows[:3]):
                    column.metric(row['Line item'].capitalize(), quarterly_value(row), help=f"{row['Fiscal period']} · {row['Basis']} · {row['Source']}")
                st.caption(f"{latest_rows[0]['Fiscal period']} · metric units and accounting basis appear in each card's details.")
        target = peer.get('target', {})
        if (isinstance(target.get('p_e'), (int, float)) and not isinstance(target.get('p_e'), bool)
                and money(target.get('price')) != 'Not available' and target.get('price_date')):
            st.caption(report_for_page(f"Filing-time P/E: {target['p_e']:.1f}× · reference close {money(target.get('price'))} on {target['price_date']}."))
        signal_cards = []
        relative_result = relative_packet.get('result', {}) if isinstance(relative_packet.get('result'), dict) else {}
        target_peer = relative_packet.get('target', {}) if isinstance(relative_packet.get('target'), dict) else {}
        if result_supported(relative_packet.get('peers', []), relative_result, target_peer) and isinstance(target_peer.get('p_e'), (int, float)):
            signal_cards.append(('Trailing P/E', f"{target_peer['p_e']:.1f}×", f"Eligible-peer median {relative_result['peer_median_p_e']:.1f}×; filing-time comparison, not intrinsic value."))
        from scripts.guidance_presentation import guidance_presentation
        checked_guidance = guidance_presentation(report.parent)
        current_revisions = [row for row in checked_guidance['revisions'] if row['current'].get('accession') == checked_guidance.get('current_accession') and row.get('change') in ('raised', 'cut', 'reaffirmed', 'mixed')]
        if current_revisions:
            item = current_revisions[0]
            signal_cards.append((f"{item.get('metric', 'Guidance')} guidance", item['change'].capitalize(), f"{item.get('period', 'period not established')} · {item.get('basis', 'basis not established')}. See Unique Features for the targets."))
        analyst = packet(report.parent / 'analyst_consensus.json')
        if analyst.get('status') == 'available' and analyst.get('recommendation'):
            signal_cards.append(('Analyst consensus', str(analyst['recommendation']).replace('_', ' ').title(), 'External provider snapshot; it does not determine the worksheet action.'))
        if signal_cards:
            st.markdown('### Research signals')
            columns = st.columns(len(signal_cards))
            for column, (label, value, explanation) in zip(columns, signal_cards):
                column.metric(label, value, help=explanation)
        scenarios = scenario_cards(data, report.parent)
        if scenarios:
            st.markdown('### Investment scenarios')
            reasons = {'Bull':'Stronger results can support the investment case.',
                       'Base':'Results remain near the saved operating baselines.',
                       'Bear':'Weaker results can pressure the investment case.'}
            for column, card in zip(st.columns(len(scenarios)), scenarios):
                conditions=''.join('<p>' + html.escape(item) + '</p>' for item in card['conditions'])
                value=('<div class="scenario-value">' + html.escape(card['value']) + '</div><div class="scenario-label">Estimated value per share</div>') if card['value'] else ''
                column.markdown('<div class="scenario-card ' + card['label'].lower() + '"><div class="scenario-title">'
                                + html.escape(card['label']) + '</div><p>' + reasons[card['label']] + '</p>'
                                + conditions + value + '</div>', unsafe_allow_html=True)
            st.caption('Conditions are monitors, not predictions. Estimates depend on the worksheet assumptions.')
        st.markdown("### Stock performance")
        symbol = str(manifest.get('ticker') or '')
        if st.button('Refresh LSEG market data', disabled=not bool(symbol), help='Requests current daily history from LSEG; does not rerun the desk.'):
            with st.spinner('Requesting daily market data…'):
                fresh = refresh_market(symbol)
            if price_rows(fresh):
                st.session_state['market_refresh'] = {'run': str(report), 'data': fresh}
            else:
                st.warning('Market data could not be refreshed. The last available history remains displayed. Check the application log or retry.')
        refreshed = st.session_state.get('market_refresh', {})
        source = refreshed.get('data') if refreshed.get('run') == str(report) else data['market']
        rows = price_rows(source or {})
        if rows:
            last = rows[-1]
            st.caption(f"Latest available daily close: {last['date']} · {money(last['close'])}. This is not a live quote. LSEG TRDPRC_1; adjustment basis not established. Price return excludes dividends; no total return is implied.")
            timeframe = st.radio('Chart period', ['1M','3M','6M','1Y'], index=3, horizontal=True, key='chart_period')
            selected = price_window(rows, {'1M':31,'3M':92,'6M':183,'1Y':365}[timeframe])
            year = price_window(rows,365)
            price_metrics = []
            if len(selected)>1:
                price_metrics.append(('Period price return',f"{(selected[-1]['close']/selected[0]['close']-1)*100:+.1f}%"))
            if len(year)>1 and (year[-1]['date']-year[0]['date']).days >= 350:
                price_metrics.append(('1Y price return',f"{(year[-1]['close']/year[0]['close']-1)*100:+.1f}%"))
            price_metrics.extend([('High close, available year',money(max(r['close'] for r in year))),
                                  ('Low close, available year',money(min(r['close'] for r in year)))])
            for column,(label,value) in zip(st.columns(len(price_metrics)),price_metrics):
                column.metric(label,value)
            frame = pd.DataFrame(selected)
            base = alt.Chart(frame).encode(x=alt.X('date:T', title=None))
            st.altair_chart(base.mark_line(color='#26796d', strokeWidth=2.5).encode(y=alt.Y('close:Q', title='Daily close', scale=alt.Scale(zero=False)), tooltip=[alt.Tooltip('date:T', title='Date'), alt.Tooltip('close:Q', title='Close', format=',.2f')]).properties(height=260), use_container_width=True)
            if any(r['volume'] is not None for r in selected):
                st.altair_chart(base.mark_bar(color='#6d91ad').encode(y=alt.Y('volume:Q', title='Volume'), tooltip=[alt.Tooltip('date:T', title='Date'), alt.Tooltip('volume:Q', title='Shares', format=',.0f')]).properties(height=100), use_container_width=True)
            if (year[-1]['date']-year[0]['date']).days < 350:
                st.caption('The saved history covers less than a full year; highs and lows cover only the available observations.')

with summary_tab:
    st.subheader('Report Summary')
    if report:
        summary = sanitize_client_text(report_summary(report.parent, report))
        st.download_button('Download report summary (Markdown)', data=financial_markdown(summary).encode('utf-8'),
                           file_name=f'{report.parent.name}_summary.md', mime='text/markdown')
        st.markdown(report_for_page(summary), unsafe_allow_html=False)
    else:
        st.info('Choose a saved run or run the desk first.')

with report_tab:
    st.subheader('Final Desk Report')
    if report:
        historical_relative = packet(report.parent / 'relative_value.json')
        historical_peers = historical_relative.get('peers', [])
        report_text = withhold_legacy_peer_conclusions(sanitize_client_text(report.read_text(encoding='utf-8')), historical_peers, historical_relative.get('target', {}))
        st.download_button('Download Markdown report', data=financial_markdown(report_text).encode('utf-8'), file_name=f'{report.parent.name}_final_desk_report.md', mime='text/markdown')
        if not re.search(r'(?m)^## Client decision\s*$', report_text):
            saved_decision = dashboard_data(report.parent, report)
            if saved_decision['recommendation']:
                st.markdown(report_for_page(f"### Worksheet decision: {saved_decision['recommendation'].upper()}\n\n{saved_decision['rationale']}"))
        headings = re.findall(r'(?m)^## ([^\n]+)$', report_text)
        with st.expander('Report section navigation'):
            for heading in headings:
                anchor = re.sub(r'[^a-z0-9 -]', '', heading.lower()).strip().replace(' ', '-')
                st.markdown(f'- [{heading}](#{anchor})')
        evidence = [p for p in (report.parent / 'verified_report.md', report.parent / 'semantic_verification.json', *sorted(report.parent.glob('worksheet_*.md'))) if p.exists()]
        verification = section(report_text, 'Verification record')
        with st.expander('Verification records and worksheet'):
            compact_marks = verification_rows_for_display(report.parent)
            if compact_marks:
                for row in compact_marks:
                    row['Claim'] = sanitize_client_text(row['Claim'])
                st.dataframe(pd.DataFrame(compact_marks), hide_index=True, use_container_width=True)
            if verification and st.checkbox('Show full verification commentary', key='full_verification'):
                st.markdown(report_for_page(verification), unsafe_allow_html=False)
            for item in evidence:
                st.download_button(f'Download {item.name}', data=item.read_bytes(), file_name=item.name, key='evidence_'+item.name)
        displayed_report = re.sub(r'(?ms)^## Verification record\s*\n.*?(?=^## |\Z)', '', report_text, count=1)
        if re.search(r'Spinoff status:\s*not applicable', displayed_report, re.I):
            for heading in ('Distribution mechanics', 'What the parent pushed into it'):
                displayed_report = re.sub(r'(?ms)^## ' + re.escape(heading) + r'\s*\n.*?(?=^## |\Z)', '', displayed_report, count=1)
        st.markdown(report_for_page(displayed_report), unsafe_allow_html=False)
    else:
        st.info('Choose a saved run or run the desk first.')

with brief_tab:
    st.subheader('Client Brief')
    if report:
        brief_text = investment_factsheet(report.parent, report)
        st.download_button('Download client brief (HTML)', data=brief_text.encode('utf-8'),
                           file_name=f'{report.parent.name}_client_brief.html', mime='text/html')
        components.html(brief_text, height=950, scrolling=True)
        saved_brief = report.parent / 'client_brief.html'
        if saved_brief.exists():
            original = saved_brief.read_text(encoding='utf-8')
            plain = BeautifulSoup(original, 'html.parser').get_text('\n')
            if not re.search(r'(?im)^\s*(?:system\s*:|how i read a company|what i receive|criteria i score|numeric decision triggers)\s*$', plain):
                with st.expander('Original saved brief'):
                    st.download_button('Download original saved brief (HTML)', data=original.encode('utf-8'),
                                       file_name=f'{report.parent.name}_original_brief.html', mime='text/html')
    else:
        st.info('Choose a saved run or run the desk first.')

with features_tab:
    st.subheader('Research features')
    if not report:
        st.info('Choose a saved run or run the desk first.')
    else:
        data = dashboard_data(report.parent, report)
        guidance = data['guidance']
        positioning = section(report.read_text(encoding='utf-8'), 'Market Positioning and Growth Outlook')
        if 'Analytical assessments, not issuer-reported facts.' in positioning:
            with st.expander('Strategic positioning assessments'):
                st.markdown(report_for_page(sanitize_client_text(positioning)))
        from scripts.guidance_presentation import guidance_presentation, chart_groups, management_commentary, revision_table
        from scripts.guidance_monitor import format_guidance_actual
        presented = guidance_presentation(report.parent)
        delivery = presented['delivery']
        st.markdown('### Interactive guidance tracker')
        st.caption('Compare management forecasts with earlier forecasts and, where the metric and accounting basis match, reported actuals.')
        groups = chart_groups(presented)
        if groups:
            metrics = sorted({item['metric'] for item in groups.values()}, key=str.casefold)
            current_metrics = [row['metric'] for row in presented['rows'] if row.get('accession') == presented.get('current_accession') and row['metric'] in metrics]
            preferred_metric = next((metric for metric in current_metrics if re.search(r'\b(?:revenue|sales)\b', metric, re.I)), current_metrics[0] if current_metrics else metrics[0])
            selected_metric = st.selectbox('Guidance metric', metrics, index=metrics.index(preferred_metric), key=f'guidance_metric_{report.parent.name}')
            choices = {f"{item['period']} · {item['units']} · {item['basis']}": item for item in groups.values() if item['metric'] == selected_metric}
            periods = sorted(choices)
            accession = str(presented.get('current_accession') or '')
            preferred_period = max(periods, key=lambda choice: (any(accession and accession in point['source'] for point in choices[choice]['points'].values()), max(point['date'] for point in choices[choice]['points'].values())))
            selected_period = st.selectbox('Forecast period and basis', periods, index=periods.index(preferred_period), key=f'guidance_period_{report.parent.name}_{selected_metric}')
            group = choices[selected_period]
            unit = group['units']
            factor = 1_000_000_000 if unit == '$ billion' else 1_000_000 if unit in ('$ million', 'million shares') else 1
            unit_label = {'$ billion':'USD billions', '$ million':'USD millions', '$ per diluted share':'USD per diluted share', 'million shares':'million shares', 'percent':'percent'}.get(unit, unit)
            points = sorted(group['points'].values(), key=lambda x: (x['date'], x['source']))
            frame = pd.DataFrame([{**item, 'low':item['low']/factor, 'high':item['high']/factor, 'mid':(item['low']+item['high'])/(2*factor)} for item in points])
            base = alt.Chart(frame).encode(x=alt.X('date:T', title='Release date', axis=alt.Axis(format='%b %Y', labelAngle=-30)))
            tips = [alt.Tooltip('date:T', title='Release date'), alt.Tooltip('target:N', title='Disclosed guidance'), alt.Tooltip('source:N', title='Source')]
            band = base.mark_rule(color='#3e7776', strokeWidth=5).encode(y=alt.Y('low:Q', title=f'{selected_metric} ({unit_label})', scale=alt.Scale(zero=False)), y2='high:Q', tooltip=tips)
            midpoint = base.mark_line(point=True, color='#3e7776').encode(y=alt.Y('mid:Q', title=f'{selected_metric} ({unit_label})', scale=alt.Scale(zero=False)), tooltip=tips)
            layers = [band, midpoint]
            actual_points = group['actuals']
            if actual_points:
                actual_frame = pd.DataFrame([{**item, 'value':item['value']/factor} for item in actual_points])
                layers.append(alt.Chart(actual_frame).mark_point(filled=True, color='#1d3f67', size=105, shape='diamond').encode(x=alt.X('date:T', title='Release date', axis=alt.Axis(format='%b %Y', labelAngle=-30)), y=alt.Y('value:Q', title=f'{selected_metric} ({unit_label})', scale=alt.Scale(zero=False)), tooltip=[alt.Tooltip('date:T', title='Reported date'), alt.Tooltip('display:N', title='Reported actual'), alt.Tooltip('outcome:N', title='Against guidance'), alt.Tooltip('source:N', title='Source')]))
            st.altair_chart(alt.layer(*layers).properties(height=270), use_container_width=True)
            st.caption('Teal bars show the disclosed range; the line joins range midpoints. Blue diamonds show comparable reported actuals. The earliest saved target may not be the original.')
            download_rows = [{'Type':'Management guidance','Release date':p['date'],'Metric':selected_metric,'Forecast period':group['period'],'Basis':group['basis'],'Guidance or actual':p['target'],'Outcome':'','Source':p['source']} for p in points]
            download_rows += [{'Type':'Reported actual','Release date':p['date'],'Metric':selected_metric,'Forecast period':group['period'],'Basis':group['basis'],'Guidance or actual':p['display'],'Outcome':p['outcome'],'Source':p['source']} for p in actual_points]
            st.download_button('Download selected guidance (CSV)', data=pd.DataFrame(download_rows).to_csv(index=False).encode('utf-8'), file_name=f"{report.parent.name}_guidance.csv", mime='text/csv', key='guidance_download')
        elif presented['rows']:
            st.caption('The saved disclosures contain guidance, but no numerical range can be charted safely.')
        else:
            st.caption('No source-matched guidance was found in these saved releases.')
        if delivery:
            st.markdown('#### Historical guidance accuracy')
            counts = {outcome: sum(row.get('outcome') == outcome for row in delivery) for outcome in ('exceeded', 'met', 'missed')}
            cols = st.columns(4)
            for col, label, value in zip(cols, ('Comparable results', 'Exceeded', 'Met', 'Missed'), (len(delivery), counts['exceeded'], counts['met'], counts['missed'])):
                col.metric(label, value)
            st.caption('Comparable saved observations only. A small sample does not establish management forecasting skill.')
            st.dataframe(pd.DataFrame([{'Metric': x.get('metric'), 'Period': x.get('period'), 'Earlier guidance': x.get('guidance'), 'Reported actual': format_guidance_actual(x.get('actual', {})), 'Outcome': x.get('outcome'), 'Guidance source': f"{x['guidance_source']['source_file']}:{x['guidance_source']['line']}", 'Actual source': f"{x['actual']['source_file']}:{x['actual']['line']}"} for x in delivery]), hide_index=True, use_container_width=True)
            for row in delivery:
                actual = row.get('actual', {})
                if actual.get('note'):
                    st.caption(f"{row.get('period')}: {actual['note']} Source: {actual.get('source_file', '')} line {actual.get('note_line', '')}.")
                if row.get('rounding_boundary'):
                    st.caption(f"{row.get('period')}: the reported result equals a guidance boundary; the unrounded result could fall on either side.")
        revisions = presented['revisions']
        if revisions:
            st.markdown('#### Comparable guidance revisions')
            table = pd.DataFrame(revision_table(presented))
            colors = {'Raised':'color: #147a58; font-weight: 600', 'Lowered':'color: #a73c42; font-weight: 600', 'Unchanged':'color: #617184', 'Mixed':'color: #9a6400'}
            style = table.style
            color_cells = getattr(style, 'map', None) or style.applymap
            st.dataframe(color_cells(lambda value: colors.get(value, ''), subset=['Revision']), hide_index=True, use_container_width=True)
            st.caption('A higher or lower numerical target is not automatically favorable or unfavorable. Sources and accounting basis appear in the table.')
        commentary = management_commentary(presented)
        if commentary:
            st.markdown('### Management commentary')
            for index, quote in enumerate(commentary):
                with st.container(border=True):
                    st.markdown(report_for_page(f"**{quote['topic']}** · {quote['date']}\n\n> {quote['quote']}\n\n**{quote['speaker']}**"))
                    st.caption(f"{quote['implication']} Source: {quote['source_file']}:{quote['line']} · accession {quote['accession']}.")
                    document = presented['documents'][quote['source_file']]
                    st.download_button('Download source filing', data=document['text'].encode('utf-8'), file_name=Path(quote['source_file']).name, mime='text/plain', key=f'commentary_source_{index}')
        st.markdown('### Peer comparison')
        from scripts.peer_interpretation import interpretation, recent_context, eligible
        relative_packet = packet(report.parent / 'relative_value.json')
        peer = relative_packet or data['peer']
        st.write(interpretation(peer.get('target', {}), peer.get('peers', []), relative_packet.get('result', {})))
        from scripts.peer_suitability import saved_mix_mismatch
        peer_rows = [] if saved_mix_mismatch(peer.get('target', {}), peer.get('peers', [])) else [peer.get('target', {}), *eligible(peer.get('peers', []))]
        peer_rows = [r for r in peer_rows if r.get('ticker') and (isinstance(r.get('p_e'), (int, float)) or isinstance(r.get('operating_margin'), (int, float)))]
        if peer_rows:
            st.dataframe(pd.DataFrame([{'Ticker': r.get('ticker'), 'P/E': r.get('p_e'), 'Revenue growth (%)': r['revenue_growth'] * 100 if isinstance(r.get('revenue_growth'), (int, float)) else None, 'Operating margin (%)': r['operating_margin'] * 100 if isinstance(r.get('operating_margin'), (int, float)) else None, 'Fiscal year end': r.get('fiscal_year_end')} for r in peer_rows]), hide_index=True, use_container_width=True)
            measures = {'P/E':'p_e', 'Revenue growth':'revenue_growth', 'Operating margin':'operating_margin'}
            available_measures = [label for label,key in measures.items() if any(isinstance(r.get(key), (int,float)) and not isinstance(r.get(key), bool) for r in peer_rows)]
            selected_measure = st.radio('Peer measure', available_measures, horizontal=True, key='peer_measure')
            key = measures[selected_measure]
            chart_rows = [{'Ticker': r['ticker'], 'Value': r[key] * (100 if key != 'p_e' else 1)} for r in peer_rows if isinstance(r.get(key), (int, float)) and not isinstance(r.get(key), bool)]
            if chart_rows:
                st.altair_chart(alt.Chart(pd.DataFrame(chart_rows)).mark_bar(color='#1d70b7').encode(x=alt.X('Ticker:N'), y=alt.Y('Value:Q', title=selected_measure + (' (×)' if key == 'p_e' else ' (%)')), tooltip=['Ticker:N', alt.Tooltip('Value:Q', format='.2f')]).properties(height=220), use_container_width=True)
            st.caption('Companies can differ in products, revenue mix, growth and profitability. Fiscal periods can differ, and a peer discount or premium alone does not establish fair value.')
        for title, filename in [('Bull / Base / Bear monitors', 'bull_bear_thesis.md'), ('Cross-feature investment synthesis', 'investment_synthesis.md'), ('External analyst-consensus context', 'analyst_consensus.md'), ('Guidance credibility and supporting evidence', 'guidance_credibility.md')]:
            path = report.parent / filename
            if path.exists():
                with st.expander(title):
                    text = sanitize_client_text(path.read_text(encoding='utf-8'))
                    if filename == 'investment_synthesis.md':
                        text = withhold_legacy_peer_conclusions(text, relative_packet.get('peers', []), relative_packet.get('target', {}))
                    st.markdown(report_for_page(text))
        with st.expander('Numeric and semantic verification'):
            st.write('The saved verification record contains the numeric marks and semantic review. The worksheet supplies the final recommendation.')
            st.caption('Download the full verification record from the Final Desk Report tab.')

with statements_tab:
    st.subheader('Financial statements')
    if not report:
        st.info('Choose a saved run or run the desk first.')
    else:
        statement = st.selectbox('Statement', ['Income Statement', 'Balance Sheet', 'Cash Flow Statement'])
        frequency = st.radio('Reporting period', ['Annual', 'Quarterly'], horizontal=True, key='statement_frequency')
        rows = financial_statement(report.parent, statement) if frequency == 'Annual' else (quarterly_income(report.parent) if statement == 'Income Statement' else [])
        if rows:
            frame = pd.DataFrame(rows)
            if frequency == 'Annual':
                dollars = frame['Units'] == 'USD'
                frame.loc[dollars, 'Value'] = frame.loc[dollars, 'Value'] / 1_000_000
                frame.loc[dollars, 'Units'] = 'USD millions'
                frame = frame.rename(columns={'Year-over-year change': 'Year-over-year change (%)'})
            st.caption('Reported figures in the units shown. Periods and sources are listed on each row; unavailable facts are omitted, not treated as zero.')
            st.dataframe(frame, hide_index=True, use_container_width=True,
                         column_config={'Value': st.column_config.NumberColumn(format='%.2f'), 'Year-over-year change (%)': st.column_config.NumberColumn(format='%.1f')})
            st.download_button('Download statement (CSV)', frame.to_csv(index=False).encode('utf-8'), file_name=f'{statement.lower().replace(" ", "_")}_{frequency.lower()}.csv', mime='text/csv')
            if frequency == 'Annual':
                groups = frame.groupby(['Line item', 'Units', 'Basis'], dropna=False).filter(lambda group: len(group) >= 2)
                if not groups.empty:
                    choices = sorted(groups['Line item'].unique().tolist())
                    trend = st.selectbox('Trend line item', choices, key='statement_trend')
                    points = groups[groups['Line item'] == trend].sort_values('Period end')
                    if points['Units'].nunique() == 1 and points['Basis'].nunique() == 1:
                        st.altair_chart(alt.Chart(points).mark_line(point=True, color='#3e7776').encode(
                            x=alt.X('Period end:T', title='Period end'), y=alt.Y('Value:Q', title=str(points.iloc[0]['Units']), scale=alt.Scale(zero=False)),
                            tooltip=['Period end', 'Value', 'Units', 'Basis', 'Source']).properties(height=220), use_container_width=True)

        else:
            st.info('Comparable saved facts are not available for this statement and period. See the filing in the run artifacts.')
