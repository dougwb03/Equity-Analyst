# Client Views, First Reactions, and LSEG Historical Base Rate

## Live-report reaction table

The four saved live runs are ready for an LSEG reaction check. The desk's
worksheet actions are preserved as saved. The table below intentionally leaves
the post-filing reaction blank until LSEG Workspace Desktop is open and the
same LSEG daily-close reader can fetch the next regular-session close.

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
| NVDA | 2026-11-17 16:20:51 | Not computed | 155.46 | Pending LSEG run | Not computed — no direction. |
| DELL | 2026-11-24 16:09:13 | Less than price | 295.28 | Pending LSEG run | Pending. |
| MRVL | 2026-12-01 16:06:11 | Less than price | 153.67 | Pending LSEG run | Pending. |
| CRM | 2026-12-02 16:06:37 | Not computed / Hold | 192.37 | Pending LSEG run | Not computed — no direction. |

No hit rate is claimed until the LSEG first-post-filing closes are saved.
Two directional views are not enough to support a performance conclusion.

## Costco historical base rate — LSEG

The course base-rate table uses eight Costco earnings releases before the
Costco run's 2026-09-24 earnings release. The LSEG source is the same daily
price field used by the desk: `TRDPRC_1`.

Create a local CSV named `cost_events.csv` with one column named
`accepted_time_eastern` and eight EDGAR index Accepted times. Then, with LSEG
Workspace Desktop open and signed in, run:

```bash
python3 scripts/lseg_event_reactions.py --ticker COST --events cost_events.csv
```

The command prints the last close before and the first close after each filing.
Copy the eight rows below, calculate the absolute reaction for each, and report
the median. Recompute one row by hand from the printed LSEG closes.

| Costco release | EDGAR Accepted time | LSEG close before | LSEG close after | Absolute reaction | Hand check |
|---|---|---:|---:|---:|---|
| 1 | Pending EDGAR index time | Pending | Pending | Pending | Pending |
| 2 | Pending EDGAR index time | Pending | Pending | Pending | Pending |
| 3 | Pending EDGAR index time | Pending | Pending | Pending | Pending |
| 4 | Pending EDGAR index time | Pending | Pending | Pending | Pending |
| 5 | Pending EDGAR index time | Pending | Pending | Pending | Pending |
| 6 | Pending EDGAR index time | Pending | Pending | Pending | Pending |
| 7 | Pending EDGAR index time | Pending | Pending | Pending | Pending |
| 8 | Pending EDGAR index time | Pending | Pending | Pending | Pending |
| **Median absolute reaction** |  |  |  | **Pending LSEG calculation** | Pending |

## Limits

- The first post-filing close does not prove or disprove a long-horizon value range.
- The base rate must use the declared LSEG price source and eight identified filing times.
- No comparison between desk views and the base rate is made before this table is complete.

This is a learning exercise, not financial advice.

AI assistance: OpenAI Agents SDK, SEC EDGAR, LSEG Data Library, and Codex. We verified the sources ourselves; the judgments are ours.

Any remaining errors are our own.
