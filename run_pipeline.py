# sentinel:skip-file — hardcoded paths / templated placeholders are fixture/registry/audit-narrative data for this repo's research workflow, not portable application configuration. Same pattern as push_all_repos.py and E156 workbook files.
"""MoneyTrail pipeline orchestrator."""

import io, sys, platform as _platform, json
from pathlib import Path

if sys.platform == "win32":
    import faulthandler
    faulthandler.dump_traceback_later(600, exit=True)
    try:
        _platform._wmi_query = lambda *a, **k: ("10.0.26100", "1", "Multiprocessor Free", 0, 0)
    except Exception:
        pass

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

import numpy as np
import pandas as pd
from config import SPONSORS, BENCHMARK_TICKER
from collect_trials import classify_outcome_favorable
from analyze_bias import compute_favorable_rates, compute_risk_ratio, compute_chi_square, per_sponsor_rates
from analyze_endpoints import analyze_endpoint_softness
from analyze_stocks import event_study_single
from analyze_correlation import correlate_money_and_outcomes

RESULTS_DIR = Path(__file__).parent / "results"
DATA_DIR = Path(__file__).parent / "data"


def load_trials():
    """Load cached trial data."""
    all_trials = []
    trials_dir = DATA_DIR / "trials"
    if not trials_dir.exists():
        return all_trials

    for sponsor in SPONSORS:
        slug = sponsor["name"].lower().replace(" ", "_").replace("&", "and")
        cache = trials_dir / f"{slug}.json"
        if cache.exists():
            with open(cache, encoding="utf-8") as f:
                trials = json.load(f)
            print(f"  Loaded {len(trials)} cached trials for {sponsor['name']}")
            all_trials.extend(trials)

    # Also load academic controls
    acad_path = trials_dir / "academic_controls.json"
    if acad_path.exists():
        with open(acad_path, encoding="utf-8") as f:
            acad = json.load(f)
        print(f"  Loaded {len(acad)} academic control trials")
        all_trials.extend(acad)

    return all_trials


