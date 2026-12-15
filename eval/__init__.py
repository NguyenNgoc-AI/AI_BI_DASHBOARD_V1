"""
Evaluation and Benchmarking Package for Synthetic Data.

Exports:
- FidelityEvaluator, FidelityReport (eval/fidelity_eval.py)
- PrivacyEvaluator, PrivacyReport (eval/privacy_eval.py)
- UtilityEvaluator, UtilityReport (eval/utility_eval.py)
"""


__all__ = [
    "FidelityEvaluator",
    "FidelityReport",
    "ColumnFidelityResult",
    "PrivacyEvaluator",
    "PrivacyReport",
    "UtilityEvaluator",
    "UtilityReport",
    "MLTaskEvaluationResult",
]

from importlib import import_module

_MODULES = {
    "ColumnFidelityResult": "fidelity_eval",
    "FidelityEvaluator": "fidelity_eval",
    "FidelityReport": "fidelity_eval",
    "PrivacyEvaluator": "privacy_eval",
    "PrivacyReport": "privacy_eval",
    "MLTaskEvaluationResult": "utility_eval",
    "UtilityEvaluator": "utility_eval",
    "UtilityReport": "utility_eval",
}


def __getattr__(name):
    """Load optional ML dependencies only for the full evaluation path."""
    if name not in _MODULES:
        raise AttributeError(name)
    return getattr(import_module(f"eval.{_MODULES[name]}"), name)
