# FIN 67110 — Fall 2026

## Team ownership and joins

We own a pre-registered spinoff factor check in `factor_check_plan.json`; it
uses the declared factors and 90-day holding period before results are read.
The desk uses a pipeline join: the seeker writes a registry when input is
`screen`, the agent team saves its filing run, the worksheet reads that saved
run, and the hook guards the worksheet and final report. No model selects the
order or recomputes a skill result.

Roles: Douglas Buckeridge is Orchestration and Verification Lead; Alex
Lisitsas is Screening and Factor-Check Lead; Kole Williams is Market Data,
Live Record, and Product Manual Lead. The team reviews material changes and
live reports together, discusses evidence, and contributes ideas across roles.

`agent_team.py` runs the seven deterministic SEC-data steps in a fixed
LangGraph workflow, followed by Research Analyst, Financial Analyst,
Investment Advisor, Strategy Manager, and a mandatory Verifier. Role
instructions are in `roles/`. The OpenAI Agents SDK makes each role call; a
model never selects the next graph node. `desk.py` is the only client entry
point: it runs the full desk in the required fixed order.

The desk requires local SEC, model-provider, and LSEG credentials. Follow the
fresh-clone procedure below. It installs the required packages, creates the
ignored local `.env` file, starts LSEG Workspace Desktop, and tests the desk
without exposing a credential.

## Fresh-clone setup — macOS and Windows

These steps are the ready-check procedure. Complete them on a computer that
does not contain an earlier copy of this project. A teammate who did not write
this README must perform this procedure before the final project submission.
Kole Williams completed this ready check on 2026-12-08. The corresponding
command, result, and no-help status are recorded in `checkpoint_4/audits.md`.

### What you need before you begin

- Git installed and available in a terminal.
- Python 3.10 or later. Python 3.11 is recommended.
- An approved model-provider `API_KEY`.
- An SEC-compliant `SEC_USER_AGENT` that identifies you and gives the SEC a
  contact address.
- An LSEG Workspace account, LSEG Workspace Desktop, and an `LSEG_APP_KEY`.
  The desktop program must be open and signed in on the same computer for a
  price-and-volume run.
- Internet access. EDGAR filings and model calls require it. The replay command
  does not fetch data.

The repository never contains credentials. Each runner creates a local `.env`
file with their own values. Do not email, commit, paste into source code, or
share an API key or LSEG App Key.

### Current-event evidence

In addition to the selected earnings 8-K, the desk checks for one later SEC
8-K with a material event item. It saves that filing as
`recent_material_event_8-K.txt` when available. The Research Analyst can use
it for a current governance, legal, financing, acquisition, or execution risk
only with an exact saved SEC line citation. The module does not treat media
reporting, social-media posts, or an unverified allegation as fact. It adds
context to the Overview and Main Risk; it cannot change the worksheet's
filing-sourced Buy, Hold, or Sell decision by itself.

### 1. Clone the repository

Use Terminal on macOS or PowerShell on Windows. Run the commands in a folder
where you keep coursework. The clone URL is public and has no credentials.

```bash
git clone https://github.com/dougwb03/Equity-Analyst.git
cd Equity-Analyst
```

### 2. Confirm Python and create an isolated environment

**macOS Terminal**

```bash
python3 --version
python3 -m venv .venv
./.venv/bin/python -m pip install --upgrade pip
./.venv/bin/python -m pip install -r requirements.txt
```

**Windows PowerShell**

