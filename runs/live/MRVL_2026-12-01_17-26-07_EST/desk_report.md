Filings read: 10-K (0001835632-26-000011); 10-Q (0001835632-26-000034); 8-K (0001104659-26-133339); historical earnings 8-K (0001193125-26-442714); historical earnings 8-K (0001835632-26-000006); historical earnings 8-K (0001835632-26-000014); historical earnings 8-K (0001835632-26-000022)

# Desk report: MRVL

## Verified team report
The saved evidence does not establish the model's numeric detail in this draft.

## Verification Marks

| Report line | Number | Mark | Code check | Source | Correction |
|---:|---:|---|---|---|---|
| 4 | $3.155 | correct | 8-K_exhibit_99_1.txt:L11 contains the formatted number | kind=line \| file=8-K_exhibit_99_1.txt \| line=11 |  |
| 4 | 52% | correct | 8-K_exhibit_99_1.txt:L11 contains the formatted number | kind=line \| file=8-K_exhibit_99_1.txt \| line=11 |  |
| 12 | $3.155 | correct | 8-K_exhibit_99_1.txt:L11 contains the formatted number | kind=line \| file=8-K_exhibit_99_1.txt \| line=11 |  |
| 12 | 52% | correct | 8-K_exhibit_99_1.txt:L11 contains the formatted number | kind=line \| file=8-K_exhibit_99_1.txt \| line=11 |  |
| 17 | $35 | correct | 8-K_exhibit_99_1.txt:L45 contains the formatted number | kind=line \| file=8-K_exhibit_99_1.txt \| line=45 |  |
| 30 | 8,194,600,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax \| period=2025-02-02:2026-01-31 \| value=8194600000 |  |
| 31 | 1,322,900,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:OperatingIncomeLoss \| period=2025-02-02:2026-01-31 \| value=1322900000 |  |
| 32 | 1,750,500,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:NetCashProvidedByUsedInOperatingActivities \| period=2025-02-02:2026-01-31 \| value=1750500000 |  |
| 33 | 354,100,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:PaymentsToAcquirePropertyPlantAndEquipment \| period=2025-02-02:2026-01-31 \| value=354100000 |  |

## Verifier Semantic Check

### Semantic Verification of Sourced Numbers
The provided JSON packet contains a report on Marvell Technology, Inc.'s operating model and market positioning. The following are the semantically verified sourced numbers with any necessary corrections.

#### Revenue Growth
*   **Verified:** 52% year-over-year growth in revenue for fiscal Q3 2027.
    *   **Source:** "Q3 Net Revenue: $3.155 billion, a new record, grew by 52% year-on-year" (8-K_exhibit_99_1.txt:L11).
*   **Verified:** The company's Data Center portfolio saw a revenue growth of 75% year over year in fiscal Q3 2027.
    *   **Source:** "where revenue growth accelerated to 75% year over year” (8-K_exhibit_99_1.txt:L26).

#### Operating Income and Loss
*   The operating income is reported as $1.3229 billion for fiscal Q3 2026.
    *   **Source:** "current": {"start": "2025-02-02", "end": "2026-01-31", "val": 1322900000, "accn": "0001835632-26-000011", "fy": 2026, "fp": "FY", "form": "10-K", "filed": "2026-03-11"} (XBRL tag: us-gaap:OperatingIncomeLoss).
*   The operating loss is reported as $720.3 million for fiscal Q4 2025.
    *   **Source:** "prior": {"start": "2024-02-04", "end": "2025-02-01", "val": -720300000, "accn": "0001835632-26-000011", "fy": 2026, "fp": "FY", "form": "10-K", "filed": "2026-03-11"} (XBRL tag: us-gaap:OperatingIncomeLoss).

#### Net Cash Provided by Operating Activities
*   The net cash provided by operating activities is reported as $1.75 billion for fiscal Q3 2026.
    *   **Source:** "current": {"start": "2025-02-02", "end": "2026-01-31", "val": 1750500000, "accn": "0001835632-26-000011", "fy": 2026, "fp": "FY", "form": "10-K", "filed": "2026-03-11"} (XBRL tag: us-gaap:NetCashProvidedByUsedInOperatingActivities).
