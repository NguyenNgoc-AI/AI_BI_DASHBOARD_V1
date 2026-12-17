from datetime import date
import pytest
from backend.chatbot.analytics_service import query
from backend.chatbot.context_cache import ContextCache
from backend.chatbot.time_parser import resolve_periods
from backend.chatbot.intent_parser import normalize


ROWS = [
    dict(date="2026-09-01", order_id="A", product="Bag", revenue=100, cost=60),
    dict(date="2026-10-02", order_id="B", product="Pen", revenue=200, cost=80),
]


def ask(question, rows=ROWS, memory=None, uid=42):
    def unexpected(*args):
        raise AssertionError("No external model or full EDA needed for a KPI")
    return query(rows, question, uid, memory, unexpected, unexpected)


@pytest.mark.parametrize("q,result", [
    ("Doanh thu tháng 8 năm 2026", "Không có dữ liệu"),
    ("Doanh thu ngày 02/10/2026", "200.0"),
    ("Doanh thu 2026-09-01", "100.0"),
    ("Doanh thu ngày 1 tháng 9 năm 2026", "100.0"),
    ("Doanh thu ngày 1/9", "đầy đủ"),
    ("So sánh doanh thu tháng 9 và 10 năm 2026", "+100.00%"),
    ("Doanh thu từ 01/09/2026 đến 02/10/2026", "300.0"),
    ("Doanh thu quý 3/2026", "100.0"),
    ("Doanh thu năm 2026", "300.0"),
    ("Doanh thu tháng 13/2026", "không hợp lệ"),
    ("Doanh thu sản phẩm Bag", "100.0"),
    ("Doanh thu sản phẩm ABC", "Không tìm thấy"),
    ("Sản phẩm nào có doanh thu cao nhất?", "Pen 200.0, Bag 100.0"),
    ("Dự báo doanh thu", "Chưa hỗ trợ dự báo"),
    ("Revenue next month", "Chưa hỗ trợ dự báo"),
    ("Doanh thu là gì?", "giá trị bán hàng"),
    ("Lợi nhuận tháng sau", "Chưa hỗ trợ dự báo"),
    ("Tại sao doanh thu tăng?", "hai kỳ"),
    ("AOV", "150.0"), ("Biên lợi nhuận", "53.33"),
    ("ROAS", "ad_spend"), ("LTV", "customer_id"), ("CAC", "new_customers"),
])
def test_scoping(q, result):
    assert result in ask(q)["answer"]


def test_history_and_isolation():
    first = ask("Doanh thu tháng 10/2026")["memory"]
    second = ask("Còn tháng trước?", memory=first)
    assert "100.0" in second["answer"]
    change = ask("Tăng bao nhiêu phần trăm?", memory=second["memory"])["answer"]
    assert "+100.00%" in change and "Pen +200" in change and "Bag -100" in change
    assert first["dataset"] != ask("AOV", uid=2)["memory"]["dataset"]
    assert first["dataset"] != ask("AOV", rows=ROWS[:1])["memory"]["dataset"]


def test_relative_and_ambiguous_periods():
    assert resolve_periods("revenue this month", {2026}, today=date(2026, 10, 5)) == [
        ("2026-10-01", "2026-10-31")]
    assert resolve_periods(normalize("quý trước"), {2026}, today=date(2026, 1, 3)) == [
        ("2025-10-01", "2025-12-31")]
    rows = ROWS + [dict(ROWS[0], date="2025-10-01")]
    assert "ghi rõ năm" in ask("doanh thu tháng 10", rows)["answer"]


def test_kpis_profit_and_zero_base():
    rows = [dict(r, customer_id="C", new_customers=2, ad_spend=10) for r in ROWS]
    assert "15.0" in ask("ROAS", rows)["answer"]
    assert "5.0" in ask("CAC", rows)["answer"]
    assert "300.0" in ask("LTV", rows)["answer"]
    rows[0]["net_profit"] = 10
    answer = ask("Lợi nhuận", rows)["answer"]
    assert all(word in answer for word in ("130.0", "10.0", "120.0"))
    rows[1]["tax_amount"] = 3
    assert "117.0" in ask("Lợi nhuận", rows)["answer"]
    assert "107.0" in ask("Lợi nhuận", rows)["answer"]
    rows[0]["revenue"] = 0
    assert "kỳ gốc bằng 0" in ask("So sánh doanh thu tháng 9 và tháng 10", rows)["answer"]


