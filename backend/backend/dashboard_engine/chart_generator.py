"""Return renderer-neutral chart specifications for the frontend following docs/DESIGN.md."""

from collections import defaultdict
from typing import Any


# CVD-Safe Okabe-Ito Palette Tokens
OKABE_ITO_PALETTE = [
    "#56B4E9",  # Sky Blue (Slot 0 - Primary Revenue)
    "#E69F00",  # Orange (Slot 1 - Profit / Highlight)
    "#009E73",  # Bluish Green (Slot 2 - Positive / Quantity / Count)
    "#0072B2",  # Blue (Slot 3 - Cost / Secondary)
    "#CC79A7",  # Reddish Purple (Slot 4 - Discount)
    "#F0E442",  # Yellow (Slot 5 - Rate / Unit Price)
    "#D55E00",  # Vermilion (Slot 6 - Marketing / Alert)
    "#7F7F7F",  # Neutral Dark Grey (Slot 7 - Other / Benchmark)
]

METRIC_CONFIGS = {
    "revenue": {"label": "Doanh thu", "format": "currency", "color": "#56B4E9", "slot": 0},
    "net_profit": {"label": "Lợi nhuận", "format": "currency", "color": "#E69F00", "slot": 1},
    "quantity": {"label": "Số lượng bán", "format": "number", "color": "#009E73", "slot": 2},
    "cost": {"label": "Chi phí / Giá vốn", "format": "currency", "color": "#0072B2", "slot": 3},
    "discount_amount": {"label": "Chiết khấu", "format": "currency", "color": "#CC79A7", "slot": 4},
    "unit_price": {"label": "Đơn giá", "format": "currency", "color": "#F0E442", "slot": 5},
    "ad_spend": {"label": "Chi phí Marketing", "format": "currency", "color": "#D55E00", "slot": 6},
}


def _safe_float(val: Any) -> float:
    try:
        return float(val) if val is not None else 0.0
    except (ValueError, TypeError):
        return 0.0


def _series(rows: list[dict], dimension: str, metric: str = "revenue") -> tuple[list[str], list[float]]:
    totals: dict[str, float] = defaultdict(float)
    for row in rows:
        val = row.get(metric)
        if val is None and metric == "net_profit":
            # Compute net_profit dynamically if missing in row
            rev = _safe_float(row.get("revenue"))
            cst = _safe_float(row.get("cost"))
            num = rev - cst
        else:
            num = _safe_float(val)
        dim_val = str(row.get(dimension, "Unknown")).strip() or "Unknown"
        totals[dim_val] += num
    labels = sorted(totals)
    return labels, [totals[label] for label in labels]


def revenue_by_date(rows: list[dict]) -> list[dict[str, str | float]]:
    labels, values = _series(rows, "date", "revenue")
    return [{"date": label, "revenue": value} for label, value in zip(labels, values)]


def detect_available_metrics(rows: list[dict]) -> list[dict[str, Any]]:
    if not rows:
        return []
    keys = list(dict.fromkeys(k for r in rows[:100] for k in r.keys()))
    metrics: list[dict[str, Any]] = []

    # Priority metrics in specific business order
    priority_keys = ["revenue", "net_profit", "quantity", "cost", "discount_amount", "ad_spend"]
    for key in priority_keys:
        if key == "net_profit":
            # Always available if revenue and cost exist
            if any("revenue" in r for r in rows[:5]):
                metrics.append({
                    "key": "net_profit",
                    "label": "Lợi nhuận ròng",
                    "format": "currency",
                    "color": "#E69F00",
                    "slot": 1,
                })
        elif key in keys:
            cfg = METRIC_CONFIGS.get(key, {})
            metrics.append({
                "key": key,
                "label": cfg.get("label", key.replace("_", " ").title()),
                "format": cfg.get("format", "number"),
                "color": cfg.get("color", OKABE_ITO_PALETTE[len(metrics) % len(OKABE_ITO_PALETTE)]),
                "slot": cfg.get("slot", len(metrics)),
            })

    # Detect any remaining numeric columns
    for key in keys:
        if key in priority_keys or key.endswith(("_id", "id", "date", "year", "month", "day")):
            continue
        # Test if column has numeric values
        num_count = sum(1 for r in rows[:50] if isinstance(r.get(key), (int, float)) and not isinstance(r.get(key), bool))
        if num_count >= min(10, len(rows)):
            metrics.append({
                "key": key,
                "label": key.replace("_", " ").title(),
                "format": "number",
                "color": OKABE_ITO_PALETTE[len(metrics) % len(OKABE_ITO_PALETTE)],
                "slot": len(metrics),
            })
    return metrics


