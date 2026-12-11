# Product Manual — FIN 67110 Equity Research Desk

**Team:** Douglas Buckeridge, Alex Lisitsas, and Kole Williams  
**Client:** An investor seeking absolute return.  
**Status:** Submission record for the current desk snapshot. This manual reports only what
the saved runs and files establish. It does not claim an investment method is
validated. Alex Lisitsas independently ran TOL from a fresh clone in VS Code on his Windows machine on 2026-12-09; the UI produced a report without help.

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
    D --> T[Guidance monitor: saved current and historical releases]
    T --> E[Research Analyst, Financial Analyst, Investment Advisor]
    E --> F[Strategy Manager review and deterministic compilation]
    F --> G[Numeric verification and one semantic review: verified_report.md]
    G --> H[Client valuation skill: worksheet and value range]
    P[LSEG closes reader] --> H
    Q[SEC filing reader and saved tools] --> D
    H --> I[Evidence hook: worksheet]
    I --> J[Worksheet final client decision]
    J --> K[Peer comparison and saved guidance context]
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

The guidance monitor runs once during the agent-team workflow, before the
report is compiled and verified. Its saved comparisons can inform the company
analysis. The peer-relative valuation, relative-value comparison, Bull / Base /
Bear thesis matrix, and external analyst-consensus context are later additions.
They do not change worksheet arithmetic or the final client view. Guidance and
other context do not replace the worksheet recommendation. If evidence is unavailable,
they say `not established` or `not computed`.
The role instructions require an evidence chain: business mechanism, cited
filing evidence, investor implication, and a measurable monitor. The Strategy
Manager is instructed to identify generic figures and unsupported causal
statements. The source gate and Verifier check the compiled report; their
checks do not remove the need for human review of interpretation.

## Evidence controls

| Control | Function | Saved evidence |
|---|---|---|
| SEC reader | Saves selected 10-K, 10-Q, 8-K, and earnings-exhibit text. | Filing text and node JSON. |
| Recent material SEC event | Saves a later material event when available; excludes it from the release-time research packet. | `recent_material_event_8-K.txt`; Step 2 and Step 3 node JSON. |
| Deterministic facts | Selects SEC facts and executes stated arithmetic. | `facts.json`; calculation records. |
| LSEG reader | Saves daily close and volume; selects the close before EDGAR Accepted time. | `market_data.json`. |
| Worksheet | Forecasts operating cash flow under declared assumptions and compares scenario values with the price when required inputs are available. | Dated `worksheet_*.md` and `forecast_valuation.json`. |
| Recommendation policy | The owner-earnings estimate can support Buy, Hold, or Sell under the worksheet rules. Sell requires the policy margin above the high scenario and either demand and earnings deterioration or a larger gap to the favorable reinvestment stress. An incomplete estimate or unresolved component bridge produces a limit-based Hold. | `worksheet_settings.json`; dated `worksheet_*.md`. |
| Verifier | Marks sourced numerical claims correct, wrong, or unsupported. | `verified_report.md`. |
| Evidence hook | Checks worksheet and final-report numbers. | Hook result and saved report. |
| Peer comparison | Checks specific business and revenue evidence before comparing filing-time measures. SIC is context; diversified parents and old screening results can be withheld. | `peer_relative_valuation.md` and JSON. |
| Earnings versus projection | Compares saved guidance and results only when the metric, period, units, currency, and accounting basis can be matched; it also records explicit issuer comparisons. | `guidance_credibility.md` and JSON. |
| Relative-value comparison | Appears in the final report before the worksheet section. It first selects filing/catalog peers. Yahoo Finance can supply clearly labeled fallback candidate rows when selection is insufficient. Only SEC/LSEG-validated peers enter the median-P/E calculation. | `relative_value.md` and JSON. |
| Analyst-consensus context | Saves a labeled public-provider snapshot for a reader's reasonableness check. It does not enter the valuation calculation or alter the final action. | `analyst_consensus.md` and JSON. |
| Bull / Base / Bear thesis matrix | Converts saved SEC annual facts, the saved worksheet action, and saved guidance evidence into explicit next-filing operating monitors. It does not forecast or replace the client action. | `bull_bear_thesis.md`, JSON, and `Thesis Matrix/thesis_settings.json`. |

