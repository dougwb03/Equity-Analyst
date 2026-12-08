# Product Manual — FIN 67110 Equity Research Desk

**Team:** Douglas Buckeridge, Alex Lisitsas, and Kole Williams  
**Client:** An investor seeking absolute return.  
**Status:** Final-submission working version. This manual reports only what
the saved runs and files establish. It does not claim an investment method is
validated.

## Question and decision

The desk reads a U.S. issuer’s saved SEC filings and earnings release. It
produces a filing-cited report and a worksheet-based view of whether the name
appears worth more or less than its filing-time regular-way price. It is
research support, not a recommendation to transact. A model does not calculate
a financial number or select the sequence of desk steps.

## Desk design

```mermaid
flowchart TD
    A[Client: ticker or screen] --> B[desk.py: fixed code order]
    B -->|screen only| C[SEC Spinoff Seeker\nregistry and ranked screen]
    C --> D[Agent team: saved filings and facts]
    B -->|ticker| D
    D --> E[Research Analyst, Financial Analyst, Investment Advisor]
    E --> F[Strategy Manager review]
    F --> G[Verifier: verified_report.md]
    G --> H[Client valuation skill: worksheet and value range]
    P[LSEG closes reader] --> H
    Q[SEC filing reader and saved tools] --> D
    H --> I[Evidence hook: worksheet]
    I --> J[Worksheet final client decision]
    J --> K[Peer comparison and guidance monitor]
    K --> L[Relative value comparison]
    L --> M[Bull / Base / Bear thesis matrix]
    M --> N[Evidence hook: final report]
    N --> O[final_desk_report.md]
```

The desk uses a **pipeline join**. `desk.py` fixes the order in code: seeker
when the input is `screen`, ticker selection, agent team, worksheet, and hook.
Each part reads from and writes to one timestamped run folder. The agent team
saves a filing packet; the worksheet reads those saved files and does not
recompute team results. The hook is the **guard**. It refuses a number that
lacks saved filing, fact, calculation, settings, or market-data support.

The peer-relative valuation, earnings-versus-filed-projection monitor,
relative-value comparison, Bull / Base / Bear thesis matrix, and external
analyst-consensus context are
post-report additions. They cannot change the core report, worksheet
arithmetic, verifier marks, or final client view. If evidence is unavailable,
they say `not established` or `not computed`.
The role instructions require an evidence chain: business mechanism, cited
filing evidence, investor implication, and a measurable monitor. The Strategy
Manager rejects a generic list of figures or an unsupported causal statement
before the Verifier marks the remaining numerical claims.

## Evidence controls

| Control | Function | Saved evidence |
|---|---|---|
| SEC reader | Saves selected 10-K, 10-Q, 8-K, and earnings-exhibit text. | Filing text and node JSON. |
| Recent material SEC event | Checks for one later, non-earnings 8-K with a material event item and saves it when present. The research role may use it for a cited current governance, legal, financing, acquisition, or execution risk. | `recent_material_event_8-K.txt`; Step 2 and Step 3 node JSON. |
| Deterministic facts | Selects SEC facts and executes stated arithmetic. | `facts.json`; calculation records. |
| LSEG reader | Saves daily close and volume; selects the close before EDGAR Accepted time. | `market_data.json`. |
| Worksheet | Calculates two filing-derived cash-flow anchors, uses the lower positive anchor, and applies the declared low/mid range. | Dated `worksheet_*.md`. |
| Recommendation policy | Buy requires declared margin of safety plus annual financial strength. Sell requires declared overvaluation plus a structural filing-derived financial weakness. A one-period cash-conversion gap is a caution, not a Sell trigger. | `worksheet_settings.json`; dated `worksheet_*.md`. |
| Verifier | Marks sourced numerical claims correct, wrong, or unsupported. | `verified_report.md`. |
| Evidence hook | Checks worksheet and final-report numbers. | Hook result and saved report. |
| Peer comparison | Selects filing-named or catalog-matched industry peers and compares reported trailing measures. | `peer_relative_valuation.md` and JSON. |
| Earnings versus projection | Reads an issuer's explicit reported result versus its own filed guidance midpoint. | `guidance_credibility.md` and JSON. |
| Relative-value comparison | Appears after the final client decision. It first selects filing/catalog peers. Yahoo Finance can supply clearly labeled fallback candidate rows when selection is insufficient. Only SEC/LSEG-validated peers enter the median-P/E calculation. | `relative_value.md` and JSON. |
| Analyst-consensus context | Saves a labeled public-provider snapshot for a reader's reasonableness check. It does not enter the valuation calculation or alter the final action. | `analyst_consensus.md` and JSON. |
| Bull / Base / Bear thesis matrix | Converts saved SEC annual facts, the saved worksheet action, and saved guidance evidence into explicit next-filing operating monitors. It does not forecast or replace the client action. | `bull_bear_thesis.md`, JSON, and `Thesis Matrix/thesis_settings.json`. |

