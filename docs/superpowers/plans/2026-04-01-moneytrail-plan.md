# MoneyTrail Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python pipeline + interactive dashboard that links ClinicalTrials.gov sponsor data to stock market behavior, quantifying whether financial incentives distort trial outcomes.

**Architecture:** Config module defines the 20 sponsors and tickers. Collection modules pull CT.gov data (via MCP API) and stock prices (via yfinance). Four analysis modules compute bias, endpoint softness, abnormal returns, and correlations. Dashboard generator produces a single-file HTML explorer. Orchestrator chains everything.

**Tech Stack:** Python 3, pandas, numpy, scipy, yfinance, CT.gov MCP API

---

### Task 1: Config and project scaffold

**Files:**
- Create: `C:\Models\MoneyTrail\config.py`
- Create: `C:\Models\MoneyTrail\tests\__init__.py`
- Create: `C:\Models\MoneyTrail\tests\test_config.py`

- [ ] **Step 1: Write config test**

```python
# tests/test_config.py
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import SPONSORS, TICKERS, ENDPOINT_KEYWORDS

def test_sponsors_count():
    assert len(SPONSORS) == 20

def test_all_public_sponsors_have_tickers():
    for s in SPONSORS:
        if not s.get("private"):
            assert s["ticker"] in TICKERS, f"{s['name']} missing ticker"

def test_endpoint_keywords_cover_all_categories():
    categories = set(v for v in ENDPOINT_KEYWORDS.values())
    assert "hard" in categories
    assert "surrogate" in categories
    assert "soft_surrogate" in categories
```

- [ ] **Step 2: Implement config.py**

```python
# config.py
"""MoneyTrail configuration: sponsors, tickers, endpoint classification."""

SPONSORS = [
    {"name": "Pfizer", "ticker": "PFE", "aliases": ["Pfizer", "Pfizer Inc"]},
    {"name": "Roche", "ticker": "RHHBY", "aliases": ["Roche", "Genentech", "Hoffmann-La Roche"]},
    {"name": "Novartis", "ticker": "NVS", "aliases": ["Novartis", "Novartis Pharmaceuticals"]},
    {"name": "Johnson & Johnson", "ticker": "JNJ", "aliases": ["Johnson & Johnson", "Janssen", "Janssen Research"]},
    {"name": "Merck", "ticker": "MRK", "aliases": ["Merck", "Merck Sharp & Dohme", "MSD"]},
    {"name": "AstraZeneca", "ticker": "AZN", "aliases": ["AstraZeneca", "AstraZeneca AB"]},
    {"name": "GSK", "ticker": "GSK", "aliases": ["GSK", "GlaxoSmithKline"]},
    {"name": "Sanofi", "ticker": "SNY", "aliases": ["Sanofi", "Sanofi-Aventis"]},
    {"name": "AbbVie", "ticker": "ABBV", "aliases": ["AbbVie", "AbbVie Inc"]},
    {"name": "Bristol-Myers Squibb", "ticker": "BMY", "aliases": ["Bristol-Myers Squibb", "BMS"]},
    {"name": "Eli Lilly", "ticker": "LLY", "aliases": ["Eli Lilly", "Lilly"]},
    {"name": "Amgen", "ticker": "AMGN", "aliases": ["Amgen", "Amgen Inc"]},
    {"name": "Bayer", "ticker": "BAYRY", "aliases": ["Bayer", "Bayer AG", "Bayer HealthCare"]},
    {"name": "Gilead", "ticker": "GILD", "aliases": ["Gilead", "Gilead Sciences"]},
    {"name": "Boehringer Ingelheim", "ticker": None, "aliases": ["Boehringer Ingelheim", "Boehringer"], "private": True},
    {"name": "Takeda", "ticker": "TAK", "aliases": ["Takeda", "Takeda Pharmaceutical"]},
    {"name": "Regeneron", "ticker": "REGN", "aliases": ["Regeneron", "Regeneron Pharmaceuticals"]},
    {"name": "Moderna", "ticker": "MRNA", "aliases": ["Moderna", "Moderna Inc", "ModernaTX"]},
    {"name": "Novo Nordisk", "ticker": "NVO", "aliases": ["Novo Nordisk", "Novo Nordisk A/S"]},
    {"name": "Biogen", "ticker": "BIIB", "aliases": ["Biogen", "Biogen Inc", "Biogen Idec"]},
]

TICKERS = {s["ticker"]: s["name"] for s in SPONSORS if s.get("ticker")}

BENCHMARK_TICKER = "XLV"  # Health Care Select Sector SPDR

EVENT_WINDOW = (-30, 30)       # trading days around result posting
ESTIMATION_WINDOW = (-60, -31) # for market model estimation

# Endpoint softness classification keywords
ENDPOINT_KEYWORDS = {
    # Hard endpoints (score 0-20)
    "overall survival": "hard", "all-cause mortality": "hard", "death": "hard",
    "myocardial infarction": "hard", "stroke": "hard", "cardiovascular death": "hard",
    # Clinical endpoints (score 20-40)
    "hospitalization": "clinical", "hospital admission": "clinical",
    "pain": "clinical", "nyha": "clinical", "symptom": "clinical",
    # Composite endpoints (score 40-60)
    "mace": "composite", "composite": "composite", "event-free": "composite",
    "disease-free survival": "composite", "relapse-free": "composite",
    # Surrogate endpoints (score 60-80)
    "hba1c": "surrogate", "ldl": "surrogate", "blood pressure": "surrogate",
    "tumor response": "surrogate", "objective response rate": "surrogate",
    "orr": "surrogate", "complete response": "surrogate", "partial response": "surrogate",
    "viral load": "surrogate", "cd4": "surrogate", "biomarker": "surrogate",
    # Soft surrogate (score 80-100)
    "progression-free survival": "soft_surrogate", "pfs": "soft_surrogate",
    "patient-reported": "soft_surrogate", "quality of life": "soft_surrogate",
    "qol": "soft_surrogate", "patient global": "soft_surrogate",
    "pharmacokinetic": "soft_surrogate", "adverse event": "soft_surrogate",
    "safety": "soft_surrogate", "tolerability": "soft_surrogate",
}

SOFTNESS_SCORES = {
    "hard": 10, "clinical": 30, "composite": 50,
    "surrogate": 70, "soft_surrogate": 85, "unknown": 50,
}
```

