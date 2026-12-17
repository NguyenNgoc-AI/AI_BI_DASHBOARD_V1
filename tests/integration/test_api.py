import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


_temporary_database = tempfile.TemporaryDirectory()
os.environ["DATABASE_PATH"] = str(Path(_temporary_database.name) / "api.db")
os.environ["ADMIN_USERNAME"] = "api_admin"
os.environ["ADMIN_PASSWORD"] = "Admin-password-2026"
os.environ["JWT_SECRET"] = "test-secret-at-least-32-chars-long-for-testing"

from fastapi.testclient import TestClient

from backend.auth import create_user, update_user_role
from backend.config import settings
from backend.main import app


CSV = b"date,order_id,product,revenue,cost\n2026-10-01,O001,Bag A,100,60\n2026-10-02,O002,Bag B,200,80\n"
ROWS = [
    {"date": "2026-10-01", "order_id": "O001", "product": "Bag A", "revenue": 100.0, "cost": 60.0},
    {"date": "2026-10-02", "order_id": "O002", "product": "Bag B", "revenue": 200.0, "cost": 80.0},
]


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        expected = Path(_temporary_database.name) / "api.db"
        if Path(settings.database_path).resolve() != expected.resolve():
            raise RuntimeError("Refusing to create QA accounts outside the test database")
        cls.client_context = TestClient(app)
        cls.client = cls.client_context.__enter__()
        cls.user = cls._register_and_login("api_user", "User-password-2026")
        manager = cls._register_and_login("api_manager", "Manager-password-2026")
        update_user_role(manager["id"], "manager", settings.database_path)
        cls.manager = cls._login("api_manager", "Manager-password-2026", manager["id"])
        cls.admin = cls._login("api_admin", "Admin-password-2026")
        cls.target = cls._register_and_login("role_target", "Target-password-2026")

    @classmethod
    def tearDownClass(cls):
        cls.client_context.__exit__(None, None, None)
        _temporary_database.cleanup()

    @classmethod
    def _register_and_login(cls, username, password):
        created = create_user(username, password, settings.database_path)
        return cls._login(username, password, created["id"])

    @classmethod
    def _login(cls, username, password, user_id=None):
        response = cls.client.post("/auth/login", json={"username": username, "password": password})
        if response.status_code != 200:
            raise AssertionError(response.text)
        return {"id": user_id, "headers": {"Authorization": f"Bearer {response.json()['access_token']}"}}

    def test_public_auth_guards_cors_and_openapi(self):
        self.assertEqual(self.client.get("/").json()["docs"], "/docs")
        self.assertEqual(self.client.get("/health").json(), {"status": "ok", "version": "0.1.0"})
        self.assertEqual(self.client.post("/dashboard/kpis", json={"rows": ROWS}).status_code, 401)
        self.assertEqual(self.client.get("/auth/me", headers={"Authorization": "Basic bad"}).status_code, 401)
        self.assertEqual(self.client.get("/auth/me", headers=self.user["headers"]).json()["role"], "user")
        oversized = self.client.get("/health", headers={"Content-Length": str(settings.max_upload_bytes + 1)})
        self.assertEqual(oversized.status_code, 413)

        allowed = self.client.options(
            "/dashboard/kpis",
            headers={"Origin": settings.cors_origins[0], "Access-Control-Request-Method": "POST"},
        )
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed.headers["access-control-allow-origin"], settings.cors_origins[0])
        denied = self.client.options(
            "/dashboard/kpis",
            headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
        )
        self.assertNotIn("access-control-allow-origin", denied.headers)

        schema = self.client.get("/openapi.json").json()
        self.assertIn("HTTPBearer", schema["components"]["securitySchemes"])
        self.assertIn("AnalysisResponse", schema["components"]["schemas"])
        self.assertTrue(schema["paths"]["/auth/me"]["get"]["security"])
        self.assertNotIn("/auth/register", schema["paths"])
        self.assertEqual(self.client.post("/auth/register", json={}).status_code, 404)
        self.assertIn("requestBody", schema["paths"]["/datasets/analyze"]["post"])
        analysis_schema = schema["paths"]["/datasets/analyze"]["post"]["responses"]["200"]["content"]["application/json"]["schema"]
        self.assertEqual(analysis_schema["$ref"], "#/components/schemas/AnalysisResponse")
        self.assertIn("401", schema["paths"]["/dashboard/kpis"]["post"]["responses"])
        self.assertIn("403", schema["paths"]["/synthetic/generate"]["post"]["responses"])

    def test_partial_profit_upload(self):
        for values, expected, filled in [
            (("40", ""), 160, 1), (("", "0"), 40, 1),
            (("-5", "0"), -5, 0), (("", ""), 160, 0),
        ]:
            with self.subTest(values=values):
                csv = ("date,order_id,product,revenue,cost,net_profit\n"
                       f"2026-10-01,A,Bag,100,60,{values[0]}\n"
                       f"2026-10-02,B,Pen,200,80,{values[1]}\n")
                response = self.client.post(
                    "/datasets/analyze?filename=sales.csv", content=csv.encode(),
                    headers={**self.user["headers"], "Content-Type": "application/octet-stream"},
                )
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json()["kpis"]["net_profit"], expected)
                self.assertEqual(response.json()["profit_filled_rows"], filled)

    def test_user_can_use_every_private_analytics_endpoint(self):
        analysis = self.client.post(
            "/datasets/analyze?filename=sales.csv",
            content=CSV,
            headers={**self.user["headers"], "Content-Type": "application/octet-stream"},
        )
        self.assertEqual(analysis.status_code, 200, analysis.text)
        self.assertEqual(analysis.json()["kpis"]["net_profit"], 160)
        self.assertFalse(analysis.json()["cost_estimated"])

        no_cost_csv = b"date,order_id,product,revenue\n2026-10-01,O001,Bag A,100\n"
        no_cost_analysis = self.client.post(
            "/datasets/analyze?filename=nocost.csv",
            content=no_cost_csv,
            headers={**self.user["headers"], "Content-Type": "application/octet-stream"},
        )
        self.assertEqual(no_cost_analysis.status_code, 200)
        self.assertTrue(no_cost_analysis.json()["cost_estimated"])

        seed_path = Path(__file__).resolve().parents[2] / "data" / "reference" / "ecommerce_seed.csv"
        with open(seed_path, "r", encoding="utf-8") as f:
            seed_sample = "".join(next(f) for _ in range(3)).encode("utf-8")
        seed_analysis = self.client.post(
            "/datasets/analyze?filename=ecommerce_seed.csv",
            content=seed_sample,
            headers={**self.user["headers"], "Content-Type": "application/octet-stream"},
        )
        self.assertEqual(seed_analysis.status_code, 200, seed_analysis.text)
        self.assertEqual(seed_analysis.json()["dataset"]["columns"], 38)
        self.assertAlmostEqual(seed_analysis.json()["kpis"]["net_profit"], 17.5, places=2)

        profile = self.client.post("/datasets/profile", json={"rows": ROWS}, headers=self.user["headers"])
        quality = self.client.post("/datasets/quality", json={"rows": ROWS}, headers=self.user["headers"])
        schema = self.client.post("/datasets/schema", json={"rows": ROWS}, headers=self.user["headers"])
        kpis = self.client.post("/dashboard/kpis", json={"rows": ROWS}, headers=self.user["headers"])
        charts = self.client.post("/dashboard/charts", json={"rows": ROWS}, headers=self.user["headers"])
        self.assertEqual(profile.json()["row_count"], 2)
        self.assertEqual(quality.json()["score"], 1.0)
        self.assertEqual(quality.json()["status"], "PASSED")
        self.assertIn("dimensions", quality.json())
        self.assertIn("violations", quality.json())
        self.assertIn("recommendations", quality.json())
        self.assertEqual(schema.json()["columns"]["revenue"]["type"], "float")
        self.assertEqual(kpis.json()["net_profit"], 160)
        self.assertTrue(charts.json())

        audit_res = self.client.post(
            "/datasets/audit?filename=audit_test.csv",
            content=CSV,
            headers={**self.user["headers"], "Content-Type": "application/octet-stream"},
        )
        self.assertEqual(audit_res.status_code, 200, audit_res.text)
        self.assertEqual(audit_res.json()["score"], 1.0)
        self.assertEqual(audit_res.json()["status"], "PASSED")
        self.assertIn("dimensions", audit_res.json())

        relations = self.client.post(
            "/schema/infer-relations",
            json={"tables": {
                "customers": [{"customer_id": "C1"}, {"customer_id": "C2"}],
                "orders": [{"order_id": "O1", "customer_id": "C1"}, {"order_id": "O2", "customer_id": "C2"}],
            }},
            headers=self.user["headers"],
        )
        self.assertEqual(relations.status_code, 200, relations.text)
        self.assertEqual(relations.json()["foreign_keys"][0]["child_table"], "orders")

        chat = self.client.post(
            "/chat/query", json={"rows": ROWS, "question": "Tóm tắt KPI"}, headers=self.user["headers"]
        )
        self.assertEqual(chat.status_code, 200, chat.text)
        self.assertIn("300.0", chat.json()["answer"])

        # Test Chatbot 4 Intent Groups via API:
        # Nhóm 1: Chào hỏi
        chat_greet = self.client.post(
            "/chat/query", json={"rows": ROWS, "question": "Xin chào bạn"}, headers=self.user["headers"]
        )
        self.assertEqual(chat_greet.status_code, 200)
        self.assertIn("Trợ lý Dữ liệu Dashboard", chat_greet.json()["answer"])

        # Nhóm 2: Giải thích công thức
        chat_formula = self.client.post(
            "/chat/query", json={"rows": ROWS, "question": "Công thức tính AOV"}, headers=self.user["headers"]
        )
        self.assertEqual(chat_formula.status_code, 200)
        self.assertIn("AOV = Tổng Doanh Thu / Tổng Số Đơn Hàng", chat_formula.json()["answer"])

        # Nhóm 4: Từ chối ngoài phạm vi
        chat_oos = self.client.post(
            "/chat/query", json={"rows": ROWS, "question": "Thời tiết hôm nay thế nào?"}, headers=self.user["headers"]
        )
        self.assertEqual(chat_oos.status_code, 200)
        self.assertEqual(chat_oos.json()["answer"], "Yêu cầu này không nằm trong phạm vi hỏi đáp của trợ lý dữ liệu Dashboard.")

        sql = self.client.post(
            "/chat/sql", json={"rows": ROWS, "question": "Doanh thu theo sản phẩm"}, headers=self.user["headers"]
        )
        self.assertEqual(sql.status_code, 200, sql.text)
        self.assertTrue(sql.json()["sql"].startswith("SELECT"))

        signatures = {"pdf": b"%PDF", "xlsx": b"PK", "pptx": b"PK"}
        for report_format in ("json", "csv", "html", "pdf", "xlsx", "pptx"):
            report = self.client.post(
                f"/reports/export?format={report_format}", json={"rows": ROWS}, headers=self.user["headers"]
            )
            self.assertEqual(report.status_code, 200, f"{report_format}: {report.text}")
            self.assertIn(f"report.{report_format}", report.headers["content-disposition"])
            if report_format in signatures:
                self.assertTrue(report.content.startswith(signatures[report_format]))

    def test_role_matrix_and_synthetic_workflow(self):
        payload = {"rows": ROWS, "count": 3, "seed": 42, "model": "bootstrap"}
        self.assertEqual(
            self.client.post("/synthetic/generate", json=payload, headers=self.user["headers"]).status_code, 403
        )
        generated = self.client.post("/synthetic/generate", json=payload, headers=self.manager["headers"])
        self.assertEqual(generated.status_code, 200, generated.text)
        self.assertEqual(len(generated.json()["rows"]), 3)
        validation = self.client.post(
            "/synthetic/validate",
            json={"original_rows": ROWS, "synthetic_rows": generated.json()["rows"]},
            headers=self.manager["headers"],
        )
        self.assertEqual(validation.status_code, 200, validation.text)
        self.assertEqual(set(validation.json()), {"validity", "fidelity", "privacy", "utility", "details"})

        role_path = f"/auth/users/{self.target['id']}/role"
        self.assertEqual(
            self.client.post(role_path, json={"role": "manager"}, headers=self.manager["headers"]).status_code, 403
        )
        changed = self.client.post(role_path, json={"role": "manager"}, headers=self.admin["headers"])
        self.assertEqual(changed.status_code, 200, changed.text)
        self.assertEqual(changed.json()["role"], "manager")

    def test_validation_and_sanitized_errors(self):
        invalid_cases = [
            self.client.post("/chat/query", json={"rows": ROWS, "question": ""}, headers=self.user["headers"]),
            self.client.post(
                "/synthetic/generate",
                json={"rows": ROWS, "count": 0, "model": "bootstrap"}, headers=self.manager["headers"]
            ),
            self.client.post(
                "/dashboard/kpis", json={"rows": ROWS, "unexpected": True}, headers=self.user["headers"]
            ),
            self.client.post(
                f"/auth/users/{self.target['id']}/role", json={"role": "owner"}, headers=self.admin["headers"]
            ),
        ]
        self.assertTrue(all(response.status_code == 422 for response in invalid_cases))
        bad_rows = [{"order_id": "O1", "revenue": "not-a-number", "cost": 1}]
        self.assertEqual(
            self.client.post("/dashboard/kpis", json={"rows": bad_rows}, headers=self.user["headers"]).status_code,
            400,
        )

        with patch("backend.main.calculate_kpis", side_effect=RuntimeError("secret C:\\example\\path")):
            with TestClient(app, raise_server_exceptions=False) as safe_client:
                response = safe_client.post("/dashboard/kpis", json={"rows": ROWS}, headers=self.user["headers"])
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["error"]["code"], "INTERNAL_ERROR")
        self.assertNotIn("secret", response.text)
        self.assertNotIn("C:\\example\\path", response.text)

    def test_registration_approval_provision_and_activation(self):
        request_body = {
            "employee_id": "emp-2026",
            "full_name": "Nguyen Van An",
            "position": "Data Analyst",
            "department": "Finance",
        }
        submitted = self.client.post("/auth/register-request", json=request_body)
        self.assertEqual(submitted.status_code, 201, submitted.text)
        request_id = submitted.json()["id"]
        self.assertEqual(submitted.json()["employee_id"], "EMP-2026")
        self.assertEqual(self.client.post("/auth/register-request", json=request_body).status_code, 400)

        self.assertEqual(
            self.client.get("/admin/registration-requests", headers=self.user["headers"]).status_code, 403
        )
        pending = self.client.get(
            "/admin/registration-requests?status=PENDING", headers=self.admin["headers"]
        )
        self.assertTrue(any(item["id"] == request_id for item in pending.json()))

        approved = self.client.post(
            f"/admin/registration-requests/{request_id}/approve", json={}, headers=self.admin["headers"]
        )
        self.assertEqual(approved.status_code, 200, approved.text)
        self.assertEqual(approved.json()["status"], "APPROVED")
        repeated = self.client.post(
            f"/admin/registration-requests/{request_id}/approve", json={}, headers=self.admin["headers"]
        )
        self.assertEqual(repeated.status_code, 409)

        provision_body = {
            "registration_request_id": request_id,
            "temporary_password": "Temporary-password-2026",
            "role": "user",
            "permissions": ["dashboard:view", "dataset:view", "kpi:view"],
            "data_scope": "own",
        }
        provisioned = self.client.post(
            "/admin/users/provision", json=provision_body, headers=self.admin["headers"]
        )
        self.assertEqual(provisioned.status_code, 201, provisioned.text)
        self.assertEqual(provisioned.json()["status"], "PENDING_ACTIVATION")
        self.assertEqual(
            self.client.post("/admin/users/provision", json=provision_body, headers=self.admin["headers"]).status_code,
            409,
        )

        pending_login = self.client.post(
            "/auth/login", json={"username": "EMP-2026", "password": "Temporary-password-2026"}
        )
        self.assertEqual(pending_login.status_code, 200, pending_login.text)
        self.assertEqual(pending_login.json()["purpose"], "activation")
        activation_headers = {"Authorization": f"Bearer {pending_login.json()['access_token']}"}
        self.assertEqual(self.client.get("/auth/me", headers=activation_headers).status_code, 401)
        self.assertEqual(
            self.client.post(
                "/auth/activate",
                json={"new_password": "New-password-2026", "confirm_password": "wrong-password"},
                headers=activation_headers,
            ).status_code,
            400,
        )
        activated = self.client.post(
            "/auth/activate",
            json={"new_password": "New-password-2026", "confirm_password": "New-password-2026"},
            headers=activation_headers,
        )
        self.assertEqual(activated.status_code, 204, activated.text)
        self.assertEqual(
            self.client.post(
                "/auth/login", json={"username": "EMP-2026", "password": "Temporary-password-2026"}
            ).status_code,
            401,
        )
        active_login = self.client.post(
            "/auth/login", json={"username": "EMP-2026", "password": "New-password-2026"}
        )
        self.assertEqual(active_login.json()["purpose"], "access")
        active_headers = {"Authorization": f"Bearer {active_login.json()['access_token']}"}
        me = self.client.get("/auth/me", headers=active_headers)
        self.assertEqual(me.json()["status"], "ACTIVE")
        self.assertEqual(me.json()["data_scope"], "own")

    def test_inventory_in_chat(self):
        response = self.client.post("/chat/query", headers=self.user["headers"], json={
            "rows": ROWS, "question": "tài liệu này có các chỉ số nào",
        })
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["provider"], "deterministic")
        self.assertIn("2 dòng và 5 cột", body["answer"])
        self.assertIn("Chỉ số gốc", body["answer"])
        self.assertIn("AOV", body["answer"])
        self.assertNotIn("Chưa đủ dữ liệu tính CAC", body["answer"])

    def test_chat_memory_and_sql_contract(self):
        def chat(question, memory=None, user=None):
            response = self.client.post("/chat/query", headers=(user or self.user)["headers"],
                                        json={"rows": ROWS, "question": question, "memory": memory})
            self.assertEqual(response.status_code, 200, response.text)
            return response.json()

        first = chat("Doanh thu ngày 01/10/2026")
        self.assertIn("100.0", first["answer"])
        follow = chat("Còn ngày 02/10/2026?", first["memory"])
        self.assertIn("200.0", follow["answer"])
        self.assertIn("+100.00%", chat("Tăng bao nhiêu?", follow["memory"])["answer"])
        self.assertNotEqual(first["memory"]["dataset"], chat("AOV", user=self.manager)["memory"]["dataset"])
        self.assertIn("Không có dữ liệu", chat("Doanh thu tháng 9/2026")["answer"])
        self.assertIn("Chưa hỗ trợ", chat("Dự báo doanh thu tháng sau")["answer"])
        sql = self.client.post("/chat/sql", headers=self.user["headers"],
                               json={"rows": ROWS, "question": "Doanh thu", "memory": first["memory"]})
        self.assertEqual(sql.status_code, 422)

    def test_registration_rejection_requires_reason(self):
        submitted = self.client.post("/auth/register-request", json={
            "employee_id": "EMP-REJECT", "full_name": "Rejected User",
            "position": "Intern", "department": "Finance",
        })
        request_id = submitted.json()["id"]
        missing_reason = self.client.post(
            f"/admin/registration-requests/{request_id}/reject", json={}, headers=self.admin["headers"]
        )
        self.assertEqual(missing_reason.status_code, 400)
        rejected = self.client.post(
            f"/admin/registration-requests/{request_id}/reject",
            json={"rejection_reason": "Employee record could not be verified"},
            headers=self.admin["headers"],
        )
        self.assertEqual(rejected.status_code, 200, rejected.text)
        self.assertEqual(rejected.json()["status"], "REJECTED")
        self.assertEqual(
            self.client.post("/auth/register-request", json={"username": "old", "password": "Old-password-2026"}).status_code,
            422,
        )


if __name__ == "__main__":
    unittest.main()
