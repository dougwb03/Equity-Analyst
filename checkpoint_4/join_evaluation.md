# Week 5 Join Evaluation — MRVL Saved Packet

## Method

This table compares the saved parts alone in the qualifying MRVL live run
(`verified_report.md` plus `worksheet_2026-12-01_17-37-55.md`) with the joined
`desk_report.md` from the same saved filing packet. The pipeline join should
preserve the parts' values and add one guarded final report.

**Result: no audited core value changed.** The joined desk preserved the
financial values and worksheet action. It added the combined client report,
peer/guidance context, and pipeline timing.

| Claim | Parts alone | Joined desk | Filing / calculation evidence | Result |
|---|---|---|---|---|
| Filing inventory | 10-K `0001835632-26-000011`; 10-Q `0001835632-26-000034`; 8-K `0001104659-26-133339`. | Same inventory on report line 1. | Saved packet. | Same |
| Q3 net revenue | $3.155B, +52% Y/Y. | $3.155B, +52% Y/Y. | Exhibit 99.1:L11. | Same |
| Q3 gross margin | 52.8% GAAP; 58.4% non-GAAP. | 52.8% GAAP; 58.4% non-GAAP. | Exhibit 99.1:L13. | Same |
| Annual revenue | 8,194,600,000. | 8,194,600,000. | SEC fact, FY ended 2026-01-31. | Same |
| Annual operating income | 1,322,900,000. | 1,322,900,000. | SEC fact, FY ended 2026-01-31. | Same |
| Annual cash from operations | 1,750,500,000. | 1,750,500,000. | SEC fact, FY ended 2026-01-31. | Same |
| Annual capital spending | 354,100,000. | 354,100,000. | SEC fact, FY ended 2026-01-31. | Same |
| Revenue growth | 42.09%. | 42.09%. | `(8,194,600,000 − 5,767,300,000) / 5,767,300,000`. | Same |
| Operating margin | 16.14%. | 16.14%. | `1,322,900,000 / 8,194,600,000`. | Same |
| Owner cash flow | 2,664,000,000. | 2,664,000,000. | The printed arithmetic uses $348.0 million depreciation; 10-K:L4028–L4029 reports $348.6 million. | Same joined value; original input and result wrong. |
| Share count | 878,200,000. | 878,200,000. | 10-Q:L1481–L1483. | Same |
| Filing-time price | 153.67 on 2026-12-01. | 153.67 on 2026-12-01. | Saved LSEG `market_data.json`, MRVL.O. | Same |
| Low value per share | 12.1339. | 12.1339. | The same formula with the filing's depreciation gives 12.1366. | Same joined value; original value wrong. |
| Final client action | Sell: 12.1339 is below 153.67. | Reproduced unchanged in final client decision. | Saved worksheet and LSEG close. | Same |
| Data Center 75% statement | Present in team report. | Present in desk report. | Support is Exhibit 99.1:L25–L27; original source pointer L15 is wrong. | Same claim; source pointer missing |

## What the join changed

The join did not change an audited numerical value or recommendation. The
2026-12-09 recheck found two errors in the original worksheet, described in
the audit; the join preserved those errors rather than correcting them. It made
the sequence reproducible: the agent team writes saved evidence, the worksheet
reads that evidence, the hooks guard outputs, and the final report combines the
verified team report with the worksheet action and later context modules.

This is a learning exercise, not financial advice.

AI assistance: OpenAI Agents SDK, SEC EDGAR, LSEG Data Library, and Codex. We verified the sources ourselves; the judgments are ours.

Any remaining errors are our own.
