# Coca-Cola valuation review

This is a diagnostic, not an investment recommendation or a validated price
target. It uses information available before the selected October 27, 2026
earnings release. The later October 28 10-Q and its share count are excluded.
The saved October 26 close was $92.70. The 2025 10-K cover reports 4,300,723,069
shares. The annual statement date is December 31, 2025, so its asset values
may have changed before the price date.

## Filing evidence

The 2025 10-K reports $47.941 billion revenue, $13.762 billion operating
income, $1.050 billion depreciation and amortization, and $2.112 billion
capital expenditures. It reports cash of $10.270 billion, separate short-term
investments of $3.602 billion, short-term debt of $1.551 billion, current
long-term debt of $1.822 billion, and noncurrent long-term debt of $42.119
billion. These give a net debt bridge of $31.620 billion. Cash held for
operations is not separately identified, and other assets and liabilities
are not fully valued.

The same 10-K reports $20.235 billion of equity-method investments and $2.031
billion of equity income. Equity income is below operating income in the
statement, so it is absent from the operating-income DCF. The note reports
$34.286 billion fair value and $13.999 billion carrying value for the publicly
traded investments. The remaining carrying value is $6.236 billion. Adding
$34.286 billion plus $6.236 billion produces a $40.522 billion illustrative
investment bridge. This combines year-end quoted values with book value for
the remaining investments; book value is not fair value, and tax, intercompany
effects and later price changes need review. It is not a verified current
market value.

Sources: `runs/KO_2026-12-07_21-45-01_EST/10-K.txt`, consolidated income
statement near line 4450, balance sheet near line 4600, equity-method note near
lines 6475–6685; `runs/KO_2026-12-07_21-45-01_EST/market_data.json`;
`runs/KO_2026-12-07_21-45-01_EST/02_step_2_output.json`. The 2025 annual facts
were retrieved from SEC company facts for accession 0001628280-26-010047.

## Diagnostic calculations

With the configured 21% tax assumption, the operating cash-flow proxy before
incremental reinvestment is $9.81 billion, or 20.46% of revenue. This uses
GAAP operating income, so employee equity compensation remains an expense.
It does not separately value outstanding grants and options. Forecast growth
starts at the one-year reported revenue growth rate and fades over 5 years to
2.5%. The model assumes incremental reinvestment of 50% of incremental
revenue, on top of treating all reported capital spending as maintenance.
These are assumptions, not filing forecasts.

Using the existing 10% base discount rate and 2 percentage point scenario
spread, the model produces approximately $15.16 / $21.62 / $32.57 per share
before any value for the equity-method investments. Adding the illustrative
$40.522 billion bridge to each scenario produces approximately $24.58 /
$31.04 / $41.99. This addition is an analyst calculation, not a supported
automated forecast or an approved Sell. It still omits other relevant claims
and assets, including any separate value for existing employee awards.
The three scenario amounts were also recomputed with separate decimal
arithmetic using the displayed annual inputs, discount factors, terminal
formula and share count; that check establishes arithmetic only.

For context, keeping the same base operating assumptions and illustrative
investment bridge yields approximately $64.04, $50.29, $41.54, $35.48,
$31.04 and $24.96 per share at 6%, 7%, 8%, 9%, 10% and 12% discount rates,
respectively. These are sensitivities, not estimates of Coca-Cola's WACC.
No rate has been selected to reproduce the market price. A supportable WACC
requires dated evidence for the risk-free rate, equity risk premium, beta,
borrowing cost, capital structure and tax treatment.

As a cross-check, the 10-year Treasury yield was approximately 5.00% on
October 26, 2026 ([Federal Reserve series summary](https://veloxmacro.com/how-to-read-10-year-u-s-treasury-yields-week-ending-october-27-2026/)).
An external Coca-Cola calculation reports a 7.0% WACC for a June 30, 2026
snapshot, using a 0.60 adjusted beta and a 5.55% equity risk premium
([Baratelli Institute](https://baratelliinstitute.com/wacc/ko)). Its snapshot
predates the valuation date, but its publication date and inputs have not
been independently established as available on that date. It is a comparison,
not a verified October 26 WACC or a reason to use 7.0% in production. A later
November 12 research report uses later data and is not eligible for this
filing-time calculation.

The reported $7.408 billion operating cash flow includes financing-related
interest and changes in working capital; it is not directly comparable to
the unlevered proxy. Maintenance capital spending, incremental investment,
normal working capital and nonrecurring items need independent review. The
large gap from the $92.70 price also requires review of omitted non-operating
assets, asset sale proceeds, future growth and margins, valuation date, and
terminal assumptions. Neither a passed arithmetic check nor a comparison
with price establishes that any of these assumptions is financially sound.

The desk now refuses a computed forecast when the extracted facts contain a
nonzero equity-method investment that the model cannot separately value. A
missing XBRL tag does not establish that such investments are zero; detection
coverage and a sourced valuation bridge still need work.
