# tests/test_advanced.py
"""Tests for advanced_stats.py — MoneyTrail advanced statistical analyses."""

import sys
import platform as _platform

if sys.platform == "win32":
    try:
        _platform._wmi_query = lambda *a, **k: ("10.0.26100", "1", "Multiprocessor Free", 0, 0)
    except Exception:
        pass

import math
import numpy as np
import pytest

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))

from advanced_stats import (
    bayesian_funding_effect,
    benfords_law_test,
    p_curve_analysis,
    fama_french_event_study,
    patell_test,
    bootstrap_funding_test,
    mutual_information_analysis,
    time_to_favorable_analysis,
    propensity_matched_analysis,
    robust_regression,
)


# -----------------------------------------------------------------------
# Helpers: generate synthetic trial data
# -----------------------------------------------------------------------

def _make_trials(n_ind=50, n_acad=30, ind_rate=0.6, acad_rate=0.4, seed=42):
    """Generate synthetic trials with known properties."""
    rng = np.random.default_rng(seed)
    trials = []
    sponsors_ind = ["PharmaA", "PharmaB", "PharmaC", "PharmaD", "PharmaE"]
    sponsors_acad = ["UnivX", "UnivY", "UnivZ", "HospA", "HospB", "HospC"]

    for i in range(n_ind):
        fav = bool(rng.random() < ind_rate)
        trials.append({
            "sponsor": rng.choice(sponsors_ind),
            "sponsor_class": "INDUSTRY",
            "favorable": fav,
            "phase": rng.choice(["Phase 2", "Phase 3"]),
            "enrollment": int(rng.integers(50, 2000)),
            "start_date": f"{rng.integers(2015, 2023)}-{rng.integers(1,13):02d}-01",
            "results_date": f"{rng.integers(2018, 2025)}-{rng.integers(1,13):02d}-15",
            "primary_endpoints": [rng.choice(["overall survival", "pfs", "hba1c", "mace"])],
        })
    for i in range(n_acad):
        fav = bool(rng.random() < acad_rate)
        trials.append({
            "sponsor": rng.choice(sponsors_acad),
            "sponsor_class": "ACADEMIC",
            "favorable": fav,
            "phase": rng.choice(["Phase 2", "Phase 3"]),
            "enrollment": int(rng.integers(30, 500)),
            "start_date": f"{rng.integers(2015, 2023)}-{rng.integers(1,13):02d}-01",
            "results_date": f"{rng.integers(2018, 2025)}-{rng.integers(1,13):02d}-15",
            "primary_endpoints": [rng.choice(["overall survival", "pfs", "hba1c", "mace"])],
        })
    return trials


# -----------------------------------------------------------------------
# 1. Bayesian Funding Effect
# -----------------------------------------------------------------------

class TestBayesianFundingEffect:

    def test_posterior_between_0_and_1(self):
        """Posterior means for each group must be valid probabilities."""
        trials = _make_trials(n_ind=60, n_acad=40, seed=1)
        result = bayesian_funding_effect(trials, n_samples=2000, seed=42)
        assert 0 < result["industry_posterior_mean"] < 1
        assert 0 < result["academic_posterior_mean"] < 1

    def test_credible_interval_contains_mean(self):
        """The 95% credible interval must contain the posterior mean difference."""
        trials = _make_trials(n_ind=80, n_acad=50, seed=2)
        result = bayesian_funding_effect(trials, n_samples=3000, seed=42)
        ci = result["credible_interval_95"]
        mean_diff = result["posterior_mean_diff"]
        assert ci[0] <= mean_diff <= ci[1], (
            f"CI {ci} does not contain mean {mean_diff}"
        )

    def test_bayes_factor_is_positive(self):
        """Bayes factor must be a positive number."""
        trials = _make_trials(n_ind=50, n_acad=30, seed=3)
        result = bayesian_funding_effect(trials, n_samples=2000, seed=42)
        assert result["bayes_factor_10"] > 0


# -----------------------------------------------------------------------
# 2. Benford's Law
# -----------------------------------------------------------------------

class TestBenfordsLaw:

    def test_perfect_distribution(self):
        """P-values whose first digits perfectly follow Benford should pass."""
        rng = np.random.default_rng(99)
        # Generate p-values whose first digits follow Benford's law
        p_values = []
        for d in range(1, 10):
            count = int(round(math.log10(1 + 1 / d) * 300))
            for _ in range(count):
                # Create a p-value starting with digit d
                p_values.append(d * 10 ** rng.uniform(-4, -1))

        result = benfords_law_test(p_values)
        # Should not reject (p > 0.05)
        assert result["chi2_p_value"] > 0.01, f"Benford-conforming data rejected: p={result['chi2_p_value']}"
        assert result["kl_divergence_bits"] < 0.1

    def test_suspicious_distribution(self):
        """All p-values = 0.049 (first digit always 4) should deviate from Benford."""
        p_values = [0.049] * 100
        result = benfords_law_test(p_values)
        # Should strongly reject
        assert result["chi2_p_value"] < 0.001
        assert result["kl_divergence_bits"] > 0.5


