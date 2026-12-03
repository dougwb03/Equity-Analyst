# Audits and Ready Check — Checkpoint 4 Draft

## Ready check

**Status:** Pending Session 10. A teammate who did not write the README must
clone the repository on their own computer, follow the README without help,
and run the desk on a company they choose.

| Command | Date | Runner | Needed help? | Result |
|---|---|---|---|---|
| Pending | Pending | Pending | Pending | Pending |

## Own-live-report audit preparation

The finished project requires two full audits of the team’s own live reports.
The selected claims and saved evidence are listed below so a team member can
perform the required human check efficiently. The final column deliberately
does not claim a human result until a member opens the cited saved filing and
marks it. Do not change a mark to Correct until the saved filing supports it.
The later CRM live run is indexed in `../runs/live/README.md`; it is not one
of the two selected final audits because this draft already prepared DELL and
MRVL for that purpose.

### Audit 1 — NVDA live report

**Errors:** Pending manual audit.

**Missing:** Pending manual audit.
**Saved report:** `../runs/live/NVDA_2026-11-17_18-41-38_EST/desk_report.md`.

| Claim category | Prepared claim and source | Human audit action | Human mark |
|---|---|---|---|
| Filing identity | `desk_report.md` names 10-K `0001045810-26-000021`, 10-Q `0001045810-26-000075`, and 8-K `0001045810-26-000088`. | Open the saved report first line and confirm each saved filing file belongs to that packet. | Not yet human-audited. |
| Operating fact | Exhibit 99.1 line 14 reports Q3 revenue of $115.8 billion, up 103% year over year. | Open `8-K_exhibit_99_1.txt` line 14; confirm period, metric, and units. | Not yet human-audited. |
| Financial fact | Worksheet revenue is 215,938,000,000 from FY 10-K `0001045810-26-000021`. | Open `facts.json` and the saved 10-K statement; confirm annual period rather than Q3. | Not yet human-audited. |
| Worksheet arithmetic | 120,067,000,000 + 2,843,000,000 − 6,042,000,000 = 116,868,000,000. | Recompute from the dated worksheet and confirm each printed input against its cited saved source. | Not yet human-audited. |
| Price | 155.4600067138672 on 2026-11-17; legacy Yahoo Finance reader. | Confirm `market_data.json`; record that this predated the current LSEG reader. | Not yet human-audited. |
| View | `not computed` because a filing-sourced share count was unavailable. | Confirm the limitation and that the worksheet did not force a value or direction. | Not yet human-audited. |

### Audit 2 — DELL live report

**Errors:** Pending manual audit.  
**Missing:** Pending manual audit.  
**Saved report:** `../runs/live/DELL_2026-11-25_10-17-35_CST/desk_report.md`.

| Claim category | Prepared claim and source | Human audit action | Human mark |
|---|---|---|---|
| Filing identity | `desk_report.md` names 10-K `0001571996-26-000008`, 10-Q `0001571996-26-000046`, and 8-K `0001571996-26-000050`. | Open the saved report first line and confirm each saved filing file belongs to that packet. | Not yet human-audited. |
| Operating fact | Exhibit 99.1 line 15 reports record Q3 revenue of $54.9 billion, up 103% year over year. | Open `8-K_exhibit_99_1.txt` line 15; confirm period, metric, and units. | Not yet human-audited. |
| Financial fact | Worksheet revenue is 113,538,000,000 from FY 10-K `0001571996-26-000008`. | Open `facts.json` and the saved 10-K; confirm the fiscal-year period. | Not yet human-audited. |
| Worksheet arithmetic | 5,936,000,000 + 3,029,000,000 − 2,633,000,000 = 6,332,000,000; low value 39.8356 per share. | Recompute arithmetic and low value from the dated worksheet and its printed share count. | Not yet human-audited. |
| Price | 295.28 on 2026-11-24 from saved LSEG `TRDPRC_1` and `ACVOL_UNS` data. | Confirm `market_data.json` selected the last regular-session close before Accepted time. | Not yet human-audited. |
| View | Less than the price: low value 39.8356 versus price 295.28. | Confirm deciding number and stated evidence limit; do not judge whether the investment call was correct. | Not yet human-audited. |

### Audit 3 — MRVL live report (latest live record; selected for final audit)

**Errors:** Pending manual audit.

**Missing:** Pending manual audit.
**Saved report:** `../runs/live/MRVL_2026-12-01_17-37-05_EST/desk_report.md`.

| Claim category | Prepared claim and source | Human audit action | Human mark |
|---|---|---|---|
| Filing identity | `desk_report.md` names 10-K `0001835632-26-000011`, 10-Q `0001835632-26-000034`, 8-K `0001104659-26-133339`, and four historical earnings 8-K exhibits. | Confirm the first report line matches the saved filing packet. | Not yet human-audited. |
| Earnings-release operating fact | Exhibit 99.1 line 11 states Q3 net revenue of $3.155 billion, up 52% year on year. | Open `8-K_exhibit_99_1.txt` line 11. Confirm the period, metric, units, and comparison. | Not yet human-audited. |
| Annual financial facts | The worksheet reports FY revenue 8,194,600,000, operating income 1,322,900,000, operating cash flow 1,750,500,000, and capital spending 354,100,000 from 10-K `0001835632-26-000011`. | Check each `facts.json` tag and period against the saved 10-K. Confirm that annual facts are not described as Q3 results. | Not yet human-audited. |
| Worksheet arithmetic | 2,670,100,000 + 348,000,000 − 354,100,000 = 2,664,000,000 owner cash flow. The declared 4x low case equals 12.1339 per share; the 6x mid case equals 18.2009. | Recompute from the dated worksheet inputs and cited share count. | Not yet human-audited. |
| Market data | The worksheet selects a 153.67 regular-session close on 2026-12-01 from saved LSEG `TRDPRC_1` and `ACVOL_UNS` data before the EDGAR Accepted time. | Check `market_data.json`, the date, and the close-selection rule. | Not yet human-audited. |
| Recommendation | The worksheet gives Sell: low value 12.1339 versus price 153.67. The peer and guidance modules do not replace that decision. | Confirm the final client-decision section reproduces the worksheet recommendation and that the add-ons are labeled context only. | Not yet human-audited. |
| Verification result | The desk report summary states 14 correct, 0 wrong, and 0 unsupported numeric claims in the team report. | Compare this summary with `verified_report.md`; investigate any mismatch before recording a final mark. | Not yet human-audited. |

## Existing practice audit

The repository also contains Costco practice-audit material in `../audits/`.
It is not a substitute for the two required own-live-report audits above.
