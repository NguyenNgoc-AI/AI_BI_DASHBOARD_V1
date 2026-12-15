"""Normalize diagnostics for internal comparison without changing API units."""


def metricRecords(result, *, sampleSize):
    """Accept a dashboard validation dict or the full gate's serialized result."""
    quick = "details" in result
    if quick:
        details = result["details"]
        methods = dict(validity="schema_cells", fidelity=details["fidelity_method"],
                       privacy=details["privacy_method"], utility=details["utility_method"])
    else:
        methods = dict(validity="business_rules", fidelity="distribution_and_correlation",
                       privacy="record_linkage_diagnostics", utility="tstr_holdout")
    records = []
    for key, method in methods.items():
        value = result[key if quick else key + "_score"]
        if quick and value is not None:
            value *= 100
        records.append({
            "metric_id": key, "method": method, "value": value, "unit": "percent",
            "sample_size": sampleSize, "policy_version": result.get("policy_version"),
            "status": "INCOMPLETE" if value is None else "MEASURED",
            "reason": "No eligible target and holdout" if value is None else None,
            "blocking_errors": result.get("validity_report", {}).get("has_blocking_errors"),
        })
    return records
