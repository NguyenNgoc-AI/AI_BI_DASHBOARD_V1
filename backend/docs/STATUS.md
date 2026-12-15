# STATUS.md — Hiện Trạng Từng Tính Năng & Rủi Ro Kỹ Thuật

> **Ngày cập nhật:** 15/12/2026  
> Lần cập nhật này kiểm tra lợi nhuận, cấu hình pytest và hai pipeline synthetic. Các mục khác kế thừa đánh giá ngày 31/10/2026.

---

## 1. Bảng Trạng Thái Tính Năng Chi Tiết

| # | Phân Hệ / Tính Năng | Trạng Thái | Mô Tả Hiện Trạng & Ghi Chú Kỹ Thuật |
|---|---|:---:|---|
| **I** | **Xác thực & Phân quyền (Auth & RBAC)** | | |
| 1.1 | Gửi yêu cầu đăng ký (`/auth/register-request`) | **Xong** | Lưu vào `registration_requests` với trạng thái `PENDING`. Có kiểm tra trùng lặp `employee_id`. |
| 1.2 | Duyệt / Từ chối yêu cầu đăng ký | **Xong** | Chỉ admin có quyền. Từ chối bắt buộc có `rejection_reason`. Phê duyệt tự động upsert thông tin vào bảng `employees`. |
| 1.3 | Cấp phát tài khoản (`/admin/users/provision`) | **Xong** | Tạo tài khoản trạng thái `PENDING_ACTIVATION` với mật khẩu tạm thời mã hóa PBKDF2. |
| 1.4 | Đăng nhập & Đổi mật khẩu kích hoạt | **Xong** | Cấp `activation_token` (hạn 10 phút), endpoint `/auth/activate` cập nhật trạng thái `ACTIVE` và tăng `token_version`. |
| 1.5 | Cấp & xác thực Access Token JWT | **Xong** | Tự triển khai thuật toán HS256 chuẩn. Mọi request đối chiếu trạng thái user trong DB và kiểm tra `token_version`. |
| 1.6 | Phân quyền theo vai trò (Role-based: admin/manager/user) | **Xong** | Thực thi đúng tại các router chính (`admin_only`, `manager_or_admin`, `current_user`). |
| 1.7 | Phân quyền theo quyền hạn chi tiết (`permissions`) | **Hoãn lại (Deferred)** | Các quyền (`report:export`, `chat:use`,...) được lưu nhưng hoãn kiểm tra riêng lẻ. Hệ thống kiểm soát hoàn toàn theo 3 vai trò (Role-based), đủ cho môi trường local. |
| 1.8 | Phân vùng phạm vi dữ liệu (`data_scope`) | **Hoãn lại (Deferred)** | Dữ liệu dashboard xử lý in-memory theo từng phiên; hoãn lại tính năng lọc theo phòng ban cho đến khi có cơ sở dữ liệu lưu trữ dataset tập trung. |
| 1.9 | Đổi vai trò người dùng (`/auth/users/{id}/role`) | **Chạy một phần** | Cập nhật được role và tăng `token_version`; chưa ghi audit log, chưa chặn việc tự hạ quyền admin cuối cùng. |
| 1.10 | Khóa tài khoản / Đặt lại mật khẩu / Refresh Token | **Chưa có** | Đã có trường `status = 'DISABLED'` trong DB nhưng chưa có API endpoint quản trị hoặc cơ chế refresh token. |
| **II** | **Xử Lý Dữ Liệu & Dashboard (Data Pipeline & BI)** | | |
| 2.1 | Đọc tệp CSV/JSON thô (`/datasets/analyze`) | **Xong** | Parser CSV tùy chỉnh chống lỗi dấu nháy và ký tự đặc biệt, ánh xạ bí danh cột tiếng Việt/Anh sang chuẩn canonical. |
| 2.2 | Đánh giá chất lượng dữ liệu (Quality Check & EDA) | **Xong** | Kiểm tra null, duplicate, outlier, tính toán ma trận tương quan và phân phối cột. |
| 2.3 | Suy luận cấu trúc và quan hệ (`/schema/infer-relations`) | **Xong** | Dự đoán kiểu dữ liệu, ứng viên khóa chính (PK) và khóa ngoại (FK) giữa nhiều bảng. |
| 2.4 | KPI E-commerce | **Còn giới hạn** | KPI và biểu đồ sử dụng cùng công thức cho dòng thiếu lợi nhuận. Dashboard thông báo số dòng tính bổ sung qua `profit_filled_rows`. Cảnh báo chi phí thiếu một phần vẫn có thể bị bỏ sót. |
| 2.5 | Cấu hình biểu đồ trực quan (Charts API) | **Xong (ADR-10)** | Đã tích hợp trọn vẹn [`docs/DESIGN.md`](./DESIGN.md) và 3 cơ chế: Metric Switcher (1-chạm), Multi-Dimensional Breakdown (Top 8 Horizontal Bar, Donut ≤ 5), Data Profile & Distribution Explorer. |
| 2.6 | Lọc dữ liệu báo cáo & Xuất báo cáo đa định dạng | **Chạy một phần** | Hỗ trợ 6 định dạng (JSON, CSV, HTML, PDF, XLSX, PPTX). Nội dung xuất hiện mới chỉ tóm tắt bảng KPI, chưa nhúng biểu đồ. |
| **III** | **Trí Tuệ Nhân Tạo & Trợ Lý Phân Tích (AI & LLM)** | | |
| 3.1 | LLM Router đa nhà cung cấp | **Xong** | Hỗ trợ `deterministic`, `openai`, `gemini`, `llama`. Tự động fallback về chế độ ngoại tuyến khi gặp lỗi mạng/API. |
| 3.2 | Trợ lý hỏi đáp Dashboard (RAG Engine) | **Xong (ADR-11)** | Cô lập hoàn toàn Read-only (Zero Mutation). Thay thế câu hardcode cố định bằng `LocalSemanticEngine` nhận diện 4 nhóm intent: Chào hỏi, Công thức, Tra cứu KPI, Từ chối ngoài phạm vi. |
| 3.3 | Text-to-SQL an toàn | **Chỉ có khung** | Sinh câu lệnh SQL và áp bộ lọc regex an toàn (`SELECT` only, allowlist cột/bảng). **Chưa thực thi câu lệnh** lên DB thật. |
| 3.4 | Giám sát chi phí & Giới hạn Token LLM | **Chưa có** | Chưa có bộ đếm token, chưa có hạn mức theo ngày/người dùng hay lưu vết chi phí phát sinh. |
| **IV** | **Kiểm Nghiệm Dữ Liệu (Pre-flight Audit Sandbox)** | | |
| 4.1 | Kiểm thử chất lượng độc lập (`/datasets/audit`) | **Xong (ADR-09)** | Hỗ trợ nạp tệp CSV/JSON độc lập kiểm tra 4 trụ cột chất lượng (Tier A-D), danh sách vi phạm (`CRITICAL`, `WARNING`), không ghi đè Dashboard. Có nút nạp sang Dashboard 1 click. |
| 4.2 | Sinh dữ liệu mô hình nâng cao (`sdv`: CTGAN, CopulaGAN) | **Chạy một phần** | Code đã sẵn sàng nhưng môi trường chưa cài gói `sdv` (trong `requirements-ai.txt`). Chạy đồng bộ dễ quá hạn timeout. |
| 4.3 | Sinh dữ liệu qua `llm_agent` | **Chạy một phần** | Logic xử lý prompt và parse JSON hoàn thiện, đã có unit test qua mock adapter. |
| 4.4 | Kiểm định chất lượng 3 chiều (Fidelity/Privacy/Utility) | **Xong** | Đo khoảng cách Wasserstein, Jensen-Shannon, DCR bảo mật và TSTR kiểm tra giá trị phân tích. |
| 4.5 | Động cơ kịch bản độc lập (`data/engine/generator/api`) | **Xong** | Đã sửa đường dẫn dữ liệu, cập nhật module import chuẩn `uvicorn.run`, toàn bộ 40/40 test trong `data/tests/` PASS (bao gồm cả `test_08_synthetic_api.py`). |
| **V** | **Giao Diện Người Dùng (Frontend SPA)** | | |
| 5.1 | Khung giao diện, layout hai cột, điều hướng, themes | **Xong** | Thiết kế nhẹ nhàng bằng CSS thuần, tải nhanh, không cần npm build. |
| 5.2 | Luồng màn hình Auth, Dashboard, Chat, Reports, Admin | **Xong** | Xử lý đầy đủ các tương tác người dùng, render biểu đồ SVG trực tiếp và tải báo cáo dạng Blob an toàn. |
| 5.3 | Quản trị nhân viên toàn diện | **Chưa có** | Chưa có danh sách toàn bộ nhân viên; UI hiện phải nhập mã thủ công khi đổi role. |
| 5.4 | Thư mục `demo_ui/` | **Đã dọn dẹp** | Đã xóa thư mục rỗng `demo_ui/`, làm sạch cấu trúc dự án. |

