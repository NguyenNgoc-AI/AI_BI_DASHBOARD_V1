"""Scoped Chat AI calculations. SQL and the dashboard's input rows stay independent."""
from collections import defaultdict
from functools import cached_property
import re

from backend.chatbot.context_cache import cache, dataset_key
from backend.chatbot.intent_parser import LABELS, comparing, metrics_for, normalize, product_filter, question_intent
from backend.chatbot.time_parser import previous, resolve_periods
from backend.dashboard_engine.data_pipeline import coerce_ecommerce_types, build_canonical_view
from backend.dashboard_engine.kpi_calculator import calculate_kpis, uses_detailed_expenses
from semantic.business_rules import calculate_net_margin


def local(answer, memory=None):
    return dict(answer=answer, memory=memory, provider="deterministic",
                source="dashboard_context", fallback_reason=None)


def number(value):
    return str(round(value, 2)) if value is not None else "chưa đủ dữ liệu"


def describe_profit(rows, total):
    supplied = [float(r["net_profit"]) for r in rows if r.get("net_profit") not in (None, "")]
    if len(supplied) == len(rows):
        return "Lấy từ cột net_profit đã nhập."
    detail = "doanh thu trừ giá vốn"
    if uses_detailed_expenses(rows):
        detail += ", chi quảng cáo, phí sàn, thuế và chi phí vận hành"
    if not supplied:
        return f"Cách tính là {detail}."
    given = sum(supplied)
    return (f"Đã nhập {number(given)}, tính bổ sung {number(total - given)} cho "
            f"{len(rows) - len(supplied)} dòng theo {detail}.")


def summarize(rows, estimated):
    k = calculate_kpis(rows)
    k["margin"] = calculate_net_margin(k["net_profit"], k["total_revenue"]) if k["total_revenue"] else None
    sales = defaultdict(float)
    for r in rows:
        sales[r["product"]] += r["revenue"]
    return dict(k=k, sales=dict(sales), estimated=estimated,
                profit=describe_profit(rows, k["net_profit"]))


class Dataset:
    def __init__(self, rows, user_id):
        self.rows = rows
        self.key = dataset_key(user_id, rows)

    @cached_property
    def raw(self):
        # JSON rows may have different optional keys even when their lengths match.
        headers = dict.fromkeys(key for row in self.rows for key in row)
        if any(len(row) != len(headers) for row in self.rows):
            return coerce_ecommerce_types([{**headers, **row} for row in self.rows])
        return coerce_ecommerce_types(self.rows)

    @cached_property
    def view(self):
        return build_canonical_view(self.raw)

    def index(self):
        return cache.get_or_compute((self.key, "index"), lambda: {
            "years": sorted({int(r["date"][:4]) for r in self.view}),
            "products": sorted({r["product"] for r in self.view}),
        })

    def select(self, span, product):
        return [i for i, r in enumerate(self.view)
                if (not span or span[0] <= r["date"] <= span[1])
                and (product is None or r["product"] == product)]

    def facts(self, span, product):
        def compute():
            ids = self.select(span, product)
            if not ids:
                return None
            roles = self.raw.mapping["roles"]
            estimated = sum(self.raw[i].get(roles.get("cost")) is None and
                            (self.raw[i].get(roles.get("quantity")) is None or
                             self.raw[i].get(roles.get("unit_cost")) is None) for i in ids)
            return summarize([self.view[i] for i in ids], estimated)
        return cache.get_or_compute((self.key, span, product), compute)


NEEDS = {"roas": "ad_spend > 0", "cac": "ad_spend và new_customers > 0",
         "ltv": "customer_id", "margin": "doanh thu > 0"}