## Run the desk

The repository [README](../README.md) contains the full fresh-clone setup for
macOS and Windows, including Python, the ignored local `.env` file, LSEG
Workspace Desktop, credentials, and preflight tests. A runner must use their
own credentials; the repository contains no keys.

After that setup, start LSEG Workspace Desktop and sign in. Then run either
the browser UI or the one-command pipeline below. The UI calls the same fixed
pipeline; it is not a separate report generator.

| Task | macOS Terminal | Windows PowerShell |
|---|---|---|
| Run the browser UI | `./.venv/bin/python -m streamlit run app.py` | `& .\.venv\Scripts\python.exe -m streamlit run app.py` |
| Run one ticker from the terminal | `./.venv/bin/python desk.py TICKER` | `& .\.venv\Scripts\python.exe desk.py TICKER` |
| Replay a saved run without a network fetch | `./.venv/bin/python desk.py --replay RUN_FOLDER` | `& .\.venv\Scripts\python.exe desk.py --replay RUN_FOLDER` |

For the UI, open the local address printed by Streamlit, enter a U.S. ticker,
and select **Run desk**. A successful run prints and saves one timestamped run
folder. The UI has separate **Final Desk Report** and **Client Brief** tabs.
The reviewer can use `client_brief.html` for a readable summary of the
supported action, operating metrics, verification counts, and add-on signals.
It is a presentation layer only: `final_desk_report.md` remains the complete
client-facing combined report, `verified_report.md` contains numerical marks,
and the dated `worksheet_*.md` is the sole authoritative Buy, Hold, or Sell
action. The folder must also contain saved filing text, `facts.json`, and
`market_data.json`. If a required filing fact or LSEG price is unavailable, the
desk reports `not known` or `not computed`; a user must not insert a replacement
number manually.

## Client method and limits

The worksheet calculates earnings-based owner cash flow as after-tax earnings
plus depreciation less capital spending and a cash-flow proxy as cash from
operations less capital spending. When both are positive, it uses the lower
amount as its conservative capitalization anchor. It applies the fixed low and
mid inputs in `worksheet_settings.json`, prints its arithmetic, and compares
the low value with the filing-time regular-way close. A missing required input
stays `not known` or `not computed`; the desk does not estimate it.

The cash-flow capitalization is a static anchor, not a forecast. It does not
explicitly forecast growth, reinvestment, or dilution, or separately value net
cash and debt. Its fixed rates can produce values far from the market price,
especially for a growing company. The forecast calculator in
`scripts/forecast_valuation.py` is tested but is not connected to the desk's
worksheet or client action. It is not a validated production valuation method.

The worksheet gives Buy only when its declared margin of safety and financial-
strength requirements are both met. It gives Sell only when its declared
overvaluation gap and a filing-derived weakness are both present. A price gap
alone cannot create Sell. Otherwise it gives Hold and names the condition that
is missing. The external analyst-consensus snapshot is a labeled reader check,
not a decision input. The cross-feature synthesis can describe supportive,
cautionary, mixed, or neutral context from the peer, guidance, scenario, and
consensus modules, but it cannot supply a missing valuation input or replace
the worksheet action.

