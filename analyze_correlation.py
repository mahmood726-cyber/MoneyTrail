# analyze_correlation.py
"""Correlation between financial metrics and trial outcome favorability."""

import sys
import platform as _platform

if sys.platform == "win32":
    try:
        _platform._wmi_query = lambda *a, **k: ("10.0.26100", "1", "Multiprocessor Free", 0, 0)
    except Exception:
        pass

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
    last_close_prices = [s.get("last_close_price") for s in sponsor_stats]
    fav_rates = [s.get("favorable_rate") for s in sponsor_stats]
    softness = [s.get("mean_softness") for s in sponsor_stats]
    pre_cars = [s.get("mean_pre_car") for s in sponsor_stats]

    results = {}
    if last_close_prices and fav_rates:
        results["last_close_price_vs_favorable_rate"] = compute_rank_correlation(last_close_prices, fav_rates)
    if last_close_prices and softness:
        results["last_close_price_vs_softness"] = compute_rank_correlation(last_close_prices, softness)
    if last_close_prices and pre_cars:
        results["last_close_price_vs_pre_car"] = compute_rank_correlation(last_close_prices, pre_cars)

    return results
