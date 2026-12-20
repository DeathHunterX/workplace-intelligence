# Nguồn dữ liệu Việt Nam

Chỉ dùng nguồn công khai đọc được bằng web search và web fetch. Trang cần đăng nhập hoặc cấm thu thập tự động thì nhờ người dùng tự xem rồi dán nội dung vào.

> Ghi chú cho người bảo trì: khi thiết kế mới chỉ mở kiểm tra trang hướng dẫn review của ITviec và trang tổng hợp cách tra cứu doanh nghiệp. Các nguồn còn lại lập từ hiểu biết sẵn có; cần kiểm tra điều khoản sử dụng và khả năng truy cập trước khi dựa vào.

Cột "Nhóm" khớp với số nhóm trong `criteria.md`. Cột "Hạng" theo `confidence-rubric.md`.

| Nguồn | Nhóm | Hạng | Cách dùng và giới hạn |
|---|---|---|---|
| [Cổng thông tin quốc gia về đăng ký doanh nghiệp](https://dangkykinhdoanh.gov.vn/) | 1 | A | Tra theo tên, phải chọn đúng doanh nghiệp trong danh sách gợi ý; chưa rõ có chặn truy cập tự động không |
| [Tra cứu người nộp thuế của Cục Thuế](https://tracuunnt.gdt.gov.vn/tcnnt/mstdn.jsp) | 1 | A | Có mã xác nhận, skill không tự vượt; nhờ người dùng tự tra và dán kết quả, hoặc dùng trang tổng hợp |
| Trang tổng hợp mã số thuế tư nhân (ví dụ [Thư Viện Pháp Luật](https://thuvienphapluat.vn/ma-so-thue/tra-cuu-ma-so-thue-doanh-nghiep)) | 1 | B | Không phải nguồn chính thức, có thể chậm cập nhật; chỉ dùng để gợi ý rồi đối chiếu |
| Cổng công bố bản án của Toà án và [thư viện bản án](https://thuvienphapluat.vn/banan/) | 1, 4 | A | Chỉ có bản án đã công bố; tên đương sự có thể được viết tắt nên dễ khớp nhầm. Chỉ coi là khớp khi tên pháp nhân, địa chỉ hoặc mã số thuế trùng |
| [Review công ty trên ITviec](https://itviec.com/blog/huong-dan-danh-gia-cong-ty/) | 4, 5, 6 | B | Ẩn danh, ITviec kiểm duyệt và có quyền gỡ; người hài lòng ít viết hơn người bất mãn |
| TopCV, VietnamWorks, TopDev | 3, 4 | B | Tin tuyển dụng cho biết tần suất đăng lại vị trí; dữ liệu review mỏng hơn |
| Các trang review ẩn danh tự do và nhóm Facebook, Voz | 5, 6 | C | Gần như không kiểm duyệt, nhiều cảm tính; nhóm Facebook cần đăng nhập nên người dùng tự xem và dán |
| Báo cáo lương thường niên (ITviec, TopDev) | 4 | B | Theo năm, chỉ cho mặt bằng chung; ghi rõ năm của báo cáo |
| Báo chí kinh tế (CafeF, VnExpress) | 2, 3 | B | Một số bài có paywall |
| Báo cáo tài chính trên sàn HOSE, HNX | 2 | A | Chỉ có với công ty niêm yết |
| Website, trang tuyển dụng, engineering blog, GitHub của công ty | 7 | D | Công ty tự giới thiệu nên luôn thiên tốt; dùng để biết stack và quy trình, không dùng để kết luận văn hoá |

## Khi một nguồn không truy cập được

Ghi vào mục "Chưa kiểm tra được" của báo cáo: tên nguồn, nhóm bị ảnh hưởng, lý do (cần đăng nhập, mã xác nhận, lỗi tải trang, paywall). Không tìm đường vòng qua bản cache, bản lưu trữ hay trang sao chép.
