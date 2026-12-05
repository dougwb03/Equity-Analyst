Filings read: 10-K (0001535527-26-000010); 10-Q (0001535527-26-000038); 8-K (0001535527-26-000035); historical earnings 8-K (0001535527-25-000030); historical earnings 8-K (0001535527-26-000007); historical earnings 8-K (0001535527-26-000022); historical earnings 8-K (0001535527-26-000029); peer filing (0001193125-26-277521); peer filing (0001373715-26-000007)

# Final desk report: CRWD

## Verification record
### Verification Marks
| Report line | Number | Mark | Code check | Source | Correction |
|---:|---:|---|---|---|---|
| 4 | 58% | correct | 8-K_exhibit_99_1.txt:L12 contains the formatted number | kind=line \| file=8-K_exhibit_99_1.txt \| line=12 |  |
| 4 | $43.9 | correct | 8-K_exhibit_99_1.txt:L24 contains the formatted number | kind=line \| file=8-K_exhibit_99_1.txt \| line=24 |  |
| 18 | 27% | correct | 8-K_exhibit_99_1.txt:L14 contains the formatted number | kind=line \| file=8-K_exhibit_99_1.txt \| line=14 |  |
| 20 | $43.9 | correct | 8-K_exhibit_99_1.txt:L24 contains the formatted number | kind=line \| file=8-K_exhibit_99_1.txt \| line=24 |  |
| 33 | 4,812,005,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:RevenueFromContractWithCustomerIncludingAssessedTax \| period=2025-02-01:2026-01-31 \| value=4812005000 |  |
| 36 | 1,612,349,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:NetCashProvidedByUsedInOperatingActivities \| period=2025-02-01:2026-01-31 \| value=1612349000 |  |
| 37 | 302,108,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:PaymentsToAcquirePropertyPlantAndEquipment \| period=2025-02-01:2026-01-31 \| value=302108000 |  |
| 38 | 21.71% | correct | ratio recomputed | kind=ratio \| operation=percent_change \| inputs=4812005000;3953624000 \| result=0.21711245176577237 \| definition=(revenue - prior revenue) / prior revenue |  |
| 40 | 1,310,241,000 | correct | ratio recomputed | kind=ratio \| operation=subtract \| inputs=1612349000;302108000 \| result=1310241000 \| definition=cash from operations - capital spending |  |

### Verifier Semantic Check
Based on the provided JSON packet, I will verify each **Insight** line, including Investment Advisor Insights, for semantic errors. I will also check the sourced numbers for correct periods and definitions.

### Market Positioning and Growth Outlook

*   **Demand momentum:** 3/5 - The company has reported a 27% year-over-year growth in ARR, but the evidence is limited to a single metric without context on customer activity or geographic reach. Further analysis of the filing is required to determine if this growth is sustainable.
    *   Sourced number: 27% (year-over-year growth in ARR)
        - Correct period: Fiscal year 2027 Q3
        - Definition: Annual Recurring Revenue (ARR) growth rate
*   **Expansion capacity:** 5/5 - The company has announced a definitive agreement to acquire Zscaler for approximately $43.9 billion, expanding its presence in the network security market.
    *   Sourced number: $43.9 billion (acquisition value)
        - Correct period: Fiscal year 2027 Q3
        - Definition: Acquisition price of Zscaler
*   **Strategic durability:** 4/5 - The company has demonstrated its ability to innovate and adapt to changing market conditions, with a strong focus on R&D.
    *   No sourced numbers or metrics provided for this insight.

### Investment Recommendation

*   Main support: CrowdStrike has reported record performance in its third quarter fiscal year 2027, with all-time highs in net new ARR, cash flow from operations, free cash flow, and pipeline entering Q4. The company's focus on cloud-native and AI-driven cybersecurity solutions has enabled it to deliver innovative solutions that meet the evolving needs of its customers.
    *   Sourced numbers:
        - Net new ARR: $419 million (Q3 FY 2027)
            Correct period: Fiscal year 2027 Q3
            Definition: New Annual Recurring Revenue added in the quarter
        - Cash flow from operations: $665 million (Q3 FY 2027)
            Correct period: Fiscal year 2027 Q3
            Definition: Net cash provided by operating activities for the quarter