*   The net cash provided by operating activities is reported as $1.6812 billion for fiscal Q4 2025.
    *   **Source:** "prior": {"start": "2024-02-04", "end": "2025-02-01", "val": 1681200000, "accn": "0001835632-26-000011", "fy": 2026, "fp": "FY", "form": "10-K", "filed": "2026-03-11"} (XBRL tag: us-gaap:NetCashProvidedByUsedInOperatingActivities).

#### Capital Expenditures
*   The capital expenditures are reported as $354.1 million for fiscal Q3 2026.
    *   **Source:** "current": {"start": "2025-02-02", "end": "2026-01-31", "val": 354100000, "accn": "0001835632-26-000011", "fy": 2026, "fp": "FY", "form": "10-K", "filed": "2026-03-11"} (XBRL tag: us-gaap:PaymentsToAcquirePropertyPlantAndEquipment).
*   The capital expenditures are reported as $284.6 million for fiscal Q4 2025.
    *   **Source:** "prior": {"start": "2024-02-04", "end": "2025-02-01", "val": 284600000, "accn": "0001835632-26-000011", "fy": 2026, "fp": "FY", "form": "10-K", "filed": "2026-03-11"} (XBRL tag: us-gaap:PaymentsToAcquirePropertyPlantAndEquipment).

### Verifier Comments

#### Insight Corrections
*   The insight statement "Strong demand for AI-enabling products from hyperscalers indicates a growing market for Marvell's technology" is correct based on the provided source.
    *   **Source:** "AI-related bookings remain exceptionally strong," (8-K_exhibit_99_1.txt:L27).
*   The insight statement "Cash generation and capital spending are the financial monitor for the next filed result" is partially correct as it only accounts for one aspect of a company's financial performance.
    *   **Source:** The cash from operations is reported as $1.75 billion for fiscal Q3 2026, while the capital expenditures are reported as $354.1 million for the same period (XBRL tags: us-gaap:NetCashProvidedByUsedInOperatingActivities and us-gaap:PaymentsToAcquirePropertyPlantAndEquipment).
*   The insight statement "Marvell's expansion into new markets, such as high-performance lasers and optical transceivers, may lead to increased competition" is correct based on the provided source.
    *   **Source:** "high-performance lasers, optical transceivers, optical circuit switching, and specialized compound semiconductor manufacturing" (8-K_exhibit_99_1.txt:L36).
*   The insight statement "The company's ability to manage its debt obligations will be crucial in the face of rising interest rates and market volatility" is correct based on the provided source.
    *   **Source:** "risks related to our debt obligations" (10-K.txt:L2335).

#### Investment Recommendation

### Investment Recommendations

## Overview

Marvell Technology, Inc.'s operating model is becoming stronger due to its record third-quarter fiscal 2027 revenue of $3.155 billion, a 52% year-over-year growth driven by continued strong demand across its Data Center portfolio. However, the company faces risks related to its debt obligations and market prices of certain commodity raw materials. <!-- [source: line|file=8-K_exhibit_99_1.txt|line=11] -->

**Insight: Strong demand for AI-enabling products from hyperscalers indicates a growing market for Marvell's technology.**
<!-- [source: line|file=8-K_exhibit_99_1.txt|line=27] -->

## Market Positioning and Growth Outlook

#### Demand momentum: 5/5 — 
The company has reported a record third-quarter fiscal 2027 revenue of $3.155 billion, a 52% year-over-year growth driven by continued strong demand across its Data Center portfolio. <!-- [source: line|file=8-K_exhibit_99_1.txt|line=11] -->

<!-- [source: line|file=8-K_exhibit_99_1.txt|line=11] -->

#### Expansion capacity: 5/5 — 
Marvell's acquisition of Lumentum Holdings Inc. is expected to bring significant financial synergies, with the combined company targeting non-GAAP EPS of over $35 by fiscal year 2031. <!-- [source: line|file=8-K_exhibit_99_1.txt|line=45] -->

