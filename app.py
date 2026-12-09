#!/usr/bin/env python3
"""Local browser interface for the fixed-order equity research desk."""
from __future__ import annotations

import re
import json
import tempfile
import logging
from datetime import date, timedelta

import altair as alt
import pandas as pd
from bs4 import BeautifulSoup
from dashboard_view import dashboard_data, price_rows, price_window, money, percent, safe_error, section, financial_statement, quarterly_income, packet, strategy_highlights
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


st.caption("Filing-backed research · Worksheet-led decisions · Saved evidence")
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
dashboard_tab, report_tab, brief_tab, features_tab, statements_tab = st.tabs(["Dashboard", "Final Desk Report", "Client Brief", "Unique Features", "Financial Statements"])

with dashboard_tab:
    if not report:
        st.info("Open a saved run or run the desk to see the investment dashboard.")
    else:
        data = dashboard_data(report.parent)
        recommendation = data['recommendation']
        manifest, annual, forecast, peer = data['manifest'], data['annual'], data['forecast'], data['peer']
        semantic = report.parent / 'semantic_verification.json'
        try:
            semantic_status = json.loads(semantic.read_text(encoding='utf-8')).get('status')
        except (OSError, ValueError, AttributeError):
            semantic_status = None
        if report.name != 'final_desk_report.md' or not (report.parent / 'verified_report.md').exists():
            st.warning('This saved report may be incomplete. Check the verification records before relying on it.')
        if semantic_status != 'completed':
            st.warning('Some research checks are incomplete. Review the Final Desk Report before relying on this result.')
        if not recommendation:
            st.warning("The worksheet recommendation is unavailable. Open the technical report and verify the run before using it.")
        else:
            name = manifest.get('company') or manifest.get('ticker') or report.parent.name
            st.subheader(f"{name} · {manifest.get('ticker', '')}")
            current_market = st.session_state.get('market_refresh', {})
            shown_market = current_market.get('data') if current_market.get('run') == str(report) else data['market']
            shown_rows = price_rows(shown_market or {})
            if shown_rows:
                st.markdown(f"**{money(shown_rows[-1]['close'])}** · daily close {shown_rows[-1]['date']}")
            cols = st.columns([1, 3])
            cols[0].metric("Worksheet recommendation", recommendation.upper())
            cols[1].markdown("**Why:** " + data['rationale'])
            st.caption("Conviction: " + data['conviction'].split(';', 1)[0].rstrip('.'))
            if recommendation == 'Hold' and re.search(r'limit|not.*valid|not establish|not computed|unavailable', data['rationale'] + ' ' + data['conviction'], re.I):
                st.info("This Hold reflects a valuation or evidence limitation. It is not necessarily an affirmative investment view.")
        synthesis_path = report.parent / 'investment_synthesis.md'
        if synthesis_path.exists():
            synthesis_text = synthesis_path.read_text(encoding='utf-8', errors='replace')
            conflict = re.search(r'(?m)^\*\*Evidence in conflict:\*\* .+$', synthesis_text)
            if conflict:
                st.markdown(report_for_page(sanitize_client_text(conflict.group(0))), unsafe_allow_html=False)
        from scripts.peer_interpretation import interpretation, recent_context
        relative_packet = packet(report.parent / 'relative_value.json')
        if relative_packet:
            st.markdown('**Relative valuation:** ' + interpretation(relative_packet.get('target', {}), relative_packet.get('peers', []), relative_packet.get('result', {})))
            for item in recent_context(report.parent):
                st.caption(item)
        report_body = report.read_text(encoding='utf-8')
        positioning = section(report_body, 'Market Positioning and Growth Outlook')
        overview_text = section(report_body, 'Overview')
        if 'Analytical assessments, not issuer-reported facts.' in positioning:
            with st.expander('Company overview and demand', expanded=False):
                st.markdown(report_for_page(sanitize_client_text(overview_text)), unsafe_allow_html=False)
                for line in positioning.splitlines():
                    if line.startswith(('**Demand momentum:', '**Expansion capacity:', '**Strategic durability:', '**Guidance revision:', 'Management outlook:')) and 'not scored' not in line:
                        st.markdown(report_for_page(sanitize_client_text(line)), unsafe_allow_html=False)
        strategy = strategy_highlights(section(report_body, 'Future Developments and Strategic Recommendations'))
        if strategy:
            with st.expander('Strategic developments'):
                st.markdown(report_for_page(sanitize_client_text(strategy)), unsafe_allow_html=False)
        st.markdown("### Investment snapshot")
        metrics = annual.get('metrics', {}); derived = annual.get('derived', {})
        strengths, risks, catalysts = st.columns(3)
        with strengths:
            st.markdown('**Strengths**')
            margin = derived.get('operating_margin')
            if isinstance(margin, (int, float)):
                st.write(f"Annual operating margin: {percent(margin)}.")
            cash = derived.get('free_cash_flow_proxy')
            if isinstance(cash, (int, float)):
                st.write(f"Annual operating cash flow after capital spending: {money(cash)}.")
        with risks:
            st.markdown('**Risks**')
            growth = derived.get('revenue_growth')
            if isinstance(growth, (int, float)):
                st.write(f"Annual revenue change: {percent(growth)}; monitor demand in the next comparable period.")
            conversion = derived.get('cash_conversion')
            if isinstance(conversion, (int, float)) and conversion < 1:
                st.write(f"Operating cash flow was {conversion:.2f}× net income; cash conversion needs monitoring.")
        with catalysts:
            st.markdown('**Next to watch**')
            targets = [x for x in data['guidance'].get('guidance_rows', []) if x.get('metric') and x.get('target') and x.get('accession') == data['guidance'].get('current_accession')]
            if targets:
                target_row = targets[0]
                st.write(f"{target_row.get('period', 'Next period')}: {target_row['metric']} guidance {target_row['target']}.")
            else:
                st.write('The next earnings release can update the operating outlook.')
        if forecast.get('status') == 'computed' and all(isinstance(forecast.get(k), (int, float)) for k in ('low', 'mid', 'high')):
            st.caption('Illustrative valuation range: ' + ' / '.join(money(forecast[k]) for k in ('low', 'mid', 'high')) + ' per share (low / base / high). This is not a validated price target.')
        st.markdown("### Company snapshot")
        fperiod = data['filings'].get('10-K', {}).get('report_period') or peer.get('target', {}).get('fiscal_year_end') or 'period not established'
        st.caption(f"Annual filing figures · year ended {fperiod}. Ratios use the saved annual financial evidence; they are not current-quarter measures.")
        metrics = annual.get('metrics', {}); derived = annual.get('derived', {})
        values = [('Revenue', money(metrics.get('total_revenue', {}).get('current'))), ('Revenue growth', percent(derived.get('revenue_growth'))), ('Operating margin', percent(derived.get('operating_margin'))), ('Net income', money(metrics.get('net_income', {}).get('current'))), ('Free cash flow proxy', money(derived.get('free_cash_flow_proxy'))), ('Cash conversion', f"{derived['cash_conversion']:.2f}x" if isinstance(derived.get('cash_conversion'), (int,float)) else 'Not available')]
        values = [(label, value) for label, value in values if value != 'Not available']
        for start in range(0, len(values), 3):
            cols = st.columns(3)
            for col, (label, value) in zip(cols, values[start:start+3]):
                col.metric(label, value)
        target = peer.get('target', {})
        if isinstance(target.get('p_e'), (int, float)):
            st.caption(f"Filing-time P/E: {target['p_e']:.1f}× · reference close {money(target.get('price'))} on {target.get('price_date', 'date not established')}.")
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
            x,y,z,w = st.columns(4)
            x.metric('Period price return', f"{(selected[-1]['close']/selected[0]['close']-1)*100:+.1f}%" if len(selected)>1 else 'Not available')
            y.metric('1Y price return', f"{(year[-1]['close']/year[0]['close']-1)*100:+.1f}%" if len(year)>1 and (year[-1]['date']-year[0]['date']).days >= 350 else 'Insufficient history')
            z.metric('High close, available year', money(max(r['close'] for r in year)))
            w.metric('Low close, available year', money(min(r['close'] for r in year)))
            frame = pd.DataFrame(selected)
            base = alt.Chart(frame).encode(x=alt.X('date:T', title=None))
            st.altair_chart(base.mark_line(color='#1d70b7', strokeWidth=2).encode(y=alt.Y('close:Q', title='Daily close', scale=alt.Scale(zero=False)), tooltip=[alt.Tooltip('date:T', title='Date'), alt.Tooltip('close:Q', title='Close', format=',.2f')]).properties(height=260), use_container_width=True)
            if any(r['volume'] is not None for r in selected):
                st.altair_chart(base.mark_bar(color='#91a9bf').encode(y=alt.Y('volume:Q', title='Volume'), tooltip=[alt.Tooltip('date:T', title='Date'), alt.Tooltip('volume:Q', title='Shares', format=',.0f')]).properties(height=100), use_container_width=True)
            if (year[-1]['date']-year[0]['date']).days < 350:
                st.caption('The saved history covers less than a full year; highs and lows cover only the available observations.')
        else:
            st.info('Daily price and volume history is unavailable in this run. You can retry the LSEG refresh.')