Debt-based strength is left unknown when the required debt components and a
supported reported aggregate are unavailable. The worksheet hook checks arithmetic operands against its supported
number set as well as checking arithmetic; this does not establish that a
number has the correct accounting meaning.

The guidance monitor presents safely parsed outlook bullets in a compact table,
with the issuer's period, metric, target, and prior target when stated. It
shows a short management quote only when the release attributes it to a named
person. Source line numbers point to the saved Exhibit 99.1. If the layout or
period cannot be parsed safely, the table records that limit; consult the
saved release. It identifies the metric behind a revision and distinguishes a
tax-rate assumption from an operating outlook. Guidance does not change the
worksheet action.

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
folder. The UI has six tabs: **Dashboard**, **Report Summary**, **Final Desk Report**, **Client Brief**, **Unique Features**, and **Financial Statements**.
The reviewer can use `client_brief.html` for a readable summary of the
supported action, operating metrics, verification counts, and add-on signals.
It is a presentation layer only: `final_desk_report.md` remains the complete
client-facing combined report, `verified_report.md` contains numerical marks,
and the dated `worksheet_*.md` is the sole authoritative Buy, Hold, or Sell
action. The Dashboard shows the recommendation and conditional Bull, Base and
Bear cards; the detailed scenario table remains in the final report. The folder
must also contain saved filing text, `facts.json`, and
`market_data.json`. If a required filing fact or LSEG price is unavailable, the
desk reports `not known` or `not computed`; a user must not insert a replacement
number manually.

The Dashboard and final report begin with **Investment Recommendation**.
They display the worksheet action, conviction, reference price and its own
reasons when available; the report consolidates repeated research headings and places the
filing inventory and verification record after the supporting research. If
the worksheet establishes fewer reasons, the display does not invent more.
Relative-value analysis follows the peer comparison. The source-gated
research, verification record and worksheet remain available for inspection.

## Client method and limits

The worksheet can calculate operating-cash-flow component scenarios even when
the enterprise bridge is incomplete; such scenarios are illustrative and
produce a limit-based Hold. Where that bridge is incomplete, it can instead use
an owner-earnings approximation for a company with positive annual
earnings and cash flows. The approximation deducts capital spending and stock
compensation from operating cash flow. It assumes no net new borrowing and
does not separately add cash or deduct debt. It is **not conventional free
cash flow to equity**. New forecasts use the latest supported annual or
trailing cash flow as the anchor. Earlier saved reports retain their original
lower-of-current-or-average calculation.

The owner-earnings base case uses a dated historical CAPM sensitivity when
aligned LSEG stock and SPY closes and an eligible Federal Reserve Treasury
yield are available. It uses a 5% assumed equity risk premium and the prior-day
ALFRED vintage; the historical beta uses unadjusted prices. The configured
adjustment weights that beta two-thirds and a market beta of one one-third.
This can increase or decrease the estimate and is not a validated future cost
of equity. When those inputs are unavailable or unsuitable,
it uses the configured 10% rate and states that limitation. The component
model retains its configured rate. Terminal growth is 2.5%. Initial revenue
growth fades toward the terminal rate; the normalized owner forecast does not
apply the older universal 25% initial growth cap. Source-matched full-year
revenue guidance is used where available. The low and
high cases vary growth and discount rates. The worksheet also shows a
one-percentage-point discount-rate sensitivity. These are assumptions, not
management forecasts or price targets. `forecast_valuation.json` records the
inputs, cases and calculations; `worksheet_settings.json` records the common
settings.

Valuation facts and the filing-sourced share count must come from a filing
accepted no later than the selected earnings release. The desk selects eligible
annual and quarterly filings and matches annual facts to the selected accession.
It excludes later events and undated calls from the release-time research packet.
The component forecast uses annual balance-sheet amounts. The owner-earnings
method can use a trailing period when the saved release contains a uniquely
matched nine-month comparison, or a complete newer annual release when its
prior-year amounts reconcile to the 10-K. Peer and add-on timing still needs a full audit.

The desk leaves value not computed when it cannot establish every required
input, and refuses a forecast when convertible debt requires a separate
settlement and dilution model. This includes issuers that do not report a
required component separately; absence is not assumed to mean zero. Banks and
other financial issuers may need a different model. A Hold caused by missing
inputs is a data limit, not an affirmative investment judgment. The hook
independently recomputes scenario values from saved facts and assumptions.
It does not establish whether accounting classifications or assumptions are
appropriate. Human review is required.

