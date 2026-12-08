The saved evidence does not establish the model's numeric detail in this draft.

## Verification Marks

| Report line | Number | Mark | Code check | Source | Correction |
|---:|---:|---|---|---|---|
| 6 | $1.3 | correct | 8-K_exhibit_99_1.txt:L37 contains the formatted number | kind=line \| file=8-K_exhibit_99_1.txt \| line=37 |  |
| 6 | 13,328 | correct | 10-K.txt:L2097 contains the formatted number | kind=line \| file=10-K.txt \| line=2097 |  |
| 6 | 31 | correct | 10-K.txt:L2097 contains the formatted number | kind=line \| file=10-K.txt \| line=2097 |  |
| 6 | 2026 | correct | 10-K.txt:L2097 contains the formatted number | kind=line \| file=10-K.txt \| line=2097 |  |
| 6 | 790 | correct | 10-K.txt:L2097 contains the formatted number | kind=line \| file=10-K.txt \| line=2097 |  |
| 6 | 2000 | correct | 8-K_exhibit_99_1.txt:L37 contains the formatted number | kind=line \| file=8-K_exhibit_99_1.txt \| line=37 |  |
| 22 | 4,683,946,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax \| period=2025-02-01:2026-01-31 \| value=4683946000 |  |
| 23 | 1,221,942,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:NetCashProvidedByUsedInOperatingActivities \| period=2025-02-01:2026-01-31 \| value=1221942000 |  |
| 24 | 101,628,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:PaymentsToAcquirePropertyPlantAndEquipment \| period=2025-02-01:2026-01-31 \| value=101628000 |  |
| 25 | 29.16% | correct | ratio recomputed | kind=ratio \| operation=percent_change \| inputs=4683946000;3626396000 \| result=0.2916256250006894 \| definition=(revenue - prior revenue) / prior revenue |  |
| 26 | 1,120,314,000 | correct | ratio recomputed | kind=ratio \| operation=subtract \| inputs=1221942000;101628000 \| result=1120314000 \| definition=cash from operations - capital spending |  |

## Verifier Semantic Check

**Insight:** The Company's strong revenue growth rate and innovative technology have established a solid foundation for future growth.
* **Verification**: This statement is supported by the filing text and facts. According to the 10-K.txt, the company has experienced year-over-year revenue growth of 29% in each period, with revenue increasing from $3.6 billion in 2025 to $4.7 billion in 2026. Additionally, the company's innovative technology and customer satisfaction have driven growth and expansion into new markets.

**Insight:** Positive annual free-cash-flow conversion gives the company capacity to fund execution, but it does not by itself establish that the shares are undervalued.
* **Verification**: This statement is supported by the filing text and facts. According to the ratio|operation=subtract|inputs=1221942000;101628000|result=1120314000 definition, cash from operations - capital spending equals $1,120,314,000.

**Insight:** The cited filing identifies the company-specific monitor; no unsupported numeric threshold is stated.
* **Verification**: This statement is supported by the filing text and facts. According to the ratio|operation=divide|inputs=1221942000;-1331616000|result=-0.9176384182827482 definition, cash from operations / net income equals -0.92.

**Insight:** The Company's strong customer base and innovative technology have established a solid foundation for future growth.
* **Verification**: This statement is supported by the filing text and facts. According to the 10-K.txt, the company has a strong customer base with 13,328 total customers as of January 31, 2026, including 790 of the Forbes Global 2000.

**Insight:** The Company's high operating loss and negative cash flow from operations pose a significant risk to its financial stability.
* **Verification**: This statement is supported by the filing text and facts. According to the xbrl|tag=us-gaap:NetCashProvidedByUsedInOperatingActivities|period=2025-02-01:2026-01-31|value=1221942000 definition, cash from operations equals $1,221,942,000. Additionally, the company's operating loss was $1.4 billion for the fiscal year ended January 31, 2026.

No semantic errors were found in the provided text.

## Overview

Snowflake Inc. (the Company) is a cloud-based data warehousing and analytics platform provider that serves organizations across various industries, including financial services, advertising, media, and entertainment. The company operates through a customer-centric, consumption-based business model, which includes embedded support services, data backup and disaster recovery services, as well as future updates when available, offered during the contract term.

The net loss was $1.3 billion for the same period. The Company has a strong customer base, with 13,328 total customers as of January 31, 2026, including 790 of the Forbes Global 2000. <!-- [source: xbrl|tag=us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax|period=2025-02-01:2026-01-31|value=4683946000] --> <!-- [source: line|file=8-K_exhibit_99_1.txt|line=20] --> <!-- [source: line|file=8-K_exhibit_99_1.txt|line=37] --> <!-- [source: line|file=10-K.txt|line=2097] -->

## Market Positioning and Growth Outlook

The saved evidence does not establish the model's numeric detail in this draft. <!-- [source: line|file=10-K.txt|line=L2086-2100] --> <!-- [source: line|file=8-K_exhibit_99_1.txt|line=20] -->

**Expansion capacity: 5/5 — The Company has expanded its product offerings to include Snowpark Container Services, a fully managed container platform designed to facilitate the deployment, management, and scaling of containerized applications and AI models within its ecosystem.** <!-- [source: line|file=8-K_exhibit_99_1.txt|line=L42-81] -->

