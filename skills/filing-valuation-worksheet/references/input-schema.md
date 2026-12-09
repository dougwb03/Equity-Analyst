# Worksheet inputs

The user writes `worksheet_settings.json`. The current project also supports `forecast_dcf`, with assumptions declared in `valuation.forecast`. The user chooses the method and all numeric values; the script does not select them. The examples below describe the legacy methods.

```json
{
  "client_purchase_size": 0,
  "valuation": {
    "method": "owner_cash_flow_multiple",
    "low_rate": 0,
    "mid_rate": 0
  },
  "decision_policy": {
    "buy_min_margin_of_safety": 0,
    "sell_min_overvaluation": 0,
    "buy_min_financial_strength_signals": 0,
    "sell_requires_financial_weakness": true,
    "cash_conversion_floor": 0,
    "debt_to_free_cash_flow_warning": 0
  },
  "conviction": {
    "high_if_all_of": ["owner_cash_flow", "low_value_per_share", "price", "liquidity"]
  }
}
```

`method` is either `owner_cash_flow_multiple`, which computes equity value as owner cash flow times the stated rate, or `capitalization_rate`, which computes equity value as owner cash flow divided by the stated rate. The script divides equity value by a filing-sourced share count. It leaves the value blank if owner cash flow or share count is unavailable.

The worksheet uses the lower of two filing-derived cash-flow anchors when both
exist: earnings-based owner cash flow (net income plus depreciation less capital
spending) and cash-flow-based owner cash flow (cash from operations less capital
spending). The fixed `decision_policy` keeps a price difference from becoming a
Sell by itself. A Buy requires the stated margin of safety and enough positive
financial-strength signals. A Sell requires the stated overvaluation gap and a
structural filing-derived weakness, such as an operating loss, negative
cash-flow proxy, or excessive debt relative to cash flow. A one-period gap
between cash from operations and net income is a caution that requires
normalization; it cannot select Sell by itself. External analyst consensus may
appear as a labeled context check, but it does not enter this calculation or
select the action.

For `forecast_dcf`, supply `discount_rate`, `terminal_growth`, `tax_rate`,
`reinvestment_rate`, `growth_cap`, `forecast_years`, and
`discount_spread` under
`valuation.forecast`. Annual SEC facts must establish current and prior revenue,
operating income, depreciation, capital spending, stock compensation, cash,
marketable securities, current debt, short-term debt, and long-term debt; the
saved filing must establish shares. Missing components are not zero. The
forecast refuses convertible debt without a settlement model, nonpositive
operating cash-flow proxies without a recovery model, and nonpositive terminal
cash flow. It retains future equity-compensation expense in GAAP operating
income rather than adding it back and applying perpetual future-grant dilution.
It does not separately value outstanding equity awards or options. Cash and
investment balances need an overlap review. The worksheet saves assumptions,
source facts, scenario rows, and per-share results in `forecast_valuation.json`.
The independent hook recomputes the scenario rows and values from the facts.

`worksheet_persona.md` is the persona the user wrote. It is used only for one judgment call after code has established the filing facts, calculations, and price comparison.

The price reader must write `worksheet_market_data.json` in this shape. `close` must be a regular closing price. The script does not infer regular-way status from a price series.

```json
{
  "source": "user's closes and volumes reader",
  "rows": [
    {"date": "YYYY-MM-DD", "close": 0, "volume": 0}
  ]
}
```

If no close is available, write:

```json
{"close":"not available"}
```
