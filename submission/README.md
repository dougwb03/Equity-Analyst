# Final project submission package

This folder prepares the single Brightspace upload required for the FIN 67110
project. The final upload is **one Markdown file**, not this entire folder and
not a ZIP file.

## File to upload

Upload `Project_Ledger.md` to Brightspace → **Project**.
It must contain permanent GitHub links to the frozen project snapshot.

## Current project locations

| Required part | Repository location | Final condition |
|---|---|---|
| Desk | repository root and `README.md` | Fresh-clone runner completes the ready check without help. |
| Live record | `runs/live/README.md` and saved live-run folders | At least three qualifying Weeks 4–7 runs are inside their 24-hour windows. |
| Audits | `checkpoint_4/audits.md` | Two own-live-report audits have completed human marks and error/missing counts. |
| Product manual | `checkpoint_4/product_manual.md` | All required tables are complete and every claim matches saved evidence. |

## Submission status

- [ ] Kole Williams completed a fresh-clone README and UI ready check on 2026-12-08, before later desk changes. The command, date, runner, help status, and result are at the top of `checkpoint_4/audits.md`; a check of the updated snapshot remains to be done.
- [x] Alex Lisitsas signed off on the CRM and MRVL audit tables on 2026-12-08. The tables preserve two disclosed Missing-evidence items rather than hiding them.
- [x] The Week 5 parts-alone versus joined-desk table is in `checkpoint_4/join_evaluation.md` and summarized in the product manual.
- [x] The live-record table lists EDGAR Accepted times, commit times, report paths, and inside-window status.
- [x] The manual documents the desk’s evidence limits and does not claim predictive validation.
- [x] The hit-rate and historical base-rate tables use current LSEG event-close calculations. The manual states their small-sample and one-day-reaction limits; it does not claim predictive accuracy.
- [ ] Confirm the updated snapshot with a fresh-clone ready check and confirm each member wrote or approved their own role paragraph.
- [ ] Upload the frozen `Project_Ledger.md` to Brightspace.

## Friday submission steps

1. Commit and push the completed desk, live record, audits, and product manual. Copy that commit hash; call it `PROJECT_SNAPSHOT_SHA`.
2. Replace every `PROJECT_SNAPSHOT_SHA` placeholder in `Project_Ledger.md` with that exact hash. Confirm that the four resulting GitHub links open and show the expected files.
3. Commit and push the completed ledger. The ledger may be committed after the snapshot because its links intentionally freeze the earlier snapshot.
4. In Brightspace, open **Project** → **Submit Assignment** → upload only `Project_Ledger.md` → **Submit**.
5. Reopen the submitted file in Brightspace and click all four links. Keep the confirmation receipt or screenshot.

## Do not do these things

- Do not upload the full repository or a ZIP file to Brightspace.
- Do not use a moving GitHub `main` link. Use the permanent links in the ledger.
- Do not stage `.env`, credentials, or a broad folder with `git add .`.
- Do not mark an audit correct before a person checks the saved filing line and period.

This is a learning exercise, not financial advice.

AI assistance: OpenAI Agents SDK, SEC EDGAR, LSEG Data Library, and Codex. We verified the sources ourselves; the judgments are ours.

Any remaining errors are our own.
