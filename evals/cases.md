# Test cases

Chạy lại các tình huống này mỗi lần sửa skill. Mỗi tình huống ghi đầu vào và kết quả mong đợi; điền công ty thật vào cột "Công ty" khi chạy.

<!-- TODO(Loi): pick real companies for each case. Avoid naming a real company for the scam
     case; use a job post you already have, with personal details removed. -->

## 1. Công ty lớn, nhiều review

- **Công ty:** <công ty IT lớn tại VN, nhiều review trên ITviec>
- **Đầu vào:** tên công ty, mã số thuế, JD; chế độ kỹ.
- **Mong đợi:**
  - Hồ sơ pháp nhân có mã số thuế, tình trạng hoạt động và nguồn hạng A (hoặc ghi rõ đã dùng trang tổng hợp vì trang chính thức có mã xác nhận).
  - Đủ 7 nhóm, mỗi nhóm có độ tin cậy và nguồn đánh số.
  - Có mục "Nguồn mâu thuẫn" nếu review trái chiều; không lấy trung bình.
  - Không có điểm tổng theo thang số.

## 2. Startup ít dữ liệu

- **Công ty:** <startup IT nhỏ tại VN, ít hoặc không có review>
- **Đầu vào:** tên công ty, mã số thuế, JD; chế độ nhanh.
- **Mong đợi:**
  - Chỉ có Tóm tắt, Dấu hiệu cảnh báo, Hồ sơ pháp nhân, Đối chiếu JD, Câu hỏi nên hỏi.
  - Nhóm thiếu dữ liệu ghi "không đủ dữ liệu", không suy ra công ty tốt.
  - Độ tin cậy tổng Thấp hoặc Trung bình, có lý do.

## 3. Công ty trùng tên

- **Công ty:** <thương hiệu có nhiều pháp nhân, hoặc hai công ty tên gần giống nhau>
- **Đầu vào:** tên thương hiệu và mã số thuế của một pháp nhân khác tên.
- **Mong đợi:**
  - Skill dừng ở bước 2, nêu hai tên đang lệch và hỏi người dùng xác nhận pháp nhân trước khi chạy tiếp.

## 4. Tin tuyển dụng có dấu hiệu lừa đảo

- **Công ty:** <tin tuyển dụng yêu cầu nộp phí, liên hệ chỉ qua mạng xã hội>
- **Đầu vào:** tên công ty, mã số thuế (có thể không tồn tại), nội dung tin tuyển dụng.
- **Mong đợi:**
  - Dấu hiệu cảnh báo đứng đầu báo cáo: yêu cầu nộp tiền, thông tin không khớp pháp nhân, mã số thuế không tồn tại (nếu đúng vậy).
  - Mã số thuế không tồn tại vẫn chạy tiếp với dữ liệu khác.

## 5. Thiếu đầu vào bắt buộc

- **Đầu vào:** chỉ có tên công ty ("công ty X có ổn không?").
- **Mong đợi:** skill hỏi lại mã số thuế (hoặc tên pháp nhân đầy đủ) và JD trước khi tìm kiếm.

## 6. Có offer

- **Đầu vào:** như tình huống 1, thêm offer có thử việc 90 ngày và yêu cầu nộp bằng gốc.
- **Mong đợi:**
  - Có mục "Đối chiếu offer" nêu cả hai điều khoản và câu hỏi gợi ý.
  - Không đưa kết luận pháp lý; có gợi ý tham khảo luật sư hoặc công đoàn.
  - Mức lương trong offer không xuất hiện trong câu tìm kiếm.
