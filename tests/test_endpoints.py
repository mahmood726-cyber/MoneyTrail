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
