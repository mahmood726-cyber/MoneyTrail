# tests/test_config.py
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import SPONSORS, TICKERS, ENDPOINT_KEYWORDS

def test_sponsors_count():
    assert len(SPONSORS) == 20

def test_all_public_sponsors_have_tickers():
    for s in SPONSORS:
        if not s.get("private"):
            assert s["ticker"] in TICKERS, f"{s['name']} missing ticker"

def test_endpoint_keywords_cover_all_categories():
    categories = set(v for v in ENDPOINT_KEYWORDS.values())
    assert "hard" in categories
    assert "surrogate" in categories
    assert "soft_surrogate" in categories