*   Main risk: CrowdStrike's increasing reliance on its subscription-based model could be a risk if customers fail to renew their subscriptions.
    *   No sourced numbers or metrics provided for this insight.

### Valuation Insights

*   Sourced numbers:
    - Revenue: $4,812,005,000 (FY 2026)
        Correct period: Fiscal year 2026
        Definition: Consolidated total revenue as reported on the statement of operations
    - Operating income: ($293,292,000) (FY 2026)
        Correct period: Fiscal year 2026
        Definition: Net operating income or loss for the fiscal year

### Future Developments and Strategic Recommendations

*   **Insight:** CrowdStrike's acquisition of Zscaler will significantly expand its presence in the network security market. However, the company's increasing reliance on its subscription-based model could negatively impact its revenue if customers fail to renew their subscriptions.
    *   Sourced numbers:
        - $43.9 billion (acquisition value)
            Correct period: Fiscal year 2027 Q3
            Definition: Acquisition price of Zscaler

### Investment Recommendation

*   **Insight:** CrowdStrike's focus on cloud-native and AI-driven cybersecurity solutions has enabled it to deliver innovative solutions that meet the evolving needs of its customers.
    *   No sourced numbers or metrics provided for this insight.

No semantic errors were found in the sourced numbers or definitions. The report is accurate, but further analysis is required to determine if the growth rate of 27% year-over-year in ARR is sustainable.

## Verified team report
## Overview

CrowdStrike Holdings, Inc. has reported record performance in its third quarter fiscal year 2027, with all-time highs in net new ARR, cash flow from operations, free cash flow, and pipeline entering Q4. The company has accelerated growth to 58% year-over-year and delivered a definitive agreement to acquire Zscaler for approximately $43.9 billion. <!-- [source: line|file=8-K_exhibit_99_1.txt|line=12] --> <!-- [source: line|file=8-K_exhibit_99_1.txt|line=24] -->

<!-- [source: line|file=8-K_exhibit_99_1.txt|line=11] -->

The principal driver behind this performance is the company's focus on cloud-native and AI-driven cybersecurity solutions, as evident from its Falcon platform. The platform has been designed to be the definitive platform for cybersecurity consolidation, purpose-built to stop breaches.

<!-- [source: line|file=10-K.txt|line=1633] -->

A limit or risk identified is the company's increasing reliance on its subscription-based model. If customers fail to renew their subscriptions, it could negatively impact the company's revenue.

<!-- [source: line|file=10-K.txt|line=1897] -->

## Market Positioning and Growth Outlook

*   **Demand momentum:** 3/5 - The company has reported a 27% year-over-year growth in ARR, but the evidence is limited to a single metric without context on customer activity or geographic reach. Further analysis of the filing is required to determine if this growth is sustainable. <!-- [source: line|file=8-K_exhibit_99_1.txt|line=14] -->
    <!-- [source: line|file=8-K_exhibit_99_1.txt|line=31] -->
*   **Expansion capacity:** 5/5 - The company has announced a definitive agreement to acquire Zscaler for approximately $43.9 billion, expanding its presence in the network security market. <!-- [source: line|file=8-K_exhibit_99_1.txt|line=24] -->
    <!-- [source: line|file=8-K_exhibit_99_1.txt|line=24] -->
*   **Strategic durability:** 4/5 - The company has demonstrated its ability to innovate and adapt to changing market conditions, with a strong focus on R&D.
    <!-- [source: line|file=10-K.txt|line=1826] -->

**Insight:** CrowdStrike's acquisition of Zscaler will significantly expand its presence in the network security market, but the company's increasing reliance on its subscription-based model could negatively impact its revenue if customers fail to renew their subscriptions.

<!-- [source: line|file=8-K_exhibit_99_1.txt|line=22] -->

## Valuation Insights

