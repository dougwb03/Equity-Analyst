# Valuation work handoff

Status at pause: the forward valuation is integrated and tested, but the
valuation problem is **not resolved**. Continue only when instructed.

## What is in place

- `worksheet_settings.json` selects `forecast_dcf`.
- `scripts/forecast_valuation.py` builds operating cash-flow scenarios from
  annual filing facts, declared tax, reinvestment and discount assumptions,
  net cash/debt, and a dilution proxy. It saves input and scenario evidence.
- `checkpoint_1/equity_desk.py` collects additional SEC concepts. The
  worksheet leaves the value uncomputed when required components are missing,
  when convertible debt needs a settlement model, or when the cash-flow proxy
  needs an explicit recovery model.
- `.codex/hooks/verify_worksheet.py` independently recomputes forecast rows
  and per-share results. Tests include altered forecast inputs and results.
- A Sell from the forecast requires a gap above the upper scenario as well as
  a filing-derived weakness. A missing forecast results in Hold, labeled as a
  data limit, not an affirmative investment judgment.
- The guidance monitor has a shorter target table, source references,
  attributable management quotes and metric-specific monitors. Historical
  live reports and audit marks were not changed.

## Evidence and important limitations

- Full SNOW run: `runs/SNOW_2026-12-08_14-55-30_EST/final_desk_report.md`.
  Both hooks passed. Its filing-time price was $298.75. The forecast was not
  computed because the saved annual packet lacked separate current and
  short-term debt; its long-term debt also includes convertible notes. The
  worksheet issued Hold as a data limit. The full run used an earlier version
  of the just-integrated forecast: later code reports the convertible-debt
  limitation explicitly. Its model narrative was rejected for an unsupported
  numeric claim. Provider delays made the run take about 13 minutes.
- A current-code SNOW worksheet test in a temporary copy passed the hook and
  reported both missing debt and the convertible-note limitation. It used a
  fixed test judgment, so it is not a full provider-backed run.
- Coca-Cola was tested with its saved filing-time shares and current annual
  SEC facts. An isolated current-code worksheet using the saved filing-time
  close of $92.70 produced approximately $11.02 / $15.31 / $21.75 and Sell;
  the hook passed. **This is a serious unresolved reasonableness problem.**
  The forecast is sensitive to discount rate, terminal assumptions, net debt,
  and especially its configured 2% annual dilution floor, which compounds
  beyond the explicit forecast period. A passed hook verifies arithmetic,
  not the financial suitability of the model or its assumptions.
- The forecast uses annual historical revenue growth and does not yet turn
  management guidance into a numeric forecast input. It assumes reported
  capital spending is maintenance and uses an incremental-reinvestment proxy
  for growth and working capital. It does not independently establish that
  marketable securities and cash do not overlap. These assumptions need review.
- SNOW's 10-Q has current convertible notes, but the annual forecast packet
  cannot safely combine quarterly and annual balance-sheet components. A
  correct treatment must align balance-sheet dates and model settlement,
  capped calls, and conversion dilution without counting both debt repayment
  and the same conversion shares.

## Next work

1. Diagnose the Coca-Cola range from filing evidence. Review WACC versus
   cost of equity, perpetual dilution, stock compensation, net debt, cash and
   marketable-security overlap, maintenance versus growth investment, and the
   terminal value. Do not choose assumptions merely to match market price.
2. Develop and verify a company-specific dilution approach. One possible
   research path is to use disclosed stock-compensation expense and a
   separately sourced share price as a share-issuance proxy, alongside reported
   share-count changes. That proxy has grant-date, tax, buyback, and timing
   limitations; it is not yet implemented or validated.
3. Add date-aligned balance-sheet extraction and an explicit convertible-note
   scenario for SNOW. Never replace missing debt with zero or double-count
   convertible debt and conversion shares.
4. Independently verify the valuation assumptions and arithmetic; add tests
   before changing rules. Run the full SNOW pipeline again, a different
   financial-profile issuer, and a missing-data or loss-making case.
5. Fine-tune the report layout after the valuation is sound. The latest user
   said the report as a whole looks good; focus on resolving valuation first.

## Desk run time and UI progress

The user also wants the long desk run time addressed, especially delays
associated with Purdue GenAI Studio, and wants the UI to show the exact step
in progress and notify them when a run may be stalled or has a problem. The
SNOW run took about 13 minutes with provider delays; this observation does not
prove that every long run is caused by Purdue. Address this work alongside the
valuation work above, without weakening the valuation or evidence checks.

1. Trace a complete run through the UI, desk pipeline, and Purdue requests.
   Measure elapsed time by step and request, including retries and timeouts.
   Identify which delays are in the provider, network, local processing, or
   UI. The current client configures a 120-second timeout and 2 retries;
   verify their actual effect before changing them. Reduce avoidable latency
   where evidence supports it, while preserving report quality and checks.
2. Emit structured progress from the actual execution path and show it in
   the UI as it happens. Identify the run, current stage and substep, role or
   provider request when applicable, elapsed run and step time, and the time
   of the last real progress event. Show completed and pending stages where
   known. Support concurrent runs without mixing their status. Do not invent
   progress, percentages, or completion-time estimates.
3. Detect and visibly notify the user of a possible stall when a configurable
   period passes without real progress. Distinguish a live process waiting on
   Purdue, a retry or timeout, an actual failure, and lost contact with the
   run when evidence permits; otherwise say the cause is unknown. Show the
   elapsed wait, latest known step, and a useful next action. A heartbeat
   alone must not reset the last-progress timer. Clear or update the warning
   when progress resumes, and show an explicit success, failure, or cancelled
   state. Do not silently mark a slow run as failed or start a duplicate run.
4. Make progress and warnings survive a page refresh or reconnect when the
   run is still available. Keep credentials, raw sensitive data, and excessive
   provider error details out of the UI and logs. Preserve partial artifacts
   and report errors clearly when a run fails.
5. Test the UI and pipeline with controlled fast, delayed, stalled, retry,
   failed, resumed, and concurrent runs, including refresh or reconnect.
   Verify event ordering, elapsed times, warning thresholds, and terminal
   states. Record before-and-after timings for a comparable provider-backed
   run if available, and state any provider-dependent limits. Do not claim a
   speed improvement without measured evidence.

## Verification at pause

Forecast tests: 8 passed. Worksheet tests: 35 passed. Hook tests: 20 passed.
The broader desk suite passed 125 tests earlier in this work; run it again
before delivery after any further code changes. Changes are local unless
explicitly pushed later. Do not overwrite the frozen submission ledger or
historical live runs.