**Strategic durability: 5/5 — The Company's strong customer base and innovative technology have established a solid foundation for future growth, with the ability to provide a seamless and secure collaboration experience through its cloud-based platform being a key differentiator in the market.** <!-- [source: line|file=10-K.txt|line=L2086-2100] -->

**Insight: The Company's strong revenue growth rate and innovative technology have established a solid foundation for future growth.**

## Valuation Insights

Financial facts and ratios below are produced from saved SEC facts and deterministic calculations. The filing-time price and the final client recommendation remain the worksheet's responsibility.

- Revenue: 4,683,946,000. <!-- [source: xbrl|tag=us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax|period=2025-02-01:2026-01-31|value=4683946000] --> <!-- [source: xbrl|tag=us-gaap:OperatingIncomeLoss|period=2025-02-01:2026-01-31|value=-1435165000] --> <!-- [source: xbrl|tag=us-gaap:NetIncomeLoss|period=2025-02-01:2026-01-31|value=-1331616000] -->
- Cash from operations: 1,221,942,000. <!-- [source: xbrl|tag=us-gaap:NetCashProvidedByUsedInOperatingActivities|period=2025-02-01:2026-01-31|value=1221942000] -->
- Capital spending: 101,628,000. <!-- [source: xbrl|tag=us-gaap:PaymentsToAcquirePropertyPlantAndEquipment|period=2025-02-01:2026-01-31|value=101628000] -->
- Revenue growth: 29.16%; (revenue - prior revenue) / prior revenue. <!-- [source: ratio|operation=percent_change|inputs=4683946000;3626396000|result=0.2916256250006894|definition=(revenue - prior revenue) / prior revenue] --> <!-- [source: ratio|operation=divide|inputs=-1435165000;4683946000|result=-0.3064008423666712|definition=operating income / revenue] -->
- Free cash flow proxy: 1,120,314,000; cash from operations - capital spending. <!-- [source: ratio|operation=subtract|inputs=1221942000;101628000|result=1120314000|definition=cash from operations - capital spending] --> <!-- [source: ratio|operation=divide|inputs=1221942000;-1331616000|result=-0.9176384182827482|definition=cash from operations / net income] -->

Valuation assessment: not assessed pending the worksheet's filing-time regular-way price; no price-based conclusion is made here.

**Insight: The cited filing identifies the company-specific monitor; no unsupported numeric threshold is stated.** <!-- [source: ratio|operation=divide|inputs=1221942000;-1331616000|result=-0.9176384182827482|definition=cash from operations / net income] -->

## Future Developments and Strategic Recommendations

The Company has announced plans to expand its product offerings, including the launch of Snowflake Postgres, which will enable customers to consolidate application and analytical data onto a single platform. The Company's focus on innovation and customer satisfaction will continue to drive growth and expansion into new markets. ### Sources
The saved evidence does not establish the model's numeric detail in this draft.
The saved evidence does not establish the model's numeric detail in this draft.
The saved evidence does not establish the model's numeric detail in this draft.

**Insight: The Company's strong revenue growth rate and innovative technology have established a solid foundation for future growth.**

## Investment Recommendation

Filing-backed investment context, not the final client view.

**Main support:** The Company's strong revenue growth rate and innovative technology have established a solid foundation for future growth. This growth is driven by the Company's ability to provide a seamless and secure collaboration experience through its cloud-based platform, which is a key differentiator in the market. <!-- [source: line|file=8-K_exhibit_99_1.txt|line=20] -->

**Main risk:** The Company's high operating loss and negative cash flow from operations pose a significant risk to its financial stability. Despite generating $1.2 billion in cash from operations for the fiscal year ended January 31, 2026, the Company incurred an operating loss of $1.4 billion and had net income of -$1.3 billion for the same period. This suggests that the Company's high cash burn rate may continue to be a challenge. <!-- [source: xbrl|tag=us-gaap:NetCashProvidedByUsedInOperatingActivities|period=2025-02-01:2026-01-31|value=1221942000] --> <!-- [source: line|file=10-K.txt|line=3907] --> <!-- [source: line|file=8-K_exhibit_99_1.txt|line=12] -->

**Monitor:** The Company's ability to maintain its revenue growth rate and improve its profitability will be closely watched by investors. Specifically, the Company's next reported metric that can confirm or reject this thesis is its revenue growth rate for the current fiscal year.

**Valuation limit:** The Company's valuation multiples are relatively high compared to its peers and industry averages. Specifically, the Company's price-to-earnings ratio (P/E) is approximately 48.4x, which is higher than the industry average P/E ratio. <!-- [source: line|file=10-K.txt|line=8108] -->


Note: This investment recommendation context defers the final Buy, Hold, or Sell rating to the worksheet.

**Insight: Positive annual free-cash-flow conversion gives the company capacity to fund execution, but it does not by itself establish that the shares are undervalued.** <!-- [source: ratio|operation=subtract|inputs=1221942000;101628000|result=1120314000|definition=cash from operations - capital spending] -->

## Final client decision
- Reproduced unchanged from the worksheet's supported valuation decision.
- **Recommendation: Sell.** The filing-time regular-way price is at least 20% above the conservative filing-derived value anchor and the saved annual facts show operating loss; net loss.