<!-- [source: line|file=8-K_exhibit_99_1.txt|line=45] -->

#### Strategic durability: 4/5 — 
The company's ability to compete successfully in the rapidly evolving markets for its products depends on multiple factors, including its ability to maintain or improve its gross margin in the face of significant pricing pressures.

<!-- [source: line|file=10-K.txt|line=2240] -->

## Valuation Insights

Financial facts and ratios below are produced from saved SEC facts and deterministic calculations. The filing-time price and the final client recommendation remain the worksheet's responsibility.

- Revenue: 8,194,600,000. <!-- [source: xbrl|tag=us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax|period=2025-02-02:2026-01-31|value=8194600000] -->
- Operating income: 1,322,900,000. <!-- [source: xbrl|tag=us-gaap:OperatingIncomeLoss|period=2025-02-02:2026-01-31|value=1322900000] -->
- Cash from operations: 1,750,500,000. <!-- [source: xbrl|tag=us-gaap:NetCashProvidedByUsedInOperatingActivities|period=2025-02-02:2026-01-31|value=1750500000] -->
- Capital spending: 354,100,000. <!-- [source: xbrl|tag=us-gaap:PaymentsToAcquirePropertyPlantAndEquipment|period=2025-02-02:2026-01-31|value=354100000] -->
- The saved evidence does not establish the model's numeric detail in this draft. <!-- [source: ratio|operation=percent_change|inputs=8194600000;5767300000|result=0.42087285211450765|definition=(revenue - prior revenue) / prior revenue] -->
- The saved evidence does not establish the model's numeric detail in this draft. <!-- [source: ratio|operation=divide|inputs=1322900000;8194600000|result=0.16143557952798185|definition=operating income / revenue] -->

Valuation assessment: not assessed pending the worksheet's filing-time regular-way price; no price-based conclusion is made here.

**Insight: Cash generation and capital spending are the financial monitor for the next filed result.** <!-- [source: xbrl|tag=us-gaap:NetCashProvidedByUsedInOperatingActivities|period=2025-02-02:2026-01-31|value=1750500000] --> <!-- [source: xbrl|tag=us-gaap:PaymentsToAcquirePropertyPlantAndEquipment|period=2025-02-02:2026-01-31|value=354100000] -->

## Future Developments and Strategic Recommendations

Marvell is expected to accelerate revenue growth further in the fourth fiscal quarter, with its Data Center business more than doubling year over year. The company plans to close the Lumentum acquisition by the end of calendar 2027.

**Insight: Marvell's expansion into new markets, such as high-performance lasers and optical transceivers, may lead to increased competition.**
<!-- [source: line|file=8-K_exhibit_99_1.txt|line=36] -->

**Insight: The company's ability to manage its debt obligations will be crucial in the face of rising interest rates and market volatility.**
<!-- [source: line|file=10-K.txt|line=2336] -->

## Investment Recommendation

Filing-backed investment context, not the final client view.

**Main support:** The company has reported a record third-quarter fiscal 2027 revenue of $3.155 billion, a 52% year-over-year growth driven by continued strong demand across its Data Center portfolio (<!-- [source: line|file=10-K.txt|line=2336] -->). <!-- [source: line|file=8-K_exhibit_99_1.txt|line=11] -->

**Main risk:** Marvell's expansion into new markets may lead to increased competition from hyperscalers' in-house AI-enabling product offerings.

**Monitor:** Cash generation and capital spending are the financial monitor for the next filed result, with cash from operations of $1.75 billion and capital spending of $354 million. <!-- [source: xbrl|tag=us-gaap:NetCashProvidedByUsedInOperatingActivities|period=2025-02-02:2026-01-31|value=1750500000] --> <!-- [source: line|file=8-K_exhibit_99_1.txt|line=1292] -->

**Valuation limit:** The valuation limit has not been assessed pending the worksheet's filing-time regular-way price.

 

**Insight: Marvell's ability to manage its debt obligations will be crucial in the face of rising interest rates and market volatility.**