```powershell
py --version
py -3 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The commands use the virtual-environment Python directly. You do not need to
activate it. If `py -3` fails, install Python 3 from python.org, reopen
PowerShell, and repeat this step. If `python3 --version` fails on macOS,
install a current Python 3 release, reopen Terminal, and repeat this step.

### 3. Create your local `.env` file

Create a file named `.env` in the repository root, beside `desk.py`. Add these
three lines and replace only the placeholder text. Do not put quotation marks
around a value unless the value itself requires them.

```text
SEC_USER_AGENT=Your Name contact-email@domain.edu
API_KEY=your-model-provider-key
LSEG_APP_KEY=your-lseg-app-key
```

`API_KEY` is the environment-variable name used by this desk. The default
model endpoint is Purdue GenAI Studio and the default model is
`llama3.1:latest`. Add `OPENAI_BASE_URL` or `OPENAI_MODEL` only when your
approved provider requires an override. The verifier makes one semantic
review request. If the provider cannot return a complete usable review, the
report and client brief state that the review is unavailable. Numeric marks
and the worksheet hook remain separate from semantic review. A completed
model review may identify unresolved issues and does not replace human review.
If its period claim contradicts saved annual facts, the desk marks the review
unavailable and retains the raw response for audit. This check does not catch
every semantic error.

Confirm that Git ignores the file. The first command must print a `.gitignore`
rule. The second command must print nothing.

```bash
git check-ignore -v .env
git ls-files .env
```

The two commands are the same in macOS Terminal and Windows PowerShell. If
`git ls-files .env` prints `.env`, stop. Remove the key from Git history and
replace the exposed key before you continue. Never upload a folder through the
GitHub web page because that can bypass the local ignore rule.

### 4. Start LSEG Workspace Desktop and confirm access

1. Open **LSEG Workspace Desktop** from Applications on macOS or the Start
   menu on Windows.
2. Sign in with the runner's approved Purdue account.
3. Leave the desktop application open while the desk runs.
4. Run a normal desk test. The saved `market_data.json` must name `LSEG Data
   Library`, `TRDPRC_1`, and `ACVOL_UNS`.

Do not treat a price from another provider as an LSEG result. If the reader
reports that it cannot connect to the Desktop session, first confirm that the
desktop application is open and signed in. Then close and reopen the desktop
application and repeat the test.

### 5. Run preflight tests

Run these commands from the repository root. They do not require a live
company filing or a model call.

**macOS Terminal**

```bash
./.venv/bin/python -m unittest discover -s scripts -p 'test_*.py'
./.venv/bin/python -m unittest discover -s .codex/hooks -p 'test_*.py'
./.venv/bin/python -m unittest discover -s skills/sec-spinoff-seeker/scripts -p 'test_*.py'
./.venv/bin/python -m unittest discover -s skills/filing-valuation-worksheet/scripts -p 'test_*.py'
```

**Windows PowerShell**

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s scripts -p 'test_*.py'
& .\.venv\Scripts\python.exe -m unittest discover -s .codex\hooks -p 'test_*.py'
& .\.venv\Scripts\python.exe -m unittest discover -s skills\sec-spinoff-seeker\scripts -p 'test_*.py'
& .\.venv\Scripts\python.exe -m unittest discover -s skills\filing-valuation-worksheet\scripts -p 'test_*.py'
```

All tests must pass before a live run. A failed test is a desk issue, not a
reason to use a report as a live record.

## One-command desk

The desk uses a pipeline join. The agent team saves its filing run first. The
worksheet reads that saved folder. The hook then checks the worksheet itself.
The final desk report stays in the same folder. No role recomputes a skill
number.

The agent team supplies filing-backed operating and financial context. It does
not issue the final client view because it runs before the price reader. The
worksheet supplies the sole authoritative `more` or `less` view after it uses
the LSEG daily close that was available before the earnings 8-K's EDGAR
Accepted time. It labels the annual period used in owner-cash-flow valuation,
the latest saved 10-Q, and the earnings-release period. It does not silently
mix annual cash-flow inputs with quarterly earnings-release figures.

The peer-relative valuation module identifies public competitors named in the
target's saved 10-K competition discussion. When that text names no safely
mapped public competitor, it uses the documented industry-keyword catalog in
`peer_catalog.json`; the target's saved 10-K must match the catalog terms. It
compares trailing P/E, reported revenue growth, and operating margin using
LSEG closes and SEC filing facts.
It labels a company potentially undervalued or overvalued only when its P/E
and both quality checks support that conclusion; a multiple discount or premium
alone is not a valuation conclusion. Use `--peers` only to override the
filing-detected peer set. If the target's 10-K does not name a public
competitor that can be safely mapped to SEC facts, the comparison states
`not established`; it never uses an unrelated issuer as a forced peer.