with report_tab:
    st.subheader('Final Desk Report')
    if report:
        st.download_button('Download Markdown report', data=sanitize_client_text(report.read_text(encoding='utf-8')).encode('utf-8'), file_name=f'{report.parent.name}_final_desk_report.md', mime='text/markdown')
        report_text = sanitize_client_text(report.read_text(encoding='utf-8'))
        headings = re.findall(r'(?m)^## ([^\n]+)$', report_text)
        with st.expander('Report section navigation'):
            for heading in headings:
                anchor = re.sub(r'[^a-z0-9 -]', '', heading.lower()).strip().replace(' ', '-')
                st.markdown(f'- [{heading}](#{anchor})')
        evidence = [p for p in (report.parent / 'verified_report.md', report.parent / 'semantic_verification.json', *sorted(report.parent.glob('worksheet_*.md'))) if p.exists()]
        with st.expander('Verification records and worksheet'):
            for item in evidence:
                st.download_button(f'Download {item.name}', data=item.read_bytes(), file_name=item.name, key='evidence_'+item.name)
        st.markdown(report_for_page(report_text), unsafe_allow_html=False)
    else:
        st.info('Choose a saved run or run the desk first.')

with brief_tab:
    st.subheader('Client Brief')
    brief = report.parent / 'client_brief.html' if report else None
    if brief and brief.exists():
        brief_text = brief.read_text(encoding='utf-8')
        plain = BeautifulSoup(brief_text, 'html.parser').get_text('\n')
        if re.search(r'(?im)^\s*(?:system\s*:|how i read a company|what i receive|criteria i score|numeric decision triggers)\s*$', plain):
            st.warning('This saved client brief contains internal instructions and cannot be safely displayed. Use the worksheet and Final Desk Report instead.')
        else:
            st.download_button('Download client brief (HTML)', data=brief_text.encode('utf-8'), file_name=f'{report.parent.name}_client_brief.html', mime='text/html')
            components.html(brief_text, height=1050, scrolling=True)
    elif report:
        st.warning('This saved run has no client brief.')
    else:
        st.info('Choose a saved run or run the desk first.')