- [ ] **Step 3: Run tests**

Run: `cd C:\Models\MoneyTrail && python -m pytest tests/test_config.py -v`

- [ ] **Step 4: Commit**

---

### Task 2: CT.gov data collection

**Files:**
- Create: `C:\Models\MoneyTrail\collect_trials.py`
- Create: `C:\Models\MoneyTrail\tests\test_collect.py`

- [ ] **Step 1: Write test**

```python
# tests/test_collect.py
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from collect_trials import parse_trial_record, classify_outcome_favorable

def test_parse_trial_record_minimal():
    raw = {
        "nctId": "NCT00001234",
        "briefTitle": "Test Trial",
        "overallStatus": "COMPLETED",
        "hasResults": True,
        "phases": ["PHASE3"],
        "enrollmentCount": 500,
        "leadSponsor": {"name": "Pfizer", "class": "INDUSTRY"},
        "conditions": ["Hypertension"],
        "startDate": "2015-01-01",
        "primaryCompletionDate": "2018-06-30",
        "resultsFirstPostDate": "2019-03-15",
        "primaryOutcomes": [{"measure": "Change in systolic blood pressure", "timeFrame": "12 weeks"}],
    }
    rec = parse_trial_record(raw, "Pfizer")
    assert rec["nct_id"] == "NCT00001234"
    assert rec["sponsor"] == "Pfizer"
    assert rec["phase"] == "PHASE3"
    assert rec["enrollment"] == 500

def test_classify_favorable_significant():
    assert classify_outcome_favorable(p_value=0.001, met_primary=True) == True

def test_classify_favorable_not_significant():
    assert classify_outcome_favorable(p_value=0.35, met_primary=False) == False

def test_classify_favorable_missing():
    assert classify_outcome_favorable(p_value=None, met_primary=None) is None
```

- [ ] **Step 2: Implement collect_trials.py**

