# advanced_stats.py
"""Advanced statistical analyses for the MoneyTrail project.

Implements Bayesian hierarchical models, Benford's law, p-curve analysis,
Fama-French event studies, bootstrap permutation tests, information-theoretic
measures, survival analysis, propensity score matching, and robust regression.
"""

import sys
import platform as _platform

if sys.platform == "win32":
    try:
        _platform._wmi_query = lambda *a, **k: ("10.0.26100", "1", "Multiprocessor Free", 0, 0)
    except Exception:
        pass

import math
import numpy as np
from scipy import stats as sp_stats
from scipy.special import gammaln, digamma
from scipy.optimize import minimize


# ---------------------------------------------------------------------------
# Utility: seeded PRNG (xoshiro128** for reproducibility)
# ---------------------------------------------------------------------------

def _xoshiro128ss_seed(seed):
    """Initialize xoshiro128** state from a 32-bit seed via splitmix32."""
    state = np.zeros(4, dtype=np.uint32)
    s = np.uint32(seed)
    for i in range(4):
        s = np.uint32(s + np.uint32(0x9E3779B9))
        z = s
        z = np.uint32((z ^ (z >> np.uint32(16))) * np.uint32(0x85EBCA6B))
        z = np.uint32((z ^ (z >> np.uint32(13))) * np.uint32(0xC2B2AE35))
        z = np.uint32(z ^ (z >> np.uint32(16)))
        state[i] = z
    return state


def _rotl(x, k):
    x = np.uint32(x)
    k = np.uint32(k)
    return np.uint32((x << k) | (x >> np.uint32(32 - k)))


def _xoshiro128ss_next(state):
    """Generate next uint32 from xoshiro128** and update state in-place."""
    s = state.copy()
    result = np.uint32(_rotl(np.uint32(s[1] * np.uint32(5)), np.uint32(7)) * np.uint32(9))
    t = np.uint32(s[1] << np.uint32(9))
    s[2] ^= s[0]
    s[3] ^= s[1]
    s[1] ^= s[2]
    s[0] ^= s[3]
    s[2] ^= t
    s[3] = _rotl(s[3], np.uint32(11))
    state[:] = s
    return result


# For practical purposes in this module we use numpy's Generator for
# the heavy lifting (Beta sampling, normal sampling) but seed it
# deterministically.

def _make_rng(seed):
    """Create a numpy Generator from seed for reproducible sampling."""
    return np.random.default_rng(seed)


# ---------------------------------------------------------------------------
# 1. Bayesian Hierarchical Funding Effect Model
# ---------------------------------------------------------------------------

