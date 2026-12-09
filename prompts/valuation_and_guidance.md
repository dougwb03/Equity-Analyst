# Prompt: Improve valuation and guidance analysis

Work in this repository. Inspect the current implementation, saved runs, tests, README, product manual, and applicable project instructions before changing code. Implement and verify the changes below. Do not stop at a plan.

## Objective

Help an absolute-value investor assess the business, its intrinsic value, and the next decision. Produce company-specific analysis that is financially coherent, easy to read, and supported by the company's filings and statements.

## Current problem

The production worksheet in `skills/filing-valuation-worksheet/scripts/worksheet.py` capitalizes a historical cash-flow anchor at fixed rates. It does not explicitly forecast growth, reinvestment, dilution, or net cash and debt. `scripts/forecast_valuation.py` contains a tested forecast calculator, but it is **not connected** to the production worksheet or recommendation. Inspect its assumptions and arithmetic before using or changing it.

In the saved SNOW diagnostic run at `runs/SNOW_2026-12-08_14-24-15_EST/`, the desk reported a $52.42 low value and a $62.90 mid value against a $298.75 filing-time close, and issued Sell. The external analyst snapshot said strong buy. These differences require investigation; they do not by themselves prove which view is correct. The guidance section preserves the outlook but is too text heavy. The full run also took about 10 minutes.

## Valuation

1. Trace each existing input from the filing through extraction, calculations, the evidence hook, recommendation, and UI. Fix incorrect units, periods, share counts, missing balance-sheet items, and accounting classifications at their source. Do not treat unknown values as zero.
2. Implement an appropriate, reproducible forward-looking valuation using company-specific financials and guidance. Forecast operating performance and cash flow, growth, and reinvestment. Account for cash, investments, debt, and dilution on a consistent basis. Explain how each input is derived and cite its filing or clearly label it as an assumption. Handle companies with losses, unusual cash flows, missing data, different business models, and material stock-based compensation.
3. Keep enterprise and equity approaches internally consistent. Do not add net cash to a cash-flow stream that already includes returns on that cash, double-count financing costs, or count the same dilution twice. Distinguish GAAP, non-GAAP, and adjusted measures. Do not equate an adjusted free-cash-flow margin with an unlevered operating cash-flow margin without a supported reconciliation.
4. Provide a clear base case and useful downside and upside sensitivities. Show the material assumptions, valuation bridge, per-share calculation, and which assumptions most affect the result. Explain what the market price implies where that calculation is supportable. A wide range or `not computed` is acceptable when the evidence does not support a narrower answer.
5. Do not tune the model to the share price or force agreement with analyst consensus. Investigate large differences and explain the business and assumptions that drive them. Analyst consensus is a separately sourced, dated comparison, not proof of value or a substitute for an independent decision.
6. Review Buy, Hold, and Sell rules so the recommendation follows the valuation, margin of safety, business risks, and evidence limits. Do not convert missing evidence into a confident action. Make the client-facing decision and the discussion consistent throughout the report and UI.
7. Extend the verifier and evidence hook to check the new inputs and arithmetic independently. Preserve the existing checks; do not bypass them or allow unsupported model-generated figures. Add meaningful tests for accounting, negative and missing inputs, growth, reinvestment, net cash and debt, dilution, terminal value, and sensitivity to assumptions.

## Guidance monitor and business discussion

1. Replace long blocks of release text with a concise, scannable section. Lead with the investment takeaway, then show the most relevant guidance metrics in a compact table: metric, period, current range or target, prior target when comparable, change, and source. Preserve units and GAAP or non-GAAP labels.
2. Select short, company-specific management quotes that explain material business drivers, decisions, planned actions, or risks. Attribute each quote to the named speaker and role **only when the saved source establishes them**. Link or cite the exact saved source and location. Do not invent a speaker, change a quote, or describe a general company statement as a personal quote.
3. Add a clear investor monitor: what to watch, why it matters for revenue, margins, cash flow, reinvestment, dilution, or valuation, and the next reported metric or management decision that would strengthen or weaken the thesis. Use the company’s actual disclosed periods and targets; do not invent thresholds.
4. Compare prior guidance and reported results only when metric, period, units, and accounting basis match. Distinguish an actual raise or cut from an update, and distinguish management guidance from analyst consensus. Say when a comparison or quote is not established.
5. Keep the discussion focused on the business and decisions management has made or plans to make. Connect each major claim to financial evidence and an investor implication. Avoid generic prose, repeated disclaimers, and large unedited excerpts. Keep detailed source material accessible in the saved run.

## Verification and delivery

- Run the relevant unit and integration tests, including the worksheet, verifier, guidance monitor, desk, and UI tests. Add regression tests for each meaningful defect found.
- Run the desk on SNOW through the normal pipeline and inspect the complete report and client brief. Report the filing-time price, valuation range, decision, key assumptions, guidance takeaway, citations, runtime, and any failed or unavailable step. Explain differences from the prior run. Check that the outputs and the hook agree.
- Test at least one issuer with a different financial profile and one missing-data or loss-making case. Verify that the desk does not force unsupported inputs or recommendations.
- Update the README and product manual to describe the method, assumptions, limitations, and how to run it. Keep historical live reports, audit marks, commit timestamps, and past conclusions intact. Do not claim a ready check or human review occurred unless the evidence establishes it.
- Summarize what changed, what passed, what did not work, and what remains uncertain. Do not claim the project is submission-ready if a required check remains incomplete.
