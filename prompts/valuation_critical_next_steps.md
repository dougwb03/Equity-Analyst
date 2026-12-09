# Critical valuation continuation prompt

## Stop condition: the current valuation is not acceptable

**The current valuation is not acceptable for investment decisions. It needs substantial work before the desk can present it as a credible estimate of intrinsic value. Do not describe it as resolved, reliable, validated, or ready for investors just because the code runs or the verifier passes.** The verifier checks evidence links and arithmetic. It does not establish that the financial inputs, accounting treatment, forecast, discount rate, capital structure, or assumptions are economically sound.

Continue the valuation work in this repository. Do not stop at a plan. Inspect the current code, saved runs, tests, README, product manual, and repository instructions before editing. Preserve the frozen submission ledger, historical live reports, audit marks, and commit timestamps. Do not commit or push unless separately instructed.

The overall report is already looking good. Resolve the valuation problem first. Make only focused report-layout changes after the valuation method is financially defensible.

## Why substantial work is required

- The previous SNOW worksheet produced `$52.42` low and `$62.90` mid against a historical filing-time close of `$298.75`. That result was not a credible supported value. The earlier run issued Sell and differed from an external analyst snapshot. Neither the market price nor analyst consensus proves the correct value. Investigate the model and evidence; do not tune it to either.
- A later SNOW diagnostic did not compute a forecast because the selected annual filing data did not establish current and short-term debt, and the convertible notes need a proper settlement and dilution treatment. The selected 10-Q was filed after the earnings release. It cannot silently supply information for a valuation dated at the earlier release.
- A KO diagnostic using the historical pre-release close of `$92.70` produced low `$15.16`, base `$21.62`, and high `$32.57`, with Sell. The hook passed. The base case implied a pre-incremental-reinvestment operating cash-flow margin of about `67.80%` to reach the reference price. This is a serious reasonableness failure that needs investigation. Do not call the model acceptable because the arithmetic reproduces.
- A share-count look-ahead issue was found: SNOW's selected earnings 8-K was accepted on December 2, 2026, but a selected 10-Q was accepted on December 4, 2026. That later 10-Q's `356,200,000` shares must not be used as if known at the release. The eligible older 10-K cover count was `345,700,000`. New filing-cutoff checks were added, but the complete desk must also be audited for later-filed information in agent inputs, filing packets, reports, recommendation, and UI.
- The numeric forecast still does not use management guidance. Balance-sheet items, required operating cash, long-term investments, reinvestment, working capital, stock compensation, taxes, and the terminal value need more rigorous treatment. The current fixed assumptions are not established as company-specific or financially appropriate.

## Current implementation and known changes

Inspect current code rather than assuming this list is complete or that each change is correct.

- `scripts/forecast_valuation.py` is connected to `skills/filing-valuation-worksheet/scripts/worksheet.py` through `worksheet_settings.json` and the `forecast_dcf` method.
- The forecast creates downside, base, and upside scenarios from annual filing facts and configured tax, reinvestment, discount, terminal-growth, and growth assumptions. The assumptions currently include a `10%` discount rate, `2.5%` terminal growth, `21%` tax, `50%` incremental-revenue reinvestment, `40%` growth cap, and a five-year forecast. These require investigation and justification, not automatic acceptance.
- The forecast subtracts net debt and uses a dilution proxy. Earlier behavior added back stock-based compensation and applied a perpetual `2%` dilution floor. Current filing-forecast behavior retains GAAP equity-compensation expense in operating income and sets extra modeled dilution to zero to avoid charging future compensation twice. This is a convention, not proof that dilution is zero. Outstanding awards and options are not fully valued. Resolve the treatment from first principles and do not both expense the same future compensation and count the same dilution twice.
- A separate short-term-investments mapping now uses balance-sheet tags supported as distinct short-term investment rows. It rejects a potentially overlapping aggregate available-for-sale securities tag. Long-term investments and required operating cash are not yet resolved in the valuation bridge.
- The worksheet extracts share counts from eligible filing text and blocks some later-filed data. Annual fact accessions are checked against selected filings. The verifier independently checks parts of these rules. Audit the whole end-to-end data path and correct remaining timing gaps.
- A reverse-price check reports the cash-flow margin implied by a reference market price. This is diagnostic only. Do not use it to tune the forecast to the price.
- A pure `convertible_settlement_scenarios` function exists. Its cash and share paths are simplified bounds. It is not a complete SNOW convertible-note model and is not yet integrated into the SNOW worksheet.
- Missing required debt or other inputs should remain unknown and result in an explicit not-computed/data-limit state, not silently become zero. A Hold caused by missing evidence must be labeled as a data limit, not as an affirmative investment judgment.
- The source and saved output references include `runs/SNOW_2026-12-08_14-55-30_EST/` and a later run folder `runs/SNOW_2026-12-08_17-31-59_EST/`. Check whether session `83734` finished and inspect its actual saved artifacts before relying on it. A run that began before subsequent code edits does not validate the latest code. Do not overwrite these historical runs.
- Existing tests previously passed: `131` tests under `scripts`, `38` worksheet tests, and `23` hook tests. These results cover the code as of the last recorded test run only. Rerun relevant tests after changes. A passing test suite is necessary but not sufficient for economic validity.

