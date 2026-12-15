"""Versioned quality policy loader."""
import json
from pathlib import Path
from math import isclose


def loadPolicy(name):
    path = Path(__file__).parent / "policies" / f"{name}.json"
    policy = json.loads(path.read_text(encoding="utf-8"))
    weights = policy["weights"]
    grades = policy["grading"]
    if not isclose(sum(weights.values()), 1) or not all(0 <= w <= 1 for w in weights.values()):
        raise ValueError(f"Invalid weights in {path}")
    if not 100 >= grades["A"] > grades["B"] > grades["C"] >= 0:
        raise ValueError(f"Invalid grades in {path}")
    if "thresholds" in policy and (weights.keys() != policy["thresholds"].keys()
            or not all(0 <= v <= 100 for v in policy["thresholds"].values())):
        raise ValueError(f"Invalid thresholds in {path}")
    return policy