def bayesian_funding_effect(trials: list, n_samples=5000, seed=42) -> dict:
    """Bayesian hierarchical model for industry vs academic favorable rates.

    Each sponsor has theta_i ~ Beta(alpha_g, beta_g) where g is the group
    (industry or academic).  We use Gibbs sampling with conjugate updates.

    Returns dict with posterior samples, credible intervals, Bayes factor, etc.
    """
    rng = _make_rng(seed)

    # Partition trials by sponsor and group
    sponsor_data = {}  # sponsor_name -> {"successes": int, "failures": int, "group": str}
    for t in trials:
        if t.get("favorable") is None:
            continue
        s = t.get("sponsor", "Unknown")
        if s not in sponsor_data:
            group = "industry" if t.get("sponsor_class") == "INDUSTRY" else "academic"
            sponsor_data[s] = {"successes": 0, "failures": 0, "group": group}
        if t["favorable"]:
            sponsor_data[s]["successes"] += 1
        else:
            sponsor_data[s]["failures"] += 1

    industry_sponsors = [k for k, v in sponsor_data.items() if v["group"] == "industry"]
    academic_sponsors = [k for k, v in sponsor_data.items() if v["group"] == "academic"]

    if not industry_sponsors or not academic_sponsors:
        return {
            "error": "Need both industry and academic sponsors",
            "posterior_mean_diff": None,
            "credible_interval_95": None,
            "prob_industry_gt_academic": None,
            "bayes_factor": None,
        }

    # Gibbs sampling
    # Hyperpriors: alpha_g, beta_g for each group
    # We use a vague hyperprior: alpha_g, beta_g ~ Gamma(1, 0.1)
    # For tractability we use Metropolis-within-Gibbs for hyperparameters

    # Initialize
    alpha_ind, beta_ind = 2.0, 2.0
    alpha_acad, beta_acad = 2.0, 2.0

    # Initialize theta_i at MLE
    thetas = {}
    for s, d in sponsor_data.items():
        n = d["successes"] + d["failures"]
        thetas[s] = (d["successes"] + 0.5) / (n + 1.0) if n > 0 else 0.5

    # Storage
    industry_means = np.zeros(n_samples)
    academic_means = np.zeros(n_samples)
    diff_samples = np.zeros(n_samples)

    # Metropolis step size
    step = 0.3

    def log_beta_likelihood(thetas_group, alpha, beta_param):
        """Log-likelihood of group thetas under Beta(alpha, beta_param)."""
        ll = 0.0
        for th in thetas_group:
            th_c = np.clip(th, 1e-10, 1 - 1e-10)
            ll += (alpha - 1) * math.log(th_c) + (beta_param - 1) * math.log(1 - th_c)
            ll += gammaln(alpha + beta_param) - gammaln(alpha) - gammaln(beta_param)
        return ll

    def log_gamma_prior(x, shape=1.0, rate=0.1):
        """Log Gamma(shape, rate) density."""
        if x <= 0:
            return -np.inf
        return (shape - 1) * math.log(x) - rate * x

    for i in range(n_samples):
        # Step 1: Sample theta_i | data, hyperparams
        for s, d in sponsor_data.items():
            if d["group"] == "industry":
                a, b = alpha_ind, beta_ind
            else:
                a, b = alpha_acad, beta_acad
            thetas[s] = rng.beta(a + d["successes"], b + d["failures"])

        # Step 2: Metropolis update for hyperparameters
        # Industry group
        ind_thetas = [thetas[s] for s in industry_sponsors]

        for _ in range(2):  # 2 MH steps per iteration for mixing
            # alpha_ind
            prop = alpha_ind + rng.normal(0, step)
            if prop > 0:
                log_r = (log_beta_likelihood(ind_thetas, prop, beta_ind)
                         + log_gamma_prior(prop)
                         - log_beta_likelihood(ind_thetas, alpha_ind, beta_ind)
                         - log_gamma_prior(alpha_ind))
                if math.log(rng.random() + 1e-300) < log_r:
                    alpha_ind = prop

            # beta_ind
            prop = beta_ind + rng.normal(0, step)
            if prop > 0:
                log_r = (log_beta_likelihood(ind_thetas, alpha_ind, prop)
                         + log_gamma_prior(prop)
                         - log_beta_likelihood(ind_thetas, alpha_ind, beta_ind)
                         - log_gamma_prior(beta_ind))
                if math.log(rng.random() + 1e-300) < log_r:
                    beta_ind = prop

        # Academic group
        acad_thetas = [thetas[s] for s in academic_sponsors]

        for _ in range(2):
            prop = alpha_acad + rng.normal(0, step)
            if prop > 0:
                log_r = (log_beta_likelihood(acad_thetas, prop, beta_acad)
                         + log_gamma_prior(prop)
                         - log_beta_likelihood(acad_thetas, alpha_acad, beta_acad)
                         - log_gamma_prior(alpha_acad))
                if math.log(rng.random() + 1e-300) < log_r:
                    alpha_acad = prop

            prop = beta_acad + rng.normal(0, step)
            if prop > 0:
                log_r = (log_beta_likelihood(acad_thetas, alpha_acad, prop)
                         + log_gamma_prior(prop)
                         - log_beta_likelihood(acad_thetas, alpha_acad, beta_acad)
                         - log_gamma_prior(beta_acad))
                if math.log(rng.random() + 1e-300) < log_r:
                    beta_acad = prop

        # Record group means
        ind_mean = float(np.mean(ind_thetas))
        acad_mean = float(np.mean(acad_thetas))
        industry_means[i] = ind_mean
        academic_means[i] = acad_mean
        diff_samples[i] = ind_mean - acad_mean

    # Discard burn-in (first 20%)
    burn = n_samples // 5
    diff_post = diff_samples[burn:]
    ind_post = industry_means[burn:]
    acad_post = academic_means[burn:]

    post_mean = float(np.mean(diff_post))
    ci_low = float(np.percentile(diff_post, 2.5))
    ci_high = float(np.percentile(diff_post, 97.5))
    prob_ind_gt = float(np.mean(diff_post > 0))

    # Savage-Dickey Bayes factor (BF10: industry != academic)
    # Under H0: diff = 0. BF = prior_density_at_0 / posterior_density_at_0
    # Prior for diff is roughly N(0, 0.25) (vague). Posterior: kernel density at 0
    from scipy.stats import gaussian_kde
    if len(np.unique(diff_post)) > 2:
        kde = gaussian_kde(diff_post)
        post_density_0 = float(kde(0.0)[0])
    else:
        post_density_0 = 1.0
    prior_density_0 = float(sp_stats.norm.pdf(0, 0, 0.25))
    bf10 = prior_density_0 / max(post_density_0, 1e-10)

    return {
        "posterior_mean_diff": round(post_mean, 4),
        "credible_interval_95": (round(ci_low, 4), round(ci_high, 4)),
        "prob_industry_gt_academic": round(prob_ind_gt, 4),
        "bayes_factor_10": round(bf10, 4),
        "industry_posterior_mean": round(float(np.mean(ind_post)), 4),
        "academic_posterior_mean": round(float(np.mean(acad_post)), 4),
        "n_industry_sponsors": len(industry_sponsors),
        "n_academic_sponsors": len(academic_sponsors),
        "n_samples_effective": len(diff_post),
        "diff_samples": diff_post.tolist(),
    }


# ---------------------------------------------------------------------------
# 2. Benford's Law Analysis on P-values
# ---------------------------------------------------------------------------

def benfords_law_test(p_values: list, group_label="all") -> dict:
    """Test whether first significant digits of p-values follow Benford's law.

    Computes chi-square goodness-of-fit and KL divergence from Benford.
    """
    # Benford's expected distribution for digits 1-9
    benford_expected = {d: math.log10(1 + 1 / d) for d in range(1, 10)}

    # Extract first significant digit from each p-value
    first_digits = []
    for p in p_values:
        if p is None or not np.isfinite(p) or p <= 0:
            continue
        # Get first significant digit
        # e.g., 0.032 -> first significant digit = 3
        s = f"{p:.15e}"  # scientific notation
        # Extract mantissa digit
        for ch in s:
            if ch.isdigit() and ch != '0':
                first_digits.append(int(ch))
                break

    if len(first_digits) < 5:
        return {
            "group": group_label,
            "n_values": len(first_digits),
            "error": "Too few p-values for analysis",
        }

    n = len(first_digits)
    observed = {d: 0 for d in range(1, 10)}
    for d in first_digits:
        if 1 <= d <= 9:
            observed[d] += 1

    # Observed and expected frequencies
    obs_freq = np.array([observed[d] for d in range(1, 10)], dtype=float)
    exp_freq = np.array([benford_expected[d] * n for d in range(1, 10)], dtype=float)

    # Chi-square test
    # Avoid zero expected (should not happen with Benford)
    chi2 = float(np.sum((obs_freq - exp_freq) ** 2 / np.where(exp_freq > 0, exp_freq, 1)))
    chi2_p = float(1 - sp_stats.chi2.cdf(chi2, df=8))  # 9 categories - 1

    # KL divergence: D_KL(observed || Benford)
    obs_prob = obs_freq / n
    exp_prob = np.array([benford_expected[d] for d in range(1, 10)])
    # Avoid log(0)
    kl_div = 0.0
    for i in range(9):
        if obs_prob[i] > 0:
            kl_div += obs_prob[i] * math.log2(obs_prob[i] / exp_prob[i])

    return {
        "group": group_label,
        "n_values": n,
        "observed_distribution": {str(d): int(observed[d]) for d in range(1, 10)},
        "expected_distribution": {str(d): round(benford_expected[d] * n, 2) for d in range(1, 10)},
        "observed_proportions": {str(d): round(obs_prob[d - 1], 4) for d in range(1, 10)},
        "benford_proportions": {str(d): round(benford_expected[d], 4) for d in range(1, 10)},
        "chi2": round(chi2, 4),
        "chi2_df": 8,
        "chi2_p_value": round(chi2_p, 6),
        "kl_divergence_bits": round(kl_div, 6),
    }