def test_partial_estimated_cost():
    assert "1 dòng dùng chi phí ước tính" in ask("Lợi nhuận", [ROWS[0], dict(ROWS[1], cost=None)])["answer"]


def test_cache_expiration_immutability_and_bounds():
    now = [0]
    store = ContextCache(limit=1, ttl=2, max_bytes=32, clock=lambda: now[0])
    store.get_or_compute("a", lambda: [1]).append(2)
    assert store.get_or_compute("a", lambda: []) == [1]
    now[0] = 2
    assert store.get_or_compute("a", lambda: [3]) == [3]
    store.get_or_compute("b", lambda: [4])
    assert "a" not in store.entries
    store.get_or_compute("big", lambda: "x" * 100)
    assert "big" not in store.entries


@pytest.mark.parametrize("q", [
    "tài liệu này có các chỉ số nào", "CÁC CHỈ SỐ LÀ GÌ?", "tai lieu nay co cac chi so nao",
    "Liệt kê các cột", "Dataset này chứa những gì?", "Các KPI hiện có?",
    "Những chỉ số nào chưa đủ dữ liệu?", "file này có những trường nào?",
])
def test_inventory_precedes_metric_and_history(q):
    rows = [dict(r, region="North") for r in ROWS]
    answer = ask(q, rows, ask("Doanh thu tháng 9", rows)["memory"])["answer"]
    assert "2 dòng và 6 cột" in answer
    assert "date, order_id, product, revenue, cost, region" in answer
    assert "Doanh thu (revenue)" in answer and answer.count("(cost)") == 1
    assert "KPI tổng hợp và tính toán" in answer and "AOV" in answer
    assert "Chưa đủ dữ liệu: CAC cần" in answer and "ROAS cần" in answer
    assert "Chưa đủ dữ liệu tính CAC" not in answer


def test_derived_and_unavailable_are_distinct():
    rows = [dict(r, ad_spend=5, new_customers=2, customer_id="id", net_profit=9) for r in ROWS]
    answer = ask("Tài liệu này có các chỉ số nào?", rows, ask("CAC", rows)["memory"])["answer"]
    assert "Lợi nhuận ròng (net_profit)" in answer
    assert "CAC, LTV, ROAS" in answer and "Chưa đủ dữ liệu: Không có" in answer
    missing = [dict(r, cost=None, ad_spend=0, new_customers=0, customer_id=None) for r in ROWS]
    answer = ask("Liệt kê các chỉ số", missing)["answer"]
    assert "Giá vốn (cost)" not in answer
    assert "2 dòng dùng chi phí ước tính" in answer and "ROAS cần" in answer
    assert "CAC cần tổng new_customers" in answer and "LTV cần" in answer


@pytest.mark.parametrize("q,expected", [
    ("các sản phẩm bán chạy", "Pen 200.0"),
    ("CÁC THÁNG CÓ DOANH THU CAO", "ghi rõ kỳ"),
    ("Các khoản chi phí", "Bạn muốn xem tổng chi phí"),
    ("CAC là gì?", "thu hút một khách hàng"),
    ("cac tháng 10/2026", "Chưa đủ dữ liệu tính CAC"),
    ("Chi phí thu hút khách hàng?", "Chưa đủ dữ liệu tính CAC"),
    ("Doanh thu hay lợi nhuận?", "Bạn muốn xem chỉ số nào"),
    ("Chỉ số này là bao nhiêu?", "Bạn muốn xem danh sách"),
    ("Biên lợi nhuận", "53.33"),
])
def test_vietnamese_intent_collisions(q, expected):
    assert expected in ask(q)["answer"]

def test_inventory_detects_source_fields_beyond_dashboard_kpis():
    rows = [dict(r, gross_profit=11, net_margin_pct=0.1, marketing_spend=2) for r in ROWS]
    rows[1]["gross_profit"] = None
    answer = ask("Tệp này có những chỉ số nào?", rows)["answer"]
    source = next(line for line in answer.splitlines() if line.startswith("Chỉ số gốc"))
    assert "gross_profit [1/2 dòng]" in source and "net_margin_pct" in source
    assert "Chi quảng cáo (marketing_spend)" in source
    assert "ROAS cần" not in answer