```python
# collect_trials.py
"""Collect trial data from ClinicalTrials.gov for the top 20 pharma sponsors."""

import json
import os
from pathlib import Path
from config import SPONSORS

DATA_DIR = Path(__file__).parent / "data" / "trials"


def parse_trial_record(raw: dict, sponsor_name: str) -> dict:
    """Extract key fields from a CT.gov trial record."""
    primary_outcomes = raw.get("primaryOutcomes") or []
    endpoint_measures = [o.get("measure", "") for o in primary_outcomes]

    return {
        "nct_id": raw.get("nctId", ""),
        "title": raw.get("briefTitle", ""),
        "sponsor": sponsor_name,
        "sponsor_class": (raw.get("leadSponsor") or {}).get("class", ""),
        "phase": (raw.get("phases") or [""])[0] if raw.get("phases") else "",
        "enrollment": raw.get("enrollmentCount", 0),
        "conditions": raw.get("conditions", []),
        "start_date": raw.get("startDate", ""),
        "completion_date": raw.get("primaryCompletionDate", ""),
        "results_date": raw.get("resultsFirstPostDate", ""),
        "primary_endpoints": endpoint_measures,
        "has_results": raw.get("hasResults", False),
    }


def classify_outcome_favorable(p_value=None, met_primary=None):
    """Classify whether a trial outcome is favorable.
    Returns True (favorable), False (not favorable), or None (indeterminate).
    """
    if p_value is not None:
        try:
            p = float(p_value)
            if p < 0.05:
                return True
            return False
        except (ValueError, TypeError):
            pass
    if met_primary is not None:
        return bool(met_primary)
    return None


def save_trials(trials: list, sponsor_slug: str):
    """Save trial records to JSON."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / f"{sponsor_slug}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(trials, f, indent=2, default=str)
    print(f"  Saved {len(trials)} trials to {path}")
    return path
```

- [ ] **Step 3: Run tests**

Run: `cd C:\Models\MoneyTrail && python -m pytest tests/test_collect.py -v`

- [ ] **Step 4: Commit**

---

### Task 3: Stock data collection

**Files:**
- Create: `C:\Models\MoneyTrail\collect_stocks.py`
- Create: `C:\Models\MoneyTrail\tests\test_stocks.py`

- [ ] **Step 1: Write tests**

```python
# tests/test_stocks.py
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from analyze_stocks import compute_abnormal_returns, compute_car

def test_compute_abnormal_returns():
    """AR = actual - expected (from market model)."""
    stock_returns = np.array([0.02, 0.01, -0.01, 0.03, 0.0])
    benchmark_returns = np.array([0.01, 0.01, -0.02, 0.02, 0.01])
    alpha, beta = 0.001, 1.0
    ar = compute_abnormal_returns(stock_returns, benchmark_returns, alpha, beta)
    # AR = R_stock - (alpha + beta * R_bench)
    expected_0 = 0.02 - (0.001 + 1.0 * 0.01)  # 0.009
    assert abs(ar[0] - expected_0) < 1e-9

def test_compute_car():
    ar = np.array([0.01, -0.005, 0.02, -0.01, 0.005])
    car = compute_car(ar)
    assert abs(car - 0.02) < 1e-9  # sum of AR

def test_car_empty():
    car = compute_car(np.array([]))
    assert car == 0.0
```

- [ ] **Step 2: Implement collect_stocks.py**

```python
# collect_stocks.py
"""Collect stock price data from Yahoo Finance for pharma sponsors."""

import os
from pathlib import Path
from datetime import timedelta
import pandas as pd

DATA_DIR = Path(__file__).parent / "data" / "stocks"


def download_stock_prices(ticker: str, event_dates: list, window_days: int = 90):
    """Download stock prices around event dates via yfinance.
    Returns DataFrame with date, close, volume columns.
    """
    import yfinance as yf

    if not event_dates:
        return pd.DataFrame(columns=["date", "close", "volume"])

    # Find overall date range needed
    all_dates = pd.to_datetime(event_dates)
    start = (all_dates.min() - timedelta(days=window_days + 30)).strftime("%Y-%m-%d")
    end = (all_dates.max() + timedelta(days=window_days + 10)).strftime("%Y-%m-%d")

    print(f"  Downloading {ticker} prices from {start} to {end}...")
    stock = yf.Ticker(ticker)
    hist = stock.history(start=start, end=end, auto_adjust=True)

    if hist.empty:
        return pd.DataFrame(columns=["date", "close", "volume"])

    hist = hist.reset_index()
    hist = hist.rename(columns={"Date": "date", "Close": "close", "Volume": "volume"})
    hist["date"] = pd.to_datetime(hist["date"]).dt.tz_localize(None)

    return hist[["date", "close", "volume"]]


def save_stock_data(df: pd.DataFrame, ticker: str):
    """Save stock data to CSV."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / f"{ticker}.csv"
    df.to_csv(path, index=False)
    print(f"  Saved {len(df)} price rows to {path}")
    return path
```

- [ ] **Step 3: Implement analyze_stocks.py**

