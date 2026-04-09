# collect_trials.py
"""Collect trial data from ClinicalTrials.gov for the top 20 pharma sponsors."""

import json
import os
from pathlib import Path
from config import SPONSORS

DATA_DIR = Path(__file__).parent / "data" / "trials"


def parse_trial_record(raw: dict, sponsor_name: str) -> dict:
    """Extract key fields from a CT.gov trial record."""
    primary_outcomes = raw.get("primaryOutcomes") or []
    endpoint_measures = [o.get("measure", "") for o in primary_outcomes]

    return {
        "nct_id": raw.get("nctId", ""),
        "title": raw.get("briefTitle", ""),
        "sponsor": sponsor_name,
        "sponsor_class": (raw.get("leadSponsor") or {}).get("class", ""),
        "phase": (raw.get("phases") or [""])[0] if raw.get("phases") else "",
        "enrollment": raw.get("enrollmentCount", 0),
        "conditions": raw.get("conditions", []),
        "start_date": raw.get("startDate", ""),
        "completion_date": raw.get("primaryCompletionDate", ""),
        "results_date": raw.get("resultsFirstPostDate", ""),
        "primary_endpoints": endpoint_measures,
        "has_results": raw.get("hasResults", False),
    }


def classify_outcome_favorable(p_value=None, met_primary=None, direction=None):
    """Classify whether a trial outcome is favorable.
    Returns True (favorable), False (not favorable), or None (indeterminate).
    """
    if direction is not None:
        if direction == "unfavorable":
            return False
    if p_value is not None:
        try:
            p = float(p_value)
            if p < 0.05:
                return True
            return False
        except (ValueError, TypeError):
            pass
    if met_primary is not None:
        return bool(met_primary)
    return None


def save_trials(trials: list, sponsor_slug: str):
    """Save trial records to JSON."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / f"{sponsor_slug}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(trials, f, indent=2, default=str)
    print(f"  Saved {len(trials)} trials to {path}")
    return path