def detect_dimensions(rows: list[dict]) -> list[str]:
    if not rows:
        return ["product"]
    keys = list(dict.fromkeys(k for r in rows[:100] for k in r.keys()))
    dims: list[str] = []
    # Known primary dimensions
    for candidate in ["product", "category", "city", "channel", "brand", "customer_segment", "payment_method"]:
        if candidate in keys and candidate not in dims:
            dims.append(candidate)
    # Check other string columns
    for key in keys:
        if key in dims or key.endswith(("_id", "id", "date", "revenue", "cost", "profit")):
            continue
        vals = [r.get(key) for r in rows[:50] if r.get(key) is not None]
        if vals and all(isinstance(v, str) for v in vals):
            distinct_cnt = len(set(vals))
            if 1 < distinct_cnt <= 30:
                dims.append(key)
    return dims or ["product"]


def build_trend_chart(rows: list[dict], metric_key: str = "revenue", metric_label: str = "Doanh thu", palette_color: str = "#56B4E9") -> dict[str, Any]:
    labels, values = _series(rows, "date", metric_key)
    # Rule: If periods <= 6 -> column, if >= 7 -> line
    chart_type = "line" if len(labels) >= 7 else "column"
    return {
        "type": chart_type,
        "title": f"Biến động {metric_label} theo thời gian",
        "metric": metric_key,
        "metric_label": metric_label,
        "palette_color": palette_color,
        "baseline": 0,
        "x": labels,
        "series": [{"name": metric_label, "data": values, "color": palette_color}],
    }


def build_breakdown_chart(rows: list[dict], dimension: str, metric_key: str = "revenue", metric_label: str = "Doanh thu", base_color: str = "#56B4E9") -> dict[str, Any]:
    labels, values = _series(rows, dimension, metric_key)
    ranked = sorted(zip(labels, values), key=lambda item: item[1], reverse=True)
    cardinality = len(ranked)
    dim_title = dimension.replace("_", " ").title()

    if cardinality <= 5:
        # Rule: <= 5 categories -> Donut with percentage
        total = sum(v for _, v in ranked) or 1.0
        slices = [{"label": lbl, "value": val, "pct": round(val / total * 100, 1)} for lbl, val in ranked]
        return {
            "type": "donut",
            "title": f"Cơ cấu {metric_label} theo {dim_title}",
            "dimension": dimension,
            "metric": metric_key,
            "cardinality": cardinality,
            "labels": [s["label"] for s in slices],
            "values": [s["value"] for s in slices],
            "slices": slices,
            "palette_color": base_color,
        }

    # Rule: > 5 categories -> Horizontal Sorted Bar (baseline = 0)
    # If > 15 categories, keep Top 7 and aggregate remainder as 'Khác'
    if cardinality > 15:
        top_items = ranked[:7]
        other_val = sum(v for _, v in ranked[7:])
        final_items = top_items + [("Khác (Other)", other_val)]
    else:
        final_items = ranked[:8]

    return {
        "type": "horizontal_bar",
        "title": f"Top {dim_title} theo {metric_label}",
        "dimension": dimension,
        "metric": metric_key,
        "cardinality": cardinality,
        "baseline": 0,
        "palette_color": base_color,
        "x": [lbl for lbl, _ in final_items],
        "series": [{"name": metric_label, "data": [val for _, val in final_items], "color": base_color}],
    }


def revenue_trend(rows: list[dict]) -> dict:
    return build_trend_chart(rows, "revenue", "Doanh thu", "#56B4E9")


def top_products(rows: list[dict], limit: int = 10) -> dict:
    labels, values = _series(rows, "product", "revenue")
    ranked = sorted(zip(labels, values), key=lambda item: item[1], reverse=True)[:limit]
    return {
        "type": "bar",
        "title": "Top Products",
        "x": [x for x, _ in ranked],
        "series": [{"name": "Revenue", "data": [y for _, y in ranked]}],
        "baseline": 0,
        "palette_color": "#56B4E9",
    }


def revenue_composition(rows: list[dict], dimension: str = "product") -> dict:
    return build_breakdown_chart(rows, dimension, "revenue", "Doanh thu", "#56B4E9")


def generate_charts(rows: list[dict]) -> list[dict]:
    metrics = detect_available_metrics(rows)
    dimensions = detect_dimensions(rows)

    # Standard default charts for backwards compatibility
    default_trend = revenue_trend(rows)
    default_products = top_products(rows)
    default_comp = revenue_composition(rows, dimensions[0] if dimensions else "product")

    # Multi-metric trends dictionary
    metric_trends = {}
    for m in metrics[:4]:
        metric_trends[m["key"]] = build_trend_chart(rows, m["key"], m["label"], m["color"])

    # Multi-dimensional breakdowns dictionary
    dimensional_breakdowns = {}
    for dim in dimensions[:3]:
        dimensional_breakdowns[dim] = {}
        for m in metrics[:4]:
            dimensional_breakdowns[dim][m["key"]] = build_breakdown_chart(rows, dim, m["key"], m["label"], m["color"])

    # Package enriched charts list
    meta_chart = {
        "type": "metadata",
        "available_metrics": metrics,
        "available_dimensions": dimensions,
        "metric_trends": metric_trends,
        "dimensional_breakdowns": dimensional_breakdowns,
    }

    return [default_trend, default_products, default_comp, meta_chart]