# ---------------------------------------------------------------------------
# 3. P-Curve Analysis (Simonsohn et al. 2014)
# ---------------------------------------------------------------------------

def p_curve_analysis(p_values: list, alpha=0.05) -> dict:
    """P-curve analysis: test for evidential value or p-hacking.

    Significant p-values should be right-skewed (more small values) if
    there is a true effect, uniform under no effect, and left-skewed
    under p-hacking.
    """
    # Filter to significant p-values only
    sig_p = [p for p in p_values if p is not None and np.isfinite(p) and 0 < p < alpha]

    if len(sig_p) < 3:
        return {
            "n_significant": len(sig_p),
            "n_total": len(p_values),
            "error": "Too few significant p-values for analysis",
        }

    n = len(sig_p)
    sig_arr = np.array(sig_p)

    # Proportion below alpha/2
    n_below_half = int(np.sum(sig_arr < alpha / 2))
    prop_below_half = n_below_half / n

    # Binomial test: under H0 (uniform on [0, alpha]), P(p < alpha/2) = 0.5
    binom_p = float(sp_stats.binom_test(n_below_half, n, 0.5)
                     if hasattr(sp_stats, 'binom_test')
                     else sp_stats.binomtest(n_below_half, n, 0.5).pvalue)

    # Fisher's method: under H0, p_i/alpha ~ Uniform(0,1)
    # So -2*ln(p_i/alpha) ~ chi2(2) and sum ~ chi2(2*n)
    pp = sig_arr / alpha  # pp_i = p_i / alpha, should be Uniform(0,1) under H0
    pp = np.clip(pp, 1e-300, 1.0)
    fisher_stat = float(-2 * np.sum(np.log(pp)))
    fisher_df = 2 * n
    fisher_p = float(1 - sp_stats.chi2.cdf(fisher_stat, fisher_df))

    # Skewness test: under H0, pp ~ U(0,1), mean should be 0.5
    mean_pp = float(np.mean(pp))

    # Classification
    if fisher_p < 0.05 and prop_below_half > 0.5:
        classification = "evidential"
    elif fisher_p > 0.95 or prop_below_half < 0.35:
        classification = "p-hacked"
    else:
        classification = "inadequate"

    return {
        "n_significant": n,
        "n_total": len(p_values),
        "alpha": alpha,
        "prop_below_half_alpha": round(prop_below_half, 4),
        "binomial_p": round(binom_p, 6),
        "fisher_statistic": round(fisher_stat, 4),
        "fisher_df": fisher_df,
        "fisher_p": round(fisher_p, 6),
        "mean_pp": round(mean_pp, 4),
        "classification": classification,
    }


# ---------------------------------------------------------------------------
# 4. Fama-French Three-Factor Event Study
# ---------------------------------------------------------------------------

