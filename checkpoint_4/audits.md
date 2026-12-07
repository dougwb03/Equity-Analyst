# Audits and Ready Check

## Ready check

**Status:** Pending. A teammate who did not write the README must clone the
repository on their own computer, follow the README without help, and run the
desk on a company they choose before final submission.

| Command | Date | Runner | Needed help? | Result |
|---|---|---|---|---|
| Pending fresh-clone run | Pending | Pending | Pending | Pending |

## Audit method

The tables audit core numerical and decision claims in two own live reports
against saved filings, `facts.json`, calculations, and market data. **Correct**
means the saved evidence supports the number, period, and definition. **Missing**
means a report lacks support or has the wrong source pointer. **Error** means
the saved evidence contradicts the claim.

These are AI-assisted source checks. Before final submission, Douglas, Alex,
or Kole must open each cited saved file and enter initials and date in the last
column. The course requires a human audit.

## Audit 1 — Salesforce, Inc. (CRM)

**Why selected:** This later live run has a complete filing packet, saved LSEG
data, and 17 deterministic verifier marks. It also tests a useful evidence
limit: the desk correctly gave Hold when a share count was not established.

**Errors: 0. Missing: 1.**

**Saved report:** `../runs/live/CRM_2026-12-03_08-57-24_EST/final_desk_report.md`.

| Core claim | Saved evidence checked | Mark | Audit result / correction | Human initials and date |
|---|---|---|---|---|
| Filing inventory | Report line 1 names 10-K `0001108524-26-000060`, 10-Q `0001108524-26-000260`, and 8-K `0001108524-26-000258`. | Correct | The saved packet agrees. | Pending team confirmation |
| Q3 cRPO | `8-K_exhibit_99_1.txt:L16`: $33.6B, +14% Y/Y and +15% constant currency. | Correct | Amount, comparison, and Q3 period agree. | Pending team confirmation |
| Annual revenue | `facts.json`, `us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax`, FY ended 2026-01-31: 41,525,000,000. | Correct | Annual value and period agree. | Pending team confirmation |
| Annual operating income | `facts.json`, `us-gaap:OperatingIncomeLoss`, FY ended 2026-01-31: 8,331,000,000. | Correct | Annual value and period agree. | Pending team confirmation |
| Annual cash from operations | `facts.json`, `us-gaap:NetCashProvidedByUsedInOperatingActivities`, FY ended 2026-01-31: 14,996,000,000. | Correct | Annual value and period agree. | Pending team confirmation |
| Annual capital spending | `facts.json`, `us-gaap:PaymentsToAcquirePropertyPlantAndEquipment`, FY ended 2026-01-31: 594,000,000. | Correct | Annual value and period agree. | Pending team confirmation |
| Revenue growth | `(41,525,000,000 − 37,895,000,000) / 37,895,000,000 = 9.58%`; `verified_report.md`. | Correct | Arithmetic and annual inputs agree. | Pending team confirmation |
| Operating margin | `8,331,000,000 / 41,525,000,000 = 20.06%`; `verified_report.md`. | Correct | Arithmetic and annual inputs agree. | Pending team confirmation |
| Filing-time price | `market_data.json`: LSEG CRM close 192.37 on 2026-12-02; worksheet states the pre-Accepted-time selection rule. | Correct | Saved LSEG close and worksheet agree. | Pending team confirmation |
| Share-count limitation | Worksheet states filing-sourced shares outstanding, low value, and mid value are `not known` or `not computed`. | Correct | The desk did not invent a share count or value. | Pending team confirmation |
| Depreciation in owner-cash-flow arithmetic | Worksheet reports 1,000,000 depreciation but labels the source only `10-K.txt, INDEX TO CONSOLIDATED FINANCIAL STATEMENTS`. | Missing | The cited saved line does not establish the amount or definition. Do not use this input for a future valuation conclusion until remapped. | Pending team confirmation |
| Final client action | Worksheet recommendation: Hold because share count and low value per share were not established. | Correct | Final report reproduces the worksheet action. | Pending team confirmation |

## Audit 2 — Marvell Technology, Inc. (MRVL)

