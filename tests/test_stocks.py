# tests/test_stocks.py
import sys, os
import platform as _platform

# Windows scipy deadlock fix
if sys.platform == "win32":
    try:
        _platform._wmi_query = lambda *a, **k: ("10.0.26100", "1", "Multiprocessor Free", 0, 0)
    except Exception:
        pass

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
