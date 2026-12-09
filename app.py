#!/usr/bin/env python3
"""Local browser interface for the fixed-order equity research desk."""
from __future__ import annotations

import re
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
    return re.sub(r"\s*<!--\s*\[source:.*?\]\s*-->", "", report, flags=re.I)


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
            status.warning("The core verified report completed; a later enrichment recorded a limitation. Review the terminal log.")
    else:
        status.error("The run did not complete. Copy the terminal output below for debugging.")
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
        --ledger-navy: #071f3d;
        --ledger-blue: #0b3a6e;
        --ledger-sky: #1d70b7;
        --ledger-ice: #f3f7fb;
        --ledger-line: #d7e2ef;
        --ledger-ink: #11243a;
    }
    .stApp { background: var(--ledger-ice); color: var(--ledger-ink); }
    [data-testid="stHeader"] { background: rgba(243, 247, 251, 0.95); }
    [data-testid="stSidebar"] { background: var(--ledger-navy); }
    .ledger-hero {
        background: linear-gradient(115deg, #061a33 0%, #0b3a6e 62%, #1d70b7 100%);
        border-radius: 14px;
        box-shadow: 0 8px 24px rgba(7, 31, 61, 0.18);
        color: #ffffff;
        margin: 0.25rem 0 1.25rem 0;
        padding: 1.45rem 1.75rem;
    }
    .ledger-hero h1 { color: #ffffff; font-size: 2rem; line-height: 1.15; margin: 0; }
    .ledger-hero p { color: #d8e9fb; font-size: 1rem; margin: 0.45rem 0 0; }
    .ledger-card { background: #ffffff; border: 1px solid var(--ledger-line); border-radius: 12px;
        min-height: 150px; padding: 1rem 1.15rem; box-shadow: 0 4px 12px rgba(7, 31, 61, 0.06); }
    .ledger-card h3 { margin: 0 0 0.4rem; font-size: 1.05rem; }
    .ledger-card p { color: #53687e; font-size: 0.94rem; margin: 0; }
    .ledger-card { background: #ffffff; border: 1px solid var(--ledger-line); border-radius: 12px;
        min-height: 150px; padding: 1rem 1.15rem; box-shadow: 0 4px 12px rgba(7, 31, 61, 0.06); }
    .ledger-card h3 { margin: 0 0 0.4rem; font-size: 1.05rem; }
    .ledger-card p { color: #53687e; font-size: 0.94rem; margin: 0; }
    .stTabs [data-baseweb="tab-list"] { gap: 0.45rem; border-bottom: 1px solid var(--ledger-line); }
    .stTabs [data-baseweb="tab"] {
        background: #ffffff; border: 1px solid var(--ledger-line); border-bottom: 0;
        border-radius: 8px 8px 0 0; color: var(--ledger-blue); font-weight: 650;
        padding: 0.55rem 0.95rem;
    }
    .stTabs [aria-selected="true"] { background: var(--ledger-navy); color: #ffffff; }
    .stButton > button, .stFormSubmitButton > button {
        background: var(--ledger-navy); border: 1px solid var(--ledger-navy); border-radius: 7px;
        color: #ffffff; font-weight: 700;
    }
    .stButton > button:hover, .stFormSubmitButton > button:hover {
        background: var(--ledger-blue); border-color: var(--ledger-blue); color: #ffffff;
    }
    [data-testid="stTextInput"] input { background: #ffffff; border-color: #a9bfd7; border-radius: 7px; }
    [data-testid="stExpander"] { background: #ffffff; border: 1px solid var(--ledger-line); border-radius: 8px; }
    [data-testid="stMetric"] { background: #ffffff; border-left: 4px solid var(--ledger-sky); padding: 0.5rem 0.75rem; }
    .stProgress > div > div > div > div { background: var(--ledger-sky); }
    h2, h3 { color: var(--ledger-navy); }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="ledger-hero">
  <h1>Team Ledger Equity Research Desk</h1>
  <p>Filing-backed equity research, deterministic verification, and evidence-bounded client decisions.</p>
</div>
""", unsafe_allow_html=True)

home_tab, desk_tab, report_tab, brief_tab, features_tab = st.tabs([
    "Welcome", "Run Desk", "Final Desk Report", "Client Brief", "What Makes It Different"
])

with home_tab:
    st.markdown("## A verified, filing-first equity research workflow")
    st.markdown("The desk reads a U.S. issuer’s EDGAR filings and earnings release, verifies saved numeric claims, uses LSEG market data, and produces an evidence-bounded client decision. It does not invent missing facts.")
    left, middle, right = st.columns(3)
    with left:
        st.markdown("""<div class="ledger-card"><h3>1. Read the filings</h3><p>EDGAR 10-K, 10-Q, 8-K, Exhibit 99.1, and historical releases are saved in the run folder.</p></div>""", unsafe_allow_html=True)
    with middle:
        st.markdown("""<div class="ledger-card"><h3>2. Verify the evidence</h3><p>The verifier checks each displayed numeric claim against saved filing lines, XBRL facts, or deterministic arithmetic.</p></div>""", unsafe_allow_html=True)
    with right:
        st.markdown("""<div class="ledger-card"><h3>3. Support the decision</h3><p>Valuation, peer context, guidance, bull/base/bear monitors, and analyst context inform—without replacing—the worksheet decision.</p></div>""", unsafe_allow_html=True)
    st.info("Start in **Run Desk**. Then open **Final Desk Report** for the audit-grade report or **Client Brief** for the presentation-ready view.")

with desk_tab:
    st.title("Run the Equity Research Desk")
    st.caption("Enter a ticker or screen. The desk detects public competitors named in the target 10-K unless you supply a peer override.")

    saved_reports = sorted(
        [* (ROOT / "runs").glob("**/final_desk_report.md"), * (ROOT / "runs").glob("**/desk_report.md")],
        reverse=True,
    )
    if saved_reports:
        saved_options = {path.parent.name: path for path in saved_reports}
        selected_run = st.selectbox("Open a saved run", options=[""] + list(saved_options), format_func=lambda value: "Select a saved run" if not value else value)
        if selected_run:
            st.session_state["last_report"] = str(saved_options[selected_run])

    with st.form("run_desk"):
        desk_input = st.text_input("Ticker or screen", placeholder="TICKER or screen", max_chars=10).strip().upper()
        peers_text = st.text_input("Peer override (optional)", placeholder="TICKER1, TICKER2")
        # A live record is a course artifact with a 24-hour filing window.
        # Make ordinary UI testing safe by requiring an explicit opt-in.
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
            exit_code, log, report_path = run_desk(desk_input.lower(), live, peers)
            st.session_state["last_log"] = log
            if exit_code == 0 and report_path:
                st.session_state["last_report"] = str(report_path)

    report = Path(st.session_state["last_report"]) if st.session_state.get("last_report") else None
    if report and report.exists():
        st.success(f"Selected run: {report.parent.name}. Open the report or brief in the tabs above.")

with report_tab:
    st.title("Final Desk Report")
    report = Path(st.session_state["last_report"]) if st.session_state.get("last_report") else None
    if report and report.exists():
        st.caption(str(report))
        st.download_button("Download Markdown report", data=report.read_bytes(),
                           file_name=f"{report.parent.name}_final_desk_report.md", mime="text/markdown")
        st.markdown(report_for_page(report.read_text(encoding="utf-8")), unsafe_allow_html=False)
    else:
        st.info("Choose a saved run in **Run Desk** first.")

with brief_tab:
    st.title("Client Brief")
    report = Path(st.session_state["last_report"]) if st.session_state.get("last_report") else None
    brief = report.parent / "client_brief.html" if report else None
    if brief and brief.exists():
        st.caption(f"Readable companion for {report.parent.name}")
        st.download_button("Download client brief (HTML)", data=brief.read_bytes(),
                           file_name=f"{report.parent.name}_client_brief.html", mime="text/html")
        components.html(brief.read_text(encoding="utf-8"), height=1050, scrolling=True)
    elif report:
        st.warning("This saved run has no client brief.")
    else:
        st.info("Choose a saved run in **Run Desk** first.")

with features_tab:
    st.title("What Makes Team Ledger Different")
    st.caption("The desk connects business evidence with an investor decision, while keeping every output bounded by saved sources.")
    feature_left, feature_right = st.columns(2)
    with feature_left:
        st.markdown("""<div class="ledger-card"><h3>Source-gated research team</h3><p>Four research roles develop the analysis. The Verifier checks each displayed figure against a saved SEC line, XBRL fact, or deterministic calculation before the report is saved.</p></div>""", unsafe_allow_html=True)
        st.markdown("""<div class="ledger-card"><h3>Guidance credibility monitor</h3><p>The desk saves the current release and prior earnings releases. It reports a guidance result only when it can match the metric, period, units, and range without estimation.</p></div>""", unsafe_allow_html=True)
    with feature_right:
        st.markdown("""<div class="ledger-card"><h3>Relative-value coverage</h3><p>The desk selects public peers. SEC and LSEG-validated facts drive the formal comparison; clearly labeled Yahoo rows preserve peer coverage when validation is unavailable.</p></div>""", unsafe_allow_html=True)
        st.markdown("""<div class="ledger-card"><h3>Filing-bounded thesis matrix</h3><p>Bull, Base, and Bear conditions turn current revenue, margin, cash conversion, and leverage evidence into concrete next-filing tests. The matrix does not invent a forecast.</p></div>""", unsafe_allow_html=True)
