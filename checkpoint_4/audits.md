# Audits and Ready Check

Ready check: `& .\.venv\Scripts\python.exe -m streamlit run app.py`, then run TOL in the UI; 2026-12-09; Alex Lisitsas; no help needed; report produced from a fresh clone on his own Windows machine using VS Code.

## Ready check

**Status:** Complete. Kole Williams, who did not write the README, completed
the fresh-clone README check and ran the desk from the documented instructions.

| Command | Date | Runner | Needed help? | Result |
|---|---|---|---|---|
| `python3 -m streamlit run app.py`, then run a ticker through the UI | 2026-12-08 | Kole Williams | No | Completed: the UI opened and produced a desk run from the README procedure. |
| `& .\.venv\Scripts\python.exe -m streamlit run app.py`, then run TOL through the UI | 2026-12-09 | Alex Lisitsas | No | Completed: fresh clone on his own Windows machine in VS Code; the desk produced a report. The command shown is the Windows UI command documented in the README. |

## Audit method

The tables audit core numerical and decision claims in two own live reports
against saved filings, `facts.json`, calculations, and market data. **Correct**
means the saved evidence supports the number, period, and definition. **Missing**
means a report lacks support or has the wrong source pointer. **Error** means
the saved evidence contradicts the claim.

These are AI-assisted source checks. Alex Lisitsas completed the human review
and signed off on both tables on 2026-12-08 after reopening the cited saved
files. Alex also audited both reports on 2026-12-09. During submission
preparation, a separate AI-assisted recheck on 2026-12-09 found the two MRVL
errors shown below. The original live reports and the original sign-off remain
unchanged; the recheck is recorded separately.

## Audit 1 — Salesforce, Inc. (CRM)

**Human audit:** Alex Lisitsas — 2026-12-08 and 2026-12-09.

**Why selected:** This later live run has a complete filing packet, saved LSEG
data, and 17 deterministic verifier marks. It also tests a useful evidence
limit: the desk correctly gave Hold when a share count was not established.

**Errors: 0. Missing: 1.**

**Saved report:** `../runs/live/CRM_2026-12-03_08-57-24_EST/final_desk_report.md`.

| Core claim | Saved evidence checked | Mark | Audit result / correction | Alex sign-off |
|---|---|---|---|---|
| Filing inventory | Report line 1 names 10-K `0001108524-26-000060`, 10-Q `0001108524-26-000260`, and 8-K `0001108524-26-000258`. | Correct | The saved packet agrees. | 2026-12-08 |
| Q3 cRPO | `8-K_exhibit_99_1.txt:L16`: $33.6B, +14% Y/Y and +15% constant currency. | Correct | Amount, comparison, and Q3 period agree. | 2026-12-08 |
| Annual revenue | `facts.json`, `us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax`, FY ended 2026-01-31: 41,525,000,000. | Correct | Annual value and period agree. | 2026-12-08 |
| Annual operating income | `facts.json`, `us-gaap:OperatingIncomeLoss`, FY ended 2026-01-31: 8,331,000,000. | Correct | Annual value and period agree. | 2026-12-08 |
| Annual cash from operations | `facts.json`, `us-gaap:NetCashProvidedByUsedInOperatingActivities`, FY ended 2026-01-31: 14,996,000,000. | Correct | Annual value and period agree. | 2026-12-08 |
| Annual capital spending | `facts.json`, `us-gaap:PaymentsToAcquirePropertyPlantAndEquipment`, FY ended 2026-01-31: 594,000,000. | Correct | Annual value and period agree. | 2026-12-08 |
| Revenue growth | `(41,525,000,000 − 37,895,000,000) / 37,895,000,000 = 9.58%`; `verified_report.md`. | Correct | Arithmetic and annual inputs agree. | 2026-12-08 |
| Operating margin | `8,331,000,000 / 41,525,000,000 = 20.06%`; `verified_report.md`. | Correct | Arithmetic and annual inputs agree. | 2026-12-08 |
| Filing-time price | `market_data.json`: LSEG CRM close 192.37 on 2026-12-02; worksheet states the pre-Accepted-time selection rule. | Correct | Saved LSEG close and worksheet agree. | 2026-12-08 |
| Share-count limitation | Worksheet states filing-sourced shares outstanding, low value, and mid value are `not known` or `not computed`. | Correct | The desk did not invent a share count or value. | 2026-12-08 |
| Depreciation in owner-cash-flow arithmetic | Worksheet reports 1,000,000 depreciation but labels the source only `10-K.txt, INDEX TO CONSOLIDATED FINANCIAL STATEMENTS`. | Missing | The cited saved line does not establish the amount or definition. Do not use this input for a future valuation conclusion until remapped. | 2026-12-08 |
| Final client action | Worksheet recommendation: Hold because share count and low value per share were not established. | Correct | Final report reproduces the worksheet action. | 2026-12-08 |

## Audit 2 — Marvell Technology, Inc. (MRVL)

**Human audit:** Alex Lisitsas — 2026-12-08 and 2026-12-09. The later
AI-assisted recheck is identified in the affected rows below.