def fama_french_event_study(stock_returns, market_returns, smb_returns,
                            hml_returns, event_idx,
                            est_window=(-250, -31), ev_window=(-5, 5)) -> dict:
    """Three-factor event study model.

    R_i = alpha + beta_mkt*R_mkt + beta_smb*SMB + beta_hml*HML + epsilon

    Parameters
    ----------
    stock_returns : array-like  (daily returns for the stock)
    market_returns : array-like (daily market returns)
    smb_returns : array-like    (SMB factor returns)
    hml_returns : array-like    (HML factor returns)
    event_idx : int             (index of the event day in the arrays)
    est_window : tuple          (start, end) relative to event_idx for estimation
    ev_window : tuple           (start, end) relative to event_idx for event window

    Returns dict with CAR, standardized CAR, t-stat, p-value.
    """
    stock_returns = np.asarray(stock_returns, dtype=float)
    market_returns = np.asarray(market_returns, dtype=float)
    smb_returns = np.asarray(smb_returns, dtype=float)
    hml_returns = np.asarray(hml_returns, dtype=float)

    n = len(stock_returns)

    # Estimation window indices
    est_start = event_idx + est_window[0]
    est_end = event_idx + est_window[1]
    if est_start < 0:
        est_start = 0
    if est_end >= n:
        return {"error": "Estimation window exceeds data range"}

    # Event window indices
    ev_start = event_idx + ev_window[0]
    ev_end = event_idx + ev_window[1]
    if ev_start < 0:
        ev_start = 0
    if ev_end >= n:
        ev_end = n - 1

    # Estimation period data
    y_est = stock_returns[est_start:est_end + 1]
    X_est = np.column_stack([
        np.ones(len(y_est)),
        market_returns[est_start:est_end + 1],
        smb_returns[est_start:est_end + 1],
        hml_returns[est_start:est_end + 1],
    ])

    if len(y_est) < 10:
        return {"error": "Insufficient estimation window data"}

    # OLS estimation
    try:
        beta_hat = np.linalg.lstsq(X_est, y_est, rcond=None)[0]
    except np.linalg.LinAlgError:
        return {"error": "Singular matrix in OLS estimation"}

    # Residuals in estimation period
    resid_est = y_est - X_est @ beta_hat
    sigma_est = float(np.std(resid_est, ddof=4))  # 4 parameters

    if sigma_est < 1e-15:
        sigma_est = 1e-15

    # Event window
    y_ev = stock_returns[ev_start:ev_end + 1]
    X_ev = np.column_stack([
        np.ones(len(y_ev)),
        market_returns[ev_start:ev_end + 1],
        smb_returns[ev_start:ev_end + 1],
        hml_returns[ev_start:ev_end + 1],
    ])

    # Abnormal returns
    expected_ev = X_ev @ beta_hat
    ar = y_ev - expected_ev
    car = float(np.sum(ar))

    # Patell standardized CAR
    L = len(y_ev)  # event window length
    sar = car / (sigma_est * math.sqrt(L))

    # Two-sided p-value
    p_value = float(2 * (1 - sp_stats.norm.cdf(abs(sar))))

    return {
        "car": round(car, 6),
        "sar": round(sar, 4),
        "t_stat": round(sar, 4),
        "p_value": round(p_value, 6),
        "sigma_est": round(sigma_est, 6),
        "n_estimation_days": len(y_est),
        "n_event_days": len(y_ev),
        "alpha": round(float(beta_hat[0]), 6),
        "beta_mkt": round(float(beta_hat[1]), 4),
        "beta_smb": round(float(beta_hat[2]), 4),
        "beta_hml": round(float(beta_hat[3]), 4),
        "abnormal_returns": ar.tolist(),
    }


# ---------------------------------------------------------------------------
# 5. Patell Standardized Residual Test
# ---------------------------------------------------------------------------

def patell_test(cars: list, residual_stds: list) -> dict:
    """Patell (1976) standardized residual test for event studies.

    Standardizes each event's CAR by its estimation-period residual std dev.
    Under H0: Z ~ N(0,1).

    Parameters
    ----------
    cars : list of float          (cumulative abnormal returns per event)
    residual_stds : list of float (residual std devs from estimation period)

    Returns dict with Z statistic, p-value, N.
    """
    cars = np.asarray(cars, dtype=float)
    stds = np.asarray(residual_stds, dtype=float)

    # Remove zero/nan stds
    valid = (stds > 1e-15) & np.isfinite(cars) & np.isfinite(stds)
    cars = cars[valid]
    stds = stds[valid]

    n = len(cars)
    if n == 0:
        return {"z_stat": None, "p_value": None, "n_events": 0}

    # Standardized abnormal returns
    sar = cars / stds

    # Test statistic
    z = float(np.sum(sar) / math.sqrt(n))
    p_value = float(2 * (1 - sp_stats.norm.cdf(abs(z))))

    return {
        "z_stat": round(z, 4),
        "p_value": round(p_value, 6),
        "n_events": n,
        "mean_sar": round(float(np.mean(sar)), 4),
        "std_sar": round(float(np.std(sar, ddof=1)), 4) if n > 1 else None,
    }


# ---------------------------------------------------------------------------
# 6. Bootstrap Permutation Test for Funding Effect
# ---------------------------------------------------------------------------

def bootstrap_funding_test(industry_outcomes: list, academic_outcomes: list,
                           n_bootstrap=10000, seed=42) -> dict:
    """Non-parametric permutation test + bootstrap CI for funding effect.

    Parameters
    ----------
    industry_outcomes : list of 0/1 (favorable = 1)
    academic_outcomes : list of 0/1
    n_bootstrap : int
    seed : int

    Returns observed difference, permutation p-value, bootstrap 95% CI.
    """
    rng = _make_rng(seed)

    ind = np.asarray(industry_outcomes, dtype=float)
    acad = np.asarray(academic_outcomes, dtype=float)

    n_ind = len(ind)
    n_acad = len(acad)

    if n_ind == 0 or n_acad == 0:
        return {"error": "Need non-empty groups"}

    obs_diff = float(np.mean(ind) - np.mean(acad))

    # Permutation test
    combined = np.concatenate([ind, acad])
    n_total = len(combined)
    perm_diffs = np.zeros(n_bootstrap)

    for i in range(n_bootstrap):
        rng.shuffle(combined)
        perm_diffs[i] = np.mean(combined[:n_ind]) - np.mean(combined[n_ind:])

    # Two-sided p-value
    perm_p = float(np.mean(np.abs(perm_diffs) >= abs(obs_diff)))

    # Bootstrap CI (resample with replacement from each group)
    boot_diffs = np.zeros(n_bootstrap)
    for i in range(n_bootstrap):
        boot_ind = rng.choice(ind, size=n_ind, replace=True)
        boot_acad = rng.choice(acad, size=n_acad, replace=True)
        boot_diffs[i] = np.mean(boot_ind) - np.mean(boot_acad)

    ci_low = float(np.percentile(boot_diffs, 2.5))
    ci_high = float(np.percentile(boot_diffs, 97.5))

    return {
        "observed_diff": round(obs_diff, 4),
        "permutation_p_value": round(perm_p, 4),
        "bootstrap_ci_95": (round(ci_low, 4), round(ci_high, 4)),
        "bootstrap_mean": round(float(np.mean(boot_diffs)), 4),
        "bootstrap_std": round(float(np.std(boot_diffs)), 4),
        "n_industry": n_ind,
        "n_academic": n_acad,
        "n_bootstrap": n_bootstrap,
    }


