# tests/test_bias.py
import sys, os
import platform as _platform

# Windows scipy deadlock fix
if sys.platform == "win32":
    try:
        _platform._wmi_query = lambda *a, **k: ("10.0.26100", "1", "Multiprocessor Free", 0, 0)
    except Exception:
        pass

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
