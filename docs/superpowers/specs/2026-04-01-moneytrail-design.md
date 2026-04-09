# MoneyTrail — Design Specification

## Date: 2026-04-01
## Status: Approved
## Target: BMJ (Research Article) or JAMA Internal Medicine

---

## 1. Problem Statement

There is extensive literature showing that industry-sponsored clinical trials are more likely to report favorable outcomes than publicly-funded trials (the "funding effect"). However, most studies stop at comparing outcome rates. MoneyTrail goes further by linking ClinicalTrials.gov trial data to stock market behavior — testing whether financial incentives predict trial design choices, whether stock prices move before results are public (information leakage), and whether sponsor revenue correlates with the magnitude of outcome bias.

## 2. Goals

1. Quantify the funding effect across the top 20 pharma sponsors vs. matched academic controls.
2. Detect abnormal stock returns around trial result posting dates.
3. Test for pre-announcement information leakage (stock moves before results go public).
4. Measure endpoint softness (surrogate vs. hard endpoint selection) by sponsor type.
5. Correlate company financial metrics with the degree of outcome favorability.
6. Deliver a Python pipeline (reproducible) + interactive HTML dashboard (explorable).

## 3. Non-Goals

- Phase 2 (Open Payments / Sunshine Act investigator payments) — deferred.
- Proving causation — this is an observational association study.
- Legal/regulatory recommendations — we present data, not policy.
- Real-time monitoring — this is a retrospective cross-sectional analysis.

## 4. Data Sources

### 4.1 ClinicalTrials.gov (via MCP API)

**Query strategy:** For each of the top 20 sponsors, search for completed trials with results posted.

**Fields needed per trial:**
- NCT ID, title, brief summary
- Sponsor name, sponsor type (INDUSTRY vs OTHER)
- Lead sponsor vs. collaborator distinction
- Study type, phase, enrollment, start/completion dates
- Primary endpoint(s): measure, time frame, description
- Results posting date
- Primary outcome results: statistical values, p-values where available
- Conditions studied
- Intervention details

**Academic control group:** For each condition represented in the industry trials, pull matching publicly-funded trials (sponsor_type = NIH, OTHER, NETWORK) with results. Match on: same condition category, similar enrollment (within 2x), similar phase, same era (within 5 years).

### 4.2 Yahoo Finance (yfinance Python library, no auth needed)

**For each sponsor's parent company:**
- Daily adjusted close prices: 60-day window around each trial's results_first_posted date
- Daily trading volume
- S&P 500 (^GSPC) or XLV (health care ETF) as market benchmark for abnormal return calculation

**Ticker mapping (top 20):**

| Sponsor | Ticker | Parent |
|---------|--------|--------|
| Pfizer | PFE | Pfizer Inc |
| Roche/Genentech | RHHBY | Roche Holding AG |
| Novartis | NVS | Novartis AG |
| Johnson & Johnson/Janssen | JNJ | Johnson & Johnson |
| Merck | MRK | Merck & Co |
| AstraZeneca | AZN | AstraZeneca PLC |
| GSK | GSK | GSK PLC |
| Sanofi | SNY | Sanofi SA |
| AbbVie | ABBV | AbbVie Inc |
| Bristol-Myers Squibb | BMY | Bristol-Myers Squibb |
| Eli Lilly | LLY | Eli Lilly & Co |
| Amgen | AMGN | Amgen Inc |
| Bayer | BAYRY | Bayer AG |
| Gilead | GILD | Gilead Sciences |
| Boehringer Ingelheim | — | Private (skip stock analysis) |
| Takeda | TAK | Takeda Pharmaceutical |
| Regeneron | REGN | Regeneron Pharmaceuticals |
| Moderna | MRNA | Moderna Inc |
| Novo Nordisk | NVO | Novo Nordisk A/S |
| Biogen | BIIB | Biogen Inc |

Note: Boehringer Ingelheim is private — included in bias analysis but excluded from stock analysis.

## 5. Architecture

### 5.1 File Structure

