import json
import io
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

from openpyxl import load_workbook
from pptx import Presentation

from backend.auth import authenticate_user, create_access_token, create_user, decode_access_token
from backend.chatbot.llm_router import DeterministicAdapter, LLMRouter
from backend.config import settings
from backend.chatbot.text_to_sql import execute_read_only, question_to_sql, validate_select_sql
from backend.dashboard_engine.chart_generator import revenue_by_date
from backend.dashboard_engine.data_pipeline import build_canonical_view, ingest
from backend.dashboard_engine.kpi_calculator import calculate_kpis
from backend.dashboard_engine.report_exporter import export_report
from backend.eda.profiling import profile_dataset
from backend.eda.quality_checker import check_quality
from backend.schema_learning.rule_parser import evaluate_rules
from backend.schema_learning.schema_extractor import infer_database_schema, infer_schema, pearson_correlation
from backend.synthetic_generator.pipeline import generate_synthetic_dataset
from backend.synthetic_generator.generator_model import create_generator


CSV = b"date,order_id,product,revenue,cost\n2026-10-01,O001,Bag A,100,60\n2026-10-01,O002,Bag B,200,80\n2026-10-02,O003,Bag A,150,70\n"


class BackendTests(unittest.TestCase):
    def setUp(self):
        self.rows = ingest(CSV, "sales.csv")

    def test_partial_profit_matches_trend_with_expenses(self):
        from backend.dashboard_engine.chart_generator import build_trend_chart

        rows = [dict(self.rows[0], net_profit=-7, platform_fee=10),
                dict(self.rows[1], net_profit=None, platform_fee=5, ad_spend=3,
                     tax_amount=2, operating_expenses=1)]
        self.assertEqual(calculate_kpis(rows)["net_profit"], 102)
        trend = build_trend_chart(rows, "net_profit")
        self.assertEqual(sum(trend["series"][0]["data"]), 102)
        self.assertIsNone(rows[1]["net_profit"])

    def test_end_to_end_analytics(self):
        self.assertEqual(calculate_kpis(self.rows)["net_profit"], 240)
        self.assertEqual(revenue_by_date(self.rows)[0]["revenue"], 300)
        self.assertEqual(profile_dataset(self.rows)["row_count"], 3)
        self.assertEqual(check_quality(self.rows)["score"], 1.0)
        self.assertEqual(infer_schema(self.rows)["columns"]["revenue"]["type"], "float")

    def test_38_column_seed_and_vietnamese_headers_preserve_columns(self):
        seed_path = Path(__file__).resolve().parent.parent / "data" / "datasets" / "ecommerce_seed.csv"
        with open(seed_path, "r", encoding="utf-8") as f:
            sample_lines = [next(f) for _ in range(6)]
        seed_bytes = "".join(sample_lines).encode("utf-8")
        seed_rows = ingest(seed_bytes, "ecommerce_seed.csv")
        self.assertEqual(len(seed_rows), 5)
        expected_headers = sample_lines[0].strip().split(",")
        self.assertEqual(list(seed_rows[0].keys()), expected_headers)
        schema = infer_schema(seed_rows)
        self.assertEqual(list(schema["columns"].keys()), expected_headers)
        self.assertEqual(schema["columns"]["net_sales"]["semantic_type"], "numerical_currency")
        # Row 1 has gross_profit=36.63 but net_profit=11.01; verify KPI uses true net_profit
        single_row_kpis = calculate_kpis(seed_rows[:1])
        self.assertAlmostEqual(single_row_kpis["total_revenue"], 85.98, places=2)
        self.assertAlmostEqual(single_row_kpis["total_cost"], 49.35, places=2)
        self.assertAlmostEqual(single_row_kpis["net_profit"], 11.01, places=2)

        vi_csv = (
            "Ngày bán,Mã đơn hàng,Tên sản phẩm,Doanh thu thuần,Giá vốn\n"
            "2026-10-01 14:30:00,DH-01,Áo khoác Gió,350000,200000\n"
            "2026-10-02 09:15:00,DH-02,Quần Jean,450000,250000\n"
        ).encode("utf-8")
        vi_rows = ingest(vi_csv, "ban_hang.csv")
        self.assertEqual(
            list(vi_rows[0].keys()),
            ["Ngày bán", "Mã đơn hàng", "Tên sản phẩm", "Doanh thu thuần", "Giá vốn"],
        )
        vi_kpis = calculate_kpis(vi_rows)
        self.assertEqual(vi_kpis["total_revenue"], 800000.0)
        self.assertEqual(vi_kpis["net_profit"], 350000.0)
        view = build_canonical_view(vi_rows)
        self.assertEqual(view[0]["date"], "2026-10-01")
        self.assertEqual(view[0]["product"], "Áo khoác Gió")

        # UCI Online Retail (`online_retail_clean`) format: CamelCase headers, DD/MM/YYYY or MM/DD/YYYY dates, no cost column
        online_retail_csv = (
            "InvoiceNo,StockCode,Description,Quantity,InvoiceDate,UnitPrice,CustomerID,Country\n"
            "536365,85123A,WHITE HANGING HEART T-LIGHT HOLDER,6,01/12/2010 8:26,2.55,17850,United Kingdom\n"
            "536366,71053,WHITE METAL LANTERN,6,25/12/2010 14:30,3.39,17850,United Kingdom\n"
        ).encode("utf-8")
        retail_rows = ingest(online_retail_csv, "online_retail_clean.csv")
        self.assertEqual(
            list(retail_rows[0].keys()),
            ["InvoiceNo", "StockCode", "Description", "Quantity", "InvoiceDate", "UnitPrice", "CustomerID", "Country"],
        )
        retail_kpis = calculate_kpis(retail_rows)
        # Total revenue = 6 * 2.55 + 6 * 3.39 = 15.30 + 20.34 = 35.64
        self.assertAlmostEqual(retail_kpis["total_revenue"], 35.64, places=2)
        # Cost imputed from learned_seed_profile.json (mean margin_rate ~ 0.5011)
        self.assertGreater(retail_kpis["total_cost"], 0.0)
        self.assertGreater(retail_kpis["net_profit"], 0.0)
        retail_view = build_canonical_view(retail_rows)
        self.assertEqual(retail_view[0]["date"], "2010-12-01")
        self.assertEqual(retail_view[1]["date"], "2010-12-25")
        self.assertEqual(retail_view[0]["product"], "WHITE HANGING HEART T-LIGHT HOLDER")

    def test_ingest_json_and_reject_bad_data(self):
        content = json.dumps(self.rows).encode()
        self.assertEqual(len(ingest(content, "sales.json")), 3)
        with self.assertRaises(ValueError):
            ingest(b"date,order_id\n2026-01-01,1\n", "bad.csv")
        with self.assertRaises(ValueError):
            ingest(b"{}", "bad.json")
        with self.assertRaises(ValueError):
            ingest(b"{", "malformed.json")
        with self.assertRaises(ValueError):
            ingest(b"date,order_id,product,revenue,cost\n2026-01-01,1,A,nan,1\n", "bad.csv")

    def test_rules_and_synthetic_are_deterministic(self):
        rules = [{"field": "revenue", "operator": ">=", "value": 0}]
        self.assertEqual(evaluate_rules(self.rows, rules)["rate"], 1.0)
        first = generate_synthetic_dataset(self.rows, 3, seed=42)
        second = generate_synthetic_dataset(self.rows, 3, seed=42)
        self.assertEqual(first, second)
        self.assertEqual(set(first["validation"]), {"validity", "fidelity", "privacy", "utility", "details"})
        self.assertNotEqual(first["rows"][0]["order_id"], self.rows[0]["order_id"])
        self.assertEqual(first["model"], "bootstrap")
        self.assertEqual(create_generator("ctgan").model, "ctgan")
        with self.assertRaises(ValueError):
            create_generator("unknown")

        evaluated = generate_synthetic_dataset(self.rows, 20, seed=42, target_column="revenue")
        self.assertEqual(evaluated["validation"]["details"]["utility_method"], "tstr_regression")

    def test_auth_hashes_password_and_signs_token(self):
        with tempfile.TemporaryDirectory() as directory:
            database = str(Path(directory) / "auth.db")
            user = create_user("ngoc_test", "strong-password", database)
            self.assertIsNone(authenticate_user("ngoc_test", "wrong-password", database))
            self.assertEqual(authenticate_user("ngoc_test", "strong-password", database)["role"], "user")
            token = create_access_token(user)
            self.assertEqual(decode_access_token(token)["username"], "ngoc_test")
            with self.assertRaises(ValueError):
                decode_access_token(token[:-1] + ("A" if token[-1] != "A" else "B"))
            with self.assertRaises(ValueError):
                decode_access_token(create_access_token(user, expires_minutes=-1))

    def test_text_to_sql_is_read_only(self):
        columns = {"order_id", "product", "revenue", "cost"}
        sql = question_to_sql("Doanh thu theo sản phẩm", {})
        validated = validate_select_sql(sql, {"sales"}, columns)
        self.assertIn("LIMIT 500", validated)
        for unsafe in ("DROP TABLE sales", "SELECT * FROM unknown", "SELECT secret FROM sales", "SELECT * FROM sales; DELETE FROM sales"):
            with self.assertRaises(ValueError):
                validate_select_sql(unsafe, {"sales"}, columns)

        connection = sqlite3.connect(":memory:")
        connection.execute("CREATE TABLE sales(revenue REAL)")
        connection.execute("INSERT INTO sales VALUES (100)")
        result = execute_read_only(connection, "SELECT SUM(revenue) AS total_revenue FROM sales LIMIT 500")
        self.assertEqual(result[0]["total_revenue"], 100)
        with self.assertRaises(sqlite3.DatabaseError):
            connection.execute("DELETE FROM sales")

        class SQLAdapter:
            def generate(self, *_args, **_kwargs):
                return "```sql\nSELECT SUM(revenue) AS total_revenue FROM sales\n```"

        generated = question_to_sql("Tổng doanh thu", {"columns": {}}, SQLAdapter())
        self.assertEqual(generated, "SELECT SUM(revenue) AS total_revenue FROM sales")

    def test_offline_llm_and_reports(self):
        kpis = calculate_kpis(self.rows)
        answer = DeterministicAdapter().generate("system", "question", {"kpis": kpis})
        self.assertIn("450.0", answer)
        report = {"kpis": {"product": "=1+1", **kpis}}
        csv_content, _ = export_report(report, "csv")
        self.assertIn(b"'=1+1", csv_content)
        for format in ("json", "html"):
            self.assertTrue(export_report(report, format)[0])
        pdf, _ = export_report(report, "pdf")
        self.assertTrue(pdf.startswith(b"%PDF"))
        xlsx, _ = export_report(report, "xlsx")
        self.assertEqual(load_workbook(io.BytesIO(xlsx))["KPI"]["A1"].value, "Metric")
        pptx, _ = export_report(report, "pptx")
        self.assertEqual(Presentation(io.BytesIO(pptx)).slides[0].shapes.title.text, "AI BI Report")
        with self.assertRaises(ValueError):
            export_report(report, "docx")

    @patch("backend.chatbot.llm_router.httpx.post")
    def test_openai_router_uses_responses_api(self, post):
        response = Mock()
        response.json.return_value = {
            "output": [{"type": "message", "content": [{"type": "output_text", "text": "Phân tích thật"}]}]
        }
        post.return_value = response
        router = LLMRouter(replace(settings, llm_provider="openai", openai_api_key="test-key"))
        answer = router.generate("system", "question", {"kpis": {}})
        self.assertEqual(answer, "Phân tích thật")
        self.assertEqual(post.call_args.args[0], "https://api.openai.com/v1/responses")
        self.assertEqual(router.used_provider, "openai")

    def test_hardening_boundaries(self):
        self.assertIsNone(pearson_correlation([1.0, 1.0], [2.0, 3.0]))
        report = {"kpis": {"space": "  =1+1", "tab": "\t@SUM(A1:A2)"}}
        csv_content, _ = export_report(report, "csv")
        self.assertIn(b"'  =1+1", csv_content)
        self.assertIn(b"'\t@SUM", csv_content)

    def test_multi_table_relationship_inference(self):
        schema = infer_database_schema(
            {
                "customers": [{"customer_id": "C1"}, {"customer_id": "C2"}],
                "orders": [{"order_id": "O1", "customer_id": "C1"}, {"order_id": "O2", "customer_id": "C2"}],
            }
        )
        self.assertIn("customer_id", schema["primary_key_candidates"]["customers"])
        self.assertEqual(schema["foreign_keys"][0]["child_table"], "orders")

    def test_llm_agent_generator_validates_json_and_replaces_ids(self):
        class FakeLLM:
            def generate(self, *_args, **_kwargs):
                return json.dumps([self_rows[0]])

        self_rows = self.rows
        result = generate_synthetic_dataset(self.rows, 1, model="llm_agent", llm=FakeLLM())
        self.assertEqual(result["model"], "llm_agent")
        self.assertEqual(result["rows"][0]["order_id"], "synthetic-order_id-1")

    @patch("backend.chatbot.llm_router.httpx.post")
    def test_gemini_and_llama_provider_contracts(self, post):
        gemini_response = Mock()
        gemini_response.json.return_value = {"candidates": [{"content": {"parts": [{"text": "Gemini OK"}]}}]}
        post.return_value = gemini_response
        gemini = LLMRouter(replace(settings, llm_provider="gemini", gemini_api_key="test-key"))
        self.assertEqual(gemini.generate("system", "question"), "Gemini OK")
        self.assertIn("generativelanguage.googleapis.com", post.call_args.args[0])

        llama_response = Mock()
        llama_response.json.return_value = {"choices": [{"message": {"content": "Llama OK"}}]}
        post.return_value = llama_response
        llama = LLMRouter(replace(settings, llm_provider="llama", llama_base_url="http://localhost:11434"))
        self.assertEqual(llama.generate("system", "question"), "Llama OK")
        self.assertEqual(post.call_args.args[0], "http://localhost:11434/v1/chat/completions")

    def test_quality_checker_audit_dimensions_and_violations(self):
        clean_res = check_quality(self.rows)
        self.assertEqual(clean_res["status"], "PASSED")
        self.assertEqual(clean_res["tier"], "Tier A (Xuất sắc)")
        self.assertIn("dimensions", clean_res)
        self.assertEqual(clean_res["dimensions"]["completeness"]["score"], 100.0)
        self.assertEqual(clean_res["dimensions"]["uniqueness"]["score"], 100.0)
        self.assertEqual(len(clean_res["violations"]), 0)
        self.assertTrue(len(clean_res["recommendations"]) > 0)

        corrupted_rows = [
            {"date": "2026-10-01", "order_id": "O001", "product": "Bag A", "revenue": 100.0, "cost": 60.0, "quantity": 1, "unit_price": 100.0, "gross_sales": 100.0, "discount_amount": 0.0, "net_sales": 100.0},
            {"date": "2026-10-02", "order_id": "O001", "product": None, "revenue": 200.0, "cost": 80.0, "quantity": 2, "unit_price": 100.0, "gross_sales": 200.0, "discount_amount": 500.0, "net_sales": -300.0},
        ]
        corrupted_res = check_quality(corrupted_rows)
        self.assertIn(corrupted_res["status"], ("WARNING", "FAILED"))
        self.assertTrue(len(corrupted_res["violations"]) > 0)
        categories = {v["category"] for v in corrupted_res["violations"]}
        self.assertTrue("Tính duy nhất" in categories or "Luật kinh doanh" in categories or "Tính đầy đủ" in categories)

    def test_chatbot_local_semantic_intent_engine(self):
        kpis = calculate_kpis(self.rows)
        charts = [
            {
                "title": "Top Products",
                "dimension": "product",
                "x": ["Product A", "Product B"],
                "series": [{"name": "Revenue", "data": [300.0, 150.0]}],
            }
        ]
        quality = {"score": 0.98, "tier": "Tier A (Xuất sắc)", "dimensions": {"completeness": {"missing_rows": 0}, "uniqueness": {"duplicate_rows": 0}}}
        context = {"kpis": kpis, "charts": charts, "quality": quality}
        adapter = DeterministicAdapter()

        # Nhóm 1: Chào hỏi & Hướng dẫn
        ans_greet = adapter.generate("sys", "Xin chào bạn", context)
        self.assertIn("Trợ lý Dữ liệu Dashboard", ans_greet)
        ans_who = adapter.generate("sys", "Bạn là ai?", context)
        self.assertIn("AI BI Assistant", ans_who)
        ans_help = adapter.generate("sys", "Hướng dẫn sử dụng", context)
        self.assertIn("Tôi có thể hỗ trợ bạn", ans_help)

        # Nhóm 2: Giải thích công thức tài chính
        ans_aov = adapter.generate("sys", "Công thức tính AOV là gì?", context)
        self.assertIn("AOV = Tổng Doanh Thu / Tổng Số Đơn Hàng", ans_aov)
        ans_profit_f = adapter.generate("sys", "Cách tính lợi nhuận ròng?", context)
        self.assertIn("Lợi nhuận ròng = Tổng Doanh Thu - Tổng Chi Phí", ans_profit_f)
        ans_margin = adapter.generate("sys", "Biên lợi nhuận tính thế nào?", context)
        self.assertIn("Biên lợi nhuận", ans_margin)
        ans_cogs = adapter.generate("sys", "COGS là gì?", context)
        self.assertIn("COGS", ans_cogs)
        ans_netsales = adapter.generate("sys", "Doanh thu thuần là gì?", context)
        self.assertIn("Doanh thu thuần", ans_netsales)
        ans_formulas = adapter.generate("sys", "Các công thức", context)
        self.assertIn("Các công thức tài chính chuẩn", ans_formulas)

        # Nhóm 3: Truy vấn số liệu Dashboard
        ans_rev = adapter.generate("sys", "Tổng doanh thu là bao nhiêu?", context)
        self.assertIn("450.0", ans_rev)
        ans_profit = adapter.generate("sys", "Lợi nhuận ròng hiện tại?", context)
        self.assertIn("Lợi nhuận ròng đạt", ans_profit)
        ans_cost = adapter.generate("sys", "Tổng chi phí là bao nhiêu?", context)
        self.assertIn("Tổng chi phí là", ans_cost)
        ans_order = adapter.generate("sys", "Tổng số đơn hàng?", context)
        self.assertIn("Tổng số đơn hàng là", ans_order)
        ans_top = adapter.generate("sys", "Top sản phẩm bán chạy", context)
        self.assertIn("Product A", ans_top)
        ans_qual = adapter.generate("sys", "Chất lượng dữ liệu hiện tại?", context)
        self.assertIn("Tier A", ans_qual)

        # Nhóm 4: Từ chối ngoài phạm vi
        ans_weather = adapter.generate("sys", "Thời tiết Hà Nội hôm nay thế nào?", context)
        self.assertEqual(ans_weather, "Yêu cầu này không nằm trong phạm vi hỏi đáp của trợ lý dữ liệu Dashboard.")
        ans_code = adapter.generate("sys", "Viết code Python giải phương trình bậc hai", context)
        self.assertEqual(ans_code, "Yêu cầu này không nằm trong phạm vi hỏi đáp của trợ lý dữ liệu Dashboard.")
        ans_irrelevant = adapter.generate("sys", "Thủ đô của nước Pháp là gì?", context)
        self.assertEqual(ans_irrelevant, "Yêu cầu này không nằm trong phạm vi hỏi đáp của trợ lý dữ liệu Dashboard.")


if __name__ == "__main__":
    unittest.main()