## Required work

### 1. Trace inputs and fix source-level defects

Trace each valuation input from its filing and exact period through extraction, normalization, calculations, evidence hook, recommendation, report, and UI. Record source accession, accepted time, period end, units, accounting basis, and transformations. Fix defects where they originate.

Use date-aligned financial statements. Do not combine balance-sheet components from different reporting dates. Do not use filing facts or share counts accepted after the selected information cutoff. Define that cutoff clearly and apply it throughout the agent team and user-facing report, not only inside the worksheet. If a required input cannot be established, show it as missing and do not compute a false-precision value.

Review cash, short-term and long-term investments, restricted cash, operating cash needs, current and long-term debt, leases where material, convertibles, preferred claims, options, awards, repurchases, and basic/diluted shares. Check whether assets overlap before adding them to equity value.

### 2. Rebuild and justify the forward valuation

Inspect the assumptions and arithmetic in `scripts/forecast_valuation.py`. Establish whether the model should use enterprise value with unlevered free cash flow discounted at WACC, or equity value with cash flow to equity discounted at cost of equity. Keep operating cash flow, financing cost, debt, cash, and shares consistent with the selected approach. Do not double-count interest, net cash, equity compensation, or dilution.

Build company-specific scenarios from supported historical financials and guidance. Separate revenue growth, operating margins, cash taxes, depreciation and amortization, capital spending, working capital, and other reinvestment. Distinguish maintenance from growth investment only when evidence supports it. Do not assume that all capital spending is maintenance and then deduct an unsupported growth-reinvestment proxy. Do not equate adjusted free-cash-flow margin with unlevered operating cash-flow margin without a supported reconciliation.

Use management guidance as an input only when metric, period, units, and accounting basis are clear. Compare old and new guidance only when those dimensions match. Show which forecast inputs come from guidance, reported financials, normalized history, and explicit assumptions. Explain why each assumption fits the issuer and its business model. Handle losses, unusual cash flows, negative working capital, changing margins, material stock compensation, and missing or inconsistent data.

Build transparent downside, base, and upside cases. Show the operating forecast, reinvestment, discounting, terminal value, cash/debt bridge, claims and dilution, and per-share calculation. Include sensitivity to the assumptions that drive value. Check terminal value share and stability. Show what the reference price would require in growth, margin, reinvestment, or discount-rate terms when supportable. This is an independent valuation, not a price-fitting exercise.

### 3. Resolve equity compensation and dilution

Investigate how the chosen valuation handles GAAP stock-based compensation, new awards, vesting, employee exercise, taxes, repurchases, net share settlement, and reported share-count changes. State whether each effect is included as an operating expense, a claim on equity, or a share-count change. Avoid both omission and double counting. A zero incremental dilution input must not be presented as zero expected dilution unless evidence supports that conclusion.

### 4. Model SNOW convertibles correctly

