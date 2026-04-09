# tests/test_correlation.py
import sys, os
import platform as _platform

# Windows scipy deadlock fix
if sys.platform == "win32":
    try:
        _platform._wmi_query = lambda *a, **k: ("10.0.26100", "1", "Multiprocessor Free", 0, 0)
    except Exception:
        pass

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