```python
# analyze_stocks.py
"""Stock market event study: abnormal returns around trial result postings."""

import numpy as np
import pandas as pd
from scipy import stats


def compute_market_model(stock_returns, benchmark_returns):
    """Estimate market model parameters: R_stock = alpha + beta * R_bench."""
    if len(stock_returns) < 10 or len(benchmark_returns) < 10:
        return 0.0, 1.0  # defaults
    slope, intercept, _, _, _ = stats.linregress(benchmark_returns, stock_returns)
    return intercept, slope  # alpha, beta


def compute_abnormal_returns(stock_returns, benchmark_returns, alpha, beta):
    """AR = R_stock - (alpha + beta * R_benchmark)."""
    expected = alpha + beta * benchmark_returns
    return stock_returns - expected


def compute_car(abnormal_returns):
    """Cumulative abnormal return = sum of AR."""
    if len(abnormal_returns) == 0:
        return 0.0
    return float(np.sum(abnormal_returns))


def event_study_single(stock_prices, bench_prices, event_date,
                       est_window=(-60, -31), event_window=(-5, 5)):
    """Run event study for a single trial result posting.
    Returns dict with CAR, pre-CAR, post-CAR, or None if insufficient data.
    """
    stock_prices = stock_prices.sort_values("date").reset_index(drop=True)
    bench_prices = bench_prices.sort_values("date").reset_index(drop=True)

    event_dt = pd.Timestamp(event_date)

    # Find trading days relative to event
    stock_dates = stock_prices["date"].values
    event_idx = np.searchsorted(stock_dates, np.datetime64(event_dt))

    if event_idx < abs(est_window[0]) or event_idx + event_window[1] >= len(stock_dates):
        return None

    # Compute returns
    closes = stock_prices["close"].values
    stock_ret = np.diff(closes) / closes[:-1]

    bench_closes = bench_prices["close"].values
    # Align bench to stock dates
    bench_df = bench_prices.set_index("date")
    aligned_bench = bench_df.reindex(stock_prices["date"], method="ffill")
    bench_closes_aligned = aligned_bench["close"].values
    bench_ret = np.diff(bench_closes_aligned) / bench_closes_aligned[:-1]

    min_len = min(len(stock_ret), len(bench_ret))
    stock_ret = stock_ret[:min_len]
    bench_ret = bench_ret[:min_len]

    # Estimation window
    est_start = event_idx + est_window[0]
    est_end = event_idx + est_window[1]
    if est_start < 0 or est_end >= min_len:
        return None

    alpha, beta = compute_market_model(
        stock_ret[est_start:est_end],
        bench_ret[est_start:est_end]
    )

    # Event window
    ev_start = max(0, event_idx + event_window[0] - 1)
    ev_end = min(min_len, event_idx + event_window[1])
    if ev_start >= ev_end:
        return None

    ar = compute_abnormal_returns(stock_ret[ev_start:ev_end], bench_ret[ev_start:ev_end], alpha, beta)

    # Split pre and post
    mid = event_idx - 1 - ev_start  # index of day -1 within event window
    pre_ar = ar[:max(0, mid + 1)]
    post_ar = ar[max(0, mid + 1):]

    return {
        "car_full": compute_car(ar),
        "car_pre": compute_car(pre_ar),
        "car_post": compute_car(post_ar),
        "n_days": len(ar),
        "alpha": round(alpha, 6),
        "beta": round(beta, 4),
    }
```

- [ ] **Step 4: Run tests**

Run: `cd C:\Models\MoneyTrail && python -m pytest tests/test_stocks.py -v`

- [ ] **Step 5: Commit**

---

### Task 4: Bias analysis and endpoint classification

**Files:**
- Create: `C:\Models\MoneyTrail\analyze_bias.py`
- Create: `C:\Models\MoneyTrail\analyze_endpoints.py`
- Create: `C:\Models\MoneyTrail\tests\test_bias.py`
- Create: `C:\Models\MoneyTrail\tests\test_endpoints.py`

- [ ] **Step 1: Write bias tests**

```python
# tests/test_bias.py
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from analyze_bias import compute_favorable_rates, compute_risk_ratio

def test_favorable_rates():
    trials = [
        {"sponsor_class": "INDUSTRY", "favorable": True},
        {"sponsor_class": "INDUSTRY", "favorable": True},
        {"sponsor_class": "INDUSTRY", "favorable": False},
        {"sponsor_class": "OTHER", "favorable": True},
        {"sponsor_class": "OTHER", "favorable": False},
        {"sponsor_class": "OTHER", "favorable": False},
    ]
    rates = compute_favorable_rates(trials)
    assert abs(rates["industry_rate"] - 66.7) < 0.1
    assert abs(rates["academic_rate"] - 33.3) < 0.1

def test_risk_ratio():
    rr = compute_risk_ratio(0.667, 0.333)
    assert abs(rr - 2.0) < 0.1

def test_risk_ratio_zero_denominator():
    rr = compute_risk_ratio(0.5, 0.0)
    assert rr is None
```

