# MoneyTrail

Funding-stratified meta-analysis of clinical trials: compares favorable-outcome
rates between industry-sponsored and academic/public-sponsored trials, with
bias-adjusted pooling and supporting statistical methods.

## What it does

- `analyze_bias.py` — favorable-outcome rates by sponsor class, risk ratio with
  log-normal CI, and chi-square test of independence.
- `analyze_endpoints.py` / `analyze_correlation.py` — endpoint-softness and
  correlation analyses.
- `analyze_stocks.py` / `download_stocks.py` / `collect_stocks.py` — sponsor
  stock-price collection (Yahoo Finance) for event-study inputs.
- `advanced_stats.py` — additional methods: Bayesian funding effect, Benford's
  law test, p-curve analysis, Fama-French event study, Patell test, bootstrap
  permutation test, mutual information, Kaplan-Meier / Cox time-to-favorable,
  propensity matching, and HC1 robust regression.
- `build_dashboard.py` — renders a self-contained HTML dashboard.
- `run_pipeline.py` — runs the collection and analysis steps end to end.

## Run

```
pip install -r requirements.txt
python run_pipeline.py
python -m pytest -q
```

`yfinance` is optional (only the stock-collection scripts need it); see
`requirements.txt`.

## E156

This repo accompanies an E156 micro-paper; see `E156-PROTOCOL.md`. `index.html`
is the project landing page. Manuscript: CC-BY-4.0 · Code: MIT.
