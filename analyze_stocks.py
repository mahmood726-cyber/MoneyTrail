# analyze_stocks.py
"""Stock market event study: abnormal returns around trial result postings."""

import sys
import platform as _platform

if sys.platform == "win32":
    try:
        _platform._wmi_query = lambda *a, **k: ("10.0.26100", "1", "Multiprocessor Free", 0, 0)
    except Exception:
        pass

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
    if np.any(closes[:-1] == 0):
        return None
    stock_ret = np.diff(closes) / closes[:-1]

    bench_closes = bench_prices["close"].values
    if np.any(bench_closes[:-1] == 0):
        return None
    # Align bench to stock dates
    bench_df = bench_prices.set_index("date")
    aligned_bench = bench_df.reindex(stock_prices["date"], method="ffill")
    if aligned_bench["close"].isna().any():
        return None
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