- [ ] **Step 2: Write endpoint tests**

```python
# tests/test_endpoints.py
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from analyze_endpoints import classify_endpoint, compute_softness_score

def test_classify_hard_endpoint():
    assert classify_endpoint("Overall Survival") == "hard"

def test_classify_surrogate():
    assert classify_endpoint("Change in HbA1c from baseline") == "surrogate"

def test_classify_soft_surrogate():
    assert classify_endpoint("Progression-Free Survival") == "soft_surrogate"

def test_classify_unknown():
    assert classify_endpoint("Some novel measure XYZ") == "unknown"

def test_softness_score_hard():
    assert compute_softness_score("hard") == 10

def test_softness_score_surrogate():
    assert compute_softness_score("surrogate") == 70
```

- [ ] **Step 3: Implement analyze_bias.py**

```python
# analyze_bias.py
"""Funding effect analysis: industry vs academic outcome rates."""

import numpy as np
from scipy.stats import chi2_contingency


def compute_favorable_rates(trials: list) -> dict:
    """Compute favorable outcome rates by sponsor class."""
    industry = [t for t in trials if t.get("sponsor_class") == "INDUSTRY" and t.get("favorable") is not None]
    academic = [t for t in trials if t.get("sponsor_class") != "INDUSTRY" and t.get("favorable") is not None]

    ind_fav = sum(1 for t in industry if t["favorable"])
    acad_fav = sum(1 for t in academic if t["favorable"])

    ind_rate = 100.0 * ind_fav / len(industry) if industry else 0.0
    acad_rate = 100.0 * acad_fav / len(academic) if academic else 0.0

    return {
        "industry_n": len(industry),
        "industry_favorable": ind_fav,
        "industry_rate": round(ind_rate, 1),
        "academic_n": len(academic),
        "academic_favorable": acad_fav,
        "academic_rate": round(acad_rate, 1),
    }


def compute_risk_ratio(industry_rate_frac: float, academic_rate_frac: float):
    """Risk ratio = industry / academic favorable rate (as fractions 0-1)."""
    if academic_rate_frac == 0:
        return None
    return round(industry_rate_frac / academic_rate_frac, 3)


def compute_chi_square(ind_fav, ind_total, acad_fav, acad_total):
    """Chi-square test for independence of sponsor type and outcome."""
    table = [
        [ind_fav, ind_total - ind_fav],
        [acad_fav, acad_total - acad_fav],
    ]
    if any(v == 0 for row in table for v in row):
        return {"chi2": None, "p_value": None}
    chi2, p, _, _ = chi2_contingency(table)
    return {"chi2": round(chi2, 3), "p_value": round(p, 6)}


def per_sponsor_rates(trials: list) -> list:
    """Compute favorable rate per sponsor."""
    sponsors = {}
    for t in trials:
        s = t.get("sponsor", "Unknown")
        if s not in sponsors:
            sponsors[s] = {"name": s, "total": 0, "favorable": 0}
        if t.get("favorable") is not None:
            sponsors[s]["total"] += 1
            if t["favorable"]:
                sponsors[s]["favorable"] += 1

    result = []
    for s in sponsors.values():
        rate = 100.0 * s["favorable"] / s["total"] if s["total"] > 0 else 0.0
        result.append({**s, "rate": round(rate, 1)})
    result.sort(key=lambda x: x["rate"], reverse=True)
    return result
```

- [ ] **Step 4: Implement analyze_endpoints.py**

