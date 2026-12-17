"""Build grounded context from the current dashboard for LLM queries."""

from backend.chatbot.llm_router import LLMAdapter
from backend.chatbot.prompt_templates import dashboard_qa_prompt, financial_system_prompt


def build_dashboard_context(schema: dict, profile: dict, quality: dict, kpis: dict, charts: list[dict]) -> dict:
    return {
        "schema": schema,
        "profile": profile,
        "quality": quality,
        "kpis": kpis,
        "charts": charts,
        "available_dimensions": sorted(schema.get("columns", {})),
    }


def answer_dashboard_question(question: str, context: dict, llm: LLMAdapter) -> dict[str, str | None]:
    if not question.strip() or len(question) > 2_000:
        raise ValueError("Question must contain 1 to 2000 characters")
    answer = llm.generate(financial_system_prompt(), dashboard_qa_prompt(question, context), context)
    return {
        "answer": answer,
        "source": "dashboard_context",
        "provider": getattr(llm, "used_provider", "custom"),
        "fallback_reason": getattr(llm, "fallback_reason", None),
    }


def dataset_inventory(raw, view, facts):
    """Report source headers and actual KPI coverage for the selected rows."""
    from backend.chatbot.intent_parser import LABELS

    roles = raw.mapping["roles"]
    headers = list(dict.fromkeys(key for row in raw for key in row))
    direct, derived, missing = [], [], []
    names = {}
    for role, label in (("revenue", "Doanh thu"), ("cost", "Giá vốn"),
                        ("net_profit", "Lợi nhuận ròng"), ("ad_spend", "Chi quảng cáo"),
                        ("new_customers", "Khách hàng mới"), ("quantity", "Số lượng"),
                        ("unit_price", "Đơn giá"), ("unit_cost", "Giá vốn đơn vị"),
                        ("platform_fee", "Phí sàn"), ("tax_amount", "Thuế"),
                        ("operating_expenses", "Chi phí vận hành")):
        col = roles.get(role)
        if col:
            names.setdefault(col, label)

    for col in headers:
        kind = raw.mapping["columns"].get(col, {}).get("semantic_type") or ""
        if col not in names and not (kind.startswith("numerical_") or kind == "percentage"):
            continue
        filled = sum(row.get(col) not in (None, "") for row in raw)
        if filled:
            display = f"{names[col]} ({col})" if col in names else col
            coverage = f" [{filled}/{len(raw)} dòng]" if filled < len(raw) else ""
            direct.append(display + coverage)

    k = facts["k"]
    for key, label in LABELS.items():
        if k[key] is not None:
            derived.append(label)
    if k["cac"] is None:
        needs = []
        if not any(row.get("ad_spend") is not None for row in view):
            needs.append("ad_spend")
        if not sum(float(row.get("new_customers") or 0) for row in view):
            needs.append("tổng new_customers > 0")
        missing.append("CAC cần " + " và ".join(needs))
    if k["roas"] is None:
        missing.append("ROAS cần tổng ad_spend > 0")
    if k["ltv"] is None:
        missing.append("LTV cần customer_id")
    if k["margin"] is None:
        missing.append("Biên lợi nhuận cần doanh thu > 0")

    lines = [
        f"Dữ liệu đang lọc có {len(raw)} dòng và {len(headers)} cột.",
        "Cột gốc: " + ", ".join(headers),
        "Chỉ số gốc có giá trị: " + (", ".join(direct) or "Không có"),
        "KPI tổng hợp và tính toán: " + ", ".join(derived),
        "Chưa đủ dữ liệu: " + ("; ".join(missing) or "Không có trong danh mục KPI của V2."),
    ]
    if any(row.get("net_profit") is not None for row in view):
        lines.append(facts["profit"])
    if facts["estimated"]:
        lines.append(f"Lưu ý: {facts['estimated']} dòng dùng chi phí ước tính, ảnh hưởng đến các KPI dựa trên chi phí.")
    return "\n".join(lines)
