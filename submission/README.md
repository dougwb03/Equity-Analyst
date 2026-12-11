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

- [x] Kole Williams completed an earlier fresh-clone README and UI ready check on 2026-12-08, before later desk changes.
- [x] Alex Lisitsas signed off on the CRM and MRVL audit tables on 2026-12-08. The tables preserve two disclosed Missing-evidence items rather than hiding them.
- [x] The Week 5 parts-alone versus joined-desk table is in `checkpoint_4/join_evaluation.md` and summarized in the product manual.
- [x] The live-record table lists EDGAR Accepted times, commit times, report paths, and inside-window status.
- [x] The manual documents the desk’s evidence limits and does not claim predictive validation.
- [x] The hit-rate and historical base-rate tables use current LSEG event-close calculations. The manual states their small-sample and one-day-reaction limits; it does not claim predictive accuracy.
- [x] Each member confirmed their own role paragraph.
- [x] Alex Lisitsas ran TOL from a fresh clone using VS Code on his Windows machine on 2026-12-09. The UI produced a report without help. The README Windows UI command is `& .\.venv\Scripts\python.exe -m streamlit run app.py`; the check is recorded in `checkpoint_4/audits.md`.
- [ ] Confirm any required four audit tables and adoption evidence against the professor's original specification. The saved audit file contains two human audit tables; no separate adoption record was found.
- [ ] Confirm whether a push within 24 hours is required. The saved record establishes commit timestamps, but not independent historical push timestamps.
- [ ] If a ready check must cover the final snapshot, repeat it: both recorded human checks predate later changes.
- [ ] Upload the frozen `Project_Ledger.md` to Brightspace.

## Submission steps

1. Verify the four permanent links in `Project_Ledger.md` open the intended
   frozen snapshot. The ledger commit can follow the snapshot it links to.
2. If the desk changes after the ready check, assess whether it must be
   repeated and update the ledger links for the final snapshot.
3. Confirm the Session 13 order. All three members confirmed their own role paragraphs.
4. Upload only `Project_Ledger.md` in Brightspace → Project, then reopen the
   submitted file and check its links.

## Do not do these things

- Do not upload the full repository or a ZIP file to Brightspace.
- Do not use a moving GitHub `main` link. Use the permanent links in the ledger.
- Do not stage `.env`, credentials, or a broad folder with `git add .`.
- Do not mark an audit correct before a person checks the saved filing line and period.

This is a learning exercise, not financial advice.

AI assistance: The team used model-provider tools and Codex for drafting, analysis and development. SEC EDGAR, LSEG and Federal Reserve data via ALFRED supplied evidence. Automated checks and documented human audits cover defined samples; they do not establish that every claim has been checked by a person. The judgments are ours.

Any remaining errors are our own.
