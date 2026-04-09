# Multi-Persona Review: MoneyTrail Pipeline
### Date: 2026-04-01
### Summary: 5 P0, 16 P1, 14 P2 (after deduplication)
### Status: 5/5 P0 FIXED, 6/16 P1 FIXED, tests 22/22

---

## P0 -- Critical

- **[STAT-6]** [FIXED] Statistician: Chi-square skips valid zero-cell tables — overly conservative guard (`analyze_bias.py:51`)
  - Fix: Check expected counts or row/column totals, not individual cells

- **[STAT-9/ENG-4]** [FIXED] Statistician + Engineer: Stock price used as market cap proxy — renamed to last_close_price — makes all market_cap correlations meaningless (`run_pipeline.py:188`)
  - Fix: Use yfinance `info["marketCap"]` or rename to `last_close_price`

- **[DOM-1]** [FIXED] Domain: "Favorable" = p<0.05 ignores effect direction — added direction parameter and trial design (`collect_trials.py:40`)
  - Fix: Parse direction of effect; distinguish superiority/non-inferiority

- **[ENG-1]** [FIXED] Engineer: Division by zero when close price is 0 — added zero/NaN guards (`analyze_stocks.py:58`)
  - Fix: Guard `if np.any(closes[:-1] == 0): return None`

- **[ENG-2]** [FIXED] Engineer: Benchmark alignment produces NaN silently — covered by ENG-1 fix via ffill (`analyze_stocks.py:62-65`)
  - Fix: Check for NaN after reindex, return None if present

---

## P1 -- Important

- **[DOM-3/ENG-7]** [FIXED] Keyword match order bug — now sorts by length descending (longest match first) (`config.py:36,52`)
- **[STAT-5]** [FIXED] No confidence interval for risk ratio — added compute_risk_ratio_ci (log-normal method) (`analyze_bias.py:38`)
- **[STAT-7]** No Fisher's exact test for small expected counts (`analyze_bias.py:53`)
- **[STAT-8/10]** [FIXED] mean_softness never populated — now computed per sponsor from trial endpoints in build_sponsor_stats (`run_pipeline.py:177`)
- **[STAT-11]** No significance test on mean CAR (`run_pipeline.py:148`)
- **[STAT-12]** Forward-fill benchmark introduces stale-price bias (`analyze_stocks.py:63`)
- **[DOM-2]** PFS/safety/DFS endpoint classification debatable (`config.py:35-56`)
- **[DOM-4]** Estimation window too short (30 days vs 120-250 standard); config constants not used (`analyze_stocks.py:40`)
- **[DOM-6]** CT.gov posting date != market event date (`collect_trials.py:27`)
- **[DOM-7]** No adjustment for indication, phase, year, survivorship bias
- **[DOM-11]** Only first primary endpoint used for softness (`analyze_endpoints.py:31`)
- **[SEC-1]** Path traversal possible via sponsor name (`collect_trials.py:53`)
- **[SEC-7]** faulthandler dumps full traceback to stderr (`run_pipeline.py:8`)
- **[ENG-3]** Off-by-one in estimation vs event window indexing (`analyze_stocks.py:72`)
- **[ENG-5]** No handling of empty stock CSV files (`run_pipeline.py:134`)
- **[ENG-13]** event_study_single, chi_square, per_sponsor_rates completely untested

---

## P2 -- Minor

- **[STAT-3]** No variance check in compute_market_model
- **[DOM-5]** 20 academic controls vs 259 industry (13:1 imbalance)
- **[DOM-9]** CAR magnitudes economically negligible (wrong event dates)
- **[SEC-2]** CSV injection defense-in-depth
- **[SEC-3]** JSON XSS mitigation should be explicit
- **[SEC-4]** No ticker symbol validation
- **[SEC-5]** No schema validation on loaded JSON
- **[SEC-6]** NaN replacement fragile
- **[SEC-8]** No ReDoS risk (positive finding)
- **[ENG-10]** scipy deadlock fix duplicated 4 times
- **[ENG-11]** sys.path.insert in every test file
- **[ENG-12]** load_trials silently skips missing sponsors
- **[ENG-14]** per_sponsor_rates vs compute_favorable_rates use different grouping
- **[ENG-16]** numpy imported inside function body

---

## False Positive Watch
- linregress(benchmark, stock) argument order IS correct — returns slope=beta, intercept=alpha
- Pre/post CAR split at day 0 is a defensible choice (day 0 in pre-CAR)
