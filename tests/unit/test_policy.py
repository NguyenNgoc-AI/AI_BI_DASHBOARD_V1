import pytest

from eval.input_quality import scoreRows, scoreTable
from eval.quality_gate import gradeQuality


@pytest.mark.parametrize("score,expected", [
    (64.99, "FAILED"), (65, "WARNING"), (79.99, "WARNING"),
    (80, "PASSED"), (89.99, "PASSED"), (90, "PASSED"), (100, "PASSED")
])
def testGateBoundaries(score, expected):
    assert gradeQuality(score, False)[1] == expected
    assert gradeQuality(score, True)[1] == "FAILED"


def testInputScores():
    assert scoreRows(.1, .2, .3, .4) == pytest.approx(.61)
    assert scoreRows(1, 1, 1, 1) == 0
    assert scoreTable({"completeness_score": 100}, {"uniqueness_score": 50},
                      {"validity_score": 80}, {"outlier_health_score": 90}) == 81


def testIncompleteUtility():
    import pandas as pd
    from eval.utility_eval import UtilityEvaluator

    rows = pd.DataFrame({"quantity": [1, 2]})
    result = UtilityEvaluator().evaluate(rows, rows, rows)
    assert result.overall_utility_score is None
    assert gradeQuality(None, False)[1] == "INCOMPLETE"
    assert gradeQuality(None, True)[1] == "FAILED"


def testComponentWarning():
    scores = dict(validity=100, fidelity=100, privacy=89, utility=100)
    assert gradeQuality(97.8, False, scores=scores)[1] == "WARNING"


def testMetricUnits():
    from eval.metrics import metricRecords
    from backend.synthetic_generator.validator import validate_synthetic

    rows = [dict(quantity=i, order_id=str(i), product="Bag", date="2026-10-01",
                 revenue=100 * i, cost=60 * i) for i in (1, 2)]
    quick = validate_synthetic(rows, rows, {"columns": {"quantity": {"type": "integer"}}})
    full = dict(validity_score=100, fidelity_score=80, privacy_score=90,
                utility_score=None, policy_version="2.0.0")
    first = metricRecords(quick, sampleSize=2)
    second = metricRecords(full, sampleSize=2)
    assert first[0]["value"] == second[0]["value"] == 100
    assert first[0]["method"] != second[0]["method"]
    assert quick["validity"] == 1
    assert second[-1]["status"] == "INCOMPLETE"