**Why selected:** This clean live run has a filing-sourced share count, saved
LSEG price data, complete worksheet value arithmetic, and 14 deterministic
numeric verifier marks.

**Errors: 0. Missing: 1.**

**Saved report:** `../runs/live/MRVL_2026-12-01_17-37-05_EST/desk_report.md`.

| Core claim | Saved evidence checked | Mark | Audit result / correction | Human initials and date |
|---|---|---|---|---|
| Filing inventory | Report line 1 names 10-K `0001835632-26-000011`, 10-Q `0001835632-26-000034`, and 8-K `0001104659-26-133339`. | Correct | The saved packet agrees. | Pending team confirmation |
| Q3 revenue | `8-K_exhibit_99_1.txt:L11`: Q3 revenue $3.155B, +52% Y/Y. | Correct | Amount, comparison, and Q3 period agree. | Pending team confirmation |
| Q3 gross margins | `8-K_exhibit_99_1.txt:L13`: 52.8% GAAP and 58.4% non-GAAP. | Correct | Labels and measures agree. | Pending team confirmation |
| Data Center growth citation | Report points to `8-K_exhibit_99_1.txt:L15`; the 75% support appears at lines 25–27. | Missing | The filing supports 75%, but the displayed source pointer is wrong. A future run should cite lines 25–27. | Pending team confirmation |
| Annual revenue | `facts.json`, `us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax`, FY ended 2026-01-31: 8,194,600,000. | Correct | Annual value and period agree. | Pending team confirmation |
| Annual operating income | `facts.json`, `us-gaap:OperatingIncomeLoss`, FY ended 2026-01-31: 1,322,900,000. | Correct | Annual value and period agree. | Pending team confirmation |
| Annual cash from operations | `facts.json`, `us-gaap:NetCashProvidedByUsedInOperatingActivities`, FY ended 2026-01-31: 1,750,500,000. | Correct | Annual value and period agree. | Pending team confirmation |
| Annual capital spending | `facts.json`, `us-gaap:PaymentsToAcquirePropertyPlantAndEquipment`, FY ended 2026-01-31: 354,100,000. | Correct | Annual value and period agree. | Pending team confirmation |
| Revenue growth | `(8,194,600,000 − 5,767,300,000) / 5,767,300,000 = 42.09%`; `verified_report.md`. | Correct | Arithmetic and annual inputs agree. | Pending team confirmation |
| Operating margin | `1,322,900,000 / 8,194,600,000 = 16.14%`; `verified_report.md`. | Correct | Arithmetic and annual inputs agree. | Pending team confirmation |
| Share count | `10-Q.txt:L1481–L1483`: 878.2M shares outstanding on 2026-11-24. | Correct | Matches worksheet input 878,200,000. | Pending team confirmation |
| Owner cash flow | `2,670,100,000 + 348,000,000 − 354,100,000 = 2,664,000,000`; worksheet. | Correct | Printed arithmetic recomputes. | Pending team confirmation |
| Low value per share | `2,664,000,000 × 4 / 878,200,000 = 12.1339`; worksheet. | Correct | Matches declared low-case setting. | Pending team confirmation |
| Filing-time price | `market_data.json`: LSEG `MRVL.O` close 153.67 on 2026-12-01. | Correct | Saved LSEG close and worksheet agree. | Pending team confirmation |
| Final client action | Worksheet recommendation: Sell because low value 12.1339 is below price 153.67. | Correct | Final report reproduces worksheet action; add-ons do not replace it. | Pending team confirmation |

## Audit conclusion and follow-up

The source checks found no numerical claim contradicted by saved evidence.
They found two missing-evidence issues: CRM's depreciation input and MRVL's
75% Data Center source pointer. The team should fix both mappings for future
runs but preserve these original live reports and audit them as saved.

DELL and NVDA are not the selected final audits. DELL remains a useful
decision-log example because its saved verifier identified many incorrect or
unsupported claims; it must not be represented as a clean verified report.

This is a learning exercise, not financial advice.

AI assistance: OpenAI Agents SDK, SEC EDGAR, LSEG Data Library, and Codex. We verified the sources ourselves; the judgments are ours.

Any remaining errors are our own.
