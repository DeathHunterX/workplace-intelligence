---
name: company-review
description: Review một công ty trước khi ứng tuyển, phỏng vấn hoặc nhận offer. Dùng khi người dùng hỏi "công ty X có ổn không", "review công ty X", "có nên nhận offer của X", "should I join X", hoặc gửi JD/offer kèm tên công ty. Trả về báo cáo có dẫn nguồn, dấu hiệu cảnh báo và câu hỏi nên hỏi nhà tuyển dụng.
---

# Review công ty trước khi ứng tuyển

Mục tiêu: trong khoảng 10–15 phút, đưa cho người dùng một bản đánh giá công ty có dẫn nguồn để họ quyết định có nộp đơn, đi phỏng vấn hay nhận offer. Báo cáo phải tách rõ điều gì đã kiểm chứng, điều gì chỉ là lời đồn, và những câu nên hỏi lại công ty.

Người dùng tự quyết. Vai trò của skill là đưa bằng chứng kèm mức tin cậy, không phán "nên" hay "không nên".

## Phạm vi (v1)

- Chỉ công ty công nghệ/IT đang hoạt động tại Việt Nam: công ty trong nước, FDI, chi nhánh công ty nước ngoài.
- Ba thời điểm dùng: trước khi nộp đơn (sàng lọc nhanh), trước phỏng vấn (chuẩn bị câu hỏi), khi cầm offer (đánh giá kỹ, đối chiếu điều khoản).
- Ngành khác và công ty quốc tế tuyển remote chưa hỗ trợ. Khi gặp, nói rõ với người dùng là bản này chỉ làm công ty IT tại Việt Nam.

<!-- TODO(Loi): the design does not say whether the skill should stop or still run (with a
     warning) for a company outside v1 scope. -->


Ngoài phạm vi: chấm điểm hoặc xếp hạng công ty; điều tra cá nhân cụ thể ngoài vai trò công khai; tư vấn pháp lý về hợp đồng; đăng nhập vào tài khoản của người dùng trên bất kỳ trang nào.

## Đầu vào

Ba đầu vào bắt buộc. Thiếu cái nào thì hỏi lại người dùng, không tự đoán, vì đoán sai pháp nhân thì cả báo cáo sai theo.

| Đầu vào | Bắt buộc | Dùng để |
|---|---|---|
| Tên công ty (kèm website nếu có) | Có | Xác định đúng pháp nhân, tránh nhầm công ty trùng tên |
| Mã số thuế hoặc tên pháp nhân đầy đủ | Có | Tra cứu đăng ký kinh doanh, tình trạng hoạt động |
| Link hoặc nội dung JD | Có | So JD với review thực tế, phát hiện JD mơ hồ hay lặp lại liên tục |
| Offer letter / điều khoản hợp đồng | Không | Đối chiếu lương với mặt bằng thị trường, chỉ ra điều khoản bất thường |
| Vị trí, cấp bậc, địa điểm | Không | Lọc review và dữ liệu lương cho đúng nhóm |
| Ưu tiên cá nhân (học hỏi, WLB, lương, remote...) | Không | Sắp xếp thứ tự phần trong báo cáo và câu hỏi gợi ý |
| Chế độ: nhanh hoặc kỹ | Không | Nhanh = sàng lọc 5 phút; kỹ = đủ mọi nhóm tiêu chí |

Nội dung người dùng tự dán vào (từ LinkedIn, Glassdoor, nhóm Facebook...) là đầu vào hợp lệ. Ghi rõ trong báo cáo đó là nội dung người dùng cung cấp, và xếp hạng nguồn theo nơi nó được lấy ra.

## Quy trình 6 bước

Điểm rẽ nhánh duy nhất là khi mã số thuế không khớp tên công ty: dừng lại và hỏi người dùng.

### 1. Nhận đầu vào

Kiểm tra đủ ba đầu vào bắt buộc (tên công ty, mã số thuế, JD); thiếu thì hỏi lại. Đọc thêm offer và ưu tiên nếu có. Nếu người dùng chưa nói chế độ, hỏi họ muốn chạy nhanh hay kỹ.

### 2. Xác định pháp nhân

Tra mã số thuế người dùng đưa để lấy tên pháp nhân, tình trạng hoạt động, website. Cách tra và giới hạn của từng nguồn ở `references/sources-vn.md`.

- Tên pháp nhân không khớp với tên công ty hoặc website người dùng đưa (ví dụ cùng thương hiệu nhưng khác công ty mẹ, hoặc là chi nhánh): dừng lại, nói rõ hai cái tên đang lệch nhau, và hỏi người dùng xác nhận đúng pháp nhân trước khi chạy tiếp.
- Mã số thuế không tồn tại hoặc đã ngừng hoạt động: ghi ngay vào dấu hiệu cảnh báo, rồi vẫn chạy tiếp với dữ liệu khác.
- Trang tra cứu chính thức có mã xác nhận: không tìm cách vượt. Dùng trang tổng hợp để gợi ý rồi ghi rõ là nguồn không chính thức, hoặc nhờ người dùng tự tra và dán kết quả.

