# Dữ liệu AI BI Dashboard V2

## 1. Bố trí dữ liệu

- `reference/` chứa mẫu nguồn và hồ sơ dùng để huấn luyện.
- `holdout/` chứa dữ liệu đối chứng, không dùng huấn luyện.
- `generated/` chứa dữ liệu sinh và tệp nạp dashboard.
- `app_database.db` là SQLite cục bộ. Bộ xử lý nằm tại [data_engine](../data_engine/), chính sách nằm tại [eval/policies](../eval/policies/).

## 2. Các Tập Dữ Liệu & Cấu Trúc 38 Thuộc Tính

Dữ liệu được phân chia theo tiêu chuẩn khoa học để huấn luyện và kiểm thử cách ly:

| Tập dữ liệu | Đường dẫn | Số dòng | Số cột | Vai trò trong hệ thống |
|---|---|:---:|:---:|---|
| **Gold Mock Data** | `data/generated/synthetic_ecommerce.csv` | **50,000** | **38** | Dữ liệu tổng hợp chất lượng cao, tuân thủ 100% luật kinh doanh, cung cấp cho toàn bộ hệ sinh thái Dashboard & Chatbot. |
| **Dashboard Feed** | `data/generated/sample_dashboard_feed.csv` | **50,000** | **6** | File trích xuất tương thích chuẩn cho Frontend upload và tính toán tức thì. |
| **Benchmark Seed** | `data/reference/ecommerce_seed.csv` | **35,000** | **38** | Dữ liệu mồi thực tế (Olist, Online Retail II, BookSQL) dùng để huấn luyện mô hình. |
| **Real Holdout** | `data/holdout/real_holdout.csv` | **15,000** | **38** | Tập kiểm thử độc lập bị cô lập, không dùng để học, dùng để chấm điểm Utility (TSTR). |

### 5 Thực thể & 38 Thuộc tính Chuẩn:
1. **Khách hàng (`customers`):** `customer_id`, `customer_segment`, `city`, `state`, `country`, `zip_code`.
2. **Sản phẩm (`products`):** `product_id`, `category`, `sub_category`, `unit_price`, `unit_cost`, `margin_rate`.
3. **Bán hàng (`sales`):** `sales_id`, `quantity`, `gross_sales`, `discount_amount`, `net_sales`, `cogs`, `gross_profit`, `gross_margin_pct`, `freight_value`, `platform_fee`.
4. **Đơn hàng (`orders`):** `order_id`, `order_status`, `order_purchase_timestamp`, `order_approved_at`, `order_delivered_carrier_date`, `order_delivered_customer_date`, `order_estimated_delivery_date`, `payment_type`, `payment_installments`, `payment_value`.
5. **Tài chính & Tiếp thị (`financials`):** `marketing_channel`, `marketing_spend`, `tax_amount`, `operating_expenses`, `net_profit`, `net_margin_pct`.

---

## 3. Chú Thích Tệp & Chức Năng Kết Nối Frontend và Dashboard

Để vận hành hoàn chỉnh giao diện Frontend (`http://localhost:5173`) và Backend API, hệ thống kết nối với các tệp trong thư mục `data/` như sau:

### 3.1. Cấp nguồn Dữ liệu cho Màn hình Tổng quan (Overview) & Báo cáo (Reports)
- **Tệp sử dụng:** `data/generated/sample_dashboard_feed.csv` (dung lượng ~2.87 MiB, 50,000 dòng).
- **Cách thức vận hành:**
  1. Người dùng mở Frontend tại tab **"Dữ liệu"**.
  2. Kéo thả hoặc chọn tệp `sample_dashboard_feed.csv` để gửi tới `POST /datasets/analyze`.
  3. API nhận diện 6 cột chuẩn:
     - `date`: Ngày phát sinh đơn hàng ($YYYY-MM-DD$).
     - `order_id`: Mã định danh đơn hàng.
     - `product`: Phân nhóm sản phẩm (`sub_category`).
     - `quantity`: Số lượng mặt hàng.
     - `revenue`: Doanh thu thuần (`net_sales`).
     - `cost`: Giá vốn hàng bán (`cogs`).
  4. **Kết quả trên UI:**
     - Tự động hiển thị 7 thẻ KPI Pastel: Tổng doanh thu, Tổng chi phí, Lợi nhuận ròng, Tỷ suất lợi nhuận, AOV, CAC, ROAS.
     - Tự động vẽ 3 biểu đồ: Xu hướng doanh thu theo thời gian, Top sản phẩm đóng góp doanh số, và Cơ cấu tỷ trọng danh mục.
     - Cho phép lọc báo cáo theo khoảng ngày và tải báo cáo đa định dạng (PDF, Excel XLSX, CSV, JSON, HTML, PowerPoint PPTX).