def run_analysis(trials):
    """Run all analyses on collected trial data."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    print(f"\nTotal trials loaded: {len(trials)}")
    print(f"  With favorable classification: {sum(1 for t in trials if t.get('favorable') is not None)}")

    print("\n--- Bias Analysis ---")
    rates = compute_favorable_rates(trials)
    print(f"  Industry: {rates['industry_favorable']}/{rates['industry_n']} = {rates['industry_rate']}%")
    print(f"  Academic: {rates['academic_favorable']}/{rates['academic_n']} = {rates['academic_rate']}%")

    if rates["industry_n"] > 0 and rates["academic_n"] > 0:
        rr = compute_risk_ratio(rates["industry_rate"] / 100, rates["academic_rate"] / 100)
        chi = compute_chi_square(
            rates["industry_favorable"], rates["industry_n"],
            rates["academic_favorable"], rates["academic_n"]
        )
        rates["risk_ratio"] = rr
        rates["chi_square"] = chi
        print(f"  Risk ratio: {rr}")
        print(f"  Chi-square p: {chi.get('p_value')}")

    sponsor_rates = per_sponsor_rates(trials)
    rates["per_sponsor"] = sponsor_rates

    with open(RESULTS_DIR / "bias_summary.json", "w") as f:
        json.dump(rates, f, indent=2)

    print("\n--- Endpoint Softness ---")
    softness = analyze_endpoint_softness(trials)
    print(f"  Industry mean softness: {softness.get('industry_mean_softness')}")
    print(f"  Academic mean softness: {softness.get('academic_mean_softness')}")

    with open(RESULTS_DIR / "endpoint_summary.json", "w") as f:
        json.dump(softness, f, indent=2)

    print("\n--- Stock Analysis ---")
    stock_results = run_stock_analysis(trials)
    with open(RESULTS_DIR / "stock_summary.json", "w") as f:
        json.dump(stock_results, f, indent=2, default=str)

    print("\n--- Correlation Analysis ---")
    sponsor_stats = build_sponsor_stats(sponsor_rates, stock_results, trials)
    correlations = correlate_money_and_outcomes(sponsor_stats)
    for key, val in correlations.items():
        print(f"  {key}: rho={val.get('rho')}, p={val.get('p_value')}")

    with open(RESULTS_DIR / "correlation_summary.json", "w") as f:
        json.dump(correlations, f, indent=2)

    return {"bias": rates, "endpoints": softness, "stocks": stock_results, "correlations": correlations}


def run_stock_analysis(trials):
    """Run event study on stock prices around result postings."""
    stocks_dir = DATA_DIR / "stocks"
    results = {"events": [], "summary": {}}

    if not stocks_dir.exists():
        print("  No stock data cached -- skipping stock analysis")
        return results

    bench_path = stocks_dir / f"{BENCHMARK_TICKER}.csv"
    if not bench_path.exists():
        print(f"  No benchmark ({BENCHMARK_TICKER}) data -- skipping")
        return results

    bench_df = pd.read_csv(bench_path, parse_dates=["date"])

    for sponsor in SPONSORS:
        ticker = sponsor.get("ticker")
        if not ticker:
            continue
        stock_path = stocks_dir / f"{ticker}.csv"
        if not stock_path.exists():
            continue

        stock_df = pd.read_csv(stock_path, parse_dates=["date"])
        sponsor_trials = [t for t in trials if t.get("sponsor") == sponsor["name"] and t.get("results_date")]

        for trial in sponsor_trials:
            es = event_study_single(stock_df, bench_df, trial["results_date"])
            if es:
                es["nct_id"] = trial["nct_id"]
                es["sponsor"] = sponsor["name"]
                es["ticker"] = ticker
                es["favorable"] = trial.get("favorable")
                es["results_date"] = trial["results_date"]
                results["events"].append(es)

    if results["events"]:
        cars = [e["car_full"] for e in results["events"]]
        pre_cars = [e["car_pre"] for e in results["events"]]
        fav_cars = [e["car_full"] for e in results["events"] if e.get("favorable") is True]
        unfav_cars = [e["car_full"] for e in results["events"] if e.get("favorable") is False]

        results["summary"] = {
            "n_events": len(results["events"]),
            "mean_car": round(float(np.mean(cars)), 4),
            "mean_pre_car": round(float(np.mean(pre_cars)), 4),
            "mean_car_favorable": round(float(np.mean(fav_cars)), 4) if fav_cars else None,
            "mean_car_unfavorable": round(float(np.mean(unfav_cars)), 4) if unfav_cars else None,
        }
        print(f"  {len(results['events'])} events analyzed")
        print(f"  Mean CAR: {results['summary']['mean_car']}")
        print(f"  Mean pre-CAR (leakage): {results['summary']['mean_pre_car']}")

    return results


def build_sponsor_stats(sponsor_rates, stock_results, trials):
    """Build per-sponsor stats for correlation analysis."""
    from analyze_endpoints import classify_endpoint, compute_softness_score

    stats = []
    rate_map = {s["name"]: s for s in sponsor_rates}

    for sponsor in SPONSORS:
        name = sponsor["name"]
        s = {
            "name": name,
            "favorable_rate": rate_map.get(name, {}).get("rate"),
            "mean_softness": None,
            "mean_pre_car": None,
            "last_close_price": None,
        }

        ticker = sponsor.get("ticker")
        if ticker:
            stock_path = DATA_DIR / "stocks" / f"{ticker}.csv"
            if stock_path.exists():
                df = pd.read_csv(stock_path, parse_dates=["date"])
                if not df.empty:
                    s["last_close_price"] = float(df.iloc[-1]["close"])

        sponsor_events = [e for e in stock_results.get("events", []) if e.get("sponsor") == name]
        if sponsor_events:
            s["mean_pre_car"] = round(float(np.mean([e["car_pre"] for e in sponsor_events])), 4)

        # Compute mean softness per sponsor
        sponsor_trials = [t for t in trials if t.get("sponsor") == name]
        softness_scores = []
        for t in sponsor_trials:
            eps = t.get("primary_endpoints", [])
            if eps:
                cat = classify_endpoint(eps[0])
                softness_scores.append(compute_softness_score(cat))
        if softness_scores:
            s["mean_softness"] = round(float(np.mean(softness_scores)), 1)

        stats.append(s)

    return stats


def main():
    print("=" * 60)
    print("MoneyTrail Pipeline")
    print("=" * 60)

    trials = load_trials()
    if not trials:
        print("\nNo trial data available. Run data collection first.")
        print("Use the CT.gov MCP tools to collect data, then re-run.")
        return

    results = run_analysis(trials)

    print("\n" + "=" * 60)
    print("Pipeline Complete")
    print("=" * 60)


if __name__ == "__main__":
    main()