# ---------------------------------------------------------------------------
# 7. Information-Theoretic Analysis
# ---------------------------------------------------------------------------

def mutual_information_analysis(trials: list) -> dict:
    """Compute mutual information I(Sponsor_Type; Outcome) with Miller-Madow
    bias correction, normalized MI, and Jensen-Shannon divergence.

    Parameters
    ----------
    trials : list of dicts with 'sponsor_class' and 'favorable' fields

    Returns MI, NMI, JSD in bits.
    """
    # Build contingency table: sponsor_type x outcome
    valid = [t for t in trials if t.get("favorable") is not None
             and t.get("sponsor_class") is not None]

    if len(valid) < 2:
        return {"error": "Too few valid trials"}

    N = len(valid)

    # Count: sponsor_type in {INDUSTRY, OTHER}, outcome in {True, False}
    counts = {}  # (type, outcome) -> count
    type_counts = {}
    outcome_counts = {}

    for t in valid:
        stype = "INDUSTRY" if t["sponsor_class"] == "INDUSTRY" else "OTHER"
        outcome = bool(t["favorable"])
        key = (stype, outcome)
        counts[key] = counts.get(key, 0) + 1
        type_counts[stype] = type_counts.get(stype, 0) + 1
        outcome_counts[outcome] = outcome_counts.get(outcome, 0) + 1

    # Both sponsor classes must be present: the Jensen-Shannon divergence
    # compares industry vs academic outcome distributions, which is undefined
    # (and silently fabricates JSD=0.5 vs an all-zero pseudo-distribution) when
    # one group is empty. Mirror bayesian_funding_effect's explicit error.
    if type_counts.get("INDUSTRY", 0) == 0 or type_counts.get("OTHER", 0) == 0:
        return {"error": "Need both industry and academic sponsors"}

    types = sorted(type_counts.keys())
    outcomes = sorted(outcome_counts.keys(), key=str)

    # H(X), H(Y), H(X,Y)
    def entropy(freq_dict, total):
        h = 0.0
        for c in freq_dict.values():
            if c > 0:
                p = c / total
                h -= p * math.log2(p)
        return h

    H_type = entropy(type_counts, N)
    H_outcome = entropy(outcome_counts, N)

    # Joint entropy
    H_joint = 0.0
    for key, c in counts.items():
        if c > 0:
            p = c / N
            H_joint -= p * math.log2(p)

    # Plugin MI
    MI_plugin = H_type + H_outcome - H_joint

    # Miller-Madow bias correction
    # k = number of cells with non-zero count
    k_nonzero = sum(1 for c in counts.values() if c > 0)
    # Total possible cells
    k_total = len(types) * len(outcomes)
    mm_correction = (k_nonzero - 1) / (2 * N * math.log(2))
    MI_corrected = MI_plugin + mm_correction

    # Normalized MI
    NMI = MI_corrected / H_outcome if H_outcome > 0 else 0.0

    # Jensen-Shannon divergence between industry and academic outcome distributions
    # P(outcome | industry) vs P(outcome | academic)
    p_ind = {}
    p_acad = {}
    for outcome in outcomes:
        p_ind[outcome] = counts.get(("INDUSTRY", outcome), 0) / max(type_counts.get("INDUSTRY", 1), 1)
        p_acad[outcome] = counts.get(("OTHER", outcome), 0) / max(type_counts.get("OTHER", 1), 1)

    # JSD = 0.5 * KL(P||M) + 0.5 * KL(Q||M) where M = 0.5*(P+Q)
    jsd = 0.0
    for outcome in outcomes:
        pi = p_ind.get(outcome, 0)
        qa = p_acad.get(outcome, 0)
        m = 0.5 * (pi + qa)
        if m > 0:
            if pi > 0:
                jsd += 0.5 * pi * math.log2(pi / m)
            if qa > 0:
                jsd += 0.5 * qa * math.log2(qa / m)

    return {
        "mutual_information_bits": round(MI_corrected, 6),
        "mi_plugin_bits": round(MI_plugin, 6),
        "miller_madow_correction": round(mm_correction, 6),
        "normalized_mi": round(NMI, 6),
        "jensen_shannon_divergence_bits": round(jsd, 6),
        "H_sponsor_type": round(H_type, 6),
        "H_outcome": round(H_outcome, 6),
        "H_joint": round(H_joint, 6),
        "n_trials": N,
        "contingency": {str(k): v for k, v in counts.items()},
    }


# ---------------------------------------------------------------------------
# 8. Survival Analysis: Time-to-Favorable-Result
# ---------------------------------------------------------------------------

def _parse_date(date_str):
    """Parse date string to ordinal (days since epoch). Supports YYYY-MM-DD and YYYY-MM."""
    if not date_str:
        return None
    try:
        from datetime import datetime
        # Try full date first
        for fmt in ("%Y-%m-%d", "%Y-%m", "%Y"):
            try:
                dt = datetime.strptime(date_str[:len("2024-01-01" if fmt == "%Y-%m-%d" else "2024-01" if fmt == "%Y-%m" else "2024")], fmt)
                return dt.toordinal()
            except ValueError:
                continue
        return None
    except Exception:
        return None


