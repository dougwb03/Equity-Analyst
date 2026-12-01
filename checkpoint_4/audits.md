# Audits and Ready Check — Checkpoint 4 Draft

## Ready check

**Status:** Pending Session 10. A teammate who did not write the README must
clone the repository on their own computer, follow the README without help,
and run the desk on a company they choose.

| Command | Date | Runner | Needed help? | Result |
|---|---|---|---|---|
| Pending | Pending | Pending | Pending | Pending |

## Own-live-report audit plan

The finished project requires two full audits of the team’s own live reports.
These tables are deliberately pending until a member checks each selected claim
against the filings that the report read. Do not change a mark to Correct until
the saved filing supports it.

### Audit 1 — NVDA live report

**Errors:** Pending manual audit.  
**Missing:** Pending manual audit.  
**Saved report:** `../runs/live/NVDA_2026-11-17_18-41-38_EST/desk_report.md`.

| Claim category | Report claim | Evidence to check | Mark |
|---|---|---|---|
| Filing identity | First-line filing inventory. | Saved filings and report first line. | Pending |
| Operating fact | One earnings-release fact. | Exhibit 99.1. | Pending |
| Financial fact | One XBRL or statement fact. | `facts.json` and saved filing. | Pending |
| Worksheet arithmetic | Owner-cash-flow inputs. | Saved worksheet. | Pending |
| Price | Filing-time regular-way close. | `market_data.json`. | Pending |
| View | Not computed. | Confirm that the limitation is stated honestly. | Pending |

### Audit 2 — DELL live report

**Errors:** Pending manual audit.  
**Missing:** Pending manual audit.  
**Saved report:** `../runs/live/DELL_2026-11-25_10-17-35_CST/desk_report.md`.

| Claim category | Report claim | Evidence to check | Mark |
|---|---|---|---|
| Filing identity | First-line filing inventory. | Saved filings and report first line. | Pending |
| Operating fact | One earnings-release fact. | Exhibit 99.1. | Pending |
| Financial fact | Revenue, operating income, or cash flow. | `facts.json` and saved filing. | Pending |
| Worksheet arithmetic | Owner cash flow and low value per share. | Saved worksheet and `facts.json`. | Pending |
| Price | Filing-time regular-way close. | `market_data.json`. | Pending |
| View | Less than the price. | Confirm deciding number and stated evidence limit. | Pending |

## Existing practice audit

The repository also contains Costco practice-audit material in `../audits/`.
It is not a substitute for the two required own-live-report audits above.
