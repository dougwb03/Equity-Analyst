# Team Ledger — Douglas Buckeridge, Alex Lisitsas, Kole Williams

Client: an investor seeking absolute return.

## Desk design

```text
                         ┌──────────────────────────────┐
                         │ Client: ticker or `screen`    │
                         └──────────────┬───────────────┘
                                        ▼
                         ┌──────────────────────────────┐
                         │ `desk.py`                    │
                         │ fixed code order             │
                         └──────────────┬───────────────┘
                                        │
             ┌──────────────────────────┴──────────────────────────┐
             │                                                     │
             ▼                                                     ▼
 ┌──────────────────────────┐                       ┌──────────────────────────┐
 │ input = `screen`         │                       │ input = ticker           │
 │ SEC Spinoff Seeker       │                       │ use supplied ticker      │
 │ registry + screen report │                       └──────────────┬───────────┘
 └──────────────┬───────────┘                                      │
                ▼                                                  │
 ┌──────────────────────────┐                                      │
 │ filing-backed ticker     │                                      │
 │ selection                │                                      │
 └──────────────┬───────────┘                                      │
                └──────────────────────────┬───────────────────────┘
                                           ▼
                         ┌──────────────────────────────┐
                         │ Agent team + verifier        │
                         │ saved filings + facts.json   │
                         │ verified_report.md           │
                         └──────────────┬───────────────┘
                                        ▼
                         ┌──────────────────────────────┐
                         │ Valuation Worksheet          │
                         │ dated worksheet + market data│
                         └──────────────┬───────────────┘
                                        ▼
                         ┌──────────────────────────────┐
                         │ Evidence hook                │
                         │ checks worksheet + report    │
                         └──────────────┬───────────────┘
                                        ▼
                         ┌──────────────────────────────┐
                         │ final_desk_report.md         │
                         │ verified report + worksheet  │
                         └──────────────────────────────┘

        Every step reads from and writes to one timestamped run folder.
```

The desk uses a pipeline join. `desk.py` fixes the order: seeker when the input is `screen`, ticker selection, agent team, worksheet, and hook checks. The agent team writes the saved filing packet and verified report. The worksheet reads those saved files and does not recompute the team’s work. The hook guards the worksheet and final report. The model does not select the order.

## Team ownership and roles

We own a pre-registered spinoff factor check. Its rules are fixed in
[`factor_check_plan.json`](../factor_check_plan.json) before return results are
read: filing-backed first regular-way entry, a 90-calendar-day holding period,
and the declared market-cap, price-return, and insider-ownership factors.

| Member | Role and contribution |
|---|---|
| **Douglas Buckeridge** | **Orchestration and Verification Lead:** owns the fixed-order desk integration, agent-team graph, and mandatory verifier. |
| **Alex Lisitsas** | **Screening and Factor-Check Lead:** owns seeker inputs and the pre-registered factor check. |
| **Kole Williams** | **Market Data, Live Record, and Product Manual Lead:** owns closes-reader operations, weekly live reports, and the manual. |

These are accountable ownership roles, not isolated work. All three members
review material changes and live reports, discuss filing evidence and judgment,
and contribute ideas across the desk before a client report is committed.

## Live record so far

Live-record folder: <https://github.com/dougwb03/Equity-Analyst/tree/main/runs/live>

| Ticker | Release / filing | EDGAR Accepted time (Eastern) | Commit time | Inside 24-hour window? |
|---|---|---|---|---|
| CRWV | 8-K, 0001769628-26-000461 | 2026-11-10 16:05:53 | commit `7aa2fa0` | No — late catch-up run. It is retained for the record but is not a clean live report. |
| NVDA | 8-K, 0001045810-26-000088 | 2026-11-17 16:20:51 | commit `c62cdc4`, 2026-11-17 18:47:35 Eastern | Yes — committed about 2 hours and 27 minutes after EDGAR Accepted the filing. |
| DELL | 8-K, 0001571996-26-000050 | 2026-11-24 16:09:13 | commit `45609ee`, 2026-11-25 12:25:47 Eastern | Yes — committed about 20 hours and 17 minutes after EDGAR Accepted the filing. |

## Lab 09 join evidence

The desk uses the pipeline join: the saved team report and worksheet are the
parts-alone column, and the joined final report reads only those saved outputs.
The [full three-column table](../checkpoint_4/join_evaluation.md) uses one
saved MRVL filing packet. It checks the filing inventory, three quarterly
earnings-release claims, five annual facts and ratios, owner cash flow, share
count, the LSEG price, low value per share, and the final Sell action. Each
checked value is unchanged in the joined report and traced to the saved filing
or calculation. The one source-pointer limitation remains marked as missing;
the join did not hide it or change its value.

## Current command evidence

- `desk.py TICKER` runs the full ticker path: agent team, verifier, LSEG reader,
  worksheet, hooks, and final report.
- `desk.py screen` first runs the seeker, selects its saved ticker, then runs
  the same full ticker path.
- `desk.py --replay RUN_FOLDER` is implemented in the current command-line
  parser. It rebuilds only the final presentation from saved artifacts and
  rechecks it without a network or model call.
- The hook checks the saved worksheet and final report. A passing worksheet
  check exits silently.

## Before upload

1. Confirm the GitHub branch in the live-record link. This draft assumes `main`.
2. Upload this single Markdown file to Brightspace → Checkpoint 3.
