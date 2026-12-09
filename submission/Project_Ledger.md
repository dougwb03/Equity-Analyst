# Project — Team Ledger (Douglas Buckeridge, Alex Lisitsas, Kole Williams)

1. Desk: https://github.com/dougwb03/Equity-Analyst/tree/87d1a42d95a008c619cb84865bc1bde840abcf10
2. Live record: https://github.com/dougwb03/Equity-Analyst/tree/87d1a42d95a008c619cb84865bc1bde840abcf10/runs/live
3. Audits: https://github.com/dougwb03/Equity-Analyst/blob/87d1a42d95a008c619cb84865bc1bde840abcf10/checkpoint_4/audits.md
4. Product manual: https://github.com/dougwb03/Equity-Analyst/blob/87d1a42d95a008c619cb84865bc1bde840abcf10/checkpoint_4/product_manual.md
5. We presented in Session 13.

The linked snapshot is the stable recovery checkpoint. It restores one semantic review request, retains the numeric checks, and discloses an unavailable semantic review rather than treating it as completed. A completed model review can still identify unresolved issues and is not proof that every claim is supported. See the [valuation implementation review](https://github.com/dougwb03/Equity-Analyst/blob/87d1a42d95a008c619cb84865bc1bde840abcf10/submission/valuation_implementation_review.md).

The full SNOW desk run saved locally at `runs/SNOW_2026-12-08_22-56-19_EST/` completed with the worksheet and final report hooks passing. Its numeric record shows 16 correct, 0 wrong, and 0 unsupported marks; the semantic model review completed. The worksheet action remains Hold because the filing-supported valuation inputs are insufficient. Independent semantic checks on saved SNOW and KO reports completed and raised evidence concerns.

The regression suites passed 183 script tests, 39 worksheet tests, 25 hook tests, and 26 spinoff tests. A Streamlit AppTest opened the new report and brief without exceptions; this was not a browser or fresh-clone ready check. The report still contains an empty Main risk label and malformed citation shorthand. The valuation model remains unvalidated and is not submission-ready. No new human audit is claimed.

This is a learning exercise, not financial advice.

AI assistance: OpenAI Agents SDK, SEC EDGAR, LSEG Data Library, and Codex. We verified the sources ourselves; the judgments are ours.

Any remaining errors are our own.
