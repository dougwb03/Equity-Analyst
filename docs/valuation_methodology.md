# Valuation methodology and limitations

The desk's Buy, Hold, and Sell actions are model-based research conclusions.
They are not guarantees of value, future performance, or suitability for a
particular investor. A Hold can reflect missing evidence or a model limit;
it does not always mean the shares are fairly priced.

## Current forecast

The production worksheet uses `forecast_dcf` and the assumptions in
`worksheet_settings.json`. Where the operating-company equity bridge is not
complete and the required evidence is available, it can forecast owner
cash flow: cash from operations less capital spending and stock compensation.
This is an approximation, not conventional free cash flow to equity. It
assumes no net new borrowing and does not separately add cash or subtract debt.
It may omit investments, changes in financing, outstanding awards, and other
claims or assets. It may not suit banks, insurers, companies with persistent
losses, or companies with complex capital structures.

When the annual share-compensation amount comes from a consolidated note, it
may include subsidiary awards. Deducting the entire expense is a cash-flow
proxy, not an estimate of dilution of the parent's shares. A dated filing may
also disclose an as-converted share total only in rounded millions; that total
can include convertible preferred shares and can predate the earnings release.
Changes in share classes, conversion rights, preferred dividends and other
claims can make the resulting per-share estimate less reliable.

The default explicit forecast is 10 years. Initial growth comes from eligible
reported revenue and, where supported, matching management guidance. For an
eligible next-quarter outlook, the model compares its revenue target with the
prior-year quarter, translates the dollar change into an illustrative
four-quarter run rate, and averages it with the observed trailing change. That
run rate is not management's annual forecast. Seasonality, a different number
of weeks, unusual comparisons, and a change in trend can make it misleading.
Growth above the terminal rate halves every two years; this is a model
assumption, not an assessment of how long a competitive advantage will last.

The scenarios use recent cash conversion and the change in cash flow relative
to the change in revenue. Working-capital movements and nonrecurring items can
distort that relationship. The model does not separately forecast membership
revenue, customer retention, product mix, or individual business segments.
Capital spending starts at the latest available rate and moves toward the
scenario's historical spending assumption. Where eligible depreciation is
available, it provides a proxy for long-term capital needs, with an additional
allowance for terminal growth. Depreciation can include items other than
replacement capital expenditure and is not a reported maintenance budget.
The continuing-value calculation retains the model's incremental conversion
relationship; its fixed base-period cash component does not grow forever.

The default terminal growth assumption is 2.5%. The owner forecast uses a
dated, independently checked historical market-beta estimate when available;
otherwise it uses the configured 10% equity discount rate. The estimate uses
unadjusted prices and an assumed 5% equity risk premium. The configured beta
adjustment weights the historical estimate two-thirds and a market beta of one
one-third. This reduces the influence of a noisy one-year estimate; it is an
assumption and can increase or decrease the discount rate. Beta, the fallback
rate, terminal growth, investment needs, and future conversion are uncertain.
Small changes can materially change a value, particularly when continuing
value is a large share of the estimate. The separate favorable reinvestment
sensitivity is reported and used in the decision rule only when its initial
growth exceeds the base assumption and its value exceeds the bull scenario.
Its absence does not establish an upside limit. Scenario values are not guaranteed
price targets or limits on possible losses.

## Verification and decision limits

The independent worksheet hook checks eligible source facts, period and
accession alignment, declared assumptions, scenario arithmetic, and the
decision rule. The final-report hook checks the assembled report against the
worksheet and supported evidence. A separate semantic review has its own
status and limits. These checks do **not** prove that a future growth rate,
margin, reinvestment assumption, accounting treatment, discount rate, or
valuation is financially correct. They do not replace an independent financial
review or establish that market prices are wrong.

The worksheet policy applies the configured margin and financial-strength
conditions to the checked scenarios. A directional action can be wrong even
when every check passes. A data-limited Hold is distinct from an affirmative
neutral thesis. The external analyst snapshot and market multiples are
context checks; they do not set the valuation or override the worksheet.

## Saved validation examples

For the saved AVGO December 10 run, the release includes a complete fiscal
2026 statement in five quarter-and-year columns. The release parser now
accepts that layout only when all five prior-year inputs reconcile to the
selected annual filing and the independent worksheet hook confirms them. On a
temporary copy of the saved run, the base estimate changed from $61.10 to
$297.24 and the action changed from Sell to Hold, against the same $316.37
filing-time price. The revised bear and bull estimates were $212.60 and
$422.62. The forecast still uses a 15.57% historical CAPM cost of equity and
66.75% initial growth, and does not incorporate the next-quarter guidance.
These are model sensitivities, not evidence that either estimate is correct.
The original run and its audit records were not changed.

The existing automatic component forecast can still take precedence over a
newer release, and the owner forecast does not yet use first-quarter guidance
after an annual release. Segment-specific economics, growth duration, beta
noise, and the fixed base cash component require further review. Do not treat
the AVGO result as a completed cross-company validation.

The saved WMT and V acceptance runs illustrate two further limitations. WMT's
owner forecast uses fiscal 2026 annual cash flow because the later release
does not separately establish all comparable compensation inputs. Its base
uses 4.73% initial revenue growth, a 10% discount rate and the stated capital
spending and cash-conversion assumptions; the result is materially below the
saved price even though the filing shows positive profitability and cash flow.
V's bear and bull cases use different discount rates and observed average
versus incremental cash conversion. The latter is sensitive to working-capital
timing, which can widen the range without establishing a lasting change in unit
economics. Neither difference proves that the market price is incorrect.

The final development comparison used the saved filing-time evidence and
prices for COST, NVDA, MSFT, AAPL, and AMZN. The deterministic worksheet and
final report were regenerated from those packets, and both hooks passed for
each company. These are not current prices or forecasts of future returns.

| Ticker | Filing-time price | Bear | Base | Bull | Model action |
|---|---:|---:|---:|---:|---|
| COST | $871.98 | $237.92 | $431.04 | $851.57 | Hold |
| NVDA | $155.46 | $172.15 | $233.83 | $329.60 | Buy |
| MSFT | $531.01 | $108.48 | $307.24 | $713.50 | Hold |
| AAPL | $338.32 | $146.53 | $282.62 | $659.03 | Hold |
| AMZN | $243.79 | $20.12 | $115.48 | $307.38 | Hold |

The COST, MSFT, and AMZN base estimates remain materially below their
filing-time prices. NVDA's 67.98% initial growth assumption remains high.
These differences warrant further financial review, including segment economics,
future investment returns, financing, and sensitivity to growth duration.
Do not infer economic accuracy from the completed checks or force estimates
to match market prices or analyst targets.
