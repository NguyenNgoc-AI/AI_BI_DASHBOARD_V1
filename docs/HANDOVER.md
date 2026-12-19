<a id="01"></a>

# 01 · Báo cáo tổng hợp dự án AI BI Dashboard V2

**Ứng dụng web Code Candy**  
**Phạm vi ** — nhánh `Unhi2`, commit `868bb1d`  
**Phiên bản API** — `0.1.0` theo cấu hình FastAPI  
**Ngày lập báo cáo và kiểm thử** — 19/12/2026  
**Nhóm thực hiện** — theo lịch sử Git gồm `phamngocuyenhi-svg`, `NgocIT`, `Ngọc Nguyễn` (tên hiển thị Git, chờ xác nhận danh sách chính thức)  

<a id="02"></a>

## 02 · Mục lục

1. [Trang bìa](#01)
2. [Mục lục](#02)
3. [Tổng quan dự án](#03)
4. [Tài liệu hệ thống](#04)
5. [Cài đặt và hướng dẫn sử dụng](#05)
6. [Kiểm thử và trạng thái hệ thống](#06)
7. [Nghiệm thu](#07)

<a id="03"></a>

## 03 · Tổng quan dự án

AI BI Dashboard hỗ trợ phân tích dữ liệu bán hàng thương mại điện tử từ CSV/JSON, rà chất lượng trước khi sử dụng, theo dõi KPI, đặt câu hỏi bằng tiếng Việt và xuất báo cáo. Người dùng nghiệp vụ thao tác trên Code Candy. Quản lý và quản trị viên có thể sinh dữ liệu tổng hợp. Quản trị viên duyệt yêu cầu và cấp tài khoản.

| Chức năng | Nội dung đã triển khai trên nhánh |
| --- | --- |
| Tài khoản | Gửi yêu cầu bằng thông tin nhân viên, duyệt hoặc từ chối, cấp tài khoản, đổi mật khẩu tạm để kích hoạt, đăng nhập lại. Có role `admin`, `manager`, `user`. |
| Nhập liệu và EDA | CSV/JSON UTF-8, chuẩn hóa cột, profiling, nhận diện dữ liệu thiếu, trùng và ngoại lệ. Suy luận kiểu cột và quan hệ nhiều bảng. |
| Kiểm nghiệm dữ liệu | Màn hình Kiểm nghiệm dữ liệu dùng `POST /datasets/audit` để kiểm tra tệp đầu vào. Báo cáo phân tích chính dùng `POST /datasets/analyze`. |
| Dashboard | Theo dõi doanh thu, chi phí, lợi nhuận, AOV, CAC, ROAS và các chỉ số khác khi đầu vào phù hợp. Biểu đồ xu hướng, nhóm sản phẩm dẫn đầu và cơ cấu. |
| Báo cáo | Lọc theo khoảng ngày và sản phẩm. Tải PDF, XLSX, PPTX, CSV, HTML hoặc JSON. |
| Chat AI và SQL | Câu hỏi tiếng Việt dựa trên dữ liệu đang nạp, hỗ trợ phân tích theo thời gian và hỏi tiếp trong phiên. Có chế độ offline `deterministic` và tùy chọn OpenAI, Gemini hoặc Llama. Mục SQL hiển thị câu `SELECT` đã qua kiểm tra của backend. |
| Dữ liệu tổng hợp | API chính hỗ trợ bootstrap và các tùy chọn SDV/LLM. Engine độc lập có kịch bản baseline, tăng trưởng và mùa lễ hội. Có kiểm tra quy tắc nghiệp vụ và đo validity, fidelity, privacy, utility theo dữ liệu khả dụng. |

Các mốc gần nhất theo Git gồm cập nhật bộ xử lý chatbot (`868bb1d`), đồng nhất kiểm thử (`df211a7`), sửa lỗi luồng báo cáo (`9d5050c`), cập nhật tài liệu thiết kế (`b8347aa`) và hoàn thiện chức năng kiểm nghiệm dữ liệu (`f213aca`).

<a id="04"></a>

## 04 · Tài liệu hệ thống

### Kiến trúc và luồng xử lý

Backend là monolith chia module, chạy bằng FastAPI/Uvicorn trên Python. Frontend dùng HTML/CSS/JavaScript và gọi REST API. SQLite lưu tài khoản và nghiệp vụ quản trị.

```mermaid
flowchart LR
    U[Người dùng] --> F[Code Candy]
    F --> A[FastAPI]
    A --> B[Chuẩn hóa và EDA]
    B --> K[Schema, KPI và biểu đồ]
    K --> R[Báo cáo]
    K --> C[Chat và Text-to-SQL]
    C -. cấu hình tùy chọn .-> L[Nhà cung cấp LLM]
    A --> S[Sinh và đánh giá dữ liệu tổng hợp]
    A --> D[(SQLite quản trị)]
```

Dashboard và các API phân tích nhận dữ liệu theo yêu cầu. Giao diện giữ dataset và token trong bộ nhớ phiên, tải lại trang sẽ cần đăng nhập và nạp lại dữ liệu. SQLite cục bộ mặc định ở `data/app_database.db`. Các bảng `users`, `employees`, `registration_requests`, `audit_logs` lần lượt phục vụ tài khoản, thông tin nhân viên, yêu cầu cấp tài khoản và nhật ký nghiệp vụ quản trị. Schema phân tích thương mại điện tử gồm 38 thuộc tính thuộc năm nhóm khách hàng, sản phẩm, bán hàng, đơn hàng, tài chính và tiếp thị.

Khi đối soát KPI, lưu ý `net_profit` đã nhập được giữ nguyên cả khi bằng 0 hoặc âm. Nếu chỉ thiếu ở một số dòng, hệ thống tính bổ sung theo dữ liệu doanh thu và chi phí hiện có. Dashboard hiển thị số dòng tính bổ sung từ `profit_filled_rows`.

| Vị trí | Nội dung cần biết để bảo trì |
| --- | --- |
| `Frontend/` | UI, API client, logic phiên, kiểm thử JavaScript và server tĩnh. Đây là tên thư mục trong Git, cần giữ đúng chữ hoa trên Linux. |
| `backend/main.py`, `config.py`, `auth.py` | Điểm vào API, cấu hình theo môi trường, đăng nhập, phân quyền và SQLite. |
| `backend/eda/`, `schema_learning/`, `dashboard_engine/` | Kiểm tra đầu vào, schema, chuẩn hóa, KPI, biểu đồ, kết xuất báo cáo. |
| `backend/chatbot/` | Hiểu ý định và thời gian, phân tích, bộ nhớ ngữ cảnh, điều phối LLM và text-to-SQL. |
| `backend/synthetic_generator/`, `data_engine/` | Bộ sinh của API chính và engine kịch bản độc lập. Entry point API độc lập tại `data_engine/generator/api/standalone_server.py`. |
| `semantic/`, `eval/` | Schema, quy tắc nghiệp vụ, chính sách và phép đo chất lượng synthetic. |
| `tests/`, `scripts/`, `data/` | Test Python, tiện ích tạo dashboard feed và hướng dẫn dữ liệu. |

Tài liệu tham chiếu trong kho mã. [Kiến trúc](architecture/ARCHITECTURE.md) · [Quy chuẩn thiết kế](architecture/DESIGN.md) · [Phương pháp đánh giá](standards/EVALUATION_REFERENCES.md) · [Hướng dẫn dữ liệu](../data/README.md)

<a id="05"></a>

## 05 · Cài đặt và hướng dẫn sử dụng

### Địa chỉ chạy

| Thành phần | Địa chỉ |
| --- | --- |
| Mã nguồn bàn giao | [Nhánh Unhi2 trên GitHub](https://github.com/NguyenNgoc-AI/AI_BI_DASHBOARD_V1/tree/Unhi2) |
| Web Code Candy | [http://localhost:5173](http://localhost:5173) |
| Backend API | [http://127.0.0.1:8000](http://127.0.0.1:8000) |
| Swagger UI | [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) |
| Health check | [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health) |
| URL demo/staging/production | Chờ bên giao xác nhận. Các địa chỉ localhost ở trên hoạt động trên máy đang chạy dịch vụ. |

### Thiết lập trên Windows PowerShell

Cần Git và Python 3.11 trở lên. Node.js phục vụ kiểm thử JavaScript. Frontend chạy trực tiếp bằng server tĩnh, không cần bước build.

```powershell
git clone --branch Unhi2 https://github.com/NguyenNgoc-AI/AI_BI_DASHBOARD_V1.git
cd AI_BI_DASHBOARD_V1
git checkout --detach 868bb1d
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Chỉ sao chép mẫu khi khởi tạo môi trường mới. Chỉnh `.env` với `ADMIN_USERNAME`, mật khẩu quản trị riêng và `JWT_SECRET` được cấp cho môi trường. Giữ `LLM_PROVIDER=deterministic` cho lần chạy thử đầu tiên. `DATABASE_PATH` phải ghi được và `CORS_ORIGINS` phải khớp địa chỉ frontend. Admin được bootstrap khi khởi tạo database, vì vậy đổi mật khẩu bootstrap trong `.env` không cập nhật tài khoản đã lưu.

Mở hai terminal tại thư mục gốc. Terminal thứ nhất chạy API, terminal thứ hai chạy web.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

```powershell
.\.venv\Scripts\python.exe Frontend/serve.py
```

Khi triển khai vào môi trường dùng chung, xác nhận tên miền, quyền truy cập, TLS, cấu hình frontend trỏ API, CORS theo origin thực tế, bí mật môi trường và quy trình sao lưu SQLite. Dùng server tĩnh phù hợp để phục vụ thư mục frontend. Đặt `APP_ENV=production` và `JWT_SECRET` dài tối thiểu 32 ký tự. Quy trình triển khai môi trường dùng chung cần được kiểm chứng khi có hạ tầng đích.

### Kịch bản sử dụng đầu tiên

1. Kiểm tra `/health`, mở Code Candy và đăng nhập admin bằng thông tin đã cấu hình.
2. Để thử tài khoản nhân viên, gửi yêu cầu, dùng admin duyệt và cấp mật khẩu tạm, sau đó đăng nhập bằng mã nhân viên để đổi mật khẩu và kích hoạt.
3. Mở **Dữ liệu**, chọn nút dữ liệu mẫu hoặc nạp CSV từ `tests/fixtures/sales.csv`. Với tệp riêng, dùng CSV/JSON UTF-8 và kiểm tra các cột `date`, `order_id`, `product`, `revenue`, `cost`. Mặc định 10 MiB và 100.000 dòng.
4. Mở **Tổng quan** để đối chiếu chỉ số. Mở **Báo cáo**, lọc và tải định dạng cần dùng. Dùng **Kiểm nghiệm dữ liệu** để kiểm tra tệp đầu vào riêng.
5. Hỏi Chat AI “Tổng doanh thu là bao nhiêu?”. Dùng tài khoản manager/admin để thử sinh dữ liệu bằng `bootstrap`. Cài `requirements-ai.txt` nếu cần SDV. `llm_agent` cần provider thực tế.

### Xử lý sự cố thường gặp

| Triệu chứng | Kiểm tra |
| --- | --- |
| Không kết nối được API | Xem `/health`, địa chỉ API trong Cài đặt kết nối, cổng và CORS. Mở web bằng `localhost:5173` để khớp cấu hình mẫu. |
| `401` hoặc `403` | Đăng nhập lại nếu phiên hết hạn. Kiểm tra trạng thái kích hoạt và role của tài khoản. |
| Không tạo được SQLite | Kiểm tra `DATABASE_PATH` và quyền ghi thư mục cha. |
| Upload, xuất file hoặc sinh dữ liệu lỗi | Kiểm tra mã hóa và giới hạn tệp, dependency xuất file, dependency SDV và cấu hình provider theo chức năng. Ghi lại request ID nếu có. |

<a id="06"></a>

## 06 · Kiểm thử và trạng thái hệ thống

| Phép kiểm | Kết quả ngày 19/12/2026 |
| --- | --- |
| `python -m pytest -q` | 124 test và 6 subtest đạt. Có 1 cảnh báo deprecation từ Starlette/AnyIO. |
| `node --test Frontend/tests/core.test.mjs Frontend/tests/chat.test.mjs` | 10 test đạt. |
| Khởi động FastAPI và web trên cổng kiểm thử | `GET /health` và trang web gốc trả HTTP 200. |
| `node Frontend/tests/live-api.mjs` | Đạt với SQLite tạm và LLM deterministic. Bao phủ vòng đời tài khoản, quyền truy cập, nạp CSV, KPI, 6 định dạng xuất, chat, SQL và synthetic. |

Cài `requirements-dev.txt` để chạy lại bộ Python. Bài live API cần backend với DB riêng, admin `frontend_test_admin`, `TEST_API_URL` và `TEST_ADMIN_PASSWORD`. Một số benchmark dùng bộ reference/holdout hiện có trên máy kiểm thử, cần tiếp nhận riêng để tái lập đầy đủ kết quả.

| Tồn đọng hoặc giới hạn | Ảnh hưởng khi tiếp nhận |
| --- | --- |
| URL triển khai, UAT trình duyệt và tải đồng thời chưa xác minh | Cần kiểm tra trên môi trường đích trước khi ký nghiệm thu. Bài live test chạy qua API client. |
| Dataset chưa được lưu và kiểm soát quyền theo từng tài nguyên đầy đủ | Cần đánh giá trước khi dùng dữ liệu chung giữa nhiều phòng ban. |
| Chưa có reset mật khẩu tự phục vụ, SSO/MFA, refresh token, đồng bộ HR | Cần thống nhất cách vận hành tài khoản với bên nhận. |
| Provider LLM thật và cấu hình production chưa kiểm thử | Xác minh các tích hợp sẽ được sử dụng tại nơi triển khai. |
| Synthetic nặng có thể vượt thời gian chờ | Xác định giới hạn dữ liệu và mô hình theo môi trường đích. |
| Khác biệt hoa thường của tên thư mục frontend trong tài liệu gốc | Trên hệ điều hành phân biệt hoa thường, dùng `Frontend/` theo Git. |

<a id="07"></a>

## 07 · Nghiệm thu

| Hạng mục | Tình trạng |
| --- | --- |
| Mã nguồn, tài liệu, cấu hình mẫu và bộ kiểm thử | Có trong Git tại mốc nêu trên. |
| Dữ liệu demo tối thiểu | Có nút dữ liệu mẫu và fixture CSV trong repo. |
| Bộ reference, holdout, generated và SQLite thực tế | Các tệp này có trong môi trường làm việc hiện tại và nằm ngoài Git. Bên giao và bên nhận cần xác nhận bộ nào được phép chuyển, đầu mối dữ liệu và nơi lưu. |
| Cấu hình, bí mật, quyền repo và hạ tầng | Xác nhận theo môi trường đích. Chuyển thông tin bí mật qua kênh đã thống nhất. |
| Bằng chứng kiểm thử | Kết quả và lệnh tái chạy tại mục 06. |



