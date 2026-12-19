# Tổng kết dự án AI BI Dashboard V2

**Sản phẩm** — Code Candy · **Nhánh** — `Unhi2` · **Mốc đánh giá** — `868bb1d`

## 01 · Tổng quan dự án

Code Candy hỗ trợ phân tích dữ liệu bán hàng thương mại điện tử từ CSV/JSON. Mục tiêu là rút ngắn luồng từ nhập tệp, rà chất lượng, xem KPI và biểu đồ đến lọc, hỏi dữ liệu và xuất báo cáo. Phạm vi hiện tại phù hợp cho trình diễn và dùng thử cục bộ. Người dùng nghiệp vụ xem và xuất kết quả, quản lý có thể sinh dữ liệu mẫu, quản trị viên duyệt yêu cầu và cấp tài khoản.

Bản tổng kết dựa trên mã nguồn của nhánh, kết quả kiểm thử tại máy cục bộ ngày 19/12/2026 và ba ảnh chụp Tổng quan, Chat AI và Đăng nhập do người dùng cung cấp. Ảnh Tổng quan chỉ cho thấy phần đầu của biểu đồ thời gian, vì vậy đánh giá biểu đồ bên dưới còn dựa vào mã nguồn và cần được kiểm tra lại trên giao diện.

## 02 · Quá trình thực hiện

- Xây backend FastAPI theo kiến trúc monolith chia module. SQLite lưu tài khoản, yêu cầu đăng ký và nhật ký quản trị. Frontend HTML/CSS/JavaScript gọi API. dữ liệu phân tích của người dùng được giữ theo phiên trên giao diện.
- Xây luồng chuẩn hóa đầu vào, profiling, kiểm tra chất lượng, suy luận schema, tính KPI và tạo biểu đồ. Tách quy tắc nghiệp vụ thương mại điện tử khỏi phần trình bày.
- Bổ sung xuất báo cáo, sinh dữ liệu tổng hợp và các phép đo đánh giá. Chat hỗ trợ xử lý theo quy tắc ở chế độ offline cùng tùy chọn nhà cung cấp LLM. Có luồng riêng để chuyển câu hỏi thành SQL chỉ đọc.
- Ở các mốc gần nhất, nhóm hoàn thiện kiểm nghiệm dữ liệu, bổ sung tài liệu thiết kế, sửa luồng báo cáo, đồng nhất kiểm thử và mở rộng xử lý ý định, thời gian, ngữ cảnh chatbot.

## 03 · Sản phẩm và kết quả đạt được