def time_to_favorable_analysis(trials: list) -> dict:
    """Kaplan-Meier survival analysis + log-rank test + Cox PH model for
    time-to-favorable-result by funding source.

    Uses Nelson-Aalen estimator for cumulative hazard.
    """
    from datetime import datetime

    # Compute duration and event for each trial
    records = []
    for t in trials:
        if t.get("favorable") is None:
            continue
        start = _parse_date(t.get("start_date"))
        end = _parse_date(t.get("results_date") or t.get("completion_date"))
        if start is None or end is None or end <= start:
            continue

        duration = (end - start) / 365.25  # years
        event = 1 if t["favorable"] else 0
        group = "industry" if t.get("sponsor_class") == "INDUSTRY" else "academic"

        phase_num = 0
        phase = str(t.get("phase", ""))
        if "3" in phase or "III" in phase:
            phase_num = 3
        elif "2" in phase or "II" in phase:
            phase_num = 2
        elif "1" in phase or "I" in phase:
            phase_num = 1

        enrollment = t.get("enrollment", 100) or 100

        records.append({
            "duration": duration,
            "event": event,
            "group": group,
            "phase": phase_num,
            "enrollment": enrollment,
        })

    if len(records) < 5:
        return {"error": "Too few trials with valid dates for survival analysis"}

    industry = [r for r in records if r["group"] == "industry"]
    academic = [r for r in records if r["group"] == "academic"]

    def kaplan_meier(recs):
        """Compute Kaplan-Meier survival function and Nelson-Aalen cumulative hazard."""
        # Sort by duration
        sorted_recs = sorted(recs, key=lambda r: r["duration"])
        times = []
        n_risk = len(sorted_recs)
        surv = 1.0
        km_table = [{"time": 0, "survival": 1.0, "n_risk": n_risk, "n_events": 0, "cum_hazard": 0.0}]
        cum_hazard = 0.0

        i = 0
        while i < len(sorted_recs):
            t = sorted_recs[i]["duration"]
            # Count events and censored at this time
            n_events = 0
            n_censored = 0
            while i < len(sorted_recs) and abs(sorted_recs[i]["duration"] - t) < 1e-10:
                if sorted_recs[i]["event"] == 1:
                    n_events += 1
                else:
                    n_censored += 1
                i += 1

            if n_risk > 0 and n_events > 0:
                surv *= (1 - n_events / n_risk)
                cum_hazard += n_events / n_risk  # Nelson-Aalen

            km_table.append({
                "time": round(t, 4),
                "survival": round(surv, 4),
                "n_risk": n_risk,
                "n_events": n_events,
                "cum_hazard": round(cum_hazard, 4),
            })

            n_risk -= (n_events + n_censored)

        return km_table

    km_industry = kaplan_meier(industry)
    km_academic = kaplan_meier(academic)

    # Log-rank test
    # Combine all unique event times
    all_times = sorted(set(
        [r["duration"] for r in records if r["event"] == 1]
    ))

    # For each time point, compute observed and expected events
    O1 = 0  # observed events in industry
    E1 = 0.0  # expected events in industry
    V = 0.0   # variance term

    ind_remaining = list(industry)
    acad_remaining = list(academic)

    for t in all_times:
        # At risk in each group at time t
        n1 = sum(1 for r in ind_remaining if r["duration"] >= t)
        n2 = sum(1 for r in acad_remaining if r["duration"] >= t)
        n = n1 + n2

        if n == 0:
            continue

        # Events at time t in each group
        d1 = sum(1 for r in ind_remaining if abs(r["duration"] - t) < 1e-10 and r["event"] == 1)
        d2 = sum(1 for r in acad_remaining if abs(r["duration"] - t) < 1e-10 and r["event"] == 1)
        d = d1 + d2

        O1 += d1
        e1 = d * n1 / n if n > 0 else 0
        E1 += e1

        if n > 1:
            V += d * n1 * n2 * (n - d) / (n * n * (n - 1))

    if V > 0:
        log_rank_chi2 = float((O1 - E1) ** 2 / V)
        log_rank_p = float(1 - sp_stats.chi2.cdf(log_rank_chi2, df=1))
    else:
        log_rank_chi2 = 0.0
        log_rank_p = 1.0

    # Cox proportional hazards (simplified: single covariate = is_industry)
    # Using partial likelihood approach
    # For a single binary covariate: beta = log(HR)
    # Estimate via Newton-Raphson on the partial log-likelihood
    sorted_all = sorted(records, key=lambda r: r["duration"])
    x_vals = np.array([1.0 if r["group"] == "industry" else 0.0 for r in sorted_all])
    event_vals = np.array([r["event"] for r in sorted_all])
    time_vals = np.array([r["duration"] for r in sorted_all])

    def cox_neg_log_partial_lik(beta_val):
        """Negative partial log-likelihood for Cox PH with single covariate."""
        b = beta_val[0]
        exp_bx = np.exp(b * x_vals)
        nll = 0.0
        risk_sum = np.sum(exp_bx)

        for i in range(len(sorted_all)):
            if event_vals[i] == 1:
                nll -= b * x_vals[i] - math.log(max(risk_sum, 1e-300))
            risk_sum -= exp_bx[i]
        return nll

    try:
        result = minimize(cox_neg_log_partial_lik, [0.0], method='Nelder-Mead')
        beta_cox = float(result.x[0])
        hr = math.exp(beta_cox)
        # Approximate SE via finite differences (Hessian)
        eps = 1e-4
        f0 = cox_neg_log_partial_lik([beta_cox])
        fp = cox_neg_log_partial_lik([beta_cox + eps])
        fm = cox_neg_log_partial_lik([beta_cox - eps])
        hessian = (fp + fm - 2 * f0) / (eps ** 2)
        se_beta = 1.0 / math.sqrt(max(hessian, 1e-10))
        hr_ci_low = math.exp(beta_cox - 1.96 * se_beta)
        hr_ci_high = math.exp(beta_cox + 1.96 * se_beta)
    except Exception:
        hr = 1.0
        hr_ci_low = None
        hr_ci_high = None
        se_beta = None

    return {
        "km_industry": km_industry,
        "km_academic": km_academic,
        "log_rank_chi2": round(log_rank_chi2, 4),
        "log_rank_p": round(log_rank_p, 6),
        "hazard_ratio": round(hr, 4),
        "hr_ci_95": (
            round(hr_ci_low, 4) if hr_ci_low is not None else None,
            round(hr_ci_high, 4) if hr_ci_high is not None else None,
        ),
        "n_industry": len(industry),
        "n_academic": len(academic),
        "n_events_industry": sum(1 for r in industry if r["event"] == 1),
        "n_events_academic": sum(1 for r in academic if r["event"] == 1),
    }


