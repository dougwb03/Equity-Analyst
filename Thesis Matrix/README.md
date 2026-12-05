# Filing-Bounded Bull / Base / Bear Thesis Matrix

This feature is a deterministic, post-report analysis module. It reads only
the saved desk run folder. It does not fetch data, call a model, calculate a
price target, or change the worksheet's Buy, Hold, or Sell decision.

It writes these files into the saved run folder:

- `bull_bear_thesis.md`: client-readable matrix.
- `bull_bear_thesis.json`: inputs, rules, calculations, and source accessions.

## Evidence and limits

The module uses annual SEC facts already saved in `facts.json`, the worksheet's
already-calculated decision, and the saved guidance-monitor packet when it is
available. It calculates revenue growth, operating margin, cash conversion,
free-cash-flow proxy, and debt-to-free-cash-flow only when all required inputs
exist. A missing or unsuitable input stays `not established`.

The matrix does not predict a future result. Its Bull, Base, and Bear cases are
three filing-bounded conditions to monitor in the next report:

- **Bull:** the reported operating and cash metrics remain at or improve from
  their stated current baselines.
- **Base:** the current worksheet decision remains the only client action until
  a filing changes a required valuation or operating input.
- **Bear:** a disclosed metric crosses a stated monitor threshold or required
  evidence weakens.

The thresholds in `thesis_settings.json` are monitor rules, not valuation
assumptions. The module never overrides the worksheet or implies that a
threshold guarantees an investment result.

## Direct run

From the repository root:

```bash
python3 "Thesis Matrix/thesis_matrix.py" --run-dir runs/TICKER_TIMESTAMP
```

The normal `desk.py TICKER` command runs the module automatically.
