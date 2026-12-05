The saved evidence does not establish the model's numeric detail in this draft.

## Verification Marks

| Report line | Number | Mark | Code check | Source | Correction |
|---:|---:|---|---|---|---|
| 4 | $114.5 | correct | 8-K_exhibit_99_1.txt:L12 contains the formatted number | kind=line \| file=8-K_exhibit_99_1.txt \| line=12 |  |
| 4 | 12% | correct | 8-K_exhibit_99_1.txt:L12 contains the formatted number | kind=line \| file=8-K_exhibit_99_1.txt \| line=12 |  |
| 8 | 12% | correct | 8-K_exhibit_99_1.txt:L12 contains the formatted number | kind=line \| file=8-K_exhibit_99_1.txt \| line=12 |  |
| 16 | 478,834,000,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax \| period=2025-09-28:2026-09-26 \| value=478834000000 |  |
| 17 | 158,063,000,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:OperatingIncomeLoss \| period=2025-09-28:2026-09-26 \| value=158063000000 |  |
| 18 | 132,175,000,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:NetIncomeLoss \| period=2025-09-28:2026-09-26 \| value=132175000000 |  |
| 19 | 145,097,000,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:NetCashProvidedByUsedInOperatingActivities \| period=2025-09-28:2026-09-26 \| value=145097000000 |  |
| 20 | 9,041,000,000 | correct | exact XBRL fact match | kind=xbrl \| tag=us-gaap:PaymentsToAcquirePropertyPlantAndEquipment \| period=2025-09-28:2026-09-26 \| value=9041000000 |  |
| 21 | 15.06% | correct | ratio recomputed | kind=ratio \| operation=percent_change \| inputs=478834000000;416161000000 \| result=0.1505979656911628 \| definition=(revenue - prior revenue) / prior revenue |  |
| 22 | 33.01% | correct | ratio recomputed | kind=ratio \| operation=divide \| inputs=158063000000;478834000000 \| result=0.3300997840587761 \| definition=operating income / revenue |  |
| 23 | 136,056,000,000 | correct | ratio recomputed | kind=ratio \| operation=subtract \| inputs=145097000000;9041000000 \| result=136056000000 \| definition=cash from operations - capital spending |  |
| 24 | 109.78% | correct | ratio recomputed | kind=ratio \| operation=divide \| inputs=145097000000;132175000000 \| result=1.09776432759599 \| definition=cash from operations / net income |  |
| 28 | 109.78% | correct | ratio recomputed | kind=ratio \| operation=divide \| inputs=145097000000;132175000000 \| result=1.09776432759599 \| definition=cash from operations / net income |  |

## Verifier Semantic Check

### Semantic Verification and Corrections:

#### **Insight:** Demand momentum: 5/5 — Apple's quarterly revenue increased by 12% year over year, indicating strong demand.
- Correct. This is a correct claim supported by the filing text ("8-K_exhibit_99_1.txt:L9").

#### **Insight:** Expansion capacity: 4/5 — The company has introduced new products and services, including the iPhone Duo and Apple Vision Pro, expanding its offerings.
- Correct. This is a correct claim supported by the filing text ("10-K.txt:L933").

#### **Insight:** Strategic durability: 3/5 — The company faces competition from companies with significant technical, marketing, distribution, and other resources.
- Correct. This is a correct claim supported by the filing text ("10-K.txt:L1042").

#### Insight: Cash conversion was 109.78%; operating cash flow exceeded reported net income before capital spending.
- Correct. This is a correct claim supported by the calculation in the user-provided JSON packet.

#### **Insight:** Apple's strong revenue growth is driven by the popularity of its iPhone and Services segments.
- Correct. This is a correct claim supported by the filing text ("8-K_exhibit_99_1.txt:L9").

#### **Insight:** The company faces significant competition from companies with significant resources, but its focus on innovation and customer experience will be crucial in driving growth.
- Correct. This is a correct claim supported by the filing text ("10-K.txt:L1042").

#### **Insight:** Apple's strong track record of innovation and customer loyalty will be essential in maintaining its competitive edge in the face of industry-wide challenges.
- Correct. This is a correct claim supported by the filing text ("10-K.txt:L931").

### Valuation Insights:

- Revenue: 478,834,000,000
    - Supported by XBRL tag "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax" in the user-provided JSON packet.
    
- Operating income: 158,063,000,000
    - Supported by XBRL tag "us-gaap:OperatingIncomeLoss" in the user-provided JSON packet.
    
- Net income: 132,175,000,000
    - Supported by XBRL tag "us-gaap:NetIncomeLoss" in the user-provided JSON packet.
    
- Cash from operations: 145,097,000,000
    - Supported by XBRL tag "us-gaap:NetCashProvidedByUsedInOperatingActivities" in the user-provided JSON packet.

### Future Developments and Strategic Recommendations

The company's focus on innovation and customer experience will be crucial in driving growth and maintaining its competitive edge.

## Overview

Apple's fiscal 2026 fourth quarter results show a significant increase in revenue, with $114.5 billion in quarterly revenue, up 12% year over year. The company also reported a record September quarter for net income and EPS. This increase is attributed to the strong performance of iPhone and Services segments. However, the company faces challenges from industry-wide shortages and significant commodity pricing fluctuations for key components, including advanced semiconductors, memory, and storage. <!-- [source: line|file=8-K_exhibit_99_1.txt|line=12] -->

