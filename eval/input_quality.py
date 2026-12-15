"""Shared scoring functions. Input penalties and table weights have different units."""
from eval.policy import loadPolicy

INPUT_POLICY = loadPolicy("input_quality")


def scoreRows(missing, duplicate, invalid, structural):
    p = INPUT_POLICY["penalties"]
    return max(0.0, 1.0 - missing * p["missing"] - duplicate * p["duplicate"]
               - invalid * p["invalid"] - structural * p["structural"])


def scoreTable(comp, uniq, val, outl):
    w = INPUT_POLICY["weights"]
    return round(w["completeness"] * comp["completeness_score"]
                 + w["uniqueness"] * uniq["uniqueness_score"]
                 + w["validity"] * val["validity_score"]
                 + w["outlier_health"] * outl["outlier_health_score"], 2)