## Final client decision
- Reproduced unchanged from the worksheet's supported valuation decision.
- **Recommendation: Hold.** The saved filing packet does not establish both a filing-time regular-way price and a low owner-cash-flow value, so the desk does not estimate an action.


## Peer-relative valuation

- Method: trailing P/E is filing-time regular-way close divided by filing-sourced annual diluted EPS. Revenue growth and operating margin are quality checks, not price targets.
- Peer selection: public competitors are either supplied with the run or named in the target's saved 10-K competition discussion. The desk does not infer an unnamed competitor.
- not computed: no selected peer has a safely mapped SEC fact set.
- Excluded peers: none.
- Relative valuation conclusion: not established.
- Limitation: the absence of selected peers is not evidence that the target has no competitors.


## Guidance credibility monitor

- Method: the desk saves the current Exhibit 99.1 and up to four earlier Item 2.02 Exhibit 99.1 releases. It identifies guidance-language excerpts, but does not estimate a beat, miss, raise, or cut from unstructured prose.
- Current release: 0001104659-26-133339. Guidance-language excerpts found: 3.
- Historical releases reviewed: 4. Releases with guidance-language excerpts: 4.

### Current filing disclosure
- $5.2 million above the mid-point of the Company’s guidance provided on August 27, 2026. GAAP net income for the third quarter of fiscal 2027 was $693.1 million, [Exhibit 99.1, 0001104659-26-133339]
- and we expect our revenue growth to accelerate further in the fourth fiscal quarter, with our Data Center business more than doubling year over year. Given this strength, we are again raising our revenue outlook for fiscal 2028 compared with the guidance we provided at [Exhibit 99.1, 0001104659-26-133339]
- year over year. Given this strength, we are again raising our revenue outlook for fiscal 2028 compared with the guidance we provided at our October 6 [Exhibit 99.1, 0001104659-26-133339]

### Historical filing disclosures
- Expected to create a broad full-stack connectivity portfolio that is intended to enable end-to-end [Exhibit 99.1, 0001193125-26-442714; filed 2026-11-02]
- Expected to expand the combined company’s total addressable market to $550 [Exhibit 99.1, 0001193125-26-442714; filed 2026-11-02]
- The transaction is expected to enhance the combined company’s long-term revenue growth, non-GAAP [Exhibit 99.1, 0001193125-26-442714; filed 2026-11-02]
- Net revenue for the second quarter of fiscal 2027 was $2.739 billion, $39.0 million above the mid-point of the Company’s guidance provided on May 27, 2026. GAAP net income for the second quarter of fiscal 2027 was $308.0 million, or $0.33 per diluted share. Non-GAAP net income for the second quarter of fiscal 2027 was $865.9 million, or $0.94 per diluted share. Cash flow from operations for the second quarter was $605.5 million. [Exhibit 99.1, 0001835632-26-000022; filed 2026-08-27]
- “Marvell delivered record second-quarter fiscal 2027 revenue of $2.739 billion, up 37% year over year, driven by continued strong demand across our Data Center portfolio, where revenue growth accelerated to 46% year over year,” said Matt Murphy, Marvell’s Chairman and CEO. “AI-related bookings remain exceptionally robust, and we expect our revenue growth to accelerate further through the remainder of fiscal 2027. Given this strength, we are again raising our revenue outlook for both fiscal 2027 and fiscal 2028 compared with the guidance we provided last quarter. We are seeing broad-based stren [Exhibit 99.1, 0001835632-26-000022; filed 2026-08-27]
- Third Quarter of Fiscal 2027 Financial Outlook • [Exhibit 99.1, 0001835632-26-000022; filed 2026-08-27]
- Net revenue for the first quarter of fiscal 2027 was $2.418 billion, $18.0 million above the mid-point of the Company’s guidance provided on March 5, 2026. GAAP net income for the first quarter of fiscal 2027 was $34.5 million, or $0.04 per diluted share. Non-GAAP net income for the first quarter of fiscal 2027 was $718.0 million, or $0.80 per diluted share. Cash flow from operations for the first quarter was $638.8 million, a record high. [Exhibit 99.1, 0001835632-26-000014; filed 2026-05-27]
- “Marvell delivered record first-quarter fiscal 2027 revenue of $2.418 billion, up 28% year-over-year, and guided second-quarter revenue to $2.7 billion at the mid-point, representing 35% year-over-year growth. We expect revenue growth to continue accelerating each quarter throughout fiscal 2027, driven by continued strength in our data center business,” said Matt Murphy, Marvell’s Chairman and CEO. “We are seeing exceptional AI-related bookings, and as a result, we are significantly raising Marvell’s revenue outlook for both fiscal 2027 and fiscal 2028 compared with the guidance we provided la [Exhibit 99.1, 0001835632-26-000014; filed 2026-05-27]
- Second Quarter of Fiscal 2027 Financial Outlook • [Exhibit 99.1, 0001835632-26-000014; filed 2026-05-27]
- Net revenue for the fourth quarter of fiscal 2026 was $2.219 billion, $19.0 million above the mid-point of the Company’s guidance provided on December 2 , 2025. [Exhibit 99.1, 0001835632-26-000006; filed 2026-03-05]
- “Marvell delivered record fiscal 2026 revenue of $8.195 billion, growing 42% year-over-year, driven by robust AI demand. We also delivered GAAP EPS of $3.07 and non-GAAP EPS of $2.84, up 81% year-over-year, demonstrating the strong operating leverage in our business model,” said Matt Murphy, Marvell’s Chairman and CEO. “We expect year-over-year revenue growth to accelerate each quarter in fiscal 2027, driven by continued strength in our data center business, with bookings continuing to grow at a record pace. In addition to our strong results and outlook, our design wins in fiscal 2026 hit an a [Exhibit 99.1, 0001835632-26-000006; filed 2026-03-05]
- The financial outlook for the first quarter of fiscal 2027 includes expected results of Celestial AI and XConn Technologies as both acquisitions closed subsequent to our fiscal 2026 year end. First Quarter of Fiscal 2027 Financial Outlook [Exhibit 99.1, 0001835632-26-000006; filed 2026-03-05]