```
C:\Models\MoneyTrail\
  collect_trials.py       — CT.gov data collection via MCP
  collect_stocks.py       — Yahoo Finance stock price collection
  analyze_bias.py         — Funding effect: industry vs academic outcomes
  analyze_endpoints.py    — Endpoint softness classification
  analyze_stocks.py       — Abnormal returns, pre-announcement signals
  analyze_correlation.py  — Financial metrics vs outcome favorability
  build_dashboard.py      — Interactive HTML dashboard generator
  run_pipeline.py         — Orchestrator: collect → analyze → build
  config.py               — Sponsor list, tickers, constants
  tests/
    test_bias.py
    test_endpoints.py
    test_stocks.py
    test_correlation.py
  data/                   — Raw collected data (gitignored)
    trials/               — CT.gov JSON per sponsor
    stocks/               — Stock price CSVs
  results/                — Analysis outputs
    bias_summary.json
    endpoint_summary.json
    stock_summary.json
    correlation_summary.json
    figures/              — PNG plots for manuscript
    dashboard.html        — Interactive dashboard
```

### 5.2 Data Collection: collect_trials.py

For each of the 20 sponsors:
1. Call `search_by_sponsor(sponsor_name, status="COMPLETED")` via MCP
2. Filter to trials with results posted (`has_results=true`)
3. For each trial, call `get_trial_details(nct_id)` to get full protocol + results
4. Extract: NCT ID, sponsor, phase, condition, enrollment, primary endpoints, results, posting date
5. Save to `data/trials/{sponsor_slug}.json`

For academic controls:
1. Identify all unique conditions from industry trials
2. For each condition, call `search_trials(condition, sponsor_type="NIH")` or similar
3. Match on condition, enrollment range, phase, era
4. Save to `data/trials/academic_controls.json`

### 5.3 Data Collection: collect_stocks.py

For each publicly-traded sponsor:
1. Get all results_first_posted dates from their trials
2. For each date, download daily prices [-30, +30] trading days via yfinance
3. Download matching benchmark (XLV) prices
4. Cache to `data/stocks/{ticker}.csv` (one file per sponsor, all event windows)

### 5.4 Analysis: analyze_bias.py

**Favorable outcome classification:**
A trial's primary outcome is "favorable" if:
- The primary endpoint shows statistically significant benefit (p < 0.05) for the experimental arm, OR
- The trial reports meeting its primary endpoint per the statistical analysis plan

**Metrics computed:**
- `favorable_rate_industry`: % of industry trials with favorable primary outcome
- `favorable_rate_academic`: % of matched academic trials with favorable primary outcome
- `risk_ratio`: industry / academic favorable rates
- `risk_difference`: absolute difference
- Per-sponsor favorable rates (rank the 20 companies)
- Chi-square test for overall industry vs academic difference

### 5.5 Analysis: analyze_endpoints.py

**Endpoint Softness Index (0-100):**
Classify each primary endpoint on a hard-to-surrogate spectrum:

| Category | Score | Examples |
|----------|-------|---------|
| Hard (mortality, major events) | 0-20 | All-cause death, MI, stroke, OS |
| Clinical (symptoms, function) | 20-40 | Hospitalization, pain scales, NYHA class |
| Composite | 40-60 | MACE, event-free survival |
| Surrogate (biomarker) | 60-80 | HbA1c, LDL, tumor response rate |
| Soft surrogate | 80-100 | Patient-reported, QoL, PFS in low-risk |

Classification approach: keyword matching on endpoint descriptions (e.g., "overall survival" → 10, "progression-free" → 70, "patient-reported" → 85). Manual curation of ambiguous cases.

**Metrics:**
- Mean endpoint softness: industry vs academic
- Distribution of endpoint categories by sponsor type
- Per-sponsor endpoint softness ranking

### 5.6 Analysis: analyze_stocks.py

**Market Model for Abnormal Returns:**

For each trial result event:
1. Estimation window: [-60, -31] trading days before posting
2. Compute market model: `R_stock = alpha + beta * R_benchmark + epsilon`
3. Event window: [-5, +5] trading days around posting
4. Abnormal return: `AR_t = R_stock_t - (alpha + beta * R_benchmark_t)`
5. Cumulative abnormal return: `CAR[-5,+5] = sum(AR_t)`

