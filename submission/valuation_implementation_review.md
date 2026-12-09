# Valuation implementation review

This is a code and saved-data review, not a validation of a share value or a new human audit. The forecast remains illustrative. The worksheet retains Hold when the method or data do not support an independent Buy or Sell.

The forecast starts with annual revenue, operating income, depreciation, capital spending, and an assumed cash tax rate. It forecasts revenue growth, applies an assumed operating cash margin and incremental reinvestment rate, discounts the projected cash flows and terminal value, then adds cash and eligible short-term investments, subtracts identified debt, and divides by filing-sourced shares. Its rates, growth fade, and maintenance-capital and reinvestment assumptions are settings, not management guidance. Outstanding awards, convertible settlement, operating cash needs, and some non-operating assets and liabilities remain unresolved. These assumptions and the equity bridge have not been financially validated.

The implementation now checks that annual operating inputs share one fiscal period and that prior revenue covers the consecutive annual period. It refuses incomplete debt, potentially overlapping investment balances, convertible debt without a settlement model, nonpositive operating cash-flow proxies without a recovery model, and equity-method investments without a separately sourced value. It reports the equity-method limit even when another input is missing. Downside and upside growth scenarios remain ordered when revenue has declined.

For the saved SNOW facts from 10-K accession 0001640147-26-000008, annual operating income was -1,435,165,000, depreciation was 220,443,000, and capital spending was 101,628,000. The forecast's operating-income-based proxy is -1,316,350,000 before a tax charge on positive operating income. This is distinct from the cash-from-operations-minus-capital-spending proxy of 1,120,314,000. The forecast is not computed because current and short-term debt components are missing, convertible settlement requires a model, the operating proxy is nonpositive, and equity-method investments require separate valuation. Missing components are not assumed to be zero.

For the saved KO facts from 10-K accession 0001628280-26-010047, the equity-method investment balance is 20,235,000,000. Its carrying value is not a sourced fair value, and operating income excludes equity-method earnings. The forecast therefore remains not computed for that saved packet.

The tests check arithmetic, terminal dilution, missing inputs, period mismatch, negative-growth scenario labels, equity-method limits, and the Hold safeguard. They do not establish that the scenario settings are appropriate for a particular issuer or that the model produces a validated valuation.

## December 9, 2026 valuation checkpoint

This section records the later implementation and verification. The earlier
review above remains a historical record. It is not a human audit, a fresh-clone
ready check, or evidence that any intrinsic value is financially validated.

The normal `forecast_dcf` worksheet path can construct component scenarios
from eligible annual facts and, when the release supplies a comparable
nine-month GAAP income statement, a blend of annual and interim growth and
margin. The existing component calculator forecasts unlevered operating cash
flow, including capital spending and incremental working capital, and uses a
terminal reinvestment assumption. It bridges cash, identified debt, and, when
supported by the filing, separately valued public and residual equity-method
holdings. The worksheet identifies assumptions, source limitations, implied
price differences and a discount-rate sensitivity. The independent worksheet
hook checks eligible sources, scenario inputs and arithmetic. The final report
copies the checked valuation into its existing Valuation Insights section;
the client brief shows the range or the missing-input reason. The Hold
safeguard remains in force for these unvalidated forecasts.

The 2026-12-09 ordinary desk runs for KO, LULU and SNOW completed their agent
team, single-call semantic review, worksheet hook and final-report hook.
Market data and the existing add-ons also completed. After the pipelines ran,
the deterministic worksheet and report display were regenerated from the saved
artifacts to include the final presentation and missing-input corrections; no
additional provider call was made. The saved pipeline stage times total about
159 seconds for KO, 154 seconds for LULU and 153 seconds for SNOW; these are
sums of rounded stage timings, not independently measured wall-clock times.

| Run | Filing-time close | Worksheet valuation and decision | Material limit |
|---|---:|---|---|
| KO | $92.70 on 2026-10-26 | Illustrative low $24.25, base $35.22, high $54.43; Hold | The 9% and 11% discount-rate sensitivities are $40.44 and $31.22, respectively; terminal value is 69.03% of base enterprise value. Discount rates and other assumptions are not validated as company-specific. The model omits contingent tax exposures and outstanding awards and uses dated investment values. The range is not a price target or support for Sell. |
| LULU | $96.12 on 2026-12-08 | Not computed; Hold is a data limit | Annual cash, investments and debt components are not all mapped. The release cash amount is not combined with a balance sheet from another date. One financial narrative insight was withheld by the source gate. |
| SNOW | $298.75 on 2026-12-02 | Not computed; Hold is a data limit | Current and short-term debt are missing; convertible settlement and dilution, an operating recovery, and equity-method investments require further evidence or modeling. Later-filed statements cannot be used at the release cutoff. |

The linked saved reports, worksheets, client briefs and verification records
are non-live test artifacts. Their provider inputs and evidence are preserved
in their run folders; they do not change the historical live record or audits.
The KO peer P/E premium and LULU discount do not by themselves establish
mispricing; SNOW's trailing P/E comparison was not established. Analyst
consensus is context only. Arithmetic and semantic checks do not validate the
financial assumptions or establish a human audit.

After the last functional changes, `python3 -m unittest discover` passed:
191 tests in `scripts`, 27 in `.codex/hooks`, 39 in
`skills/filing-valuation-worksheet/scripts`, and 26 in
`skills/sec-spinoff-seeker/scripts`. The Streamlit test harness rendered the
initial page with zero exceptions; it did not perform a browser-driven desk
submission. The earlier fresh-clone ready check predates these changes and has
not been repeated for this checkpoint.

In the LULU run, the source-gated recommendation narrative also contains empty
Main support, Main risk and Monitor labels. The checked worksheet decision and
valuation-data limit are present, but those empty labels are a presentation
limitation; they are not evidence of a completed investment rationale.

The same four suites also passed from an isolated checkout of the staged
snapshot with the same counts. This is a regression check, not the required
human fresh-clone ready check.