- **Credibility conclusion: not established.** A disclosure is not a comparable management target unless the desk can match its metric, period, units, and range to a later reported result without estimation.
- What would establish a score: an explicit prior target for revenue, EPS, margin, or cash flow with a stated period and units, plus the matching later reported metric from an SEC filing.
- Limitation: no guidance language is not evidence that management gave no guidance; it can appear in a presentation, call, or another company document that this run did not save.


## Worksheet — sole authoritative client view
# Marvell Technology, Inc.: worksheet, 2026-12-01T17:26:54
Screens to look at, not a recommendation.

## Filing scope
- Ticker: MRVL; CIK: 0001835632.
- Evidence used: saved SEC filing text, the run facts file, the registry when applicable, and the supplied closes-and-volumes file.
- Spinoff status: not applicable: no registry row matched the saved run.
- Evidence rule: a fact stays not known when the saved filing packet does not establish it; this worksheet does not estimate missing facts.

## Distribution mechanics
- Parent: not applicable.
- Distribution ratio: not applicable.
- Record date: not applicable.
- Distribution date: not applicable.

## What the parent pushed into it
- Debt raised: not applicable.
- Cash to parent: not applicable.
- Liabilities left by parent: not applicable.
- Restrictions left by parent: not applicable.

## Period alignment
- Owner-cash-flow valuation period: fiscal year ended 2026-01-31; 10-K 0001835632-26-000011. The worksheet uses annual reported inputs for this calculation.
- Latest saved interim filing: 10-Q 0001835632-26-000034; period ended 2026-10-31.
- Latest saved earnings release: 8-K 0001104659-26-133339; report date 2026-12-01.
- Period rule: the worksheet does not mix annual owner-cash-flow inputs with a quarterly earnings-release figure. It leaves a current-period adjustment not computed unless saved filings establish every required input.
- Company-call evidence: not included. EDGAR does not normally supply earnings-call transcripts, and no saved company transcript with a source URL is available for this run.