| Sản phẩm | Kết quả trên nhánh |
| --- | --- |
| Code Candy | Luồng đăng nhập và cấp tài khoản, nạp dữ liệu, xem tổng quan, kiểm nghiệm, lọc và xuất báo cáo. Web chạy cục bộ ở [localhost:5173](http://localhost:5173) khi đã khởi động dịch vụ. |
| API phân tích | Profiler, chất lượng đầu vào, schema, KPI, biểu đồ, chat và SQL. Swagger cục bộ tại [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). |
| Báo cáo | Xuất PDF, XLSX, PPTX, CSV, HTML và JSON. Bài kiểm tra tích hợp đã xác nhận cả sáu định dạng. |
| Sinh và đánh giá dữ liệu | Có bootstrap, tùy chọn SDV/LLM, engine kịch bản độc lập và chính sách đo chất lượng. Những phép đo cần dữ liệu reference/holdout phụ thuộc bộ dữ liệu được cấp. |
| Tài liệu | Có thiết kế kiến trúc, quy tắc màu và chọn biểu đồ, hướng dẫn dữ liệu và tài liệu tiếp nhận. [Bàn giao](HANDOVER.md) · [Thiết kế](architecture/DESIGN.md) |

## 04 · Đánh giá dự án

**Mức độ hoàn thành.** Luồng BI cốt lõi đã chạy qua API với SQLite tạm và LLM deterministic. Kết quả ghi nhận gồm 124 test Python, 6 subtest, 10 test JavaScript và bài tích hợp qua API đều đạt. Có một cảnh báo phụ thuộc Starlette/AnyIO. Các con số kiểm thử phản ánh phạm vi kỹ thuật đã kiểm tra. Hiệu quả hỗ trợ ra quyết định và thời gian hoàn thành thao tác của người dùng chưa được đo.

**Đánh giá dashboard.** Bố cục, điều hướng và các thẻ số dễ nhận diện ở ảnh desktop. Việc triển khai nguyên tắc trực quan hóa mới đạt một phần. Điểm yếu quan trọng nhất là cách gán ý nghĩa nghiệp vụ cho cột dữ liệu và thứ tự ưu tiên thông tin trên màn hình.

| Tiêu chí | Quan sát và tác động | Cải thiện |
| --- | --- | --- |
| Ngữ nghĩa chỉ số | Ảnh Tổng quan đưa `Zip Code` vào nhóm chỉ số. Mã bưu chính có thể có dạng số nhưng là mã định danh địa lý. Khi chọn `Payment Installments`, giao diện nhấn mạnh tổng, trung bình theo dòng và giá trị lớn nhất. Người xem khó biết các số này trả lời câu hỏi nghiệp vụ nào. | Phân loại cột thành định danh, danh mục, thời gian, số tiền, tỷ lệ và số đếm. Với kỳ trả góp, ưu tiên phân bố theo số kỳ và tỷ lệ đơn trả góp khi dữ liệu đủ. Với tỷ suất, tính theo tử số và mẫu số phù hợp. |
| Đơn vị đếm và khả năng đối soát | Thẻ “Tổng số giao dịch” hiển thị 20.189 với chú thích “Số dòng dữ liệu”. Mã giao diện dùng bộ đếm dòng cho thẻ này. Một đơn có nhiều dòng sẽ làm hai số khác nhau. “Trung bình / dòng” cũng có thể bị đọc thành bình quân theo giao dịch vì chú thích bên dưới. | Đặt tên “Số dòng dữ liệu” cho phép đếm hiện tại. Nếu cần đếm đơn, dùng `order_id` duy nhất và công bố cách xử lý mã trống. Hiển thị đơn vị, phạm vi ngày và bộ lọc cho KPI. |
| Thứ bậc thông tin | Ảnh cho thấy lời chào, nút kết nối và 20 nút chọn chỉ số xuất hiện trước các KPI. Phần biểu đồ bắt đầu ở cuối khung hình, khiến người xem phải cuộn để thấy xu hướng. | Đưa KPI cốt lõi, phạm vi dữ liệu và biểu đồ chính lên đầu. Thu gọn bộ chọn cột vào khu vực khám phá. Tách chỉ số điều hành khỏi thống kê mô tả. |
| Chọn biểu đồ và độ trung thực | Xu hướng theo thời gian, xếp hạng và cơ cấu là ba mục đích phù hợp với dashboard bán hàng. Riêng histogram thu nhỏ trong mã giao diện ép chiều cao cột tối thiểu 6%, kể cả dải có tần suất 0, và thiếu nhãn khoảng giá trị ở từng cột. | Để dải rỗng bằng 0, hiển thị khoảng giá trị và số quan sát. Dùng đường cho xu hướng, cột ngang cho xếp hạng và chỉ dùng biểu đồ cơ cấu khi có ít nhóm và mẫu số rõ. Kiểm tra trục, thang, điểm thiếu và cách gom thời gian trên dữ liệu thật. |
| Màu sắc, nhãn và khả năng tiếp cận | Màu nền dịu, chữ số nổi bật và chỉ số được chọn có nền riêng. Nhãn trộn tiếng Việt và tiếng Anh như “Lợi nhuận ròng”, “Unit Cost”, “Payment Installments”. Ảnh chưa đủ để xác nhận độ tương phản, trạng thái focus và điều khiển bằng bàn phím. | Chuẩn hóa thuật ngữ tiếng Việt, giữ tên cột gốc trong phần chi tiết. Dùng nhãn hoặc ký hiệu cùng màu, đo tương phản và thử bàn phím, trình đọc màn hình, màn hình nhỏ. |

**Trải nghiệm ngoài dashboard.** Màn hình đăng nhập có nhãn trường và nút chính rõ. Nút “Quên mật khẩu?” hiện chỉ hiện thông báo liên hệ quản trị viên, nên tên hành động cần phản ánh đúng bước người dùng có thể thực hiện. Chat có trạng thái “Có ngữ cảnh dữ liệu”, nhưng ảnh minh họa mới cho thấy lời chào. Chất lượng câu trả lời về số liệu cần được đo bằng câu hỏi có đáp án đối soát. Khi hiển thị kết quả, nên ghi kỳ thời gian, nguồn dữ liệu và cách tính để người dùng kiểm tra.

## 05 · Khó khăn, hạn chế và vấn đề tồn đọng

- Tệp CSV/JSON có kiểu và mức chi tiết khác nhau. KPI có thể được tính đúng theo dòng nhưng sai ý nghĩa theo đơn hàng. Dòng thiếu lợi nhuận có thể được tính bổ sung theo dữ liệu chi phí sẵn có, nên kết quả cần phân biệt số nhập và số suy ra.
- Dữ liệu phân tích chưa được lưu và quản lý quyền đầy đủ theo từng dataset. Tải lại giao diện cần nạp lại dữ liệu. Vai trò tài khoản đã có, còn quyền truy cập theo chủ sở hữu và phòng ban là phần cần hoàn thiện trước khi dùng chung.
- Chưa có tự đặt lại mật khẩu. Chưa xác nhận URL triển khai, khả năng chịu tải, tính khả dụng của các LLM bên ngoài và khả năng tái lập benchmark trên máy mới nếu thiếu dữ liệu reference/holdout.
- Chưa có bằng chứng UAT đủ cho giao diện trên trình duyệt, màn hình nhỏ hoặc công nghệ hỗ trợ. Bài kiểm tra tích hợp hiện có gọi API qua client. Các phép đo quyền riêng tư của dữ liệu tổng hợp là chỉ báo đánh giá theo bộ dữ liệu, chưa đủ để kết luận dữ liệu có thể công bố.


## 06 · Định hướng cải tiến

| Ưu tiên | Công việc | Tiêu chí kiểm tra |
| --- | --- | --- |
| P0 | Lập từ điển KPI, sửa nhãn giao dịch, phân loại cột và chặn phép cộng vô nghĩa. | Mã bưu chính không xuất hiện như KPI định lượng. Số dòng và số đơn khớp kỳ vọng trên fixture có đơn nhiều dòng. |
| P0 | Sắp lại trang Tổng quan và sửa histogram. | KPI chính, phạm vi lọc và xu hướng xuất hiện sớm ở viewport đã thống nhất. Dải histogram rỗng hiển thị đúng 0. |
| P1 | Đối chiếu dashboard, xuất file và chat theo cùng dữ liệu. Chạy đánh giá trực quan và UAT desktop/mobile. | KPI có định nghĩa và bộ lọc nhất quán. Chat trả đúng các ca chuẩn và thừa nhận khi thiếu dữ liệu. Người dùng hoàn thành luồng chính bằng bàn phím và trên màn hình nhỏ. |
| P1 | Làm rõ hỗ trợ mật khẩu, hoàn thiện quyền theo dataset và kiểm thử khôi phục. | Luồng hỗ trợ phản ánh đúng khả năng hệ thống. Kiểm thử chéo tài khoản xác nhận quyền đọc và xuất theo phạm vi. Khôi phục SQLite thành công trong môi trường thử. |
| P2 | Triển khai staging, đo thời gian phản hồi và chạy benchmark synthetic/LLM với dữ liệu đã cấp quyền. | Có URL staging, kịch bản tái lập, số liệu độ trễ và ngưỡng chấp nhận do bên vận hành thống nhất. |

Với quy mô hiện tại, ưu tiên sửa ngữ nghĩa và cách trình bày KPI trước khi mở rộng số biểu đồ. Đây là thay đổi tác động trực tiếp đến việc người xem có hiểu đúng con số và tìm được thông tin cần thiết hay không.
