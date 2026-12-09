Filings read: 8-K (0001640147-26-000046); 10-K (0001640147-26-000008); 10-Q (0001640147-26-000037)

## Verification Marks

| Report line | Number | Mark | Code check | Source | Correction |
|---:|---:|---|---|---|---|
| 4 | 31 | correct | 10-K.txt:L2097 contains the formatted number | kind=line \| file=10-K.txt \| line=2097 |  |
| 4 | 2026 | correct | 10-K.txt:L2097 contains the formatted number | kind=line \| file=10-K.txt \| line=2097 |  |
| 4 | 13,328 | correct | 10-K.txt:L2097 contains the formatted number | kind=line \| file=10-K.txt \| line=2097 |  |
| 4 | 790 | correct | 10-K.txt:L2097 contains the formatted number | kind=line \| file=10-K.txt \| line=2097 |  |
| 4 | 2000 | correct | 10-K.txt:L2097 contains the formatted number | kind=line \| file=10-K.txt \| line=2097 |  |
| 6 | $1.3 | correct | 8-K_exhibit_99_1.txt:L12 contains the formatted number | kind=line \| file=8-K_exhibit_99_1.txt \| line=12 |  |
| 8 | 29.16% | correct | ratio recomputed | kind=ratio \| operation=percent_change \| inputs=4683946000;3626396000 \| result=0.2916256250006894 \| definition=(revenue - prior revenue) / prior revenue |  |
| 12 | 125% | correct | 10-K.txt:L2097 contains the formatted number | kind=line \| file=10-K.txt \| line=2097 |  |
| 12 | 31 | correct | 10-K.txt:L2097 contains the formatted number | kind=line \| file=10-K.txt \| line=2097 |  |
| 12 | 2026 | correct | 10-K.txt:L2097 contains the formatted number | kind=line \| file=10-K.txt \| line=2097 |  |
| 13 | 13,328 | correct | 10-K.txt:L2097 contains the formatted number | kind=line \| file=10-K.txt \| line=2097 |  |
| 13 | 31 | correct | 10-K.txt:L2097 contains the formatted number | kind=line \| file=10-K.txt \| line=2097 |  |
| 13 | 2026 | correct | 10-K.txt:L2097 contains the formatted number | kind=line \| file=10-K.txt \| line=2097 |  |
| 16 | -30.64% | correct | ratio recomputed | kind=ratio \| operation=divide \| inputs=-1435165000;4683946000 \| result=-0.3064008423666712 \| definition=operating income / revenue |  |
| 22 | 4,683,946,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax \| period=2025-02-01:2026-01-31 \| value=4683946000 |  |
| 23 | -1,435,165,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:OperatingIncomeLoss \| period=2025-02-01:2026-01-31 \| value=-1435165000 |  |
| 24 | -1,331,616,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:NetIncomeLoss \| period=2025-02-01:2026-01-31 \| value=-1331616000 |  |
| 25 | 1,221,942,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:NetCashProvidedByUsedInOperatingActivities \| period=2025-02-01:2026-01-31 \| value=1221942000 |  |
| 26 | 101,628,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:PaymentsToAcquirePropertyPlantAndEquipment \| period=2025-02-01:2026-01-31 \| value=101628000 |  |
| 27 | 29.16% | correct | ratio recomputed | kind=ratio \| operation=percent_change \| inputs=4683946000;3626396000 \| result=0.2916256250006894 \| definition=(revenue - prior revenue) / prior revenue |  |
| 28 | -30.64% | correct | ratio recomputed | kind=ratio \| operation=divide \| inputs=-1435165000;4683946000 \| result=-0.3064008423666712 \| definition=operating income / revenue |  |
| 29 | 1,120,314,000 | correct | ratio recomputed | kind=ratio \| operation=subtract \| inputs=1221942000;101628000 \| result=1120314000 \| definition=cash from operations - capital spending |  |
| 53 | 1,120,314,000 | correct | ratio recomputed | kind=ratio \| operation=subtract \| inputs=1221942000;101628000 \| result=1120314000 \| definition=cash from operations - capital spending |  |

## Verifier Semantic Check

