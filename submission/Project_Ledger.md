# Project — Team Ledger (Douglas Buckeridge, Alex Lisitsas, Kole Williams)

1. Desk: <https://github.com/dougwb03/Equity-Analyst/tree/bcdbb27707562b99b1f5f995fbe571654e959819>
2. Live record: <https://github.com/dougwb03/Equity-Analyst/tree/bcdbb27707562b99b1f5f995fbe571654e959819/runs/live>
3. Audits: <https://github.com/dougwb03/Equity-Analyst/blob/bcdbb27707562b99b1f5f995fbe571654e959819/checkpoint_4/audits.md>
4. Product manual: <https://github.com/dougwb03/Equity-Analyst/blob/bcdbb27707562b99b1f5f995fbe571654e959819/checkpoint_4/product_manual.md>

   The worksheet uses a source-checked owner-earnings approximation when the component bridge is incomplete. It assumes no net new borrowing; it is not conventional FCFE. Low, base and high estimates use stated growth and discount assumptions. The hook checks sources, arithmetic and decision rules.

   Saved-evidence replay: KO $24.25 / $35.22 / $54.43 (Hold, bridge limit); LULU $65.54 / $88.63 / $129.58 (Hold); ADBE $211.51 / $286.56 / $418.39 (Hold); SNOW not computed (Hold, data limit); NVDA $78.11 / $105.73 / $145.30 (Hold); CRWD not computed (Hold, data limit). All six passed the hook. Prices and detailed limits are in the manual.

   Regression results: 30 hook, 34 worksheet, 19 forecast, 6 component, 4 scenario, 4 balance, 7 market reader, 6 decision synthesis, 6 dashboard, 5 summary and 4 strategy tests passed. Buy and Sell were also tested with hypothetical inputs. Limits include refinancing and dilution assumptions, terminal-value sensitivity, narrow trailing-period extraction, and unresolved convertible debt and financial-industry treatment.
5. We presented in Session 13.


This is a learning exercise, not financial advice.

AI assistance: OpenAI Agents SDK, SEC EDGAR, LSEG Data Library, and Codex. We verified the sources ourselves; the judgments are ours.

Any remaining errors are our own.