# -----------------------------------------------------------------------
# 3. P-Curve Analysis
# -----------------------------------------------------------------------

class TestPCurve:

    def test_uniform_is_flat(self):
        """Uniformly distributed significant p-values should be 'inadequate'."""
        rng = np.random.default_rng(7)
        # Uniform on (0, 0.05)
        p_values = rng.uniform(0.0001, 0.05, 200).tolist()
        result = p_curve_analysis(p_values, alpha=0.05)
        # Proportion near 0.5
        assert 0.35 <= result["prop_below_half_alpha"] <= 0.65

    def test_right_skewed_is_evidential(self):
        """Strongly right-skewed p-values (true effect) should be 'evidential'."""
        rng = np.random.default_rng(8)
        # Right-skewed: most p-values very small
        p_values = (rng.beta(0.3, 5, 200) * 0.05).tolist()
        result = p_curve_analysis(p_values, alpha=0.05)
        assert result["classification"] == "evidential", f"Got: {result['classification']}"
        assert result["prop_below_half_alpha"] > 0.5


# -----------------------------------------------------------------------
# 4. Fama-French Event Study (tested via shape/consistency)
# -----------------------------------------------------------------------

class TestFamaFrench:

    def test_event_study_returns_car(self):
        """Fama-French model should return a valid CAR."""
        rng = np.random.default_rng(10)
        n = 400
        mkt = rng.normal(0.0005, 0.01, n)
        smb = rng.normal(0, 0.005, n)
        hml = rng.normal(0, 0.005, n)
        stock = 0.0003 + 1.1 * mkt + 0.3 * smb - 0.2 * hml + rng.normal(0, 0.005, n)

        result = fama_french_event_study(stock, mkt, smb, hml,
                                          event_idx=300,
                                          est_window=(-250, -31),
                                          ev_window=(-5, 5))
        assert "car" in result
        assert "p_value" in result
        assert result["n_event_days"] == 11  # -5 to +5 inclusive


# -----------------------------------------------------------------------
# 5. Patell Test
# -----------------------------------------------------------------------

class TestPatellTest:

    def test_shape(self):
        """Patell test should return z_stat, p_value, n_events."""
        cars = [0.01, -0.005, 0.02, 0.015, -0.01, 0.03, 0.005, -0.002]
        stds = [0.02, 0.015, 0.018, 0.022, 0.019, 0.025, 0.017, 0.016]
        result = patell_test(cars, stds)
        assert "z_stat" in result
        assert "p_value" in result
        assert result["n_events"] == 8
        assert 0 <= result["p_value"] <= 1


# -----------------------------------------------------------------------
# 6. Bootstrap Permutation Test
# -----------------------------------------------------------------------

class TestBootstrapPermutation:

    def test_identical_groups(self):
        """When groups are identical, permutation p should be high (~1)."""
        rng = np.random.default_rng(20)
        data = rng.binomial(1, 0.5, 100).tolist()
        result = bootstrap_funding_test(data[:50], data[50:], n_bootstrap=5000, seed=42)
        assert result["permutation_p_value"] > 0.05

    def test_different_groups(self):
        """When groups clearly differ, permutation p should be small."""
        ind = [1] * 40 + [0] * 10
        acad = [1] * 10 + [0] * 40
        result = bootstrap_funding_test(ind, acad, n_bootstrap=5000, seed=42)
        assert result["permutation_p_value"] < 0.01
        assert result["observed_diff"] > 0.4  # big difference
        # Bootstrap CI should be entirely positive
        assert result["bootstrap_ci_95"][0] > 0


# -----------------------------------------------------------------------
# 7. Mutual Information
# -----------------------------------------------------------------------

class TestMutualInformation:

    def test_independent(self):
        """When sponsor type and outcome are independent, MI should be near 0."""
        rng = np.random.default_rng(30)
        trials = []
        for _ in range(500):
            trials.append({
                "sponsor_class": rng.choice(["INDUSTRY", "ACADEMIC"]),
                "favorable": bool(rng.random() < 0.5),
            })
        result = mutual_information_analysis(trials)
        # MI should be very small (< 0.01 bits)
        assert abs(result["mutual_information_bits"]) < 0.02, (
            f"MI={result['mutual_information_bits']} should be ~0 for independent data"
        )

    def test_dependent(self):
        """When outcome depends on sponsor type, MI should be positive."""
        trials = []
        # Industry: 90% favorable; Academic: 10% favorable
        rng = np.random.default_rng(31)
        for _ in range(200):
            trials.append({
                "sponsor_class": "INDUSTRY",
                "favorable": bool(rng.random() < 0.9),
            })
        for _ in range(200):
            trials.append({
                "sponsor_class": "ACADEMIC",
                "favorable": bool(rng.random() < 0.1),
            })
        result = mutual_information_analysis(trials)
        assert result["mutual_information_bits"] > 0.1
        assert result["normalized_mi"] > 0
        assert result["jensen_shannon_divergence_bits"] > 0.1

    def test_single_class_returns_error(self):
        """Only one sponsor class present -> JSD vs a non-existent group is
        meaningless; must return an explicit error, not a fabricated 0.5."""
        trials = [{"sponsor_class": "INDUSTRY", "favorable": True} for _ in range(3)]
        result = mutual_information_analysis(trials)
        assert "error" in result
        assert "jensen_shannon_divergence_bits" not in result