```python
# analyze_endpoints.py
"""Endpoint softness classification for clinical trials."""

from config import ENDPOINT_KEYWORDS, SOFTNESS_SCORES


def classify_endpoint(endpoint_text: str) -> str:
    """Classify endpoint into category based on keyword matching."""
    text = endpoint_text.lower()
    for keyword, category in ENDPOINT_KEYWORDS.items():
        if keyword in text:
            return category
    return "unknown"


def compute_softness_score(category: str) -> int:
    """Convert category to numeric softness score (0=hard, 100=soft)."""
    return SOFTNESS_SCORES.get(category, 50)


def analyze_endpoint_softness(trials: list) -> dict:
    """Analyze endpoint softness across industry vs academic trials."""
    industry_scores = []
    academic_scores = []

    for t in trials:
        endpoints = t.get("primary_endpoints", [])
        if not endpoints:
            continue
        # Use first primary endpoint
        cat = classify_endpoint(endpoints[0])
        score = compute_softness_score(cat)

        if t.get("sponsor_class") == "INDUSTRY":
            industry_scores.append(score)
        else:
            academic_scores.append(score)

    import numpy as np
    return {
        "industry_mean_softness": round(float(np.mean(industry_scores)), 1) if industry_scores else None,
        "academic_mean_softness": round(float(np.mean(academic_scores)), 1) if academic_scores else None,
        "industry_n": len(industry_scores),
        "academic_n": len(academic_scores),
    }
```

- [ ] **Step 5: Run all tests**

Run: `cd C:\Models\MoneyTrail && python -m pytest tests/ -v`

- [ ] **Step 6: Commit**

---

### Task 5: Correlation analysis

**Files:**
- Create: `C:\Models\MoneyTrail\analyze_correlation.py`
- Create: `C:\Models\MoneyTrail\tests\test_correlation.py`

- [ ] **Step 1: Write tests**

```python
# tests/test_correlation.py
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from analyze_correlation import compute_rank_correlation

def test_rank_correlation_perfect():
    x = [1, 2, 3, 4, 5]
    y = [10, 20, 30, 40, 50]
    result = compute_rank_correlation(x, y)
    assert abs(result["rho"] - 1.0) < 1e-6

def test_rank_correlation_inverse():
    x = [1, 2, 3, 4, 5]
    y = [50, 40, 30, 20, 10]
    result = compute_rank_correlation(x, y)
    assert abs(result["rho"] - (-1.0)) < 1e-6

def test_rank_correlation_too_few():
    result = compute_rank_correlation([1, 2], [3, 4])
    assert result["rho"] is not None  # still computable with 2 points
```

- [ ] **Step 2: Implement analyze_correlation.py**

```python
# analyze_correlation.py
"""Correlation between financial metrics and trial outcome favorability."""

from scipy.stats import spearmanr
import numpy as np


def compute_rank_correlation(x: list, y: list) -> dict:
    """Spearman rank correlation with p-value."""
    x = np.array(x, dtype=float)
    y = np.array(y, dtype=float)
    mask = np.isfinite(x) & np.isfinite(y)
    x, y = x[mask], y[mask]
    if len(x) < 2:
        return {"rho": None, "p_value": None, "n": 0}
    rho, p = spearmanr(x, y)
    return {"rho": round(float(rho), 4), "p_value": round(float(p), 6), "n": len(x)}


def correlate_money_and_outcomes(sponsor_stats: list) -> dict:
    """Correlate financial metrics with outcome favorability across sponsors."""
    # Extract arrays
    names = [s["name"] for s in sponsor_stats]
    market_caps = [s.get("market_cap") for s in sponsor_stats]
    fav_rates = [s.get("favorable_rate") for s in sponsor_stats]
    softness = [s.get("mean_softness") for s in sponsor_stats]
    pre_cars = [s.get("mean_pre_car") for s in sponsor_stats]

    results = {}
    if market_caps and fav_rates:
        results["market_cap_vs_favorable_rate"] = compute_rank_correlation(market_caps, fav_rates)
    if market_caps and softness:
        results["market_cap_vs_softness"] = compute_rank_correlation(market_caps, softness)
    if market_caps and pre_cars:
        results["market_cap_vs_pre_car"] = compute_rank_correlation(market_caps, pre_cars)

    return results
```

- [ ] **Step 3: Run tests**

Run: `cd C:\Models\MoneyTrail && python -m pytest tests/test_correlation.py -v`

- [ ] **Step 4: Commit**

---

### Task 6: Pipeline orchestrator

**Files:**
- Create: `C:\Models\MoneyTrail\run_pipeline.py`

- [ ] **Step 1: Implement run_pipeline.py**

This is the orchestrator that chains collection and analysis. It uses the CT.gov MCP tools for data collection but falls back to cached data if available.