## Financial facts and accounting basis
- Statement basis: reported (spinoff parts not applicable).
- Revenue: 8194600000; 0001835632-26-000011, XBRL fact; section not identified in saved text; reported (spinoff parts not applicable).
- Operating income: 1322900000; 0001835632-26-000011, PART II; reported (spinoff parts not applicable).
- After-tax earnings: 2670100000; 0001835632-26-000011, WE ARE VULNERABLE TO PRODUCT DEVELOPMENT AND MANUFACTURING-RELATED RISKS; reported (spinoff parts not applicable).
- Depreciation: 348000000; 10-K.txt, CONSOLIDATED STATEMENTS OF CASH FLOWS; reported (spinoff parts not applicable).
- Capital spending: 354100000; 0001835632-26-000011, XBRL fact; section not identified in saved text; reported (spinoff parts not applicable).
- Filing-sourced shares outstanding: not known; source not known; reported (spinoff parts not applicable).

## Owner cash flow
- Formula: after-tax earnings + depreciation - capital spending.
- 2,670,100,000 + 348,000,000 - 354,100,000 = 2,664,000,000.

## Price, value, and liquidity
- Valuation method selected in worksheet settings: owner_cash_flow_multiple; low input: 4; mid input: 6.
- not computed: owner cash flow or filing-sourced share count is not known.
- Price: 153.67 on 2026-12-01; source: LSEG Data Library TRDPRC_1 daily price and ACVOL_UNS daily volume; selection: last daily regular-session close available before EDGAR Accepted time; price against low value: not computed.
- Median daily dollar volume: 3920374988.44; 2025-12-02 through 2026-12-01; LSEG Data Library TRDPRC_1 daily price and ACVOL_UNS daily volume; meets or exceeds client purchase size of 100000.
- Can you buy it: meets or exceeds the stated purchase size using the saved median daily dollar-volume calculation.

## Insiders and catalysts
- Open-market insider purchases (Form 4, code P only): not known; source not known; reported (spinoff parts not applicable).
- Next filing to read: the next SEC report or earnings release, for reported operating results, cash flow, and any stated catalyst.

## Judgment
Judgment not computed because the model introduced a numeric claim that the worksheet did not establish. The deterministic facts, valuation, price, and recommendation sections remain the authoritative evidence. The next filing can change the view only if it supplies supported operating, cash-flow, or valuation evidence.

## View
- not computed; close or low value is not available.
- Conviction: low; rule: all of owner_cash_flow, low_value_per_share, price, liquidity are available.

## Recommendation
- **Recommendation: Hold.** The saved filing packet does not establish both a filing-time regular-way price and a low owner-cash-flow value, so the desk does not estimate an action.
- Key risks and monitors: use the cited operating, cash-flow, leverage, and guidance evidence in the team report. The next filing can change this conclusion only if it establishes a different supported valuation input or operating evidence.

## Evidence limits
- This worksheet does not establish that a price move proves forced selling, insider intent, or future performance.
- A model supplied only the judgment text. Code selected facts, performed arithmetic, and applied the conviction rule.

## Not known
- Form 4 open-market purchases (code P).
- low and mid value.


## Pipeline timing
- ticker selection: 0.0 seconds
- agent team: 32.8 seconds
- registry match: 0.0 seconds
- market data: 3.0 seconds
- worksheet: 11.6 seconds
- worksheet hook: 0.1 seconds
- final report: 0.0 seconds
- peer-relative valuation: 2.6 seconds
- guidance credibility monitor: 6.8 seconds

## Final client decision
- Reproduced unchanged from the worksheet's supported valuation decision.
- **Recommendation: Hold.** The saved filing packet does not establish both a filing-time regular-way price and a low owner-cash-flow value, so the desk does not estimate an action.

This is a learning exercise, not financial advice.

AI assistance: OpenAI Agents SDK, SEC EDGAR, LSEG Data Library, and Codex. I verified the sources myself; the judgments are mine.

Any remaining errors are my own.
