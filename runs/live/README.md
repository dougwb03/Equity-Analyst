# Live record

| Company | Trigger filing | EDGAR Accepted time (Eastern) | Report run time (Eastern) | Commit | Status | Saved report |
|---|---|---|---|---|---|---|
| CoreWeave, Inc. (CRWV) | 8-K, 0001769628-26-000461 | 2026-11-10 16:05:53 | 2026-11-15 20:19:50 | `7aa2fa0`, 2026-11-15 20:27:27 Eastern | Late catch-up: outside the 24-hour window. The saved verifier output identifies unsupported or incorrect claims. Do not treat this run as a clean, verified client report. | `CoreWeave_Inc_2026-11-15_20-19-50_123121_EST/verified_report.md` |
| NVIDIA Corp. (NVDA) | 8-K, 0001045810-26-000088 | 2026-11-17 16:20:51 | 2026-11-17 18:44:04 | `c62cdc4`, 2026-11-17 18:47:35 Eastern | Inside the 24-hour window. Both output hooks passed. | `NVDA_2026-11-17_18-41-38_EST/desk_report.md` |
| Dell Technologies Inc. (DELL) | 8-K, 0001571996-26-000050 | 2026-11-24 16:09:13 | 2026-11-25 11:21:43 | `45609ee`, 2026-11-25 10:25:47 Central / 11:25:47 Eastern | Inside the 24-hour window: committed about 19 hours and 17 minutes after EDGAR Accepted time. LSEG price-and-volume data were saved; the worksheet and final-report hooks passed. | `DELL_2026-11-25_10-17-35_CST/desk_report.md` |
| Marvell Technology, Inc. (MRVL) | 8-K, 0001104659-26-133339 | 2026-12-01 16:06:11 | 2026-12-01 17:37:55 | `a01dc10`, 2026-12-01 17:43:04 Eastern | Inside the 24-hour window: committed about 1 hour and 37 minutes after EDGAR Accepted time. The clean run has a filing-sourced share count, LSEG price-and-volume data, and passing worksheet and final-report hooks. | `MRVL_2026-12-01_17-37-05_EST/desk_report.md` |
| Salesforce, Inc. (CRM) | 8-K, 0001108524-26-000258 | 2026-12-02 16:06:37 | 2026-12-03 08:57:27 | `392c6c3`, 2026-12-03 09:08:23 Eastern | Inside the 24-hour window: committed about 17 hours and 2 minutes after EDGAR Accepted time. The verifier marked 17 numeric claims correct, with 0 wrong and 0 unsupported; worksheet and final-report hooks passed. | `CRM_2026-12-03_08-57-24_EST/final_desk_report.md` |


| Marvell Technology, Inc. (MRVL), earlier saved run | 8-K, 0001104659-26-133339 | 2026-12-01 16:06:11 | 2026-12-01 17:26:07 | `6cfaa04`, 2026-12-08 14:37:32 Eastern | Late archival addition; outside 24 hours. It does not replace the qualifying MRVL report. | `MRVL_2026-12-01_17-26-07_EST/desk_report.md` |
| Marvell Technology, Inc. (MRVL), earlier saved run | 8-K, 0001104659-26-133339 | 2026-12-01 16:06:11 | 2026-12-01 17:34:50 | `6cfaa04`, 2026-12-08 14:37:32 Eastern | Late archival addition; outside 24 hours. It does not replace the qualifying MRVL report. | `MRVL_2026-12-01_17-34-50_EST/desk_report.md` |

Commit `6cfaa04` also adds four later worksheets to the already indexed CRWV
run and saves incomplete or intermediate run folders for CRWD, CRWV, DELL, KO,
MRVL, and VRT. These artifacts were first committed on 2026-12-08 at 14:37:32
Eastern. Their folder names or creation times do not establish an earlier
commit, and they are not used as additional qualifying live reports.

The EDGAR Accepted time, not the report run time, starts the 24-hour live-record window.

Under the Monday–Sunday course weeks, Week 4 (November 9–15) was missed:
CRWV was committed late. Week 5 (November 16–22) has NVDA; Week 6
(November 23–29) has DELL; and Week 7 (November 30–December 6) has MRVL
and CRM. The course rule uses the commit timestamp as the record.