The separate spinoff seeker uses filing-backed distribution facts, first
regular-way prices, and a declared factor file. The team’s factor check is
pre-registered in `../factor_check_plan.json`. It is not yet a return claim.

## Live record

The EDGAR Accepted time starts the 24-hour window. The Git commit time decides
whether a report is inside the window. The authoritative index is
[`../runs/live/README.md`](../runs/live/README.md).

| Ticker | Trigger filing | Accepted time, Eastern | Commit time | Status | Client view |
|---|---|---:|---|---|---|
| CRWV | 8-K `0001769628-26-000461` | 2026-11-10 16:05:53 | `7aa2fa0`, 2026-11-15 20:27:27 Eastern | Late catch-up; not a clean client report. | Not used as a scored client view. |
| NVDA | 8-K `0001045810-26-000088` | 2026-11-17 16:20:51 | `c62cdc4`, 2026-11-17 18:47:35 Eastern | Inside 24 hours. | Not computed: filing-sourced share count was unavailable. |
| DELL | 8-K `0001571996-26-000050` | 2026-11-24 16:09:13 | `45609ee`, 2026-11-25 11:25:47 Eastern | Inside 24 hours. | Less than the price: low value 39.8356 versus price 295.28. |
| MRVL | 8-K `0001104659-26-133339` | 2026-12-01 16:06:11 | `a01dc10`, 2026-12-01 17:43:04 Eastern | Inside 24 hours. | Less than the price: low value 12.1339 versus price 153.67. |
| CRM | 8-K `0001108524-26-000258` | 2026-12-02 16:06:37 | `392c6c3`, 2026-12-03 09:08:23 Eastern | Inside 24 hours. | Hold: the filing packet did not establish both a share count and a low value per share. |


| MRVL, earlier run at 17:26 | 8-K `0001104659-26-133339` | 2026-12-01 16:06:11 | `6cfaa04`, 2026-12-08 14:37:32 Eastern | Outside 24 hours; late archival addition. | Not included in hit-rate sample. |
| MRVL, earlier run at 17:34 | 8-K `0001104659-26-133339` | 2026-12-01 16:06:11 | `6cfaa04`, 2026-12-08 14:37:32 Eastern | Outside 24 hours; late archival addition. | Not included in hit-rate sample. |

The same commit adds four later CRWV worksheets and incomplete or intermediate
run artifacts. Their filenames are not proof of an earlier commit. See the live
record index for the distinction between these files and client reports.

## Current client recommendation

The latest qualifying live-record client action is the CRM worksheet's **Hold** result. The
saved filing packet did not establish both a filing-sourced share count and a
low owner-cash-flow value per share, so the desk did not estimate an action
from incomplete valuation inputs. This is an evidence limit, not a positive or
negative thesis on Salesforce. The report's peer comparison and
earnings-versus-filed-projection sections add context, but do not replace the
worksheet as the sole source of the final client action.

## Client views, reactions, and base rate

| Run | Original view | LSEG reaction status | Honest conclusion |
|---|---|---|---|
| NVDA live run | Not computed. | -2.89% next-session LSEG reaction. | The desk did not force a directional view without a required input. |
| DELL live run | Less than the price. | +0.60% next-session LSEG reaction. | The view disagreed with this one-day reaction; one observation is not evidence of accuracy. |
| MRVL live run | Less than the price. | +0.16% next-session LSEG reaction. | The view disagreed with this one-day reaction; one observation is not evidence of accuracy. |
| CRM live run | Hold; value not computed. | -4.93% next-session LSEG reaction. | The desk preserved the valuation limitation rather than forcing a directional view. |

