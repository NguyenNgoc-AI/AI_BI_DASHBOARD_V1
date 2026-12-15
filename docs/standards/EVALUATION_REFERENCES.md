# AI BI Dashboard V2 — Tài liệu tham khảo và quy trình đánh giá

Ngày tổng hợp 15/12/2026. Phạm vi gồm backend, giao diện, dữ liệu thương mại điện tử, dữ liệu tổng hợp và trợ lý tiếng Việt. Các ngưỡng đề xuất bên dưới chưa được áp dụng tự động và không chứng minh dự án đã đạt chứng nhận.

## 1. Căn cứ lựa chọn tiêu chí

| Nguồn | Cách dùng trong dự án |
|---|---|
| [ISO/IEC 25010:2023 — Product quality model](https://webstore.iec.ch/en/publication/90024) | Dùng mô hình chất lượng sản phẩm để nhóm yêu cầu chức năng, hiệu năng, độ tin cậy, bảo mật, khả năng tương tác với người dùng và bảo trì. Chỉ tham khảo mô tả công khai của IEC. |
| [Government Data Quality Framework](https://www.gov.uk/government/publications/the-government-data-quality-framework/the-government-data-quality-framework) | Tách tính đầy đủ, duy nhất, nhất quán, kịp thời, hợp lệ và chính xác. Muốn đo độ chính xác cần dữ liệu đối chứng. |
| [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) | Chọn yêu cầu xác thực, phân quyền, kiểm tra đầu vào và xử lý lỗi. Ghi phiên bản và mã yêu cầu khi lập biên bản kiểm thử. |
| [WCAG 2.2](https://www.w3.org/TR/WCAG22/) | Kiểm tra dashboard bằng bàn phím (2.1.1), màu sắc (1.4.1), tương phản chữ (1.4.3) và tiêu điểm (2.4.7). Đây là tập kiểm tra chọn lọc. |
| [NIST AI RMF](https://www.nist.gov/itl/ai-risk-management-framework) | Lưu tình huống rủi ro, người phụ trách, cách đo, biện pháp xử lý và kết quả kiểm tra lại khi đổi mô hình. |

## 2. Tài liệu tham khảo kỹ thuật

| Tài liệu | Ứng dụng và giới hạn |
|---|---|
| [Xu và cộng sự, 2019 — CTGAN](https://arxiv.org/abs/1907.00503) | Cơ sở lựa chọn mô hình cho bảng có cả biến liên tục và phân loại. So sánh với bootstrap trên cùng dữ liệu. |
| [SDMetrics — Quality Report](https://docs.sdv.dev/sdmetrics/data-metrics/quality/quality-report) | Đối chiếu phân phối từng cột và quan hệ từng cặp. Điểm tự tính trong [fidelity_eval.py](../../eval/fidelity_eval.py) có công thức riêng. |
| [Esteban và cộng sự, 2017 — TSTR](https://arxiv.org/abs/1706.02633) | Tham khảo thiết kế học trên dữ liệu tổng hợp và kiểm tra trên dữ liệu thật. Bài gốc nghiên cứu chuỗi thời gian y tế, cần chọn lại bài toán đích cho bán lẻ. |
| [Giomi và cộng sự — Anonymeter](https://arxiv.org/abs/2211.10459) | Bổ sung đánh giá nguy cơ nhận diện cá thể, liên kết và suy luận thông tin. Khoảng cách bản ghi đơn thuần chưa chứng minh tính ẩn danh. |
| [Zhong và cộng sự, 2020 — Semantic Evaluation for Text-to-SQL](https://aclanthology.org/2020.emnlp-main.29/) | Chấm kết quả thực thi trên nhiều bộ dữ liệu để phát hiện truy vấn sai nhưng tình cờ trả đúng kết quả. |
| [Es và cộng sự, 2024 — RAGAs](https://aclanthology.org/2024.eacl-demo.16/) | Đánh giá riêng ngữ cảnh truy xuất và mức độ câu trả lời bám sát bằng chứng. Đối soát số liệu bằng phép tính độc lập. |
| [Microsoft Learn — Dashboard design](https://learn.microsoft.com/en-us/power-bi/create-reports/service-dashboards-design-tips) | Tham khảo cách sắp xếp KPI, chọn biểu đồ và làm nổi bật thông tin quan trọng trên một màn hình. |

## 3. Ma trận nghiệm thu đề xuất

Quy tắc nghiệp vụ lấy từ [rules.json](../../semantic/rules.json) và đặc tả KPI đã duyệt. Các tỷ lệ mục tiêu khác trong bảng là đề xuất của nhóm đánh giá để thử nghiệm ban đầu. Chốt ngưỡng trước khi xem kết quả. Ghi số ca đạt trên tổng số ca, kể cả lỗi và timeout.

| Hạng mục | Cách đo | Điều kiện đề xuất |
|---|---|---|
| Nhập liệu và EDA | Gài ô trống, dòng trùng, ngày sai, số dạng chuỗi vào CSV và JSON. So vị trí lỗi với nhãn đã lập. | Đúng toàn bộ ca chuẩn có quy tắc xác định. Báo precision và recall riêng cho ngoại lệ thống kê. |
| KPI và xuất báo cáo | Tính tay doanh thu, lợi nhuận, AOV trên đơn nhiều dòng, hoàn trả, thiếu một phần giá vốn và tập rỗng. So API, biểu đồ và từng định dạng xuất cùng bộ lọc. | Mọi tổng tiền khớp sau khi làm tròn theo đơn vị tiền. Giá trị ước tính phải có cảnh báo. |
| Dữ liệu tổng hợp hợp lệ | Kiểm tra từng quy tắc bắt buộc trước và sau sửa. HR_SALES_001 cho phép sai số tuyệt đối 0,05 khi tính gross_sales. | 100% dòng áp dụng đạt từng quy tắc bắt buộc ở đầu ra. Báo riêng số dòng sửa, loại và không đủ trường để kiểm tra. |
| Độ tương đồng | Đo KS cho cột số, TVD cho cột phân loại, sai lệch tương quan và KPI theo nhóm. So với chênh lệch giữa hai mẫu thật độc lập cùng cỡ. | Chạy thí điểm để chốt dung sai từng biến. Báo cả cột kém nhất và nhóm ít gặp. |
| Riêng tư | Dùng [privacy_eval.py](../../eval/privacy_eval.py) đo trùng dòng, lộ định danh, DCR và NNDR. Đối chiếu với tập thật giữ lại. | Chặn chia sẻ nếu còn định danh thật thuộc diện cấm. Rà soát bản ghi trùng và rủi ro liên kết trước khi chia sẻ. |
| Giá trị sử dụng | Dùng [utility_eval.py](../../eval/utility_eval.py) so TSTR và TRTR trên cùng tập kiểm tra thật. Chọn macro-F1 cho phân loại hoặc MAE cho hồi quy. | Mục tiêu thử nghiệm là macro-F1 giảm tối đa 0,05 hoặc MAE tăng tối đa 10% nếu MAE gốc dương. Thiếu biến đích thì ghi chưa đánh giá. |
| Chatbot và SQL | Dùng 50 câu tiếng Việt gồm 40 câu trả lời được và 10 câu thiếu dữ kiện. Kiểm tra số, kỳ, đơn vị và bộ lọc. Chạy mỗi câu SQL trên ít nhất hai bộ dữ liệu. | Đúng ít nhất 36/40 câu và xử lý đúng 10/10 câu cần hỏi lại hoặc từ chối. Báo riêng từng nhà cung cấp và chế độ dự phòng. |
| Quyền truy cập | Lập ma trận vai trò × thao tác × phạm vi dữ liệu cho API, chatbot và xuất file. Kiểm tra cả trường hợp được phép và bị từ chối. | Không có ca đọc ngoài phạm vi hoặc ghi qua kênh SQL chỉ đọc. Mọi ca hợp lệ phải hoạt động. |
| Giao diện | Thực hiện nhập tệp, lọc thời gian, đọc KPI và xuất báo cáo bằng bàn phím. Kiểm tra nhãn và tương phản theo WCAG ở trên. | Hoàn thành cả bốn tác vụ, có tiêu điểm rõ và đọc được ý nghĩa biểu đồ khi bỏ màu. |
| Hiệu năng và ổn định | Đo p50, p95, tỷ lệ lỗi và bộ nhớ với 1.000, 10.000 và 100.000 dòng trên cùng máy. Tách thời gian gọi LLM. | Lấy mốc từ phiên bản ổn định với ít nhất 30 lượt mỗi cấu hình. Điều tra nếu p95 tăng trên 20% hoặc xuất hiện lỗi mới. |

## 4. Thực hiện và lưu bằng chứng

1. Ghi phiên bản mã, môi trường, mã băm dữ liệu, cấu hình, bộ lọc, mô hình và seed. Dùng dữ liệu thử đã loại thông tin nhạy cảm.
2. Chạy `python -m pytest -q` từ thư mục gốc theo [pytest.ini](../../pytest.ini). Chạy riêng `python -m pytest -q -s tests/benchmark/test_synthetic_comparison.py` để xem số dòng khớp công thức.
3. Tách dữ liệu thật trước khi huấn luyện bộ sinh hoặc học tham số tiền xử lý. Tách theo khách hàng nếu có nhiều dòng mỗi người, theo thời gian nếu dự báo. Giữ nguyên tập kiểm tra. So các bộ sinh với cùng số dòng và ít nhất 5 seed, báo trung bình và độ lệch chuẩn. Tránh dùng cột suy ra trực tiếp biến đích.
4. Lưu mỗi phép đo theo mẫu bên dưới. Đánh dấu **chưa đánh giá** nếu thiếu bằng chứng hoặc chưa chốt ngưỡng. Không dùng điểm trung bình để bù lỗi phân quyền hoặc sai công thức bắt buộc.

| Mã ca | Đầu vào | Kỳ vọng | Thực đo | Kết luận | Bằng chứng |
|---|---|---|---|---|---|
| KPI-01 | Hai dòng cùng đơn, net_sales 120 và 80, cogs 70 và 50 | Tổng net_sales 200, gross_profit 80 | — | Chưa chạy | Lưu phản hồi API và file xuất |
| SYN-01 | Mẫu sales của bài so sánh | Đề xuất mọi dòng có sai số gross_profit tối đa 0,01 | — | Chưa chạy lại | Lưu log theo bộ sinh |

[Bài kiểm thử so sánh](../../tests/benchmark/test_synthetic_comparison.py) in tỷ lệ dòng khớp công thức lợi nhuận. Đối chiếu tỷ lệ này với tiêu chí SYN-01 trước khi kết luận.
