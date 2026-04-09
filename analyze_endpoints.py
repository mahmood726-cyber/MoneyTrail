# analyze_endpoints.py
"""Endpoint softness classification for clinical trials."""

from config import ENDPOINT_KEYWORDS, SOFTNESS_SCORES


def classify_endpoint(endpoint_text: str) -> str:
    """Classify endpoint into category based on keyword matching."""
    text = endpoint_text.lower()
    # Sort by keyword length descending to match longest first
    for keyword in sorted(ENDPOINT_KEYWORDS.keys(), key=len, reverse=True):
        if keyword in text:
            return ENDPOINT_KEYWORDS[keyword]
    return "unknown"


def compute_softness_score(category: str) -> int:
    """Convert category to numeric softness score (0=hard, 100=soft)."""
    return SOFTNESS_SCORES.get(category, 50)


def analyze_endpoint_softness(trials: list) -> dict:
    """Analyze endpoint softness across industry vs academic trials."""
    industry_scores = []
    academic_scores = []

    for t in trials:
        endpoints = t.get("primary_endpoints", [])
        if not endpoints:
            continue
        # Use first primary endpoint
        cat = classify_endpoint(endpoints[0])
        score = compute_softness_score(cat)

        if t.get("sponsor_class") == "INDUSTRY":
            industry_scores.append(score)
        else:
            academic_scores.append(score)

    import numpy as np
    return {
        "industry_mean_softness": round(float(np.mean(industry_scores)), 1) if industry_scores else None,
        "academic_mean_softness": round(float(np.mean(academic_scores)), 1) if academic_scores else None,
        "industry_n": len(industry_scores),
        "academic_n": len(academic_scores),
    }