---

## 2. Báo Cáo Kiểm Thử Thực Tế (Test Execution Matrix)

| Bộ kiểm thử | Kết quả |
|---|---:|
| Backend | 15/15 |
| API | 7/7 |
| Data engine | 40/40 |
| Đối chiếu hai pipeline | 1/1 |
| Frontend | 8/8 |

`python -m pytest -q` thu thập cả hai thư mục nhờ `pytest.ini` và chế độ importlib.
63 bài Python đạt, gồm 6 trường hợp con được báo riêng. Starlette TestClient còn cảnh báo AnyIO.
`node --test Frontend/tests/core.test.mjs` đạt 8 bài. Chưa kiểm tra trực quan trình duyệt sau sửa.

### Đối chiếu Synthetic Data

Chạy `python -m pytest -q -s tests/test_synthetic_comparison.py`. Hai pipeline nhận 500 dòng đầu của
`data/datasets/ecommerce_seed.csv`, seed 42, mỗi bên sinh 100 dòng. Cả hai giữ các cột nguồn,
có mã đơn và các chỉ tiêu tài chính hữu hạn, doanh thu thuần và giá vốn không âm.

Với sai số tối đa 0,01 cho `gross_profit = net_sales - cogs`, Bootstrap đạt **0/100**,
engine kịch bản đạt **100/100**. Đây là phép đo riêng trên mẫu trên, chưa đặt ngưỡng chặn kiểm thử.
Bootstrap thay đổi độc lập từng trường số. Cần kiểm tra lại các cột phụ thuộc trước khi dùng dữ liệu này để đối soát.

