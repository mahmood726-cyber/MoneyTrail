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

from analyze_bias import compute_favorable_rates, compute_risk_ratio, compute_risk_ratio_ci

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

def test_risk_ratio_ci():
    # a=10,n1=50,c=5,n2=50 -> RR=2.0; log-normal SE=sqrt(0.26)=0.5099
    # 95% CI approx (0.736, 5.433), hand-computed / metafor-consistent
    lo, hi = compute_risk_ratio_ci(10, 50, 5, 50)
    assert lo == 0.736
    assert hi == 5.433

def test_risk_ratio_ci_zero_cell():
    # Zero events in either arm -> log-normal SE undefined -> (None, None)
    assert compute_risk_ratio_ci(0, 50, 5, 50) == (None, None)
    assert compute_risk_ratio_ci(10, 50, 0, 50) == (None, None)
    assert compute_risk_ratio_ci(10, 0, 5, 50) == (None, None)