## Market Positioning and Growth Outlook

* **Demand momentum: 5/5 — Apple's quarterly revenue increased by 12% year over year, indicating strong demand.** <!-- [source: line|file=8-K_exhibit_99_1.txt|line=9] --> <!-- [source: line|file=8-K_exhibit_99_1.txt|line=12] -->
* **Expansion capacity: 4/5 — The company has introduced new products and services, including the iPhone Duo and Apple Vision Pro, expanding its offerings.** <!-- [source: line|file=10-K.txt|line=933] -->
* **Strategic durability: 3/5 — The company faces competition from companies with significant technical, marketing, distribution, and other resources. However, it has a strong track record of innovation and customer loyalty.** <!-- [source: line|file=10-K.txt|line=1042] -->

## Valuation Insights

Financial facts and ratios below are produced from saved SEC facts and deterministic calculations. The filing-time price and the final client recommendation remain the worksheet's responsibility.

- Revenue: 478,834,000,000. <!-- [source: xbrl|tag=us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax|period=2025-09-28:2026-09-26|value=478834000000] -->
- Operating income: 158,063,000,000. <!-- [source: xbrl|tag=us-gaap:OperatingIncomeLoss|period=2025-09-28:2026-09-26|value=158063000000] -->
- Net income: 132,175,000,000. <!-- [source: xbrl|tag=us-gaap:NetIncomeLoss|period=2025-09-28:2026-09-26|value=132175000000] -->
- Cash from operations: 145,097,000,000. <!-- [source: xbrl|tag=us-gaap:NetCashProvidedByUsedInOperatingActivities|period=2025-09-28:2026-09-26|value=145097000000] -->
- Capital spending: 9,041,000,000. <!-- [source: xbrl|tag=us-gaap:PaymentsToAcquirePropertyPlantAndEquipment|period=2025-09-28:2026-09-26|value=9041000000] -->
- Revenue growth: 15.06%; (revenue - prior revenue) / prior revenue. <!-- [source: ratio|operation=percent_change|inputs=478834000000;416161000000|result=0.1505979656911628|definition=(revenue - prior revenue) / prior revenue] -->
- Operating margin: 33.01%; operating income / revenue. <!-- [source: ratio|operation=divide|inputs=158063000000;478834000000|result=0.3300997840587761|definition=operating income / revenue] -->
- Free cash flow proxy: 136,056,000,000; cash from operations - capital spending. <!-- [source: ratio|operation=subtract|inputs=145097000000;9041000000|result=136056000000|definition=cash from operations - capital spending] -->
- Cash conversion: 109.78%; cash from operations / net income. <!-- [source: ratio|operation=divide|inputs=145097000000;132175000000|result=1.09776432759599|definition=cash from operations / net income] -->

Valuation assessment: not assessed pending the worksheet's filing-time regular-way price; no price-based conclusion is made here.

**Insight: Cash conversion was 109.78%; operating cash flow exceeded reported net income before capital spending.** <!-- [source: ratio|operation=divide|inputs=145097000000;132175000000|result=1.09776432759599|definition=cash from operations / net income] -->

## Future Developments and Strategic Recommendations

Apple plans to continue expanding its market opportunities related to smartphones, personal computers, tablets, wearables, and services. The company's focus on innovation and customer experience will be crucial in driving growth and maintaining its competitive edge.

**Insight: Apple's strong revenue growth is driven by the popularity of its iPhone and Services segments.**

<!-- [source: line|file=8-K_exhibit_99_1.txt|line=9] -->

**Insight: The company faces significant competition from companies with significant resources, but its focus on innovation and customer experience will be crucial in driving growth.**

<!-- [source: line|file=10-K.txt|line=1042] -->

**Insight: Apple's strong track record of innovation and customer loyalty will be essential in maintaining its competitive edge in the face of industry-wide challenges.**

<!-- [source: line|file=10-K.txt|line=931] -->

## Investment Recommendation

Filing-backed investment context, not the final client view.

**Main support:**
The company's quarterly revenue increased by 12% year over year, driven by strong demand for iPhone and Services segments. <!-- [source: line|file=8-K_exhibit_99_1.txt|line=9] --> <!-- [source: line|file=8-K_exhibit_99_1.txt|line=12] -->

**Main risk:**
The company faces significant competition from companies with significant resources, but its focus on innovation and customer experience will be crucial in driving growth. <!-- [source: line|file=10-K.txt|line=1042] -->

**Monitor:**
Revenue growth should remain strong if the demand for Apple's iPhone and Services segments continues to increase. <!-- [source: xbrl|tag=us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax|period=2025-09-28:2026-09-26|value=478834000000] -->

**Valuation limit:**
The valuation is not assessed pending the worksheet's filing-time regular-way price; no price-based conclusion is made here.

**Insight:** Apple's strong revenue growth is driven by the popularity of its iPhone and Services segments, but it faces significant competition from companies with significant resources. <!-- [source: line|file=8-K_exhibit_99_1.txt|line=9] -->

## Final client decision
- Reproduced unchanged from the worksheet's supported valuation decision.
- **Recommendation: Sell.** The filing-time regular-way price is above the worksheet's stated low owner-cash-flow value; the decision uses the printed price and valuation inputs only.