**Pre-announcement leakage test:**
- Split CAR into pre-posting [-5, -1] and post-posting [0, +5]
- If pre-posting CAR is significantly different from 0, information leaked
- Test with one-sample t-test across all events

**Metrics:**
- Mean CAR[-5,+5] for favorable vs unfavorable results
- Mean pre-posting CAR[-5,-1] (leakage signal)
- Abnormal volume ratio in pre-posting window
- Per-sponsor CAR by result type

### 5.7 Analysis: analyze_correlation.py

**Financial metrics per sponsor (from Yahoo Finance):**
- Market capitalization (most recent)
- 5-year stock return
- Average daily trading volume

**Correlation analysis:**
- Spearman rank correlation: market cap vs favorable outcome rate
- Spearman rank correlation: market cap vs endpoint softness
- Spearman rank correlation: pre-posting CAR magnitude vs company size
- Multiple regression: favorable_rate ~ market_cap + n_trials + mean_phase

### 5.8 Dashboard: build_dashboard.py

Single-file interactive HTML dashboard with:

1. **Hero section** — Key finding headline stats
2. **Sponsor Leaderboard** — Ranked cards for all 20 sponsors: trial count, favorable rate, endpoint softness, mean CAR
3. **Bias Panel** — Side-by-side: industry vs academic favorable rates, risk ratio with CI, forest plot style
4. **Endpoint Softness Chart** — Bar chart: sponsor type vs endpoint category distribution
5. **Stock Event Study** — Interactive CAR plot with mean + individual event traces, split by favorable/unfavorable
6. **Leakage Panel** — Pre-posting vs post-posting CARs, highlight suspicious patterns
7. **Correlation Scatterplots** — Market cap vs favorable rate, market cap vs softness
8. **Methodology section** — Data sources, definitions, limitations

## 6. Testing Strategy

### Unit tests (25+):
- `test_bias.py`: favorable outcome classification (known trials), rate calculations, matching logic
- `test_endpoints.py`: endpoint softness keyword classifier (known endpoints → expected scores)
- `test_stocks.py`: market model estimation, CAR calculation, abnormal volume, edge cases (missing data, holidays)
- `test_correlation.py`: correlation computation, regression output shape

### Validation:
- Spot-check against published funding effect estimates (~RR 1.27 from Lundh et al., Cochrane 2017)
- Validate stock model against known high-impact trial announcements (e.g., FOURIER, ODYSSEY)
- Cross-reference endpoint classifications with FDA guidance on surrogate endpoints

## 7. Known Limitations (for manuscript)

1. CT.gov results data is incomplete — many trials don't post full statistical results
2. Results posting date may lag actual announcement (conference/press release)
3. Stock prices reflect all news, not just trial results — noise is inevitable
4. Endpoint softness classification is semi-automated and involves judgment
5. Association, not causation — financial incentives may correlate with other confounders
6. Private companies (Boehringer Ingelheim) excluded from stock analysis
7. Survivorship bias — we only see trials that were registered and completed

## 8. Success Criteria

1. Collect trial data for all 20 sponsors + matched academic controls
2. Favorable outcome rate difference is quantified with confidence interval
3. CAR analysis shows meaningful signal (favorable vs unfavorable differentiated)
4. At least one pre-announcement leakage signal detected
5. Correlation between company size and outcome favorability is tested
6. Dashboard renders all 8 sections
7. 25+ tests pass
8. Pipeline runs end-to-end reproducibly from `run_pipeline.py`

## 9. Risks and Mitigations

| Risk | Mitigation |
|------|------------|
| CT.gov API rate limits | Cache aggressively, collect once, analyze many times |
| Yahoo Finance blocks requests | Use yfinance with delays, cache all downloads |
| Too few trials with posted results per sponsor | Aggregate across sponsors for stock analysis; per-sponsor only for bias |
| Endpoint classification ambiguity | Semi-automated with manual review of top 50 most common endpoints |
| Results posting date != actual announcement | Acknowledge as limitation; test wider event windows [-10,+10] |
| scipy import deadlock on Windows | Apply platform._wmi_query monkey-patch before scipy import |