```python
# run_pipeline.py
"""MoneyTrail pipeline orchestrator."""

import io, sys, platform as _platform, json
from pathlib import Path

if sys.platform == "win32":
    import faulthandler
    faulthandler.dump_traceback_later(600, exit=True)
    try:
        _platform._wmi_query = lambda *a, **k: ("10.0.26100", "1", "Multiprocessor Free", 0, 0)
    except Exception:
        pass

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

import numpy as np
import pandas as pd
from config import SPONSORS, TICKERS, BENCHMARK_TICKER
from collect_trials import parse_trial_record, classify_outcome_favorable, save_trials
from collect_stocks import download_stock_prices, save_stock_data
from analyze_bias import compute_favorable_rates, compute_risk_ratio, compute_chi_square, per_sponsor_rates
from analyze_endpoints import analyze_endpoint_softness
from analyze_stocks import event_study_single
from analyze_correlation import correlate_money_and_outcomes

RESULTS_DIR = Path(__file__).parent / "results"
DATA_DIR = Path(__file__).parent / "data"


def load_or_collect_trials():
    """Load cached trial data or collect from CT.gov."""
    all_trials = []
    trials_dir = DATA_DIR / "trials"

    for sponsor in SPONSORS:
        slug = sponsor["name"].lower().replace(" ", "_").replace("&", "and")
        cache = trials_dir / f"{slug}.json"
        if cache.exists():
            with open(cache, encoding="utf-8") as f:
                trials = json.load(f)
            print(f"  Loaded {len(trials)} cached trials for {sponsor['name']}")
            all_trials.extend(trials)
        else:
            print(f"  No cached data for {sponsor['name']} — run collection separately")

    return all_trials


def run_analysis(trials):
    """Run all analyses on collected trial data."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    print("\n--- Bias Analysis ---")
    rates = compute_favorable_rates(trials)
    print(f"  Industry: {rates['industry_favorable']}/{rates['industry_n']} = {rates['industry_rate']}%")
    print(f"  Academic: {rates['academic_favorable']}/{rates['academic_n']} = {rates['academic_rate']}%")

    if rates["industry_n"] > 0 and rates["academic_n"] > 0:
        rr = compute_risk_ratio(rates["industry_rate"] / 100, rates["academic_rate"] / 100)
        chi = compute_chi_square(
            rates["industry_favorable"], rates["industry_n"],
            rates["academic_favorable"], rates["academic_n"]
        )
        rates["risk_ratio"] = rr
        rates["chi_square"] = chi
        print(f"  Risk ratio: {rr}")
        print(f"  Chi-square: {chi}")

    sponsor_rates = per_sponsor_rates(trials)
    rates["per_sponsor"] = sponsor_rates

    with open(RESULTS_DIR / "bias_summary.json", "w") as f:
        json.dump(rates, f, indent=2)

    print("\n--- Endpoint Softness ---")
    softness = analyze_endpoint_softness(trials)
    print(f"  Industry mean softness: {softness['industry_mean_softness']}")
    print(f"  Academic mean softness: {softness['academic_mean_softness']}")

    with open(RESULTS_DIR / "endpoint_summary.json", "w") as f:
        json.dump(softness, f, indent=2)

    print("\n--- Stock Analysis ---")
    stock_results = run_stock_analysis(trials)

    with open(RESULTS_DIR / "stock_summary.json", "w") as f:
        json.dump(stock_results, f, indent=2, default=str)

    print("\n--- Correlation Analysis ---")
    sponsor_stats = build_sponsor_stats(sponsor_rates, softness, stock_results)
    correlations = correlate_money_and_outcomes(sponsor_stats)
    print(f"  Correlations: {json.dumps(correlations, indent=2)}")

    with open(RESULTS_DIR / "correlation_summary.json", "w") as f:
        json.dump(correlations, f, indent=2)

    return {
        "bias": rates,
        "endpoints": softness,
        "stocks": stock_results,
        "correlations": correlations,
    }


def run_stock_analysis(trials):
    """Run event study on stock prices around result postings."""
    stocks_dir = DATA_DIR / "stocks"
    results = {"events": [], "summary": {}}

    if not stocks_dir.exists():
        print("  No stock data cached — skipping stock analysis")
        return results

    bench_path = stocks_dir / f"{BENCHMARK_TICKER}.csv"
    if not bench_path.exists():
        print(f"  No benchmark ({BENCHMARK_TICKER}) data — skipping")
        return results

    bench_df = pd.read_csv(bench_path, parse_dates=["date"])

    for sponsor in SPONSORS:
        ticker = sponsor.get("ticker")
        if not ticker:
            continue
        stock_path = stocks_dir / f"{ticker}.csv"
        if not stock_path.exists():
            continue

        stock_df = pd.read_csv(stock_path, parse_dates=["date"])
        sponsor_trials = [t for t in trials if t.get("sponsor") == sponsor["name"] and t.get("results_date")]

        for trial in sponsor_trials:
            es = event_study_single(stock_df, bench_df, trial["results_date"])
            if es:
                es["nct_id"] = trial["nct_id"]
                es["sponsor"] = sponsor["name"]
                es["ticker"] = ticker
                es["favorable"] = trial.get("favorable")
                es["results_date"] = trial["results_date"]
                results["events"].append(es)

    if results["events"]:
        cars = [e["car_full"] for e in results["events"]]
        pre_cars = [e["car_pre"] for e in results["events"]]
        fav_cars = [e["car_full"] for e in results["events"] if e.get("favorable") is True]
        unfav_cars = [e["car_full"] for e in results["events"] if e.get("favorable") is False]

        results["summary"] = {
            "n_events": len(results["events"]),
            "mean_car": round(float(np.mean(cars)), 4),
            "mean_pre_car": round(float(np.mean(pre_cars)), 4),
            "mean_car_favorable": round(float(np.mean(fav_cars)), 4) if fav_cars else None,
            "mean_car_unfavorable": round(float(np.mean(unfav_cars)), 4) if unfav_cars else None,
        }
        print(f"  {len(results['events'])} events analyzed")
        print(f"  Mean CAR: {results['summary']['mean_car']}")
        print(f"  Mean pre-CAR (leakage): {results['summary']['mean_pre_car']}")

    return results


def build_sponsor_stats(sponsor_rates, softness, stock_results):
    """Build per-sponsor stats for correlation analysis."""
    stats = []
    rate_map = {s["name"]: s for s in sponsor_rates}

    for sponsor in SPONSORS:
        name = sponsor["name"]
        s = {
            "name": name,
            "favorable_rate": rate_map.get(name, {}).get("rate"),
            "mean_softness": None,
            "mean_pre_car": None,
            "market_cap": None,
        }

        # Get market cap from yfinance cache if available
        ticker = sponsor.get("ticker")
        if ticker:
            stock_path = DATA_DIR / "stocks" / f"{ticker}.csv"
            if stock_path.exists():
                df = pd.read_csv(stock_path, parse_dates=["date"])
                if not df.empty:
                    latest_close = df.iloc[-1]["close"]
                    s["market_cap"] = latest_close  # proxy (price, not full market cap)

        # Get pre-CAR from stock analysis
        sponsor_events = [e for e in stock_results.get("events", []) if e.get("sponsor") == name]
        if sponsor_events:
            s["mean_pre_car"] = round(float(np.mean([e["car_pre"] for e in sponsor_events])), 4)

        stats.append(s)

    return stats


def main():
    print("=" * 60)
    print("MoneyTrail Pipeline")
    print("=" * 60)

    trials = load_or_collect_trials()
    if not trials:
        print("No trial data available. Run data collection first.")
        return

    results = run_analysis(trials)

    print("\n" + "=" * 60)
    print("Pipeline Complete")
    print("=" * 60)


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Commit**

---

### Task 7: Interactive dashboard

**Files:**
- Create: `C:\Models\MoneyTrail\build_dashboard.py`

- [ ] **Step 1: Implement dashboard generator**

Build single-file HTML dashboard with 8 sections: hero stats, sponsor leaderboard, bias panel, endpoint softness chart, stock event study, leakage panel, correlation scatterplots, methodology.

Canvas-based charts (no external dependencies). Read from results/*.json files.

- [ ] **Step 2: Run dashboard build**

Run: `cd C:\Models\MoneyTrail && python build_dashboard.py`

- [ ] **Step 3: Verify in browser**

- [ ] **Step 4: Commit**

---

### Task 8: Data collection execution (CT.gov + stocks)

- [ ] **Step 1: Collect CT.gov trial data using MCP tools**

For each of the 20 sponsors, use `search_by_sponsor` and `get_trial_details` MCP tools to collect trials with results. Save to `data/trials/`.

- [ ] **Step 2: Collect stock price data**

Run: `cd C:\Models\MoneyTrail && python collect_stocks.py`

- [ ] **Step 3: Run full pipeline**

Run: `cd C:\Models\MoneyTrail && python run_pipeline.py`

- [ ] **Step 4: Run full test suite**

Run: `cd C:\Models\MoneyTrail && python -m pytest tests/ -v`
Expected: 25+ tests pass

- [ ] **Step 5: Build dashboard**

Run: `cd C:\Models\MoneyTrail && python build_dashboard.py`

- [ ] **Step 6: Commit and update INDEX.md**