# ---------------------------------------------------------------------------
# 9. Caliper-Matched Propensity Score Analysis
# ---------------------------------------------------------------------------

def _logistic_loss(beta, X, y):
    """Negative log-likelihood for logistic regression."""
    z = X @ beta
    z = np.clip(z, -500, 500)
    ll = np.sum(y * z - np.log(1 + np.exp(z)))
    return -ll


def _logistic_grad(beta, X, y):
    """Gradient of negative log-likelihood for logistic regression."""
    z = X @ beta
    z = np.clip(z, -500, 500)
    p = 1 / (1 + np.exp(-z))
    return -X.T @ (y - p)


def propensity_matched_analysis(trials: list) -> dict:
    """Propensity score matching with caliper for industry vs academic trials.

    Builds propensity score from phase, enrollment, year, endpoint softness.
    Uses 0.2*SD caliper matching.
    """
    from config import ENDPOINT_KEYWORDS, SOFTNESS_SCORES

    # Build dataset
    records = []
    for t in trials:
        if t.get("favorable") is None:
            continue

        is_industry = 1 if t.get("sponsor_class") == "INDUSTRY" else 0

        # Phase as numeric
        phase_num = 2  # default
        phase = str(t.get("phase", ""))
        if "3" in phase or "III" in phase:
            phase_num = 3
        elif "2" in phase or "II" in phase:
            phase_num = 2
        elif "1" in phase or "I" in phase:
            phase_num = 1
        elif "4" in phase or "IV" in phase:
            phase_num = 4

        enrollment = t.get("enrollment") or 100
        year = 2020  # default
        start = t.get("start_date", "")
        if start and len(start) >= 4:
            try:
                year = int(start[:4])
            except ValueError:
                pass

        # Endpoint softness
        softness = 50  # default
        endpoints = t.get("primary_endpoints", [])
        if endpoints:
            ep = endpoints[0].lower()
            for kw, cat in ENDPOINT_KEYWORDS.items():
                if kw in ep:
                    softness = SOFTNESS_SCORES.get(cat, 50)
                    break

        records.append({
            "is_industry": is_industry,
            "favorable": 1 if t["favorable"] else 0,
            "phase": phase_num,
            "enrollment": enrollment,
            "year": year,
            "softness": softness,
        })

    if len(records) < 10:
        return {"error": "Too few trials for propensity score matching"}

    # Build design matrix
    arr = np.array([[r["phase"], math.log(max(r["enrollment"], 1)),
                     r["year"] - 2000, r["softness"] / 100]
                    for r in records])
    # Standardize
    means = arr.mean(axis=0)
    stds = arr.std(axis=0)
    stds[stds < 1e-10] = 1.0
    X = (arr - means) / stds
    X = np.column_stack([np.ones(len(X)), X])  # add intercept

    y = np.array([r["is_industry"] for r in records], dtype=float)

    # Fit logistic regression
    beta0 = np.zeros(X.shape[1])
    try:
        result = minimize(_logistic_loss, beta0, args=(X, y), jac=_logistic_grad,
                          method='L-BFGS-B', options={"maxiter": 1000})
        beta = result.x
    except Exception:
        beta = beta0

    # Compute propensity scores
    z = X @ beta
    z = np.clip(z, -500, 500)
    ps = 1 / (1 + np.exp(-z))

    # Add PS to records
    for i, r in enumerate(records):
        r["ps"] = float(ps[i])

    # Caliper matching (0.2 * SD of logit(PS))
    logit_ps = np.log(np.clip(ps, 1e-10, 1 - 1e-10) / (1 - np.clip(ps, 1e-10, 1 - 1e-10)))
    caliper = 0.2 * float(np.std(logit_ps))

    industry_idx = [i for i, r in enumerate(records) if r["is_industry"] == 1]
    academic_idx = [i for i, r in enumerate(records) if r["is_industry"] == 0]

    if not academic_idx:
        return {"error": "No academic trials for matching"}

    # Greedy nearest-neighbor matching
    matched_pairs = []
    used_academic = set()

    for i_idx in industry_idx:
        best_dist = float('inf')
        best_j = None
        for j_idx in academic_idx:
            if j_idx in used_academic:
                continue
            dist = abs(logit_ps[i_idx] - logit_ps[j_idx])
            if dist < best_dist and dist <= caliper:
                best_dist = dist
                best_j = j_idx
        if best_j is not None:
            matched_pairs.append((i_idx, best_j))
            used_academic.add(best_j)

    if len(matched_pairs) < 2:
        return {
            "error": "Too few matched pairs",
            "n_industry": len(industry_idx),
            "n_academic": len(academic_idx),
            "caliper": round(caliper, 4),
            "ps_range": (round(float(np.min(ps)), 4), round(float(np.max(ps)), 4)),
        }

    # Matched outcomes
    ind_matched_fav = [records[i]["favorable"] for i, j in matched_pairs]
    acad_matched_fav = [records[j]["favorable"] for i, j in matched_pairs]

    ind_matched_rate = float(np.mean(ind_matched_fav))
    acad_matched_rate = float(np.mean(acad_matched_fav))

    # McNemar's test (for paired binary data)
    # b = discordant: industry favorable & academic not
    # c = discordant: academic favorable & industry not
    b = sum(1 for k in range(len(matched_pairs)) if ind_matched_fav[k] == 1 and acad_matched_fav[k] == 0)
    c = sum(1 for k in range(len(matched_pairs)) if ind_matched_fav[k] == 0 and acad_matched_fav[k] == 1)

    if b + c > 0:
        mcnemar_chi2 = (abs(b - c) - 1) ** 2 / (b + c)  # continuity correction
        mcnemar_p = float(1 - sp_stats.chi2.cdf(mcnemar_chi2, df=1))
    else:
        mcnemar_chi2 = 0.0
        mcnemar_p = 1.0

    # Standardized mean differences before and after matching
    def smd(x1, x0):
        m1, m0 = np.mean(x1), np.mean(x0)
        s = math.sqrt((np.var(x1, ddof=1) + np.var(x0, ddof=1)) / 2)
        return float((m1 - m0) / s) if s > 1e-10 else 0.0

    covariates = ["phase", "enrollment", "year", "softness"]
    balance = {}
    for cov in covariates:
        before_ind = [records[i][cov] for i in industry_idx]
        before_acad = [records[i][cov] for i in academic_idx]
        after_ind = [records[i][cov] for i, j in matched_pairs]
        after_acad = [records[j][cov] for i, j in matched_pairs]
        balance[cov] = {
            "smd_before": round(smd(before_ind, before_acad), 4),
            "smd_after": round(smd(after_ind, after_acad), 4),
        }

    return {
        "n_matched_pairs": len(matched_pairs),
        "industry_matched_rate": round(ind_matched_rate, 4),
        "academic_matched_rate": round(acad_matched_rate, 4),
        "rate_difference": round(ind_matched_rate - acad_matched_rate, 4),
        "mcnemar_chi2": round(mcnemar_chi2, 4),
        "mcnemar_p": round(mcnemar_p, 6),
        "caliper": round(caliper, 4),
        "balance_table": balance,
        "ps_range": (round(float(np.min(ps)), 4), round(float(np.max(ps)), 4)),
        "n_industry_total": len(industry_idx),
        "n_academic_total": len(academic_idx),
    }