**Why selected:** This qualifying live run has a filing-sourced share count, saved
LSEG price data, complete worksheet value arithmetic, and 14 deterministic
numeric verifier marks.

**Errors: 2. Missing: 1.** The 2026-12-09 recheck revised the original
2026-12-08 count of 0 errors and 1 missing item; see the two rows marked
Error. The original report and original human sign-off remain unchanged.

**Saved report:** `../runs/live/MRVL_2026-12-01_17-37-05_EST/desk_report.md`.

| Core claim | Saved evidence checked | Mark | Audit result / correction | Alex sign-off |
|---|---|---|---|---|
| Filing inventory | Report line 1 names 10-K `0001835632-26-000011`, 10-Q `0001835632-26-000034`, and 8-K `0001104659-26-133339`. | Correct | The saved packet agrees. | 2026-12-08 |
| Q3 revenue | `8-K_exhibit_99_1.txt:L11`: Q3 revenue $3.155B, +52% Y/Y. | Correct | Amount, comparison, and Q3 period agree. | 2026-12-08 |
| Q3 gross margins | `8-K_exhibit_99_1.txt:L13`: 52.8% GAAP and 58.4% non-GAAP. | Correct | Labels and measures agree. | 2026-12-08 |
| Data Center growth citation | Report points to `8-K_exhibit_99_1.txt:L15`; the 75% support appears at lines 25–27. | Missing | The filing supports 75%, but the displayed source pointer is wrong. A future run should cite lines 25–27. | 2026-12-08 |
| Annual revenue | `facts.json`, `us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax`, FY ended 2026-01-31: 8,194,600,000. | Correct | Annual value and period agree. | 2026-12-08 |
| Annual operating income | `facts.json`, `us-gaap:OperatingIncomeLoss`, FY ended 2026-01-31: 1,322,900,000. | Correct | Annual value and period agree. | 2026-12-08 |
| Annual cash from operations | `facts.json`, `us-gaap:NetCashProvidedByUsedInOperatingActivities`, FY ended 2026-01-31: 1,750,500,000. | Correct | Annual value and period agree. | 2026-12-08 |
| Annual capital spending | `facts.json`, `us-gaap:PaymentsToAcquirePropertyPlantAndEquipment`, FY ended 2026-01-31: 354,100,000. | Correct | Annual value and period agree. | 2026-12-08 |
| Revenue growth | `(8,194,600,000 − 5,767,300,000) / 5,767,300,000 = 42.09%`; `verified_report.md`. | Correct | Arithmetic and annual inputs agree. | 2026-12-08 |
| Operating margin | `1,322,900,000 / 8,194,600,000 = 16.14%`; `verified_report.md`. | Correct | Arithmetic and annual inputs agree. | 2026-12-08 |
| Share count | `10-Q.txt:L1481–L1483`: 878.2M shares outstanding on 2026-11-24. | Correct | Matches worksheet input 878,200,000. | 2026-12-08 |
| Owner cash flow | `2,670,100,000 + 348,000,000 − 354,100,000 = 2,664,000,000`; worksheet. | Error | The printed arithmetic recomputes, but `10-K.txt:L4028–L4029` reports $348.6 million of depreciation and amortization, not $348.0 million. Using that reported input gives $2,664,600,000. Originally marked Correct on 2026-12-08; revised in the later AI-assisted recheck. | 2026-12-08 and 2026-12-09 audit; separate recheck. |
| Low value per share | `2,664,000,000 × 4 / 878,200,000 = 12.1339`; worksheet. | Error | The printed arithmetic follows the worksheet input, but the $348.0 million depreciation input is wrong. With $348.6 million, the same formula gives $12.1366. Originally marked Correct on 2026-12-08; revised in the later AI-assisted recheck. | 2026-12-08 and 2026-12-09 audit; separate recheck. |
| Filing-time price | `market_data.json`: LSEG `MRVL.O` close 153.67 on 2026-12-01. | Correct | Saved LSEG close and worksheet agree. | 2026-12-08 |
| Final client action | Worksheet recommendation: Sell because low value 12.1339 is below price 153.67. | Correct | Final report reproduces worksheet action; add-ons do not replace it. | 2026-12-08 |

## Audit conclusion and follow-up

The CRM table has 0 errors and 1 missing-evidence issue. The rechecked MRVL
table has 2 errors and 1 missing-evidence issue. The MRVL errors share one
incorrect depreciation input; they affect both owner cash flow and the low
value. The corrected low value remains below the saved $153.67 price under the
historical rule. CRM's depreciation source and MRVL's 75% Data Center source
pointer remain missing-evidence issues. Preserve the original reports.

DELL and NVDA are not the selected final audits. DELL remains a useful
decision-log example because its saved verifier identified many incorrect or
unsupported claims; it must not be represented as a clean verified report.

This is a learning exercise, not financial advice.

AI assistance: OpenAI Agents SDK, SEC EDGAR, LSEG Data Library, and Codex. We verified the sources ourselves; the judgments are ours.

Any remaining errors are our own.