The owner-earnings model can support a directional decision when the hook
independently checks its sources, calculations and policy. Buy requires the
policy margin above the filing-time price, sufficient annual financial
strength, and no demonstrated revenue contraction. Sell requires the price to
exceed the high scenario by the policy margin and either declining demand and
materially lower annual earnings or the larger policy gap to a favorable
reinvestment stress. The stress assumes prior investment intensity can return,
stronger initial growth and a lower discount rate over a longer horizon. It is
not a value ceiling and does not independently value excess cash or debt.
Component scenarios remain illustrative when
the equity bridge is unresolved; convertible debt requires further settlement
analysis. The external analyst-consensus snapshot is a labeled reader check,
not a decision input. The cross-feature synthesis can describe supportive,
cautionary, mixed, or neutral context from the peer, guidance, scenario, and
consensus modules, but it cannot supply a missing valuation input or replace
the worksheet action.

### Saved-evidence valuation replay, December 9, 2026

The following estimates use saved filing-time prices. They are not current
prices or targets. Each local replay passed the worksheet hook. These diagnostic
run folders are not part of the committed live record; this table alone does not
make them independently reproducible from the submitted repository.

| Company | Filing-time price | Low / base / high | Worksheet decision and limit |
|---|---:|---:|---|
| KO | $92.70 | $24.25 / $35.22 / $54.43 | Hold; component equity bridge remains unresolved. |
| LULU | $96.12 | $65.54 / $88.63 / $129.58 | Hold; price is in the range and guidance indicates lower revenue. |
| ADBE | $248.83 | $211.51 / $286.56 / $418.39 | Hold; price is in the range. |
| SNOW | $298.75 | Not computed | Hold due to missing inputs, losses and convertible-debt treatment. |
| NVDA | $155.46 | $78.11 / $105.73 / $145.30 | Hold; the Sell weakness requirements are not met. |
| CRWD | Saved run | Not computed | Hold due to missing valuation inputs. |

The replay recovered LULU annual cash of $1.807202 billion and ADBE reported
current and noncurrent debt of $6.21 billion from their saved balance sheets.
The latter excludes leases and other liabilities. NVIDIA's saved release
supported a trailing cash-flow calculation; its initial growth assumption
reached the 25% cap. The hook, worksheet, forecast, component, scenario,
balance extraction, market reader, decision synthesis, dashboard and report
summary suites passed: 30, 34, 19, 6, 4, 4, 7, 6, 6 and 5 tests respectively.
Hypothetical Buy and Sell tests exercised the rules; they are not historical
recommendations. The owner-earnings method can misstate value when cash,
financing, dilution, or reinvestment differ from its assumptions. Its
trailing-period extractor supports limited filing layouts, and banks and
insurers need further methodology review.

On 2026-12-09, a fresh PG run stopped at the worksheet hook because it did not
recognize two annual statement labels. After the label fix, the saved-evidence
worksheet replay and final report passed both hooks; no additional model call
was made. The saved semantic review was marked unavailable because it wrongly
said fiscal 2026 data was missing. The raw review was retained in the local
replay. This was a diagnostic, not a qualifying live report. The final local
regression run passed 271 application, 32 hook, 43 worksheet and 26 seeker
tests. These checks do not establish valuation accuracy.

The separate spinoff seeker uses filing-backed distribution facts, first
regular-way prices, and a declared factor file. The team’s factor check is
pre-registered in `../factor_check_plan.json`. It is not yet a return claim.

## Live record

The EDGAR Accepted time starts the 24-hour window. The course rule uses the
Git commit timestamp as the record. The index is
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

The four on-time commits contain their corresponding reports. The Monday to
Sunday weeks are: Week 4, November 9–15 (CRWV was late); Week 5, November
16–22 (NVDA); Week 6, November 23–29 (DELL); and Week 7, November 30–December
6 (MRVL and CRM). Three of Weeks 4–7 have an on-time report under the course's
commit-timestamp rule.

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

The two directional observations agreed with **0 of 2** next-session price movements. The other two views were not directional. This is a small-sample comparison, not a test of the long-horizon valuation method.