# ---------------------------------------------------------------------------
# 10. Robust Regression with Heteroskedasticity-Consistent SEs
# ---------------------------------------------------------------------------

def robust_regression(y, X, labels=None) -> dict:
    """OLS regression with HC1 (White) heteroskedasticity-consistent standard errors.

    Parameters
    ----------
    y : array-like, shape (n,)
    X : array-like, shape (n, k)  — should include intercept column if desired
    labels : list of str, optional — names for each column of X

    Returns coefficients, HC1 SEs, t-stats, p-values, R-squared, F-stat.
    """
    y = np.asarray(y, dtype=float).ravel()
    X = np.asarray(X, dtype=float)

    if X.ndim == 1:
        X = X.reshape(-1, 1)

    n, k = X.shape

    if labels is None:
        labels = [f"x{i}" for i in range(k)]

    if n <= k:
        return {"error": "n must be greater than k (number of predictors)"}

    # OLS: beta = (X'X)^{-1} X'y
    XtX = X.T @ X
    try:
        XtX_inv = np.linalg.inv(XtX)
    except np.linalg.LinAlgError:
        return {"error": "Singular X'X matrix"}

    beta = XtX_inv @ (X.T @ y)

    # Residuals
    y_hat = X @ beta
    e = y - y_hat

    # R-squared
    ss_res = float(np.sum(e ** 2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r_squared = 1 - ss_res / ss_tot if ss_tot > 0 else 0.0

    # HC1 (White) standard errors
    # V_HC1 = (n/(n-k)) * (X'X)^{-1} X' diag(e_i^2) X (X'X)^{-1}
    omega = np.diag(e ** 2)
    bread = XtX_inv
    meat = X.T @ omega @ X
    V_hc1 = (n / (n - k)) * bread @ meat @ bread

    se_hc1 = np.sqrt(np.diag(V_hc1))

    # t-statistics and p-values
    t_stats = beta / np.where(se_hc1 > 1e-15, se_hc1, 1e-15)
    p_values = 2 * (1 - sp_stats.t.cdf(np.abs(t_stats), df=n - k))

    # OLS standard errors for comparison
    s2 = ss_res / (n - k)
    V_ols = s2 * XtX_inv
    se_ols = np.sqrt(np.diag(V_ols))

    # F-statistic (joint significance, excluding intercept if present)
    # Using HC1 covariance
    if k > 1:
        # Test beta[1:] = 0 (assuming first column is intercept)
        R = np.eye(k)[1:]  # restriction matrix
        Rb = R @ beta
        try:
            RVRt_inv = np.linalg.inv(R @ V_hc1 @ R.T)
            f_stat = float(Rb.T @ RVRt_inv @ Rb / (k - 1))
            f_p = float(1 - sp_stats.f.cdf(f_stat, k - 1, n - k))
        except np.linalg.LinAlgError:
            f_stat = None
            f_p = None
    else:
        f_stat = float(t_stats[0] ** 2)
        f_p = float(p_values[0])

    coefficients = {}
    for i, label in enumerate(labels):
        coefficients[label] = {
            "estimate": round(float(beta[i]), 6),
            "se_hc1": round(float(se_hc1[i]), 6),
            "se_ols": round(float(se_ols[i]), 6),
            "t_stat": round(float(t_stats[i]), 4),
            "p_value": round(float(p_values[i]), 6),
        }

    return {
        "coefficients": coefficients,
        "r_squared": round(r_squared, 4),
        "adj_r_squared": round(1 - (1 - r_squared) * (n - 1) / (n - k), 4) if n > k else None,
        "f_stat": round(f_stat, 4) if f_stat is not None else None,
        "f_p_value": round(f_p, 6) if f_p is not None else None,
        "n": n,
        "k": k,
        "residual_std": round(math.sqrt(s2), 6),
    }