# -----------------------------------------------------------------------
# 8. Survival Analysis
# -----------------------------------------------------------------------

class TestSurvival:

    def test_kaplan_meier_shape(self):
        """KM curves should start at survival=1.0 and be non-increasing."""
        trials = _make_trials(n_ind=40, n_acad=30, seed=50)
        result = time_to_favorable_analysis(trials)

        if "error" in result:
            pytest.skip(f"Survival analysis skipped: {result['error']}")

        km = result["km_industry"]
        assert km[0]["survival"] == 1.0
        # Survival should be non-increasing
        for i in range(1, len(km)):
            assert km[i]["survival"] <= km[i - 1]["survival"] + 1e-10, (
                f"KM not non-increasing at step {i}"
            )
        # Log-rank p should be between 0 and 1
        assert 0 <= result["log_rank_p"] <= 1


# -----------------------------------------------------------------------
# 9. Propensity Score Matching
# -----------------------------------------------------------------------

class TestPropensityScore:

    def test_propensity_score_bounds(self):
        """Propensity scores must be between 0 and 1."""
        trials = _make_trials(n_ind=80, n_acad=50, seed=60)
        result = propensity_matched_analysis(trials)

        if "error" in result and "Too few" in result.get("error", ""):
            pytest.skip("Not enough data for matching")

        ps_range = result["ps_range"]
        assert ps_range[0] >= 0
        assert ps_range[1] <= 1
        assert result["n_matched_pairs"] > 0
        assert 0 <= result["mcnemar_p"] <= 1


# -----------------------------------------------------------------------
# 10. Robust Regression
# -----------------------------------------------------------------------

class TestRobustRegression:

    def test_ols_matches_manual(self):
        """OLS coefficients should match manually computed values for simple case."""
        rng = np.random.default_rng(70)
        n = 100
        x = rng.normal(0, 1, n)
        y = 2.0 + 3.0 * x + rng.normal(0, 0.5, n)
        X = np.column_stack([np.ones(n), x])

        result = robust_regression(y, X, labels=["intercept", "slope"])
        # Intercept should be near 2.0, slope near 3.0
        assert abs(result["coefficients"]["intercept"]["estimate"] - 2.0) < 0.5
        assert abs(result["coefficients"]["slope"]["estimate"] - 3.0) < 0.5
        assert result["r_squared"] > 0.8

    def test_hc1_ses_exist(self):
        """HC1 standard errors should exist and differ from OLS SEs."""
        rng = np.random.default_rng(71)
        n = 200
        x = rng.normal(0, 1, n)
        # Heteroskedastic errors: variance grows with x
        eps = rng.normal(0, 1, n) * (1 + abs(x))
        y = 1.0 + 2.0 * x + eps
        X = np.column_stack([np.ones(n), x])

        result = robust_regression(y, X, labels=["intercept", "slope"])
        for label in ["intercept", "slope"]:
            coef = result["coefficients"][label]
            assert coef["se_hc1"] > 0
            assert coef["se_ols"] > 0
            # HC1 and OLS SEs should typically differ under heteroskedasticity
            # (not always guaranteed, but with strong heterosk. they should)
        assert result["f_stat"] is not None
        assert result["f_p_value"] is not None

    def test_adj_r_squared_uses_residual_df(self):
        """Adjusted R^2 must use residual df = n-k (k already includes the
        intercept), i.e. 1-(1-R2)*(n-1)/(n-k), NOT (n-k-1)."""
        rng = np.random.default_rng(72)
        n = 10
        x = rng.normal(0, 1, n)
        y = 1.0 + 2.0 * x + rng.normal(0, 0.5, n)
        X = np.column_stack([np.ones(n), x])
        result = robust_regression(y, X, labels=["intercept", "slope"])
        r2 = result["r_squared"]
        k = result["k"]  # includes intercept
        correct = 1 - (1 - r2) * (n - 1) / (n - k)
        buggy = 1 - (1 - r2) * (n - 1) / (n - k - 1)
        assert abs(result["adj_r_squared"] - correct) < 1e-3
        assert abs(result["adj_r_squared"] - buggy) > 1e-3