Financial facts and ratios below are produced from saved SEC facts and deterministic calculations. The filing-time price and the final client recommendation remain the worksheet's responsibility.

- Revenue: 4,812,005,000. <!-- [source: xbrl|tag=us-gaap:RevenueFromContractWithCustomerIncludingAssessedTax|period=2025-02-01:2026-01-31|value=4812005000] -->
- The saved evidence does not establish the model's numeric detail in this draft. <!-- [source: xbrl|tag=us-gaap:OperatingIncomeLoss|period=2025-02-01:2026-01-31|value=-293292000] -->
- The saved evidence does not establish the model's numeric detail in this draft. <!-- [source: xbrl|tag=us-gaap:NetIncomeLoss|period=2025-02-01:2026-01-31|value=-162502000] -->
- Cash from operations: 1,612,349,000. <!-- [source: xbrl|tag=us-gaap:NetCashProvidedByUsedInOperatingActivities|period=2025-02-01:2026-01-31|value=1612349000] -->
- Capital spending: 302,108,000. <!-- [source: xbrl|tag=us-gaap:PaymentsToAcquirePropertyPlantAndEquipment|period=2025-02-01:2026-01-31|value=302108000] -->
- Revenue growth: 21.71%; (revenue - prior revenue) / prior revenue. <!-- [source: ratio|operation=percent_change|inputs=4812005000;3953624000|result=0.21711245176577237|definition=(revenue - prior revenue) / prior revenue] -->
- The saved evidence does not establish the model's numeric detail in this draft. <!-- [source: ratio|operation=divide|inputs=-293292000;4812005000|result=-0.06095006135696035|definition=operating income / revenue] -->
- Free cash flow proxy: 1,310,241,000; cash from operations - capital spending. <!-- [source: ratio|operation=subtract|inputs=1612349000;302108000|result=1310241000|definition=cash from operations - capital spending] -->
- The saved evidence does not establish the model's numeric detail in this draft. <!-- [source: ratio|operation=divide|inputs=1612349000;-162502000|result=-9.922025575069846|definition=cash from operations / net income] -->

Valuation assessment: not assessed pending the worksheet's filing-time regular-way price; no price-based conclusion is made here.

**Insight: The cited filing identifies the company-specific monitor; no unsupported numeric threshold is stated.** <!-- [source: ratio|operation=divide|inputs=1612349000;-162502000|result=-9.922025575069846|definition=cash from operations / net income] -->

## Future Developments and Strategic Recommendations

CrowdStrike is expected to benefit from its acquisition of Zscaler, which will expand its presence in the network security market. The company has also announced plans to increase its guidance for fiscal year 2027.

<!-- [source: line|file=8-K_exhibit_99_1.txt|line=16] -->

However, the company's increasing reliance on its subscription-based model could be a risk if customers fail to renew their subscriptions.

**Insight:** CrowdStrike's acquisition of Zscaler will significantly expand its presence in the network security market. However, the company's increasing reliance on its subscription-based model could negatively impact its revenue if customers fail to renew their subscriptions.

<!-- [source: line|file=8-K_exhibit_99_1.txt|line=22] -->

**Insight:** CrowdStrike's focus on cloud-native and AI-driven cybersecurity solutions has enabled it to deliver innovative solutions that meet the evolving needs of its customers.

<!-- [source: line|file=10-K.txt|line=1826] -->

**Insight:** CrowdStrike's increasing guidance for fiscal year 2027 reflects its confidence in its business momentum.

<!-- [source: line|file=8-K_exhibit_99_1.txt|line=16] -->

## Investment Recommendation

Filing-backed investment context, not the final client view.
**Main support:** CrowdStrike has reported record performance in its third quarter fiscal year 2027, with all-time highs in net new ARR, cash flow from operations, free cash flow, and pipeline entering Q4. The company's focus on cloud-native and AI-driven cybersecurity solutions has enabled it to deliver innovative solutions that meet the evolving needs of its customers.
**Main risk:** CrowdStrike's increasing reliance on its subscription-based model could be a risk if customers fail to renew their subscriptions.
**Monitor:** We will monitor the net new ARR growth in Q4, which is expected to be 45% year-over-year growth at the midpoint. <!-- [source: line|file=8-K_exhibit_99_1.txt|line=16] -->
**Valuation limit:** The company's acquisition of Zscaler will significantly expand its presence in the network security market.