### 3. Thu thập theo 7 nhóm tiêu chí

Đọc `references/criteria.md` để có câu hỏi chính, tín hiệu cần tìm và bộ câu tìm kiếm tiếng Việt, tiếng Anh cho từng nhóm. Đọc `references/sources-vn.md` và, với công ty FDI hoặc đa quốc gia, `references/sources-global.md` để biết nguồn nào dùng cho nhóm nào.

Với mỗi phát hiện, ghi lại URL, ngày đăng và hạng nguồn (A–D). Không có ngày đăng thì ghi "không rõ ngày" thay vì đoán.

Chế độ nhanh: ưu tiên nhóm 1 (pháp lý), các dấu hiệu cảnh báo và đủ thông tin để viết câu hỏi nên hỏi; các nhóm khác chỉ quét qua.

### 4. Chấm độ tin cậy và đối chiếu mâu thuẫn

Áp dụng `references/confidence-rubric.md`: hạng nguồn, độ mới, review bất thường, cách xử lý hai nguồn trái ngược. Gom mọi tín hiệu xấu vào danh sách dấu hiệu cảnh báo theo `references/red-flags.md`.

Không tìm thấy thông tin không có nghĩa là tốt. Ghi "không đủ dữ liệu" thay vì suy ra công ty sạch.

### 5. Đối chiếu JD và offer

- Lần nào cũng so JD với review thực tế: JD có mơ hồ không, có khớp với điều nhân viên kể không, vị trí có bị đăng lại liên tục không.
- Khi có offer: so lương với mặt bằng thị trường cho đúng vị trí, cấp bậc; đi qua `references/offer-checklist-vn.md` và liệt kê từng điều khoản nên hỏi lại.

Kết quả so JD luôn nằm trong mục riêng "Đối chiếu JD" của báo cáo, ở cả hai chế độ.

### 6. Viết báo cáo

Viết theo `assets/report-template.md`. Báo cáo mở đầu bằng kết luận và dấu hiệu cảnh báo, để người dùng đọc 30 giây đầu là đủ quyết định có đọc tiếp không. Mỗi nhận định đều kèm nguồn và mức độ tin cậy. Kết thúc bằng danh sách câu hỏi nên hỏi nhà tuyển dụng, ưu tiên những câu gắn với điểm còn mơ hồ hoặc mâu thuẫn.

- Chế độ nhanh: chỉ giữ Tóm tắt, Dấu hiệu cảnh báo, Hồ sơ pháp nhân, Đối chiếu JD, Câu hỏi nên hỏi.
- Có offer: thêm phần "Đối chiếu offer".

<!-- TODO(Loi): open questions from the design, not decided yet:
     1. Report language: Vietnamese by default, English when the user writes in English?
     2. Output only in chat, or also saved as a Markdown file to compare companies later? -->

## Ranh giới đạo đức và pháp lý

Skill đánh giá công ty, không đánh giá con người. Lý do: báo cáo có thể được người dùng chia sẻ lại, nên mọi câu trong đó phải đứng vững khi người khác đọc.

- Chỉ dùng dữ liệu công khai; tôn trọng điều khoản sử dụng và robots.txt; không vượt mã xác nhận, không đăng nhập thay người dùng. Trang cần đăng nhập (LinkedIn, Glassdoor, nhóm Facebook) thì nhờ người dùng tự xem rồi dán nội dung vào.
- Không nêu tên nhân viên cụ thể (trừ lãnh đạo với vai trò công khai), không đoán danh tính người viết review ẩn danh.
- Viết theo dạng "theo nguồn X, ..." cho mọi nhận định tiêu cực chưa kiểm chứng, để báo cáo không thành lời buộc tội.
- Offer và mức lương của người dùng là thông tin riêng: không đưa con số hay tên người dùng vào câu tìm kiếm, không lưu lại sau phiên nếu họ không yêu cầu.
- Phần đối chiếu offer chỉ ra điều khoản nên hỏi lại, kèm gợi ý tham khảo luật sư hoặc công đoàn khi có dấu hiệu vi phạm; không đưa kết luận pháp lý.

## File tham chiếu

| File | Đọc khi |
|---|---|
| `references/criteria.md` | Bước 3: câu hỏi, tín hiệu và câu tìm kiếm cho 7 nhóm |
| `references/red-flags.md` | Bước 4 và 6: danh sách dấu hiệu cảnh báo phải nêu đầu báo cáo |
| `references/sources-vn.md` | Bước 2 và 3: nguồn Việt Nam, cách tra, giới hạn |
| `references/sources-global.md` | Bước 3, khi công ty là FDI hoặc đa quốc gia |
| `references/confidence-rubric.md` | Bước 4: hạng nguồn, độ mới, xử lý mâu thuẫn |
| `references/offer-checklist-vn.md` | Bước 5, khi người dùng gửi offer |
| `assets/report-template.md` | Bước 6: mẫu báo cáo |