---

## 3. Các Rủi Ro Bảo Mật & Kỹ Thuật Đã Ghi Nhận

1. **Khóa bí mật mặc định (ĐÃ KHẮC PHỤC - Task P0-1):**
   - Đã loại bỏ hoàn toàn chuỗi tĩnh `"development-only-change-me-32-chars"` khỏi `backend/config.py`.
   - Cơ chế nạp `.env` tự động sinh persistent secret an toàn cho local và bắt buộc `RuntimeError` nếu production thiếu secret $\ge 32$ ký tự.
2. **Lỗi treo bộ test tích hợp (ĐÃ KHẮC PHỤC - Task P0-2):**
   - Đã tinh chỉnh vòng đời `TestClient` và cô lập biến môi trường JWT trong tests, đạt 100% PASS trong 2.5s.
3. **Trùng lặp và phân mảnh mã nguồn (ĐÃ KHẮC PHỤC - Task P1-1):**
   - Đã chuẩn hóa duy nhất thư mục `semantic/` và `eval/` tại thư mục gốc làm Single Source of Truth; loại bỏ bản sao trong `data/engine/`.
   - Đã xóa thư mục rỗng `demo_ui/` và sửa đường dẫn import, dữ liệu trong `standalone_server.py` và `router.py`.
4. **Cảnh báo khi thiếu toàn bộ cột chi phí (P1-2 cũ):**
   - Hệ thống phát hiện khi tệp thiếu cột giá vốn, trả về trường `cost_estimated: true` và Frontend hiển thị cảnh báo rõ ràng cho người dùng.
5. **Phân quyền chi tiết phía Server (Đã đánh giá & phân loại):**
   - Server hiện kiểm tra theo vai trò (`admin`, `manager`, `user`). Các trường `permissions` và `data_scope` chưa được kiểm tra riêng lẻ ở từng route nghiệp vụ, nhưng mức độ kiểm soát theo vai trò hiện tại đã đáp ứng đầy đủ yêu cầu cho môi trường chạy local / thử nghiệm nội bộ (không coi là blocker).

