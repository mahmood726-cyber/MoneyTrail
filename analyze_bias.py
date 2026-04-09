# analyze_bias.py
"""Funding effect analysis: industry vs academic outcome rates."""

import sys
import math
import platform as _platform

if sys.platform == "win32":
    try:
        _platform._wmi_query = lambda *a, **k: ("10.0.26100", "1", "Multiprocessor Free", 0, 0)
    except Exception:
        pass

import numpy as np
from scipy.stats import chi2_contingency, norm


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


def compute_risk_ratio_ci(ind_fav, ind_total, acad_fav, acad_total, alpha=0.05):
    """Compute confidence interval for the risk ratio using log-normal method."""
    if ind_fav == 0 or acad_fav == 0 or ind_total == 0 or acad_total == 0:
        return None, None
    rr = (ind_fav / ind_total) / (acad_fav / acad_total)
    log_rr = math.log(rr)
    se = math.sqrt(1/ind_fav - 1/ind_total + 1/acad_fav - 1/acad_total)
    z = norm.ppf(1 - alpha/2)
    ci_lower = math.exp(log_rr - z * se)
    ci_upper = math.exp(log_rr + z * se)
    return round(ci_lower, 3), round(ci_upper, 3)


def compute_chi_square(ind_fav, ind_total, acad_fav, acad_total):
    """Chi-square test for independence of sponsor type and outcome."""
    table = [
        [ind_fav, ind_total - ind_fav],
        [acad_fav, acad_total - acad_fav],
    ]
    if any(sum(row) == 0 for row in table) or any(sum(col) == 0 for col in zip(*table)):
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
