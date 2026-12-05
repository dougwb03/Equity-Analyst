## Relative value analysis

- Financial and price sources: SEC/LSEG-validated rows use saved SEC EDGAR annual facts and saved LSEG Data Library filing-time regular-way closes.
- Peer selection: filing-named or catalog peers are used first. Yahoo Finance identifies same-industry candidate tickers only when fewer than two validated peers remain. A Yahoo fallback row is explicitly labeled and is not included in the SEC/LSEG relative P/E calculation.
- Method: median eligible peer trailing P/E × target annual diluted EPS. This is a relative P/E comparison, not an owner-cash-flow value range or a price target.
- Eligibility: a peer needs a positive SEC annual diluted EPS and a positive LSEG filing-time price. The calculation requires at least two eligible selected peers.

| Issuer | Price / date | Annual diluted EPS | Trailing P/E | Revenue growth | Operating margin | Source / validation |
|---|---:|---:|---:|---:|---:|---|
| AAPL | 338.32 / 2026-11-02 | 8.98 | 37.67 | 15.06% | 33.01% | 0000320193-26-000026; target filing-time regular-way close; SEC/LSEG validated |
| NVDA | 202.06 / 2026-11-02 | 4.90 | 41.24 | 65.47% | 60.38% | 0001045810-26-000021; catalog peer for accelerated computing and semiconductors; target saved 10-K industry anchors matched: semiconductor; SEC/LSEG validated |
| AMD | 466.84 / 2026-11-02 | 2.65 | 176.17 | 34.34% | 10.66% | 0000002488-26-000018; catalog peer for semiconductors; target saved 10-K industry anchors matched: semiconductor; SEC/LSEG validated |
| AVGO | 322.23 / 2026-11-02 | 4.77 | 67.55 | 23.87% | 39.89% | 0001730168-25-000121; catalog peer for semiconductors and infrastructure software; target saved 10-K industry anchors matched: semiconductor; SEC/LSEG validated |

- Eligible peers: 3; median trailing P/E: 67.55x.
- Implied relative price: 606.63; filing-time reference price: 338.32.
- **Relative P/E comparison: indicated above the filing-time price (+79.31%).**
- **Investor interpretation: supportive relative-value context only; the worksheet decision remains unchanged.**
- Discovery record: saved filing-named or catalog peer selection.
- Quality context remains in the filing-backed peer-relative valuation section. A P/E difference alone does not establish undervaluation or overvaluation.
- Yahoo fallback figures are provider data, not SEC/LSEG-validated facts. They are shown for peer coverage only and cannot change the worksheet decision or the SEC/LSEG relative P/E calculation.
- Limitation: fiscal year ends and accounting definitions can differ across issuers. This add-on does not change the worksheet's final Buy, Hold, or Sell decision.