**Semantic model review completed.** The review below may identify unresolved issues; completion does not mean every claim is supported.

The following **Insight** lines have been semantically verified:

*   **Annual revenue changed 29.16% from the prior year; compare the next annual result on the same basis.**: This statement is correct based on the provided data, where total revenue increased from $3,626,396,000 (2025) to $4,683,946,000 (2026). The percent change in revenue was indeed 29.16% ((revenue - prior revenue) / prior revenue).
*   **Annual operating margin was -30.64%; compare the next result on the same accounting basis.**: This statement is correct based on the provided data, where the operating income was -$1,435,165,000 and total revenue was $4,683,946,000. The operating margin was indeed -30.64% (operating income / revenue).
*   **Annual operating cash flow exceeded capital spending; monitor whether the cash-flow proxy remains positive in the next filing.**: This statement is correct based on the provided data, where cash from operations was $1,221,942,000 and additions to property and equipment were $101,628,000. The free-cash-flow proxy (cash from operations - capital spending) was indeed 1,120,314,000.
*   **The company's expansion into new product categories, such as transactions and collaborations, may pose significant growth opportunities.**: This statement is correct based on the text in "10-K.txt:L2101".
*   **Snowflake's increasing dependence on public clouds for its architecture may lead to changes in the market or regulatory environment that could impact the company's operations.**: This statement is correct based on the text in "10-K.txt:L2126".
*   **The annual filing reports a net loss; the next comparable result can show whether profitability changes.**: This statement is correct based on the provided data, where net income was -$1,331,616,000.

No corrections are suggested based on the provided information.

## Overview

Snowflake is a cloud computing platform that provides data and artificial intelligence (AI) at its core. The company's vision is to create a data-connected world where organizations have seamless access to explore, share, and unlock the value of their data. Snowflake's platform is built on a cloud-native architecture that leverages the scalability and performance of the public cloud. As of January 31, 2026, Snowflake had 13,328 total customers, with 790 being part of the Forbes Global 2000 list. <!-- [source: line|file=10-K.txt|line=2097] -->

However, Snowflake also reported a net loss of $1.3 billion for the same period. <!-- [source: xbrl|tag=us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax|period=2025-02-01:2026-01-31|value=4683946000] --> <!-- [source: line|file=8-K_exhibit_99_1.txt|line=20] --> <!-- [source: line|file=8-K_exhibit_99_1.txt|line=12] -->

**Insight: Annual revenue changed 29.16% from the prior year; compare the next annual result on the same basis.** <!-- [source: ratio|operation=percent_change|inputs=4683946000;3626396000|result=0.2916256250006894|definition=(revenue - prior revenue) / prior revenue] -->

## Market Positioning and Growth Outlook

*   Demand momentum: 5/5 — As evidenced by the 125% net revenue retention rate as of January 31, 2026, Snowflake's customers are expanding their usage significantly. This strong customer retention is a key indicator of Snowflake's success in maintaining its position in the cloud computing market. <!-- [source: 10-K.txt:L2097] --> <!-- [source: line|file=10-K.txt|line=2097] -->
*   Expansion capacity: 4/5 — With 13,328 total customers as of January 31, 2026, and a growing customer base, Snowflake is increasing its expansion capacity. <!-- [source: line|file=10-K.txt|line=2097] -->
*   Strategic durability: 4/5 — Snowflake's industry-vertical focus allows it to go to market with tailored business solutions.

**Insight: Annual operating margin was -30.64%; compare the next result on the same accounting basis.** <!-- [source: ratio|operation=divide|inputs=-1435165000;4683946000|result=-0.3064008423666712|definition=operating income / revenue] -->

## Valuation Insights

Financial facts and ratios below are produced from saved SEC facts and deterministic calculations. The filing-time price and the final client recommendation remain the worksheet's responsibility.

