## Relative value analysis

- Financial and price sources: SEC/LSEG-validated rows use saved SEC EDGAR annual facts and saved LSEG Data Library filing-time regular-way closes.
- Peer selection: filing-named or catalog peers are used first. Yahoo Finance identifies same-industry candidate tickers only when fewer than two validated peers remain. A Yahoo fallback row is explicitly labeled and is not included in the SEC/LSEG relative P/E calculation.
- Method: median eligible peer trailing P/E × target annual diluted EPS. This is a relative P/E comparison, not an owner-cash-flow value range or a price target.
- Eligibility: a peer needs a positive SEC annual diluted EPS and a positive LSEG filing-time price. The calculation requires at least two eligible selected peers.

| Issuer | Price / date | Annual diluted EPS | Trailing P/E | Revenue growth | Operating margin | Source / validation |
|---|---:|---:|---:|---:|---:|---|
| CRM | 192.37 / 2026-12-02 | 7.80 | 24.66 | 9.58% | 20.06% | 0001108524-26-000060; target filing-time regular-way close; SEC/LSEG validated |
| AMD | 457.75 / 2026-12-02 | 2.65 | 172.74 | 34.34% | 10.66% | 0000002488-26-000018; catalog peer for semiconductors; target saved 10-K matched: processor, data center; SEC/LSEG validated |
| AVGO | 340.36 / 2026-12-02 | 4.77 | 71.35 | 23.87% | 39.89% | 0001730168-25-000121; catalog peer for semiconductors and infrastructure software; target saved 10-K matched: data center, networking; SEC/LSEG validated |
| INTC | 60.50 / 2026-12-02 | -0.06 | not computed | -0.47% | -4.19% | 0000050863-26-000011; catalog peer for semiconductors; target saved 10-K matched: processor, data center; SEC/LSEG validated |

- Eligible peers: 2; median trailing P/E: 122.05x.
- Implied relative price: 951.95; filing-time reference price: 192.37.
- **Relative P/E comparison: indicated above the filing-time price (+394.85%).**
- Discovery record: saved filing-named or catalog peer selection.
- Quality context remains in the filing-backed peer-relative valuation section. A P/E difference alone does not establish undervaluation or overvaluation.
- Yahoo fallback figures are provider data, not SEC/LSEG-validated facts. They are shown for peer coverage only and cannot change the worksheet decision or the SEC/LSEG relative P/E calculation.
- Limitation: fiscal year ends and accounting definitions can differ across issuers. This add-on does not change the worksheet's final Buy, Hold, or Sell decision.