def comparison(metric, first, last):
    a, b = first["k"][metric], last["k"][metric]
    delta = b - a
    rate = f"{delta / abs(a) * 100:+.2f}%" if a else "không tính % vì kỳ gốc bằng 0"
    lines = [f"{LABELS[metric]} từ {number(a)} đến {number(b)}. Chênh lệch {delta:+.2f} ({rate})."]
    if metric in ("total_revenue", "net_profit"):
        for field in ("order_count", "average_order_value", "total_cost"):
            lines.append(f"{LABELS[field]} {number(first['k'][field])} → {number(last['k'][field])}.")
        changes = [(p, last["sales"].get(p, 0) - first["sales"].get(p, 0))
                   for p in sorted(first["sales"].keys() | last["sales"].keys())]
        leaders = sorted(changes, key=lambda pair: -abs(pair[1]))[:5]
        lines.append("Biến động doanh thu theo sản phẩm (đến 5 mức lớn nhất) " +
                     ", ".join(f"{p} {v:+.2f}" for p, v in leaders) + ".")
    lines.append("Các biến động này chưa chứng minh nguyên nhân.")
    return " ".join(lines)


def query(rows, question, user_id, memory, analyze, router):
    from backend.chatbot.rag_engine import answer_dashboard_question, build_dashboard_context, dataset_inventory

    text = normalize(question)
    if not text or not rows:
        raise ValueError("Vui lòng nhập câu hỏi và cung cấp dữ liệu.")
    intent = question_intent(text)
    if intent == "forecast":
        return local("Chưa hỗ trợ dự báo. Bạn có thể so sánh hai kỳ lịch sử.")
    if intent == "discovery":
        dataset = Dataset(rows, user_id)
        return local(cache.get_or_compute(
            (dataset.key, "inventory"),
            lambda: dataset_inventory(dataset.raw, dataset.view, dataset.facts(None, None)),
        ))
    if intent == "clarify_cost":
        return local("Bạn muốn xem tổng chi phí hay danh sách các cột chi phí trong tệp?")
    if intent == "clarify":
        return local("Bạn muốn xem danh sách chỉ số hay giá trị của một KPI cụ thể, ví dụ doanh thu hoặc AOV?")
    metrics = metrics_for(question)
    if len(metrics) > 1:
        choices = ", ".join(LABELS[key] for key in metrics)
        return local(f"Bạn muốn xem chỉ số nào trước trong các chỉ số sau: {choices}?")
    metric = metrics[0] if metrics else None
    if intent == "definition":
        if metric == "cac":
            return local("CAC là chi phí thu hút một khách hàng mới. V2 chia tổng chi quảng cáo "
                         "(ad_spend) cho tổng số khách hàng mới (new_customers) khi mẫu số lớn hơn 0.")
        if metric == "ltv":
            return local("LTV là giá trị vòng đời khách hàng. V2 dùng doanh thu trên mỗi mã khách hàng "
                         "duy nhất trong dữ liệu đang lọc để ước tính chỉ số này.")
        if metric == "total_revenue" and "thuan" not in text and "gop" not in text:
            return local("Doanh thu là giá trị bán hàng. V2 cộng cột doanh thu đã chuẩn hóa "
                         "của các dòng trong phạm vi lọc, trước khi trừ chi phí.")
        return answer_dashboard_question(question, {}, router())

    compare = comparing(text)
    follow = re.search(r"\b(con|vay|truoc|last|previous|ky do|thang do|quy do|nam do|tiep)\b", text)
    overview = re.search(r"\b(chat luong|kiem dinh|tong quan|tom tat|kpi|outlier|bao cao|quality|dashboard|du lieu)\b", text)
    product_query = re.search(r"\b(san pham|product|hang hoa|mat hang|top|xep hang)\b", text)
    if not (metric or compare or follow or overview or product_query or memory):
        return answer_dashboard_question(question, {}, router())

    dataset = Dataset(rows, user_id)
    index = dataset.index()
    state = memory if memory and memory["dataset"] == dataset.key else {}
    if overview and not metric:
        state = {}
    old = state.get("periods", [])
    if not (metric or compare or overview or product_query or follow) and not re.match(
        r"^(thang|quy|ngay|nam|\d)", text
    ):
        return answer_dashboard_question(question, {}, router())
    try:
        spans = resolve_periods(text, set(index["years"]), old[-1] if old else None)
        product = product_filter(text, index["products"])
        if not product and (follow or compare) and "san pham" not in text and "tat ca" not in text:
            product = state.get("product")
        if not metric and (follow or compare or spans or product) and not (product_query and not product):
            metric = state.get("metric")
        if not spans and old and (follow or compare):
            spans = sorted(old) if compare else old[-1:]
        if compare and len(spans) == 1:
            spans = [previous(spans[0]), spans[0]]
    except (ValueError, OverflowError) as exc:
        return local(str(exc) if str(exc).startswith(("Vui", "Có ", "Ngày", "Không")) else
                     "Ngày hoặc kỳ không hợp lệ. Vui lòng ghi rõ ngày, tháng và năm.")
    if compare and not spans:
        return local("Vui lòng cho biết hai kỳ cần so sánh.")
    if len(spans) == 2 and not metric:
        return local("Bạn muốn so sánh chỉ số nào giữa hai kỳ?")
    if not metric and spans and not (product or product_query or overview):
        return local("Bạn muốn xem chỉ số nào trong kỳ này?")
    if not metric and product:
        metric = "total_revenue"
    ranking = not product and product_query
    if ranking and not metric:
        metric = "total_revenue"
    labels = [" – ".join(period) for period in spans]
    prefix = (" → ".join(labels) if labels else "Dữ liệu đang lọc") + (f" · {product}" if product else "")
    if not metric:
        span = spans[0] if spans else None
        def context():
            selected = [dataset.raw[i] for i in dataset.select(span, product)]
            if not selected:
                return None
            result = analyze(selected)
            return build_dashboard_context(result["schema"], result["profile"], result["quality"],
                                           result["kpis"], result["charts"])
        ctx = cache.get_or_compute((dataset.key, "context", span, product), context)
        if not ctx:
            return local(f"Không có dữ liệu cho {prefix}.")
        response = answer_dashboard_question(question, ctx, router())
        if spans:
            response["answer"] = prefix + ". " + response["answer"]
        return response

    results = []
    for i, span in enumerate(spans or [None]):
        facts = dataset.facts(span, product)
        if not facts:
            return local(f"Không có dữ liệu cho {labels[i] if span else prefix} trong bộ lọc hiện tại.")
        if facts["k"][metric] is None:
            return local(f"{prefix}. Chưa đủ dữ liệu tính {LABELS[metric]}. Cần {NEEDS.get(metric, metric)}.")
        results.append(facts)
    current = results[-1]
    if len(results) == 2:
        answer = comparison(metric, *results)
    elif ranking:
        if metric != "total_revenue":
            return local("Hiện chỉ xếp hạng sản phẩm theo doanh thu.")
        ranked = sorted(current["sales"].items(), key=lambda x: x[1], reverse="thap nhat" not in text)
        answer = "Doanh thu theo sản phẩm " + ", ".join(f"{p} {number(v)}" for p, v in ranked[:5])
    else:
        answer = f"{LABELS[metric]} đạt {number(current['k'][metric])}."
        if metric == "net_profit":
            answer += " " + current["profit"]
        if metric == "ltv":
            answer += " V2 tính bằng doanh thu chia số khách hàng có mã duy nhất."
    estimated = sum(r["estimated"] for r in results)
    if estimated and metric in ("total_cost", "net_profit", "margin"):
        answer += f" Có {estimated} dòng dùng chi phí ước tính."
    history = spans
    if len(spans) == 1 and old and spans[0] != old[-1]:
        history = [old[-1], spans[0]]
    return local(f"{prefix}. {answer}", dict(dataset=dataset.key, product=product,
                                            metric=metric, periods=history))