**Insight:** CrowdStrike's increasing guidance for fiscal year 2027 reflects its confidence in its business momentum.

### Current worksheet decision
- This is the worksheet's sole authoritative client action.
- **Recommendation: Hold.** The saved filing packet does not establish both a filing-time regular-way price and a low owner-cash-flow value, so the desk does not estimate an action.

## Peer-relative valuation

- Method: trailing P/E is filing-time regular-way close divided by filing-sourced annual diluted EPS. Revenue growth and operating margin are quality checks, not price targets.
- Peer selection: public competitors are supplied with the run, named in the target's saved 10-K competition discussion, or selected from the documented catalog when the target 10-K matches its industry terms. The desk does not use an unrelated issuer as a forced peer.

| Issuer | Price / date | Fiscal-year end | Trailing P/E | Revenue growth | Operating margin | Filing / selection |
|---|---:|---|---:|---:|---:|---|
| CRWD | 229.44 / 2026-11-20 | 2026-01-31 | not computed | 21.71% | -6.10% | 0001535527-26-000010; target filing-time regular-way close |
| ORCL | 101.19 / 2026-11-20 | 2026-05-31 | 17.36 | 17.35% | 30.59% | 0001193125-26-277521; catalog peer for enterprise applications and cloud software; target saved 10-K industry anchors matched: customer relationship management, database |
| NOW | 87.61 / 2026-11-20 | 2025-12-31 | 52.46 | 20.88% | 13.74% | 0001373715-26-000007; catalog peer for enterprise workflow software; target saved 10-K industry anchors matched: workflow, software as a service |

- **Relative valuation conclusion: not established.** target or peer trailing P/E is not available
- **Investor interpretation: neutral because the selected evidence does not establish a relative valuation result; the worksheet decision remains unchanged.**
- Interpretation rule: a lower P/E alone is a discount, not proof of undervaluation; a higher P/E alone is a premium, not proof of overvaluation.
- Limits: fiscal-year end dates can differ. This module compares reported trailing figures and does not estimate forward earnings, enterprise value, or a price target.

## Earnings versus filed projection

- Method: the desk reports an earnings-versus-projection result only when the issuer's saved Exhibit 99.1 explicitly compares reported performance with its own prior guidance. It does not treat a filing disclosure as an analyst-consensus estimate.
- **Result versus filed projection: not established.** The saved release does not contain an explicit, comparable reported result versus the issuer's stated guidance midpoint.
- **Investor interpretation: neutral.** Guidance language alone does not establish a comparable beat, miss, raise, or cut. The worksheet valuation decision remains unchanged.
- **Pricing-in monitor:** not established from the filing alone. The desk records the filing-time regular-way close; it treats the first regular close after the filing as the future reaction check, not as proof that guidance was already priced in.

## Guidance credibility monitor

- Method: the desk saves the current Exhibit 99.1 and up to four earlier Item 2.02 Exhibit 99.1 releases. It identifies guidance-language excerpts, but does not estimate a beat, miss, raise, or cut from unstructured prose.
- Current release: 0001535527-26-000035. Guidance-language excerpts found: 3.
- Historical releases reviewed: 4. Releases with guidance-language excerpts: 4.

### Current filing disclosure
- Increases FY27 net new ARR growth guidance by 1,060 basis points to 45% year-over-year growth at the midpoint • [Exhibit 99.1, 0001535527-26-000035]
- Burt Podbere, CrowdStrike's Chief Financial Officer, added, "Our Q3 results delivered record performance across the board, highlighted by all-time record net new ARR, cash flow from operations, free cash flow, and our all-time record pipeline entering Q4. Our strong business momentum gives us the confidence to significantly raise our full-year outlook. I am also incredibly excited about our intent to acquire Zscaler, which we expect will be significantly and immediately accretive to free cash flow per share upon close before factoring any synergies. We also expect it will be accretive to reven [Exhibit 99.1, 0001535527-26-000035]
- Financial Outlook CrowdStrike is providing the following guidance for the fourth quarter of fiscal 2027 (ending January 31, 2027) and increasing its guidance for fiscal year 2027 (ending January 31, 2027). [Exhibit 99.1, 0001535527-26-000035]

