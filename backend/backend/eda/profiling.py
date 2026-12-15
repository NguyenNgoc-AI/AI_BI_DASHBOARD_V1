"""Small, deterministic dataset profiler following docs/DESIGN.md."""

from collections import Counter
from statistics import mean, median, stdev
from typing import Any


def profile_column(values: list[Any]) -> dict[str, Any]:
    present = [value for value in values if value is not None and value != ""]
    null_cnt = len(values) - len(present)
    result: dict[str, Any] = {
        "count": len(present),
        "null_count": null_cnt,
        "null_rate": round(null_cnt / len(values), 4) if values else 0.0,
        "unique_count": len({str(value) for value in present}),
    }
    numeric = [float(value) for value in present if isinstance(value, (int, float)) and not isinstance(value, bool)]
    if present and len(numeric) == len(present):
        min_v = min(numeric)
        max_v = max(numeric)
        result.update({
            "type": "numeric",
            "mean": round(mean(numeric), 2),
            "median": round(median(numeric), 2),
            "std": round(stdev(numeric), 2) if len(numeric) > 1 else 0.0,
            "min": min_v,
            "max": max_v,
        })
        # Generate 5-6 histogram distribution bins for Mini Histogram
        if max_v > min_v and len(numeric) >= 4:
            num_bins = min(6, len(numeric))
            bin_size = (max_v - min_v) / num_bins
            counts = [0] * num_bins
            for v in numeric:
                idx = min(int((v - min_v) / bin_size), num_bins - 1)
                counts[idx] += 1
            bins = []
            for i in range(num_bins):
                b_start = round(min_v + i * bin_size, 1)
                b_end = round(min_v + (i + 1) * bin_size, 1)
                bins.append({
                    "range": f"{b_start} - {b_end}",
                    "count": counts[i],
                    "pct": round(counts[i] / len(numeric) * 100, 1),
                })
            result["histogram_bins"] = bins
        else:
            result["histogram_bins"] = [{"range": f"{min_v}", "count": len(numeric), "pct": 100.0}]
    else:
        result["type"] = "categorical"
        # Generate Top 5 most frequent values for Data Bars
        val_counts = Counter(str(v) for v in present)
        total_present = len(present) or 1
        result["top_values"] = [
            {
                "value": v,
                "count": c,
                "pct": round(c / total_present * 100, 1),
            }
            for v, c in val_counts.most_common(5)
        ]
    return result


def profile_dataset(rows: list[dict]) -> dict:
    columns = list(dict.fromkeys(key for row in rows for key in row.keys())) if rows else []
    return {"row_count": len(rows), "columns": {column: profile_column([row.get(column) for row in rows]) for column in columns}}