with features_tab:
    st.subheader('Research features')
    if not report:
        st.info('Choose a saved run or run the desk first.')
    else:
        data = dashboard_data(report.parent)
        guidance = data['guidance']
        delivery = guidance.get('guidance_delivery', [])
        st.markdown('### Guidance delivery')
        if delivery:
            counts = {outcome: sum(row.get('outcome') == outcome for row in delivery) for outcome in ('exceeded', 'met', 'missed')}
            cols = st.columns(4)
            for col, label, value in zip(cols, ('Comparable results', 'Exceeded', 'Met', 'Missed'), (len(delivery), counts['exceeded'], counts['met'], counts['missed'])):
                col.metric(label, value)
            st.caption('Comparable saved observations only. A small sample does not establish management forecasting skill.')
            st.dataframe(pd.DataFrame([{'Metric': x.get('metric'), 'Period': x.get('period'), 'Guidance': x.get('guidance'), 'Actual': str(x.get('actual', {}).get('value', '')) + ' ' + str(x.get('actual', {}).get('units', '')), 'Outcome': x.get('outcome'), 'Source': f"{x.get('actual', {}).get('accession', '')} · {x.get('actual', {}).get('source_file', '')}:{x.get('actual', {}).get('line', '')}"} for x in delivery]), hide_index=True, use_container_width=True)
            for row in delivery:
                actual = row.get('actual', {})
                if actual.get('note'):
                    st.caption(f"{row.get('period')}: {actual['note']} Source: {actual.get('source_file', '')} line {actual.get('note_line', '')}.")
                if row.get('rounding_boundary'):
                    st.caption(f"{row.get('period')}: the reported result equals a guidance boundary; the unrounded result could fall on either side.")
        else:
            st.info('No comparable guidance and actual results are established in this saved run.')
        revisions = guidance.get('guidance_revisions', [])
        st.markdown('### Management guidance revisions')
        if revisions:
            options = sorted({f"{r.get('metric')} · {r.get('period')} · {r.get('units')} · {r.get('basis')}" for r in revisions})
            selected_revision = st.selectbox('Compare one metric and period', options, key='revision_metric')
            group = [r for r in revisions if f"{r.get('metric')} · {r.get('period')} · {r.get('units')} · {r.get('basis')}" == selected_revision]
            st.dataframe(pd.DataFrame([{'Prior date': r['prior'].get('filed'), 'Prior guidance': r['prior'].get('target'), 'New date': r['current'].get('filed'), 'New guidance': r['current'].get('target'), 'Change': r.get('change')} for r in group]), hide_index=True, use_container_width=True)
            from scripts.guidance_monitor import _range
            points = {}
            for row in group:
                for revision in (row['prior'], row['current']):
                    interval = _range(revision)
                    if interval and interval[0] is not None and interval[1] is not None and revision.get('filed'):
                        factor = 1_000_000_000 if group[0].get('units') == '$ billion' else 1_000_000 if group[0].get('units') in ('$ million', 'million shares') else 1
                        points[revision['filed']] = {'Date': revision['filed'], 'Low': float(interval[0]) / factor, 'High': float(interval[1]) / factor}
            if len(points) > 1:
                frame = pd.DataFrame(sorted(points.values(), key=lambda item: item['Date']))
                chart = alt.Chart(frame).mark_line(point=True).encode(x=alt.X('Date:T'), y=alt.Y('value:Q', title=f"Guidance ({group[0].get('units')})", scale=alt.Scale(zero=False)), color='bound:N', tooltip=['Date:T', 'bound:N', alt.Tooltip('value:Q', format=',.2f')]).transform_fold(['Low', 'High'], as_=['bound', 'value']).properties(height=220)
                st.altair_chart(chart, use_container_width=True)
            st.caption('The earliest saved target may not be the original. Higher or lower numerical guidance is not automatically good or bad.')
        else:
            st.info('Comparable guidance revisions are not available in this saved run.')
        st.markdown('### Peer comparison')
        from scripts.peer_interpretation import interpretation, recent_context
        relative_packet = packet(report.parent / 'relative_value.json')
        peer = relative_packet or data['peer']
        st.write(interpretation(peer.get('target', {}), peer.get('peers', []), relative_packet.get('result', {})))
        peer_rows = [peer.get('target', {}), *peer.get('peers', [])]
        peer_rows = [r for r in peer_rows if r.get('ticker') and (isinstance(r.get('p_e'), (int, float)) or isinstance(r.get('operating_margin'), (int, float)))]
        if peer_rows:
            st.dataframe(pd.DataFrame([{'Ticker': r.get('ticker'), 'P/E': r.get('p_e'), 'Operating margin (%)': r['operating_margin'] * 100 if isinstance(r.get('operating_margin'), (int, float)) else None, 'Fiscal year end': r.get('fiscal_year_end')} for r in peer_rows]), hide_index=True, use_container_width=True)
            selected_measure = st.radio('Peer measure', ['P/E', 'Operating margin'], horizontal=True, key='peer_measure')
            key = 'p_e' if selected_measure == 'P/E' else 'operating_margin'
            chart_rows = [{'Ticker': r['ticker'], 'Value': r[key] * (100 if key == 'operating_margin' else 1)} for r in peer_rows if isinstance(r.get(key), (int, float))]
            if chart_rows:
                st.altair_chart(alt.Chart(pd.DataFrame(chart_rows)).mark_bar(color='#1d70b7').encode(x=alt.X('Ticker:N'), y=alt.Y('Value:Q', title=selected_measure + (' (%)' if key == 'operating_margin' else ' (×)')), tooltip=['Ticker:N', alt.Tooltip('Value:Q', format='.2f')]).properties(height=220), use_container_width=True)
            st.caption('Fiscal periods can differ. A peer discount or premium alone does not establish fair value.')
        for title, filename in [('Bull / Base / Bear monitors', 'bull_bear_thesis.md'), ('Cross-feature investment synthesis', 'investment_synthesis.md'), ('External analyst-consensus context', 'analyst_consensus.md'), ('Guidance credibility and supporting evidence', 'guidance_credibility.md')]:
            path = report.parent / filename
            if path.exists():
                with st.expander(title):
                    st.markdown(report_for_page(sanitize_client_text(path.read_text(encoding='utf-8'))))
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
            st.caption('Reported figures in the units shown. Periods and sources are listed on each row; unavailable facts are omitted, not treated as zero.')
            st.dataframe(frame, hide_index=True, use_container_width=True)
            st.download_button('Download statement (CSV)', frame.to_csv(index=False).encode('utf-8'), file_name=f'{statement.lower().replace(" ", "_")}_{frequency.lower()}.csv', mime='text/csv')
        else:
            st.info('Comparable saved facts are not available for this statement and period. See the filing in the run artifacts.')