### 3.2. Cấp bối cảnh cho Trợ lý Chatbot AI & Text-to-SQL
- Dữ liệu từ `sample_dashboard_feed.csv` khi được tải lên sẽ nạp vào bộ nhớ ngữ cảnh RAG (`backend/chatbot/rag_engine.py`) và tạo bảng SQLite tạm thời.
- Khi người dùng hỏi tại tab **"Chat AI"** (ví dụ: *"Tổng lợi nhuận của Fitness & Recreation trong tháng 2 là bao nhiêu?"*):
  - Chatbot trích xuất KPI tương ứng hoặc dịch câu hỏi sang câu lệnh `SELECT` an toàn (`backend/chatbot/text_to_sql.py`) để truy vấn trực tiếp trên dữ liệu mẫu này.

### 3.3. Sinh Dữ liệu Giả lập theo Kịch bản Doanh nghiệp (Manager & Admin)
- **Module sử dụng:** `data_engine/generator/generator_model.py` và `pipeline.py`.
- **Hỗ trợ kịch bản:**
  - `baseline`: Phân phối thông thường dựa theo tập mồi `learned_seed_profile.json`.
  - `growth_rate`: Tăng trưởng doanh số theo tỷ lệ định trước.
  - `holiday_season`: Kịch bản mùa lễ hội / Flash Sale (tăng đột biến đơn hàng, tỷ lệ chiết khấu cao, chi phí quảng cáo tăng).
  - Tùy biến khoảng ngày mô phỏng (`start_date`, `end_date`).
- **Cổng kiểm soát chất lượng (Quality Gate):** Dữ liệu sinh ra trước khi trả về phải vượt qua `validator.py` kiểm tra 100% các đẳng thức tài chính:
  $$\text{gross\_sales} = \text{quantity} \times \text{unit\_price}$$
  $$\text{net\_sales} = \text{gross\_sales} - \text{discount\_amount}$$
  $$\text{net\_profit} = \text{net\_sales} - \text{cogs} - \text{marketing\_spend} - \text{platform\_fee} - \text{freight\_value} - \text{tax\_amount} - \text{operating\_expenses}$$

### 3.4. Đánh giá Chất lượng Dữ liệu 3 Chiều Khoa học
- **Module sử dụng:** `eval/`.
- Khi cần nghiệm thu hoặc xuất báo cáo độ tin cậy của dữ liệu tổng hợp:
  - `fidelity_eval.py`: Chứng minh phân phối dữ liệu giả lập tương đồng với dữ liệu thực tế ($p\text{-value}$, Wasserstein distance).
  - `privacy_eval.py`: Chứng minh không có hiện tượng sao chép nguyên mẫu dữ liệu nhạy cảm ($DCR > 0$).
  - `utility_eval.py`: Chứng minh mô hình học máy huấn luyện trên dữ liệu tổng hợp đạt hiệu quả tương đương khi kiểm thử trên tập thực tế độc lập `real_holdout.csv` (TSTR).

---

## 4. Helper Script: Tái tạo Dashboard Feed

Nếu có cập nhật dữ liệu mới trong `synthetic_ecommerce.csv` và muốn tạo lại tệp `sample_dashboard_feed.csv`:

```powershell
python scripts/create_dashboard_feed.py
```
Script sẽ tự động đọc tệp 38 cột, trích xuất và chuẩn hóa ngày tháng thành 50,000 dòng 6 cột sẵn sàng cho Frontend.

---

## 5. Kiểm thử

Từ thư mục gốc chạy `python -m pytest -q`. Dùng `python -m pytest -q tests/benchmark` để kiểm tra riêng dữ liệu, SQI và so sánh bộ sinh. Dùng `python -m data_engine.eda.run_eda` để ghi báo cáo vào `reports/eda/`.