| Costco historical release | Absolute next-session reaction |
|---|---:|
| 2024-09-26 | 1.75% |
| 2024-12-12 | 0.10% |
| 2025-03-06 | 6.07% |
| 2025-05-29 | 3.12% |
| 2025-09-25 | 2.90% |
| 2025-12-11 | 0.00% |
| 2026-03-05 | 1.58% |
| 2026-05-28 | 3.91% |
| **Median absolute reaction** | **2.33%** |

The [hit-rate and base-rate table](hit_rate.md) uses the same LSEG daily price
source as the desk. On 2026-12-08, its four live-run first reactions and eight
Costco historical reactions were calculated from saved or listed EDGAR Accepted
times. The Costco median absolute next-session reaction was 2.33%. The two
directional desk views had 0 agreements out of 2 reactions. Neither result
tests a multi-year value range or validates an investment method.

## Audits

[`audits.md`](audits.md) contains the ready check and two selected own-live
audit tables:

| Own live report | Errors | Missing | Why selected |
|---|---:|---:|---|
| CRM | 0 | 1 | A complete filing packet and a data-limited Hold test the evidence limits. |
| MRVL | 2 | 1 | A filing-sourced share count and valuation arithmetic test the worksheet. |

MRVL's count is after the 2026-12-09 AI-assisted recheck: its worksheet used
$348.0 million of depreciation instead of the filing's $348.6 million, which
also changed its low value per share. CRM's depreciation source is not mapped;
MRVL's 75% Data Center claim points to the wrong exhibit line. Alex Lisitsas
audited both reports on 2026-12-08 and 2026-12-09; the later AI-assisted
correction is identified separately in the audit. The original reports and
their historical decisions remain unchanged. The ready checks were completed
by Kole Williams and Alex. DELL is an earlier failure case, not a selected audit.

## Join evaluation

The [Week 5 join evaluation](join_evaluation.md) compares the qualifying MRVL run's separate `verified_report.md` and worksheet with its joined `desk_report.md` from one saved filing packet. The full table checks filing inventory, operating claims, annual SEC facts, worksheet arithmetic, price, and the final action.

| Claim group | Parts alone | Joined desk and change |
|---|---|---|
| Earnings-release operating claims | Saved team report. | Same amounts and periods; no change. |
| Annual SEC facts and ratios | Saved team report and worksheet. | Same values and calculations; no change. |
| Price, value, and final action | Saved LSEG market data and worksheet. | Same LSEG price, low value, and Sell action; no join change. The depreciation input and resulting low value were later found to be wrong. |
| Data Center 75% source pointer | Team report points to the wrong line. | Same pointer appears in joined report; missing source pointer, not a join change. |

The pipeline join made the run reproducible and combined the verified report, worksheet action, hooks, and later context modules. It did not change an audited core value. That does not prove the original value was correct: the later audit found the depreciation and low-value errors.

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
| Sell calibration and financial strength | A single annual cash-conversion gap can reflect timing or non-cash earnings, and could label a financially strong issuer Sell when price exceeded the low value. | The worksheet treats a one-period cash-conversion gap as a caution. A checked owner-earnings estimate can support Buy or Sell under the stated thresholds. Sell requires either demand and earnings deterioration or a larger gap to the favorable reinvestment stress. An unresolved component bridge remains a limit-based Hold. Earlier runs retain their historical settings. |
| Insight verification | Earlier verifier feedback identified incorrect or unsupported Insight numbers. | The desk now refuses client output when its deterministic check finds a wrong or unsupported number inside a bold Insight; regression tests include a seeded four-percentage-point growth error. |
| Live-report audit | CRM's depreciation source was not mapped, and MRVL's 75% Data Center claim pointed to the wrong line. A later AI-assisted recheck also found MRVL's depreciation was $348.6 million, not $348.0 million. | The original reports and human audit history are preserved. The audit records CRM as 0 errors / 1 missing and MRVL as 2 errors / 1 missing. The two MRVL errors share the depreciation input and affect owner cash flow and low value. |
| Generalisation and semantic review | A fresh PG worksheet was rejected because the hook did not recognize its annual statement labels; its semantic review also incorrectly said fiscal 2026 data was missing. | The hook now checks the equivalent labels against the same saved values and periods. The saved PG replay passed both hooks. A detected period contradiction marks the semantic review unavailable and preserves its raw response; the guard cannot catch every semantic error. |
| Peer and guidance interpretation | Fresh ADBE and SNOW peer packets used generic overlap, and KO's lower tax-rate assumption appeared as a general guidance cut. | The peer screen now requires specific shared business and revenue evidence; old screen results are withheld until revalidated. Guidance displays the affected metric and distinguishes tax assumptions. Comparability and future outcomes still require judgment. |