The [hit-rate and base-rate table](hit_rate.md) uses the same LSEG daily price
source as the desk. On 2026-12-08, its four live-run first reactions and eight
Costco historical reactions were calculated from saved or listed EDGAR Accepted
times. The Costco median absolute next-session reaction was 2.33%. The two
directional desk views had 0 agreements out of 2 reactions. Neither result
tests a multi-year value range or validates an investment method.

## Audits

[`audits.md`](audits.md) contains the ready-check format and two selected
own-live-report audit tables: CRM and MRVL. The audit records 0 errors and 1
missing-evidence item for each report. CRM's depreciation input is not mapped
to a saved financial-statement line; MRVL's 75% Data Center claim points to the
wrong exhibit line even though the filing supports the figure elsewhere. The
ready check was completed by Kole Williams on 2026-12-08, and Alex Lisitsas
completed the human audit sign-off on 2026-12-08. DELL remains a documented
earlier-run failure case, not a selected clean audit.

## Join evaluation

The [Week 5 join evaluation](join_evaluation.md) compares the clean MRVL run's separate `verified_report.md` and worksheet with its joined `desk_report.md` from one saved filing packet. The full table checks filing inventory, operating claims, annual SEC facts, worksheet arithmetic, price, and the final action.

| Claim group | Parts alone | Joined desk and change |
|---|---|---|
| Earnings-release operating claims | Saved team report. | Same amounts and periods; no change. |
| Annual SEC facts and ratios | Saved team report and worksheet. | Same values and calculations; no change. |
| Price, value, and final action | Saved LSEG market data and worksheet. | Same LSEG price, low value, and Sell action; no change. |
| Data Center 75% source pointer | Team report points to the wrong line. | Same pointer appears in joined report; missing source pointer, not a join change. |

The pipeline join made the run reproducible and combined the verified report, worksheet action, hooks, and later context modules. It did not change an audited core value. A changed value would be retained only if the saved filing supported it.

## Decision log

| Issue | How it was found | Change and remaining limit |
|---|---|---|
| Form 10 false positives | Seeker filing exclusions. | Funds, shells, and existing-share registrations are excluded unless a later filing establishes a parent distribution. |
| When-issued price risk | First-price rule. | The seeker uses only the first regular-way close after distribution; otherwise price stays blank. |
| Missing valuation input | NVDA worksheet printed `not computed`. | The desk does not infer share count or force a price conclusion. |
| Unsupported model claim | Verifier and hook check. | The desk marks or refuses unsupported numbers; human review remains required before a live commit. |
| Missing peer or guidance evidence | Add-on output. | Add-ons state `not established`; they do not invent competitors, guidance, or a beat/miss. |
| Legacy price-provider difference | NVDA saved a Yahoo Finance close before the LSEG reader became the current reader. | The NVDA audit must identify the provider clearly; subsequent live runs use saved LSEG price and volume data. |
| Guidance and peer additions | MRVL test run exposed broad peer-keyword matches and a curly-apostrophe guidance pattern. | The peer catalog now favors a supported industry group, and the projection monitor accepts explicit issuer wording without changing the core view. |
| Provider consistency in relative value | The initial relative-value test used a Yahoo Finance snapshot. | Yahoo Finance now supplies candidate tickers when filing/catalog selection is insufficient. SEC facts and LSEG prices validate candidates for calculation; an unvalidated Yahoo fallback row is explicit provider context and cannot change the client decision. |
| Investor-facing scenario analysis | The desk had valuation and guidance evidence, but no transparent way to organize the next filing's upside, base, and downside conditions. | The deterministic Bull / Base / Bear matrix reads only saved facts and the worksheet action. Its thresholds are declared monitor rules; it does not forecast, calculate a price target, or change the recommendation. |
| Sell calibration and financial strength | A single annual cash-conversion gap can reflect timing or non-cash earnings, and could label a financially strong issuer Sell when price exceeded the low value. | The worksheet now treats a one-period cash-conversion gap as a disclosed caution. Buy requires margin of safety plus financial strength; Sell requires material overvaluation plus a structural weakness such as an operating loss, negative cash-flow proxy, or excessive debt relative to cash flow. The public analyst snapshot is labeled context only and cannot override the action. Earlier saved runs remain historical records under their saved settings. |
| Insight verification | Earlier verifier feedback identified incorrect or unsupported Insight numbers. | The desk now refuses client output when its deterministic check finds a wrong or unsupported number inside a bold Insight; regression tests include a seeded four-percentage-point growth error. |
| Human audits of live reports | The CRM and MRVL source checks found two evidence-quality problems that the automatic marks did not fully expose: CRM's depreciation source was not mapped, and MRVL's 75% Data Center claim pointed to the wrong line. | The project preserves the original reports, marks both items Missing in `audits.md`, and will fix their mappings for future runs. A human team member signs each audit row after reopening the saved evidence. |

