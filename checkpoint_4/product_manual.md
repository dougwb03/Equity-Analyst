# Product Manual — FIN 67110 Equity Research Desk

**Team:** Douglas Buckeridge, Alex Lisitsas, and Kole Williams  
**Client:** An investor seeking absolute return.  
**Status:** Checkpoint 4 draft. This manual reports only what the saved runs
and files establish. It does not claim an investment method is validated.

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
    D --> E[Research, Financial, and Investment roles]
    E --> F[Strategy Manager review]
    F --> G[Verifier: verified_report.md]
    G --> H[Worksheet: market data and value range]
    H --> I[Evidence hook: worksheet]
    I --> J[Final desk report]
    J --> K[Peer comparison and guidance monitor]
    K --> L[Evidence hook: final report]
```

The desk uses a **pipeline join**. `desk.py` fixes the order in code: seeker
when the input is `screen`, ticker selection, agent team, worksheet, and hook.
Each part reads from and writes to one timestamped run folder. The agent team
saves a filing packet; the worksheet reads those saved files and does not
recompute team results. The hook is the **guard**. It refuses a number that
lacks saved filing, fact, calculation, settings, or market-data support.

The peer-relative valuation and guidance monitor are post-report additions.
They cannot change the core report, worksheet arithmetic, verifier marks, or
final client view. If evidence is unavailable, they say `not established`.

## Evidence controls

| Control | Function | Saved evidence |
|---|---|---|
| SEC reader | Saves selected 10-K, 10-Q, 8-K, and earnings-exhibit text. | Filing text and node JSON. |
| Deterministic facts | Selects SEC facts and executes stated arithmetic. | `facts.json`; calculation records. |
| LSEG reader | Saves daily close and volume; selects the close before EDGAR Accepted time. | `market_data.json`. |
| Worksheet | Calculates owner cash flow and the declared low/mid range. | Dated `worksheet_*.md`. |
| Verifier | Marks sourced numerical claims correct, wrong, or unsupported. | `verified_report.md`. |
| Evidence hook | Checks worksheet and final-report numbers. | Hook result and saved report. |

## Client method and limits

The worksheet calculates owner cash flow as after-tax earnings plus depreciation
less capital spending. It applies the low and mid inputs in
`worksheet_settings.json`, prints its arithmetic, and compares the low value
with the filing-time regular-way close. A missing required input stays `not
known` or `not computed`; the desk does not estimate it.

The separate spinoff seeker uses filing-backed distribution facts, first
regular-way prices, and a declared factor file. The team’s factor check is
pre-registered in `../factor_check_plan.json`. It is not yet a return claim.

## Live record

The EDGAR Accepted time starts the 24-hour window. The Git commit time decides
whether a report is inside the window. The authoritative index is
[`../runs/live/README.md`](../runs/live/README.md).

| Ticker | Trigger filing | Accepted time, Eastern | Commit time | Status | Client view |
|---|---|---:|---|---|---|
| CRWV | 8-K `0001769628-26-000461` | 2026-11-10 16:05:53 | `7aa2fa0` | Late catch-up; not a clean client report. | Not used as a scored client view. |
| NVDA | 8-K `0001045810-26-000088` | 2026-11-17 16:20:51 | `c62cdc4`, 2026-11-17 18:47:35 Eastern | Inside 24 hours. | Not computed: filing-sourced share count was unavailable. |
| DELL | 8-K `0001571996-26-000050` | 2026-11-24 16:09:13 | `45609ee`, 2026-11-25 12:25:47 Eastern | Inside 24 hours. | Less than the price: low value 39.8356 versus price 295.28. |
| MRVL | 8-K `0001104659-26-133339` | 2026-12-01 16:06:11 | Pending this commit | Clean run ready to commit before 2026-12-02 16:06:11 Eastern. | Less than the price: low value 12.1339 versus price 153.67. |

## Client views, reactions, and base rate

| Run | Original view | Reaction status | Honest conclusion |
|---|---|---|---|
| NVDA live run | Not computed. | Not scored. | The desk did not force a view without a required input. |
| DELL live run | Less than the price. | Pending. | One observation is not evidence of accuracy. |
| MRVL live run | Less than the price. | Pending. | The report has a supported view; one observation is not evidence of accuracy. |

The hit-rate command reads saved runs without changing their original view or
time. A one-day reaction does not test a multi-year value range. A directional
coin flip agrees with an observed reaction about half the time. The required
historical base-rate exercise is not yet complete, so this manual makes no
comparison with an uncalculated base-rate result.

## Audits

[`audits.md`](audits.md) contains the Session 10 ready-check format and two
selected own-live-report audit tables. The completed project requires two full
audits. This draft labels unfinished audit rows as pending.

## Join evaluation — draft status

The Week 5 comparison must test one name through the parts-alone workflow and
the joined desk, then check every changed core claim against the filing. The
table below is the required structure. It remains pending until the team runs
the two versions on the same saved filing packet; no comparison is inferred
from different runs or from a later filing.

| Claim | Parts alone | Joined desk | Filing evidence | Status |
|---|---|---|---|---|
| Filing inventory | Pending same-packet run. | Pending same-packet run. | Saved filing index and texts. | Pending. |
| One operating claim | Pending same-packet run. | Pending same-packet run. | Exact filing line. | Pending. |
| One financial claim | Pending same-packet run. | Pending same-packet run. | `facts.json` and filing line. | Pending. |
| Worksheet arithmetic | Pending same-packet run. | Pending same-packet run. | Printed worksheet inputs. | Pending. |
| Final view and deciding number | Pending same-packet run. | Pending same-packet run. | Saved worksheet and market data. | Pending. |

The final table will explicitly state `same` where the pipeline made no
change. A changed value will be retained only if the saved filing supports it.

## Decision log

| Issue | How it was found | Change and remaining limit |
|---|---|---|
| Form 10 false positives | Seeker filing exclusions. | Funds, shells, and existing-share registrations are excluded unless a later filing establishes a parent distribution. |
| When-issued price risk | First-price rule. | The seeker uses only the first regular-way close after distribution; otherwise price stays blank. |
| Missing valuation input | NVDA worksheet printed `not computed`. | The desk does not infer share count or force a price conclusion. |
| Unsupported model claim | Verifier and hook check. | The desk marks or refuses unsupported numbers; human review remains required before a live commit. |
| Missing peer or guidance evidence | Add-on output. | Add-ons state `not established`; they do not invent competitors, guidance, or a beat/miss. |

## What the desk cannot show

- A filing-backed screen does not prove a spinoff is undervalued.
- A value range depends on the declared method and stated inputs.
- No guidance disclosure is not proof that management gave no guidance.
- No peer comparison is not proof that the company has no competitors.
- The current live-record sample cannot validate an investment method.
- Human review is necessary for filing context and accounting definitions.

## Team contributions

These are draft paragraphs. Each member must review and revise their own
paragraph before submission.

**Douglas Buckeridge — Orchestration and Verification Lead.** Douglas maintains
the fixed-order desk workflow, agent-team graph, verifier, and report
integration. He coordinates reliability testing and shared review of filing
evidence and live-report output before material changes are committed.

**Alex Lisitsas — Screening and Factor-Check Lead.** Alex owns seeker inputs,
factor-screen design, and the pre-registered factor-check work. He reviews
spinoff evidence, exclusions, factor interpretation, and research priorities
with the team.

**Kole Williams — Market Data, Live Record, and Product Manual Lead.** Kole
owns market-data operations, weekly live-record process, and manual upkeep. He
reviews price evidence, records report timing and audit status, and contributes
to team review of live reports and product choices.

These roles establish accountability, not silos. All three members review
material changes and live reports, discuss filing evidence, and contribute
ideas before a client report is committed.

## Reproduce the desk

From a fresh clone, install `requirements.txt`, create a local `.env` with the
user’s own approved credentials, open LSEG Workspace Desktop, and follow the
repository README. Credentials are never committed. The Session 10 ready check
will record the exact command, date, runner, and whether help was needed.

This is a learning exercise, not financial advice.

AI assistance: OpenAI Agents SDK, SEC EDGAR, LSEG Data Library, and Codex. I verified the sources myself; the judgments are mine.

Any remaining errors are my own.
