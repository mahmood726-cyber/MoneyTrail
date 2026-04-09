# tests/test_collect.py
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from collect_trials import parse_trial_record, classify_outcome_favorable

def test_parse_trial_record_minimal():
    raw = {
        "nctId": "NCT00001234",
        "briefTitle": "Test Trial",
        "overallStatus": "COMPLETED",
        "hasResults": True,
        "phases": ["PHASE3"],
        "enrollmentCount": 500,
        "leadSponsor": {"name": "Pfizer", "class": "INDUSTRY"},
        "conditions": ["Hypertension"],
        "startDate": "2015-01-01",
        "primaryCompletionDate": "2018-06-30",
        "resultsFirstPostDate": "2019-03-15",
        "primaryOutcomes": [{"measure": "Change in systolic blood pressure", "timeFrame": "12 weeks"}],
    }
    rec = parse_trial_record(raw, "Pfizer")
    assert rec["nct_id"] == "NCT00001234"
    assert rec["sponsor"] == "Pfizer"
    assert rec["phase"] == "PHASE3"
    assert rec["enrollment"] == 500

def test_classify_favorable_significant():
    assert classify_outcome_favorable(p_value=0.001, met_primary=True) == True

def test_classify_favorable_not_significant():
    assert classify_outcome_favorable(p_value=0.35, met_primary=False) == False

def test_classify_favorable_missing():
    assert classify_outcome_favorable(p_value=None, met_primary=None) is None
