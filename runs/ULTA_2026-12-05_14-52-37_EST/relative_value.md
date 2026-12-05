## Relative value analysis

- Financial and price sources: SEC/LSEG-validated rows use saved SEC EDGAR annual facts and saved LSEG Data Library filing-time regular-way closes.
- Peer selection: filing-named or catalog peers are used first. Yahoo Finance identifies same-industry candidate tickers only when fewer than two validated peers remain. A Yahoo fallback row is explicitly labeled and is not included in the SEC/LSEG relative P/E calculation.
- Method: median eligible peer trailing P/E × target annual diluted EPS. This is a relative P/E comparison, not an owner-cash-flow value range or a price target.
- Eligibility: a peer needs a positive SEC annual diluted EPS and a positive LSEG filing-time price. The calculation requires at least two eligible selected peers.

| Issuer | Price / date | Annual diluted EPS | Trailing P/E | Revenue growth | Operating margin | Source / validation |
|---|---:|---:|---:|---:|---:|---|
| ULTA | 636.45 / 2026-12-03 | 25.64 | 24.82 | 9.71% | 12.37% | 0001104659-26-035243; target filing-time regular-way close; SEC/LSEG validated |
| WMT | 126.04 / 2026-12-03 | 2.73 | 46.17 | 4.73% | 4.18% | 0000104169-26-000055; catalog peer for mass retail; target saved 10-K industry anchors matched: retail, store, merchandise; SEC/LSEG validated |
| CASY | 722.52 / current provider snapshot | 21.11 | 34.23 | 24.30% | 5.93% | Yahoo Finance fallback; Yahoo Finance industry discovery: specialty-retail. SEC EDGAR and LSEG validation attempted.; Yahoo Finance fallback; SEC/LSEG validation unavailable |
| WSM | 193.32 / current provider snapshot | 10.17 | 19.01 | 5.80% | 17.95% | Yahoo Finance fallback; Yahoo Finance industry discovery: specialty-retail. SEC EDGAR and LSEG validation attempted.; Yahoo Finance fallback; SEC/LSEG validation unavailable |
| BBY | 105.61 / current provider snapshot | 7.01 | 15.07 | 5.80% | 4.30% | Yahoo Finance fallback; Yahoo Finance industry discovery: specialty-retail. SEC EDGAR and LSEG validation attempted.; Yahoo Finance fallback; SEC/LSEG validation unavailable |
| TSCO | 37.39 / current provider snapshot | 1.86 | 20.10 | 5.10% | 8.70% | Yahoo Finance fallback; Yahoo Finance industry discovery: specialty-retail. SEC EDGAR and LSEG validation attempted.; Yahoo Finance fallback; SEC/LSEG validation unavailable |
| GME | 25.20 / current provider snapshot | 1.56 | 16.15 | -18.70% | 13.87% | Yahoo Finance fallback; Yahoo Finance industry discovery: specialty-retail. SEC EDGAR and LSEG validation attempted.; Yahoo Finance fallback; SEC/LSEG validation unavailable |
| DKS | 142.54 / current provider snapshot | 10.27 | 13.88 | 23.20% | 7.41% | Yahoo Finance fallback; Yahoo Finance industry discovery: specialty-retail. SEC EDGAR and LSEG validation attempted.; Yahoo Finance fallback; SEC/LSEG validation unavailable |
| FIVE | 210.98 / current provider snapshot | 12.06 | 17.49 | 25.40% | 12.21% | Yahoo Finance fallback; Yahoo Finance industry discovery: specialty-retail. SEC EDGAR and LSEG validation attempted.; Yahoo Finance fallback; SEC/LSEG validation unavailable |
| MUSA | 506.16 / current provider snapshot | 35.55 | 14.24 | 39.30% | 4.73% | Yahoo Finance fallback; Yahoo Finance industry discovery: specialty-retail. SEC EDGAR and LSEG validation attempted.; Yahoo Finance fallback; SEC/LSEG validation unavailable |
| ASO | 66.44 / current provider snapshot | 5.96 | 11.15 | 3.00% | 9.31% | Yahoo Finance fallback; Yahoo Finance industry discovery: specialty-retail. SEC EDGAR and LSEG validation attempted.; Yahoo Finance fallback; SEC/LSEG validation unavailable |
| BBWI | 18.08 / current provider snapshot | 3.62 | 4.99 | -1.10% | 14.33% | Yahoo Finance fallback; Yahoo Finance industry discovery: specialty-retail. SEC EDGAR and LSEG validation attempted.; Yahoo Finance fallback; SEC/LSEG validation unavailable |
| BOBS | 20.85 / current provider snapshot | 1.07 | 19.49 | 10.30% | 6.63% | Yahoo Finance fallback; Yahoo Finance industry discovery: specialty-retail. SEC EDGAR and LSEG validation attempted.; Yahoo Finance fallback; SEC/LSEG validation unavailable |
| RH | 97.87 / current provider snapshot | 5.66 | 17.29 | 2.60% | 7.87% | Yahoo Finance fallback; Yahoo Finance industry discovery: specialty-retail. SEC EDGAR and LSEG validation attempted.; Yahoo Finance fallback; SEC/LSEG validation unavailable |

- not computed: fewer than two selected peers have a positive trailing P/E and LSEG price.
- Eligible peers: 1.
- **Investor interpretation: neutral.** The evidence does not establish a SEC/LSEG relative-P/E result, so this add-on does not change the worksheet decision.
- Discovery record: Yahoo Finance industry candidate discovery; SEC EDGAR and LSEG validation was attempted for every candidate.
- Excluded candidate peers: CASY — SEC/LSEG validation failed: ValueError; WSM — SEC/LSEG validation failed: ValueError; BBY — SEC/LSEG validation failed: ValueError; TSCO — SEC/LSEG validation failed: ValueError; GME — SEC/LSEG validation failed: ValueError; DKS — SEC/LSEG validation failed: ValueError; FIVE — SEC/LSEG validation failed: ValueError; MUSA — SEC/LSEG validation failed: ValueError; ASO — SEC/LSEG validation failed: ValueError; BBWI — SEC/LSEG validation failed: ValueError; BOBS — SEC/LSEG validation failed: ValueError; RH — SEC/LSEG validation failed: ValueError.
- Quality context remains in the filing-backed peer-relative valuation section. A P/E difference alone does not establish undervaluation or overvaluation.
- Yahoo fallback figures are provider data, not SEC/LSEG-validated facts. They are shown for peer coverage only and cannot change the worksheet decision or the SEC/LSEG relative P/E calculation.
- Limitation: fiscal year ends and accounting definitions can differ across issuers. This add-on does not change the worksheet's final Buy, Hold, or Sell decision.