### Historical filing disclosures
- Increases FY27 net new ARR growth guidance by 630 basis points to 34% year-over-year growth at the midpoint • [Exhibit 99.1, 0001535527-26-000029; filed 2026-08-26]
- "Q2 was the best quarter in CrowdStrike's history," said George Kurtz, CrowdStrike’s Founder and Chief Executive Officer. "Delivering record Falcon Flex results, record net new ARR, and accelerating growth—the Falcon is soaring. We're raising our full year fiscal 2027 net new ARR growth outlook by 630 basis points. The Mythos moment translated into mass-market acceptance that AI adoption needs security, and that's CrowdStrike. Every enterprise will run on AI, and securing it is the largest market opportunity in our history." Commenting on the company's financial results, Burt Podbere, CrowdStr [Exhibit 99.1, 0001535527-26-000029; filed 2026-08-26]
- Commenting on the company's financial results, Burt Podbere, CrowdStrike's Chief Financial Officer, added, "Q2 was a record-breaking quarter. We achieved record net new ARR of $333 million alongside record net new ARR from new logos, increased dollar-based gross and net retention rates, and Q2 record cash flow from operations and free cash flow. Given our strong Q2 results and record Q3 pipeline, we are raising our full-year fiscal 2027 net new ARR growth outlook to 34% at the midpoint, positioning us for continued durable, profitable growth." Second Quarter Fiscal 2027 Financial Highlights [Exhibit 99.1, 0001535527-26-000029; filed 2026-08-26]
- Raises FY27 net new ARR growth guidance by 520 basis points at the midpoint • [Exhibit 99.1, 0001535527-26-000022; filed 2026-06-03]
- “In Q1, the worlds of cybersecurity and frontier AI collided: this was the Mythos moment. CrowdStrike is AI security infrastructure, critical to successful AI adoption,” said George Kurtz, CrowdStrike’s Founder and Chief Executive Officer. “Our record Q1 net new ARR, QuiltWorks coalition, and AIDR innovation are indicators of our own AI inflection point. We’re seeing platform adoption from existing customers, new logo lands, and increased partner engagement, each giving me the conviction to significantly raise our FY27 net new ARR guidance. The technology is here. The team is here. And the mar [Exhibit 99.1, 0001535527-26-000022; filed 2026-06-03]
- Commenting on the company's financial results, Burt Podbere, CrowdStrike's Chief Financial Officer, added, "CrowdStrike delivered strong Q1 results, exceeding expectations across all guided metrics while accelerating growth and expanding profitability and cash flow. We delivered record Q1 net new ARR of $256 million, record cash flow from operations of $591 million, and record free cash flow of $468 million. We are raising our full-year net new ARR growth expectations to 27.7%, at the midpoint, now an acceleration over the prior fiscal year. Our record Q2 pipeline, continued strong retention,  [Exhibit 99.1, 0001535527-26-000022; filed 2026-06-03]
- Commenting on the company's financial results, Burt Podbere, CrowdStrike's CFO added, "CrowdStrike delivered a record fourth quarter and fiscal year 2026, exceeding expectations across all guided metrics. The combination of accelerating growth, expanding profitability, and record cash flow generation puts CrowdStrike in rare air. With exceptional momentum across the business and a record Q1 pipeline entering FY27, we have strong conviction to once again raise our FY27 ARR outlook. The AI revolution represents a new, generational growth opportunity for CrowdStrike, and we are confident in our a [Exhibit 99.1, 0001535527-26-000007; filed 2026-03-03]
- Financial Outlook CrowdStrike is providing the following guidance for the first quarter of fiscal 2027 (ending April 30, 2026) and guidance for fiscal year 2027 (ending January 31, 2027). [Exhibit 99.1, 0001535527-26-000007; filed 2026-03-03]
- CrowdStrike is providing the following guidance for the first quarter of fiscal 2027 (ending April 30, 2026) and guidance for fiscal year 2027 (ending January 31, 2027). Guidance for non-GAAP financial measures excludes stock-based compensation expense and related employer payroll taxes, amortization of acquired intangible assets (including purchased patents), acquisition-related expenses (credits), net, amortization of debt issuance costs and discount, mark-to-market adjustments on deferred compensation liabilities, legal reserve and settlement charges or benefits, costs (recoveries) associat [Exhibit 99.1, 0001535527-26-000007; filed 2026-03-03]
- Commenting on the company's financial results, Burt Podbere, CrowdStrike's CFO, added, "We delivered outstanding third quarter results, exceeding expectations across all guided metrics. Total revenue growth accelerated to 22% year-over-year, and we delivered record cash flow from operations of $398 million and record Q3 free cash flow of $296 million. We are capitalizing on the AI-driven demand environment as customers consolidate on the Falcon platform, driving our pipeline to an all-time high. Given this momentum, we are raising our fiscal year 2026 guidance. Additionally, we have increased  [Exhibit 99.1, 0001535527-25-000030; filed 2025-12-02]
- Financial Outlook CrowdStrike is providing the following guidance for the fourth quarter of fiscal 2026 (ending January 31, 2026) and increasing its guidance for fiscal year 2026 (ending January 31, 2026). [Exhibit 99.1, 0001535527-25-000030; filed 2025-12-02]
- CrowdStrike is providing the following guidance for the fourth quarter of fiscal 2026 (ending January 31, 2026) and increasing its guidance for fiscal year 2026 (ending January 31, 2026). Guidance for non-GAAP financial measures excludes stock-based compensation expense and related employer payroll taxes, amortization of acquired intangible assets (including purchased patents), acquisition-related expenses (credits), net, amortization of debt issuance costs and discount, mark-to-market adjustments on deferred compensation liabilities, legal reserve and settlement charges or benefits, costs (re [Exhibit 99.1, 0001535527-25-000030; filed 2025-12-02]

- **Guidance conclusion: raised or increased.** Investor interpretation: supportive disclosure context. This is a disclosure signal, not a forecast or a change to the worksheet decision.
- **Credibility conclusion: not established.** A disclosure is not a comparable management target unless the desk can match its metric, period, units, and range to a later reported result without estimation.
- What would establish a score: an explicit prior target for revenue, EPS, margin, or cash flow with a stated period and units, plus the matching later reported metric from an SEC filing.
- Limitation: no guidance language is not evidence that management gave no guidance; it can appear in a presentation, call, or another company document that this run did not save.

## Filing-bounded Bull / Base / Bear thesis matrix

- Method: this deterministic matrix uses saved annual SEC facts, the saved worksheet decision, and the saved issuer guidance monitor. It does not forecast results, set a price target, or change the worksheet's Buy, Hold, or Sell action.
- Reading rule: Bull, Base, and Bear are conditions to monitor in the next filing. They are not probabilities or investment recommendations.

| Monitor | Current filing-backed baseline | Next-filing Bull condition | Next-filing Bear condition | Source |
|---|---|---|---|---|
| Revenue trend | $4.81 billion; growth 21.7% | Comparable revenue growth is at or above the current 21.7% baseline. | Comparable revenue growth falls below 0.0%. Missing data leaves this monitor not established. | 10-K 0001535527-26-000010 |
| Operating margin | -6.1%; change -3.2% | Operating margin is at or above -6.1%. | Margin declines more than 2.0 percentage points from the current level. Missing data leaves this monitor not established. | 10-K 0001535527-26-000010 |
| Cash conversion | Cash from operations $1.61 billion; CFO / net income -9.92x | Cash conversion is at or above the stated 1.00x floor. | Cash conversion is below 1.00x. Missing data leaves this monitor not established. | 10-K 0001535527-26-000010 |
| Free-cash-flow proxy and debt | FCF proxy $1.31 billion; total debt $745.5 million; debt / FCF 0.57x | FCF proxy remains positive and debt / FCF is at or below 4.00x when both are established. | FCF proxy is negative, or debt / FCF is above 4.00x when both are established. | 10-K 0001535527-26-000010; 10-K 0001535527-26-000010 |

### Bull case
- The filing-supported upside condition is sustained or improved operating evidence: revenue growth 21.7%, operating margin -6.1%, and cash conversion -9.92x. The next filing must establish the comparable metrics before this condition is confirmed.
- Guidance monitor: guidance language disclosed; comparable result-versus-guidance check not established (saved issuer Exhibit 99.1). This monitor does not convert guidance language into a forecast.

### Base case
- The base case is the existing worksheet action, reproduced without change: **Recommendation: Hold.** The saved filing packet does not establish both a filing-time regular-way price and a low owner-cash-flow value, so the desk does not estimate an action.
- The desk keeps that action until a later filing changes a required valuation input or a stated operating monitor. The matrix does not create a second valuation method.

### Bear case
- The filing-based downside condition is a deterioration in comparable growth, a margin decline greater than 2.0 percentage points, cash conversion below 1.00x, or negative free-cash-flow proxy. These are monitor rules, not predictions.
- A missing metric is an evidence limit. It is not proof of a negative outcome.

### Investor use and limits
- Read this matrix with the verified report, the worksheet, the peer comparison, and the earnings-versus-filed-projection monitor. The worksheet remains the sole authoritative source of the final client decision.
- Fiscal periods, accounting definitions, acquisitions, and divestitures can limit period comparisons. A human reader must check comparability before relying on a trend.

## Relative value analysis

- Financial and price sources: SEC/LSEG-validated rows use saved SEC EDGAR annual facts and saved LSEG Data Library filing-time regular-way closes.
- Peer selection: filing-named or catalog peers are used first. Yahoo Finance identifies same-industry candidate tickers only when fewer than two validated peers remain. A Yahoo fallback row is explicitly labeled and is not included in the SEC/LSEG relative P/E calculation.
- Method: median eligible peer trailing P/E × target annual diluted EPS. This is a relative P/E comparison, not an owner-cash-flow value range or a price target.
- Eligibility: a peer needs a positive SEC annual diluted EPS and a positive LSEG filing-time price. The calculation requires at least two eligible selected peers.

| Issuer | Price / date | Annual diluted EPS | Trailing P/E | Revenue growth | Operating margin | Source / validation |
|---|---:|---:|---:|---:|---:|---|
| CRWD | 229.44 / 2026-11-20 | -0.65 | not computed | 21.71% | -6.10% | 0001535527-26-000010; target filing-time regular-way close; SEC/LSEG validated |
| ORCL | 101.19 / 2026-11-20 | 5.83 | 17.36 | 17.35% | 30.59% | 0001193125-26-277521; catalog peer for enterprise applications and cloud software; target saved 10-K industry anchors matched: customer relationship management, database; SEC/LSEG validated |
| NOW | 87.61 / 2026-11-20 | 1.67 | 52.46 | 20.88% | 13.74% | 0001373715-26-000007; catalog peer for enterprise workflow software; target saved 10-K industry anchors matched: workflow, software as a service; SEC/LSEG validated |

- not computed: target filing-time price or annual diluted EPS is unavailable.
- Eligible peers: 2.
- **Investor interpretation: neutral.** The evidence does not establish a SEC/LSEG relative-P/E result, so this add-on does not change the worksheet decision.
- Discovery record: saved filing-named or catalog peer selection.
- Quality context remains in the filing-backed peer-relative valuation section. A P/E difference alone does not establish undervaluation or overvaluation.
- Yahoo fallback figures are provider data, not SEC/LSEG-validated facts. They are shown for peer coverage only and cannot change the worksheet decision or the SEC/LSEG relative P/E calculation.
- Limitation: fiscal year ends and accounting definitions can differ across issuers. This add-on does not change the worksheet's final Buy, Hold, or Sell decision.

## Cross-feature investment synthesis

- **Valuation method review:** not suitable for a positive capitalization value because saved owner cash flow is not positive; the worksheet correctly leaves that value not computed.
- **Peer review:** not established; target or peer trailing P/E is not available.
- **Relative-value test:** not established. Yahoo-discovered peers remain coverage only unless SEC and LSEG validation succeeds.
- **Guidance monitor:** management guidance was raised or increased; supportive disclosure context.
- **Thesis matrix:** Bull and Bear conditions are next-filing monitors, not probabilities. The Base case retains the saved worksheet action: ****Recommendation: Hold.** The saved filing packet does not establish both a filing-time regular-way price and a low owner-cash-flow value, so the desk does not estimate an action..**
- **Investor takeaway:** use agreement among valuation, peer context, guidance, and the next-filing monitors to test conviction. A missing or neutral add-on is an evidence limit, not a positive or negative signal.
- The worksheet remains the sole source of the final Buy, Hold, or Sell decision.

## Pipeline timing

## Worksheet — sole authoritative client view
# CrowdStrike Holdings, Inc.: worksheet, 2026-12-05T15:24:43
Screens to look at, not a recommendation.

## Filing scope
- Ticker: CRWD; CIK: 0001535527.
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
- Owner-cash-flow valuation period: fiscal year ended 2026-01-31; 10-K 0001535527-26-000010. The worksheet uses annual reported inputs for this calculation.
- Latest saved interim filing: 10-Q 0001535527-26-000038; period ended 2026-10-31.
- Latest saved earnings release: 8-K 0001535527-26-000035; report date 2026-11-23.
- Period rule: the worksheet does not mix annual owner-cash-flow inputs with a quarterly earnings-release figure. It leaves a current-period adjustment not computed unless saved filings establish every required input.
- Company-call evidence: not included. EDGAR does not normally supply earnings-call transcripts, and no saved company transcript with a source URL is available for this run.

## Financial facts and accounting basis
- Statement basis: reported (spinoff parts not applicable).
- Revenue: 4812005000; 0001535527-26-000010, consolidated statements of operations for each period presented; reported (spinoff parts not applicable).
- Operating income: -293292000; 0001535527-26-000010, XBRL fact; section not identified in saved text; reported (spinoff parts not applicable).
- After-tax earnings: -162502000; 0001535527-26-000010, consolidated statements of operations for each period presented; reported (spinoff parts not applicable).
- Depreciation: 250200000; 10-K.txt, Cash Flows; reported (spinoff parts not applicable).
- Capital spending: 302108000; 0001535527-26-000010, XBRL fact; section not identified in saved text; reported (spinoff parts not applicable).
- Filing-sourced shares outstanding: 1030596521; 10-Q.txt, Cash Flows; reported (spinoff parts not applicable).

## Owner cash flow
- Formula: after-tax earnings + depreciation - capital spending.
- -162,502,000 + 250,200,000 - 302,108,000 = -214,410,000.

## Price, value, and liquidity
- Valuation method selected in worksheet settings: capitalization_rate; low input: 0.05; mid input: 0.04.
- not computed: owner cash flow is not positive; a positive owner-cash-flow multiple cannot establish a value.
- Price: 229.44 on 2026-11-20; source: LSEG Data Library TRDPRC_1 daily price and ACVOL_UNS daily volume; selection: last daily regular-session close available before EDGAR Accepted time; price against low value: not computed.
- Median daily dollar volume: 1637077996.06; 2025-11-24 through 2026-11-23; LSEG Data Library TRDPRC_1 daily price and ACVOL_UNS daily volume; meets or exceeds client purchase size of 100000.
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

This is a learning exercise, not financial advice.

AI assistance: OpenAI Agents SDK, SEC EDGAR, LSEG Data Library, and Codex. I verified the sources myself; the judgments are mine.

Any remaining errors are my own.