- Revenue: 4,683,946,000. <!-- [source: xbrl|tag=us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax|period=2025-02-01:2026-01-31|value=4683946000] -->
- Operating income: -1,435,165,000. <!-- [source: xbrl|tag=us-gaap:OperatingIncomeLoss|period=2025-02-01:2026-01-31|value=-1435165000] -->
- Net income: -1,331,616,000. <!-- [source: xbrl|tag=us-gaap:NetIncomeLoss|period=2025-02-01:2026-01-31|value=-1331616000] -->
- Cash from operations: 1,221,942,000. <!-- [source: xbrl|tag=us-gaap:NetCashProvidedByUsedInOperatingActivities|period=2025-02-01:2026-01-31|value=1221942000] -->
- Capital spending: 101,628,000. <!-- [source: xbrl|tag=us-gaap:PaymentsToAcquirePropertyPlantAndEquipment|period=2025-02-01:2026-01-31|value=101628000] -->
- Revenue growth: 29.16%; (revenue - prior revenue) / prior revenue. <!-- [source: ratio|operation=percent_change|inputs=4683946000;3626396000|result=0.2916256250006894|definition=(revenue - prior revenue) / prior revenue] -->
- Operating margin: -30.64%; operating income / revenue. <!-- [source: ratio|operation=divide|inputs=-1435165000;4683946000|result=-0.3064008423666712|definition=operating income / revenue] -->
- Free cash flow proxy: 1,120,314,000; cash from operations - capital spending. <!-- [source: ratio|operation=subtract|inputs=1221942000;101628000|result=1120314000|definition=cash from operations - capital spending] -->
- Cash conversion: not meaningful when net income is not positive; compare operating cash flow and capital spending directly.

Valuation assessment: not assessed pending the worksheet's filing-time regular-way price; no price-based conclusion is made here.

**Insight: Annual operating cash flow exceeded capital spending; monitor whether the cash-flow proxy remains positive in the next filing.** <!-- [source: xbrl|tag=us-gaap:NetCashProvidedByUsedInOperatingActivities|period=2025-02-01:2026-01-31|value=1221942000] --> <!-- [source: xbrl|tag=us-gaap:PaymentsToAcquirePropertyPlantAndEquipment|period=2025-02-01:2026-01-31|value=101628000] -->

## Future Developments and Strategic Recommendations

Snowflake plans to continue expanding its platform's product features and use cases. The company has announced several new products and services, including Snowpark Container Services and Snowflake Postgres. These initiatives are expected to drive growth and improve customer engagement. The most relevant company-specific risk to execution is the competitive landscape, as Snowflake faces competition from other cloud computing providers. Additionally, the company's dependence on public clouds for its architecture may pose a risk if there are changes in the market or regulatory environment. * **Insight:** The company's expansion into new product categories, such as transactions and collaborations, may pose significant growth opportunities. <!-- [source: 10-K.txt:L2101] -->
* **Insight:** Snowflake's increasing dependence on public clouds for its architecture may lead to changes in the market or regulatory environment that could impact the company's operations. <!-- [source: 10-K.txt:L2126] -->

**Insight: The annual filing reports a net loss; the next comparable result can show whether profitability changes.** <!-- [source: xbrl|tag=us-gaap:NetIncomeLoss|period=2025-02-01:2026-01-31|value=-1331616000] -->

## Investment Recommendation

Filing-backed investment context, not the final client view. <!-- [source: line|file=10-K.txt|line=2097] -->

**Main risk:** The competitive landscape poses a significant risk to execution, as Snowflake faces competition from other cloud computing providers.

**Monitor:** Net income is not positive, so cash conversion is not a meaningful comparison. Track operating cash flow and capital spending in the next filing. <!-- [source: ratio|operation=subtract|inputs=1221942000;101628000|result=1120314000|definition=cash from operations - capital spending] -->

**Valuation limit:** Not assessed pending the worksheet's filing-time regular-way price; no price-based conclusion is made here.

**Insight: The annual free-cash-flow proxy was 1,120,314,000; it does not establish share value.** <!-- [source: ratio|operation=subtract|inputs=1221942000;101628000|result=1120314000|definition=cash from operations - capital spending] -->

## Final client decision
- Reproduced unchanged from the worksheet's supported valuation decision.
- **Recommendation: Hold.** The desk makes an explicit Hold decision because the saved packet does not establish a filing-supported forecast range. A Buy or Sell would require the missing input rather than an assumption. Reassess when the required input is saved; this is a valuation-data limit, not a negative operating judgment.