Use only data that was available by the valuation cutoff. Identify note principal, maturity, conversion rate and price, settlement choices, cash settlement, share settlement, capped calls, and any related cash or share effects from the filings. Model the cash and share cases using the actual settlement terms and avoid subtracting principal and counting the same converted claim as dilution. Do not infer gross conversion shares from company-reported non-GAAP EPS dilution without checking the definitions and capped-call treatment.

If the available documents do not support a defensible range, report the equity value as not computed or show clearly separated conditional cases with their required assumptions. Do not hide the limitation inside a single per-share number.

### 5. Make decision rules match evidence and value

Review Buy, Hold, and Sell rules for margin of safety, scenario range, business risks, valuation uncertainty, and evidence quality. Recommendations must follow the displayed valuation and business analysis. Do not issue a confident action from missing inputs. The report, client brief, recommendation, and UI must use the same decision and explain it consistently. Keep analyst consensus separately sourced and dated; it is context only.

### 6. Strengthen independent verification

Extend the verifier and evidence hook. Verify source dates, accessions, periods, units, accounting classifications, key derived inputs, forecast rows, debt and cash bridge, share/dilution treatment, terminal value, scenario arithmetic, per-share calculation, reverse-price calculations, and decision logic independently. Keep current checks. Do not simply call the production calculator to verify itself. Add regression tests for real discovered defects and meaningful cases: negative or missing inputs, stale and post-cutoff filings, date-misaligned balance sheets, growth, reinvestment, cash overlap, debt, convertibles, dilution, terminal assumptions, sensitivities, and losses.

### 7. Verify representative issuers and complete reports

After changes, run the relevant tests for the forecast, worksheet, verifier, guidance monitor, desk, and UI. Then run the full desk on SNOW through the normal pipeline. Inspect the complete report and client brief, and confirm the hook, report, decision, and UI agree. Record the filing-time reference price, valuation range or not-computed reason, recommendation, major assumptions, guidance takeaway, source citations, runtime, and every failed or unavailable step. Explain differences from previous SNOW runs and identify any run that used older code.

Also test at least:

- One issuer with a different financial profile from SNOW.
- One loss-making issuer or a case with important missing data.

Confirm that the desk does not invent, default, or confidently recommend when evidence is insufficient. Do not claim an end-to-end check passed unless the full run and output establish it. If a model provider or network fails, report the exact failure and preserve the evidence. Do not let a long-running process imply success.

## Guidance monitor and business discussion

Keep the guidance monitor concise and scannable. Lead with the company-specific investment takeaway. Show relevant metrics in a compact table with metric, period, current target or range, comparable prior target, change, units/accounting basis, and exact source. Select short quotes that show a material driver, decision, planned action, or risk. Attribute a speaker and role only when the saved source establishes them. Link the saved source and location. Do not invent or silently rewrite quotes.

For each monitor item, state what the investor should watch, why it matters to revenue, margins, cash flow, reinvestment, dilution, or valuation, and which next reported metric or management decision would strengthen or weaken the thesis. Use disclosed periods and thresholds only. Distinguish management guidance from analyst expectations and a true raise or cut from an update. Say when evidence does not establish a comparison or quotation.

Connect each major business claim to reported financial evidence and an investor implication. Keep detailed source material available in the saved run, without placing large unedited excerpts in the client-facing report.

## Documentation and final handoff

Update README and product manual only after the method is supportable. Describe the valuation approach, assumptions, source cutoffs, limitations, scenario and recommendation logic, and run command accurately. Keep historical reports, audit tables and marks, live-record commits, and prior conclusions intact. Do not claim a ready check or human review unless the evidence establishes it.

At completion, report:

1. What changed and where.
2. What tests passed and their exact counts.
3. Which complete desk runs were performed, on which code version, and their actual results.
4. Why the valuation is now more defensible, with source-based evidence and remaining uncertainty.
5. What failed, did not run, remains not computed, or remains uncertain.

**Do not call the valuation acceptable or the work submission-ready while a material reasonableness failure, unsupported assumption, look-ahead issue, or required end-to-end verification remains unresolved.**