## Later diagnostic run: Snowflake

The [non-live SNOW diagnostic run](../runs/SNOW_2026-12-08_14-24-15_EST/final_desk_report.md) on 2026-12-08 used Snowflake's saved earnings release
and filings. It was not a Week 4–7 live report and was not part of the two
human-audited tables or the hit-rate sample. The saved close was $298.75; the
current static worksheet returned low and mid anchors of $52.42 and $62.90
and a Sell. A separately sourced analyst-consensus snapshot said strong buy;
its coverage and timing may differ. This gap is a warning to inspect the
method and assumptions, not proof that either view is correct. The model's
narrative was rejected because it contained an unsupported number. The full
run, including provider waits, took about 10 minutes. Both the valuation and
runtime require further work before relying on this desk in a live case.

The guidance monitor now retains the outlook table and its GAAP or non-GAAP
labels. For Snowflake, it records increased product-revenue and non-GAAP margin
guidance. The peer comparison now recognizes named cloud competitors, but
Amazon, Microsoft, and Alphabet are diversified parents; their consolidated
results are not direct product-level comparisons. These features provide
context and do not change the worksheet action.

## What the desk cannot show

- A filing-backed screen does not prove a spinoff is undervalued.
- A value range depends on the declared method and stated inputs.
- The public analyst-consensus snapshot can differ in date, methodology, and coverage from the filing-time decision; it is context, not a valuation input.
- No guidance disclosure is not proof that management gave no guidance.
- No peer comparison is not proof that the company has no competitors.
- A Bull, Base, or Bear monitor is not a probability, forecast, or second client recommendation.
- The current live-record sample cannot validate an investment method.
- Human review is necessary for filing context and accounting definitions.

## Team contributions

Each member must confirm that their own paragraph states their contribution in their own words.

**Douglas Buckeridge — desk and project management.** Douglas built and
maintains the desk workflow, agent-team integration, verification controls, and
report pipeline. He manages the project process, coordinates testing and live
runs, and works with the team to review filing evidence and priorities.

**Alex Lisitsas — verification and peer-value feature design.** Alex helped
verify the desk's evidence and report process, signed off on the two final
audit tables, and contributed to the design of the peer-value feature. The
feature adds peer context without replacing filing-sourced valuation or the
worksheet decision.

**Kole Williams — product verification and current-state review.** Kole
verified the README from a fresh clone, ran the desk from its documented UI
procedure, reviewed whether reports and project materials were current, and
supported the team's review of the desk, live record, and required project
items.

The project has been a full team effort. These descriptions identify primary
contributions at this stage, not fixed job boundaries. The team changes tasks
as project needs change; all three members review material work, discuss ideas,
and contribute across the desk before a client report or project submission is
finalized.

## Reproduce the desk

From a fresh clone, install `requirements.txt`, create a local `.env` with the
user’s own approved credentials, open LSEG Workspace Desktop, and follow the
repository README. Credentials are never committed. The ready check in `audits.md` records the earlier run; a fresh-clone check of the current snapshot remains to be done.

This is a learning exercise, not financial advice.

AI assistance: OpenAI Agents SDK, SEC EDGAR, LSEG Data Library, and Codex. I verified the sources myself; the judgments are mine.

Any remaining errors are my own.
