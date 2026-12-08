# Client Views, First Reactions, and LSEG Historical Base Rate

## Live-report reaction table

The desk's worksheet actions are preserved as saved. On 2026-12-08, the team
ran the same LSEG daily-close reader used by the desk. For releases accepted
after the regular session, the table compares that day's close with the next
regular-session close. It does not treat a one-day reaction as a test of the
desk's long-horizon value range.

With LSEG Workspace Desktop open and signed in, run the clean indexed folders
only:

```bash
python3 scripts/hit_rate.py --runs-dir runs/live \
  --run NVDA_2026-11-17_18-41-38_EST \
  --run DELL_2026-11-25_10-17-35_CST \
  --run MRVL_2026-12-01_17-37-05_EST \
  --run CRM_2026-12-03_08-57-24_EST
```

| Ticker | Filing Accepted time (Eastern) | Saved worksheet view | Filing-time LSEG close | First post-filing LSEG close | Result |
|---|---|---|---:|---:|---|
| NVDA | 2026-11-17 16:20:51 | Not computed | 155.46 | 150.96 on 2026-11-18 (-2.89%) | Not computed — no directional view. |
| DELL | 2026-11-24 16:09:13 | Less than price | 295.28 | 297.06 on 2026-11-25 (+0.60%) | Disagreed with the one-day reaction. |
| MRVL | 2026-12-01 16:06:11 | Less than price | 153.67 | 153.92 on 2026-12-02 (+0.16%) | Disagreed with the one-day reaction. |
| CRM | 2026-12-02 16:06:37 | Not computed / Hold | 192.37 | 182.88 on 2026-12-03 (-4.93%) | Not computed — no directional view. |

The two directional live views had **0 agreements out of 2** one-day reactions.
This is not a hit rate for the investment method: the sample is only two
directional observations, it measures a next-session reaction rather than
long-run value, and both views were produced under earlier saved settings.

## Costco historical base rate — LSEG

The course base-rate table uses eight Costco earnings releases before the
Costco run's 2026-09-24 earnings release. The LSEG source is the same daily
price field used by the desk: `TRDPRC_1`.

The eight Accepted times are recorded in `cost_events.csv`. They are the eight
Costco Item 2.02 earnings releases immediately before the 2026-09-24 Costco
release. With LSEG Workspace Desktop open and signed in, the team ran:

```bash
python3 scripts/lseg_event_reactions.py --ticker COST --events cost_events.csv
```

The command prints the last close before and the first close after each filing.
Copy the eight rows below, calculate the absolute reaction for each, and report
the median. Recompute one row by hand from the printed LSEG closes.

| Costco release | EDGAR Accepted time | LSEG close before | LSEG close after | Absolute reaction | Hand check |
|---|---|---:|---:|---:|---|
| 1 | 2024-09-26 16:17:15 Eastern | 876.808152 (2024-09-26) | 861.420434 (2024-09-27) | 1.75% | Recomputed: -1.7550%. |
| 2 | 2024-12-12 16:18:05 Eastern | 961.382243 (2024-12-12) | 962.316011 (2024-12-13) | 0.10% | Recomputed: +0.0971%. |
| 3 | 2025-03-06 16:21:08 Eastern | 998.567609 (2025-03-06) | 937.960229 (2025-03-07) | 6.07% | Recomputed: -6.0694%. |
| 4 | 2025-05-29 16:24:57 Eastern | 981.176180 (2025-05-29) | 1011.757082 (2025-05-30) | 3.12% | Recomputed: +3.1168%. |
| 5 | 2025-09-25 16:16:57 Eastern | 917.534054 (2025-09-25) | 890.921666 (2025-09-26) | 2.90% | Recomputed: -2.9004%. |
| 6 | 2025-12-11 16:22:04 Eastern | 860.311584 (2025-12-11) | 860.301857 (2025-12-12) | 0.00% | Recomputed: -0.0011%. |
| 7 | 2026-03-05 16:19:07 Eastern | 955.721275 (2026-03-05) | 970.826918 (2026-03-06) | 1.58% | Recomputed: +1.5805%. |
| 8 | 2026-05-28 16:17:32 Eastern | 968.006160 (2026-05-28) | 930.188556 (2026-05-29) | 3.91% | Recomputed: -3.9068%. |
| **Median absolute reaction** |  |  |  | **2.33%** | Middle absolute reactions: 1.7550% and 2.9004%; mean = 2.3277%. |

## Limits

- The first post-filing close does not prove or disprove a long-horizon value range.
- The base rate uses the declared LSEG price source and eight identified EDGAR Accepted times.
- The two directional desk observations are too few for a meaningful comparison with the 2.33% Costco historical reaction baseline.

This is a learning exercise, not financial advice.

AI assistance: OpenAI Agents SDK, SEC EDGAR, LSEG Data Library, and Codex. We verified the sources ourselves; the judgments are ours.

Any remaining errors are our own.