The earnings-versus-filed-projection monitor reports a beat or miss only when
the current Exhibit 99.1 explicitly compares a reported result with the
issuer's own prior guidance midpoint. It does not substitute analyst-consensus
estimates. It also states that whether the result was priced in is not
established from the filing alone; the next regular-session close is the future
reaction check. The guidance credibility monitor saves the current Exhibit 99.1
and up to four earlier Item 2.02 exhibits. It reports disclosed guidance
language and its filing accession. It gives no credibility score unless a
stated metric, period, units, and range can be matched to a later reported SEC
result without estimation. A failed historical fetch writes the monitor's
limitation and does not stop the desk.

The guidance monitor runs during the agent-team workflow. Peer, relative-value
and Bull / Base / Bear modules add context after the worksheet. These features
do not change the worksheet calculation or its final recommendation.

The production worksheet selects a filing-supported forecast method. It can
calculate component scenarios with an unresolved equity bridge, but treats
those scenarios as illustrative and returns a limit-based Hold. When the
bridge is incomplete and annual profits and cash flows qualify, it can instead
use an owner-earnings approximation:
operating cash flow less capital spending and stock compensation. This is not
conventional FCFE. It assumes no net new borrowing and does not separately
add cash or deduct debt. The low, base and high estimates use declared growth
and discount-rate assumptions; a sensitivity changes the discount rate.
For owner-earnings scenarios, the desk can estimate a company-specific equity
discount rate from one year of aligned LSEG daily closes against SPY, a dated
Federal Reserve ten-year Treasury yield, and a **5% assumed equity risk
premium**. It uses the prior-day ALFRED vintage and only a Treasury observation
published before the filing time. The prices are unadjusted and the beta can be
unstable. The configured adjustment weights the historical beta two-thirds
and a market beta of one one-third; it can raise or lower the estimate. The
rate is a sensitivity, not a validated cost of equity. If the
inputs are unavailable or unsuitable, the desk discloses and uses the configured
10% rate. The component model retains its configured assumptions. Sources:
[Federal Reserve H.15](https://www.federalreserve.gov/releases/h15/) and
[ALFRED](https://alfred.stlouisfed.org/series?seid=DGS10).
These estimates are not validated price targets. The saved worksheet and
`forecast_valuation.json` state the method, source facts and limitations.
The Buy, Hold, or Sell action is a model-based research conclusion, not a
guarantee of value, future returns, or investment suitability. The range can
change materially when growth, cash conversion, investment needs, financing,
or the discount rate changes. A passing calculation check does not establish
that those assumptions are financially accurate. See
[Valuation methodology and limitations](docs/valuation_methodology.md) for
the current assumptions, evidence limits, and validation results.

The final report and Dashboard lead with **Investment Recommendation** and
the worksheet's action and stated reasons, with conviction and the filing-time
reference price when available. The report merges repeated research headings,
places relative-value details with the peer comparison, and keeps the complete
worksheet and verification record in its appendix. The complete worksheet remains the
authoritative decision; filing inventory and verification details follow in
the report's supporting sections. The display does not create new reasons or
change the action when evidence is missing.
Replaying a saved run rebuilds the presentation from its saved report and
worksheet without changing the original filing evidence or client decision.

Valuation facts and the filing-sourced share count must come from a filing
accepted no later than the selected earnings release. The desk selects the
latest eligible annual and quarterly filings and matches annual facts to the
selected accession. A later material event can still be saved separately, but
it is excluded from the release-time research packet. A supplied conference
call is also excluded until its publication time can be established. The
owner forecast can use a complete newer annual release or a comparable trailing
period when required inputs reconcile to the saved filings. Otherwise it uses
an eligible earlier annual period or leaves the result not computed. The
component forecast uses annual balance-sheet amounts and does not establish a
complete later-quarter equity bridge. Peer selection, guidance parsing,
segment economics and the consistency of all report periods remain limited by
the available evidence and filing layouts.

The desk leaves value not computed when it cannot establish every required
input, and refuses a forecast when convertible debt requires a separate
settlement and dilution model. This includes issuers that do not report a
required component separately; absence is not assumed to mean zero. Banks and
other financial issuers may need a different model. A Hold caused by missing
inputs is a data limit, not an affirmative investment judgment. The hook
independently recomputes scenario values from saved facts and assumptions.
It does not establish whether accounting classifications or assumptions are
appropriate. Human review is required.

The owner-earnings approximation can support Buy, Hold or Sell under the
worksheet policy when the hook checks the evidence and calculations. Buy
requires the specified margin of safety, financial strength and no demonstrated
revenue contraction. Sell requires the price to exceed the high estimate by
the policy margin and either demand and earnings deterioration or a much
larger gap to a favorable reinvestment stress. That stress assumes spending
can return to an earlier share of revenue, stronger initial growth and a lower
discount rate over a longer horizon. It is not a value ceiling, and may still
miss required spending or excess cash. An unresolved component bridge or insufficient evidence
produces a limit-based Hold. Convertible debt, loss-making cash flow and
equity-method investments can require separate treatment. The hook checks the
inputs and arithmetic; it does not validate future assumptions.

The external analyst-consensus module saves a clearly labeled Yahoo Finance
provider snapshot when available. It is a reader-facing reasonableness check,
not SEC/LSEG filing evidence. It does not enter valuation, the financial-
strength gate, or the final client action. If the desk differs from the
provider category, the report explains that the desk action follows its saved
filing facts and fixed assumptions. The cross-feature synthesis can describe
supportive, cautionary, mixed, or neutral context from the add-ons, but it
cannot turn a peer multiple, consensus snapshot, or guidance sentence into a
missing valuation input or a second client action.

Debt-based financial-strength checks remain unknown when neither the required
components nor a supported aggregate establish debt; the desk does not treat a
missing component as zero. The evidence hook also checks that arithmetic inputs are in its
supported-number set before it checks the arithmetic. This is a number check,
not a substitute for a human review of the source and accounting meaning.

The guidance monitor presents safely parsed outlook bullets in a compact table,
with the issuer's period, metric, target, and prior target when stated. It
shows a short management quote only when the release attributes it to a named
person. Source line numbers point to the saved Exhibit 99.1. If the layout or
period cannot be parsed safely, the table records that limit; consult the
saved release. Guidance remains operating context and does not change the
worksheet action.

## What a completed run contains

Each timestamped run folder is the audit contract between desk parts. It saves
the selected filing texts, `facts.json`, every role's input and output JSON,
`investment_report.md`, `verified_report.md`, market data, the dated worksheet,
and `final_desk_report.md`. It also writes `client_brief.html`: a short,
read-only companion that surfaces the supported action, key operating metrics,
verification counts, and add-on signals. The HTML brief never changes the
worksheet action or replaces the complete Markdown evidence. The final desk
report starts with every filing it read. The worksheet supplies the only final
Buy, Hold, or Sell action. The verified report keeps the full numerical
verification table; the client-facing desk report shows its verification
summary and preserves the source-gated team report.

The peer module requires specific business and revenue evidence, then compares
filing-time P/E and operating measures. SIC is context, not sufficient proof of
comparability. A relative price requires at least two eligible SEC/LSEG peers.
The guidance monitor compares saved targets and actuals only when their metric,
period, units and accounting basis match; it also records explicit issuer
comparisons. Analyst consensus does not determine either calculation.

If a core part fails, the command stops and keeps the run folder for replay.
If a post-report feature fails, it writes a limitation and the checked core
report remains available. A missing fact remains `not known` or `not
computed`; it is never estimated.

## Run the desk after setup

Start with an ordinary test run. Choose a U.S. issuer that has an available
EDGAR filing. Do not use `--live` for a practice run. The command prints the
saved run folder at completion.

**macOS Terminal**

```bash
./.venv/bin/python desk.py MSFT
```

**Windows PowerShell**

```powershell
& .\.venv\Scripts\python.exe desk.py MSFT
```

Open the printed run folder and confirm that it contains `final_desk_report.md`,
`client_brief.html`, `verified_report.md`, `market_data.json`, a dated
`worksheet_*.md`, saved filings, and `facts.json`. Open `client_brief.html` in
a browser for the readable client summary. `final_desk_report.md` is the
complete client-facing combined report. `verified_report.md` is the numerical
verification record. The worksheet holds the final Buy, Hold, or Sell decision.
A missing price or filing fact must remain `not computed` or `not known`; it is
not a reason to insert a number manually.

If this ordinary run succeeds, a runner can use the browser UI:

**macOS Terminal**

```bash
./.venv/bin/python -m streamlit run app.py
```

**Windows PowerShell**

```powershell
& .\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the local address printed by Streamlit, enter a ticker or `screen`, and
select **Run desk**. The page calls the same fixed desk pipeline; it is not a
separate report generator.

### Command reference

The examples below use `python3` for brevity. On macOS use
`./.venv/bin/python` instead. On Windows use
`& .\.venv\Scripts\python.exe` instead.

Run the full desk for one ticker:

```bash
python3 desk.py TICKER
```

Override automatic peer detection only when you have a declared peer set:

```bash
python3 desk.py TICKER --peers PEER1 PEER2
```

Write a weekly live record only when the target filing was accepted this week:

```bash
python3 desk.py TICKER --live
```

Run the cited spinoff screen, then use its highest-ranked in-window ticker:

```bash
python3 desk.py screen --live
```

Replay and recheck a completed saved run without fetching any data:

```bash
python3 desk.py --replay runs/live/TICKER_YYYY-MM-DD_HH-MM-SS_ZONE
```

Run the local browser UI:

```bash
streamlit run app.py
```

Run all regression tests before a material change or a live run:

```bash
python3 -m unittest discover -s scripts -p 'test_*.py'
python3 -m unittest discover -s .codex/hooks -p 'test_*.py'
python3 -m unittest discover -s skills/sec-spinoff-seeker/scripts -p 'test_*.py'
python3 -m unittest discover -s skills/filing-valuation-worksheet/scripts -p 'test_*.py'
```

The optional pre-registered factor check uses only completed, saved outcomes.
It is not evidence of causation and does not alter a live report:

```bash
python3 scripts/factor_check.py \
  --registry PATH_TO_REGISTRY.json \
  --outcomes PATH_TO_COMPLETED_OUTCOMES.json \
  --plan factor_check_plan.json \
  --output factor_check_report.md
```

The desk command stops at the first failed part and keeps the saved run folder
for replay. It prints the elapsed seconds for each pipeline part.

The `Relative Value Test/` feature uses filing-named or catalog candidates;
Yahoo Finance can suggest additional candidates. The desk requires specific
business and revenue evidence and SEC/LSEG validation before a peer enters a
median. It withholds a relative price if fewer than two eligible peers remain.
Rejected candidates and limitations are retained in the peer audit. A peer
price is not an intrinsic value or validated target.

The `Thesis Matrix/` feature appears in every new final report. It creates a
filing-bounded Bull / Base / Bear matrix from saved SEC annual facts, the
saved worksheet action, and the saved guidance-monitor packet. It calculates
only stated monitor metrics: revenue growth, operating margin, cash conversion,
free-cash-flow proxy, and debt-to-free-cash-flow when every required input
exists. Its thresholds are declared in `Thesis Matrix/thesis_settings.json`.
They are next-filing monitor rules, not forecasts, price targets, or inputs to
the worksheet decision. A missing input stays `not established`.

Each run creates a new company-and-time folder in `runs/`. It saves filing
texts, `facts.json`, every node's JSON input and output, `investment_report.md`,
and `verified_report.md`. The verified report preserves the filings line first
and puts its table of marks directly below it.

## Live record and ready check

Live reports belong in `runs/live/`. Commit and push the completed live run
within 24 hours of the earnings 8-K EDGAR Accepted time. The Git commit time,
not the local report time, is the course record. Each live row is listed in
[`runs/live/README.md`](runs/live/README.md).

### Weekly live-record procedure

1. Find a company that filed an earnings release or another SEC report in the
   current Monday-to-Sunday course week. Open the filing index page and record
   its EDGAR **Accepted** time. That time starts the 24-hour window.
2. Start LSEG Workspace Desktop and sign in. Run the desk with `--live`.
3. Read the first line of `final_desk_report.md`. It must name the trigger release
   among the filings read. Check the dated worksheet, verification output, and
   final client decision before the commit.
4. Add one row to `runs/live/README.md` with the ticker, trigger accession,
   Accepted time, run time, commit hash after the commit, status, and report
   path. Do not call a failed or catch-up run a clean live report.
5. Stage only the completed live folder and its index. Never use a broad
   `git add .` command in a repository that contains local credentials.
6. Commit and push before the window closes. Record the commit time in the
   live-record row after the push.

**macOS Terminal**

```bash
./.venv/bin/python desk.py TICKER --live
git add runs/live/TICKER_YYYY-MM-DD_HH-MM-SS_ZONE runs/live/README.md
git status --short
git diff --cached --name-only
git commit -m "Add TICKER live report"
git push origin main
```

**Windows PowerShell**

```powershell
& .\.venv\Scripts\python.exe desk.py TICKER --live
git add runs/live/TICKER_YYYY-MM-DD_HH-MM-SS_ZONE runs/live/README.md
git status --short
git diff --cached --name-only
git commit -m "Add TICKER live report"
git push origin main
```

Before the commit, read `git diff --cached --name-only`. It must list the live
folder and index only. It must not list `.env`, a key file, a virtual
environment, or an unrelated failed run. The actual folder name is printed by
the desk command; replace the placeholder in the command with that name.
If Git says the exact live folder is ignored, first run
`git check-ignore -v runs/live/TICKER_YYYY-MM-DD_HH-MM-SS_ZONE`. Use
`git add -f` only on that exact completed live folder after you confirm that it
contains no credential or unrelated failed-run file. Do not use `git add -f .`.

### Troubleshooting and safe failure behavior

| Symptom | Check first | Safe action |
|---|---|---|
| `API_KEY is required` | Confirm `.env` is in the repository root and has a non-empty `API_KEY`. | Correct the local file. Do not print or commit the key. |
| SEC request is rejected | Confirm `SEC_USER_AGENT` identifies the runner and includes contact information. | Correct the local value and retry at the SEC-compliant request rate. |
| LSEG reports no proxy or no Desktop session | Confirm LSEG Workspace Desktop is open and signed in on the same computer. | Restart Workspace Desktop, then run a non-live test before retrying a live run. |
| Model call or core pipeline fails | Read the printed failed part and keep the saved run folder. | Do not call the run complete. Replay only after the cause is fixed. Use the course fallback only when it meets the course rule. |
| Price, share count, or filing fact is unavailable | Read the worksheet and verification record. | Keep the affected conclusion `not computed` or `not known`; do not estimate the missing value. |

For the Session 10 ready check, a teammate who did not write this README must
clone the repository on their own machine, follow this README without help,
run `python3 desk.py TICKER` on a company they select, and record the command,
date, runner, and whether help was needed at the top of `audits.md`.

## Checkpoint limitations and review

The Dashboard has six tabs and conditional Bull, Base and Bear cards. The
client brief is a presentation of the saved evidence and worksheet decision;
it does not create a second recommendation. Company overview and sales-channel
statements use saved filing text when a suitable passage is available. A missing
passage is a limitation, not evidence that the business has no such activity.

Numeric verification and the single model semantic review are separate. An
unavailable semantic review is disclosed; completion of a model review does
not establish that every interpretation is correct. The worksheet and final
report hooks independently check the evidence and calculations within their
scope. Human review remains necessary. Owner-earnings values are conditional
approximations, not validated price targets; a data-limit Hold is not an
affirmative investment judgment.

Fresh WMT and V runs completed the worksheet and final-report hooks. The later
acceptance copies add source-checked strategic and guidance excerpts without a
second semantic review. Their six-tab UI loaded in automated tests. These are
not fresh-clone team ready checks of the final snapshot. The prior human ready
checks and their dates remain in the audit record. The desk's verification
checks evidence and arithmetic; they do not validate future valuation
assumptions or prove that the forecast range is financially correct.

AI assistance: The team used model-provider tools and Codex for drafting,
analysis and development. SEC EDGAR, LSEG and Federal Reserve data via ALFRED
supplied evidence. Automated checks and the documented human audits cover defined samples; they do not establish
that every claim has been checked by a person. The team owns its judgments.

## Project-delivery status

The desk, live record, audits and product manual are linked from
`submission/Project_Ledger.md`. The ledger is the single Markdown file for the
Brightspace Project upload. It uses permanent links; refresh them only after
the final desk and supporting documents are committed. The live record and
audits preserve their original reports and identify later corrections.