The team would not delegate the accounting meaning of a cited number or final audit judgment to an agent without a human checking the saved source and period. The CRM and MRVL findings show why the automatic marks alone are not enough.

## Later diagnostic run: Snowflake

The [non-live SNOW diagnostic run](../runs/SNOW_2026-12-08_14-24-15_EST/final_desk_report.md) on 2026-12-08 used Snowflake's saved earnings release
and filings. It was not a Week 4–7 live report and was not part of the two
human-audited tables or the hit-rate sample. The saved close was $298.75; the
current static worksheet returned low and mid anchors of $52.42 and $62.90
and a Sell. A separately sourced analyst-consensus snapshot said strong buy;
its coverage and timing may differ. This gap is a warning to inspect the
method and assumptions, not proof that either view is correct. The model's
narrative was rejected because it contained an unsupported number. The full
run, including provider waits, took about 10 minutes. This historical run used
the earlier static model; it was not rerun with the forecast method. Both the valuation and
runtime require further work before relying on this desk in a live case.

The guidance monitor now retains the outlook table and its GAAP or non-GAAP
labels. For Snowflake, it records increased product-revenue and non-GAAP margin
guidance. The peer comparison now recognizes named cloud competitors, but
Amazon, Microsoft, and Alphabet are diversified parents; their consolidated
results are not direct product-level comparisons. These features provide
context and do not change the worksheet action.

### Current checkpoint review

The latest local suites passed 295 script, 47 worksheet, 45 hook and 26
spinoff tests. A temporary replay of saved LULU evidence produced a report and
client brief and passed the worksheet and final-report hooks. Semantic review
was deliberately marked unavailable in that replay; it was not a new model
review. Streamlit AppTest covered the six tabs and saved-run interactions. It
was not a browser check, new live run, human audit or fresh-clone ready check.
Earlier ready checks and audits retain their original dates and scope.

The overview selects suitable business and sales-channel statements from saved
filing lines and distinguishes comparable sales from total revenue. The
selection can be incomplete for unfamiliar filing layouts. Numeric checks and
the single semantic model review are separate. A completed semantic review is
not proof that all claims are supported, and unavailable reviews are disclosed.
The owner-earnings scenarios remain conditional approximations, not validated
price targets. The hooks do not validate the economic assumptions.

## What the desk cannot show

- A filing-backed screen does not prove a spinoff is undervalued.
- A value range depends on the declared method and stated inputs.
- The public analyst-consensus snapshot can differ in date, methodology, and coverage from the filing-time decision; it is context, not a valuation input.
- No guidance disclosure is not proof that management gave no guidance.
- No peer comparison is not proof that the company has no competitors.
- A Bull, Base, or Bear monitor is not a probability, forecast, or second client recommendation.
- The current live-record sample cannot validate an investment method.
- Human review is necessary for filing context and accounting definitions.
- Latest releases and trailing figures are used only when the required inputs
  can be matched. WMT's tested owner forecast still used the previous annual
  cash-flow baseline. V's tested as-converted shares were rounded and predated
  its earnings release; capital structure and financing can affect value.
- The WMT and V fresh agents did not provide usable cited strategy paragraphs.
  The acceptance copies use source-checked filing excerpts; they did not receive
  a second semantic review. Peer comparability and guidance can remain
  unestablished even where competitors or guidance exist.
- The recorded human ready checks predate subsequent desk changes; they do not
  establish a fresh-clone check of the final snapshot. A cross-team check is
  optional under the course instructions.

## Team contributions

All three members confirmed their respective role paragraphs.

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
repository README. Credentials are never committed. The ready checks in `audits.md` record both runs. Alex Lisitsas independently ran TOL from a fresh clone in VS Code on his Windows machine on 2026-12-09; the UI produced a report without help.

This is a learning exercise, not financial advice.

AI assistance: The team used model-provider tools and Codex for drafting, analysis and development. SEC EDGAR, LSEG and Federal Reserve data via ALFRED supplied evidence. Automated checks and documented human audits cover defined samples; they do not establish that every claim has been checked by a person. The judgments are ours.

Any remaining errors are my own.
