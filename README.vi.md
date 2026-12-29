# workplace-intelligence

[English](README.md) | **Tiếng Việt**

> Bản dịch tiếng Việt. Bản gốc là [README.md](README.md) bằng tiếng Anh; nếu hai bản khác nhau, theo bản tiếng Anh.

Claude skill giúp review một công ty IT tại Việt Nam trước khi ứng tuyển, phỏng vấn hoặc nhận offer. Kết quả là một báo cáo có dẫn nguồn, nêu rõ điều gì đã kiểm chứng, điều gì chỉ là lời đồn, các dấu hiệu cảnh báo và những câu nên hỏi lại nhà tuyển dụng.

Skill theo định dạng mở [Agent Skills](https://agentskills.io/specification) (`SKILL.md`), nên các AI agent khác hỗ trợ định dạng này cũng nạp được. Mục [Yêu cầu khi chạy](#yêu-cầu-khi-chạy) nói rõ những gì đã được kiểm thử.

- Skill chỉ chấm điểm môi trường làm việc từ bằng chứng đã ghi lại.
- Điểm, mức rủi ro và độ tin cậy của kết luận được tách riêng.
- Điểm số không bao giờ che rủi ro nghiêm trọng.
- Khi bằng chứng quá mỏng, skill ghi "chưa đủ cơ sở" thay vì cố tạo điểm.
- Người dùng tự quyết.

## Ví dụ kết quả

Đây là minh họa với công ty hư cấu và bằng chứng tự đặt ra, không phải review thật. Đoạn trích theo định dạng của [report-template.md](company-review/assets/report-template.md); báo cáo đầy đủ còn nhiều mục khác, gồm cả nguồn cho từng con số.

```markdown
# Review: Example Technology Co., Ltd — 2026-12-22

## Tóm tắt
- Khuyến nghị: Tiếp tục nhưng cần làm rõ trước
  - Lý do: một tín hiệu nghiêm trọng còn nghi vấn từ 1 nguồn; văn hóa và quản lý ở mức lẫn lộn (3)
  - Bằng chứng: [1], [2]
  - Rủi ro: nghiêm trọng, còn nghi vấn (không trả lương làm thêm)
  - Giới hạn: chưa đủ dữ liệu về độ ổn định nhân sự và quy trình tuyển dụng
- Workplace Quality Score: 69
- Mức rủi ro: nghiêm trọng, còn nghi vấn
- Kết luận: công việc của nhóm có vẻ tốt để học hỏi, nhưng nên hỏi về lương làm thêm trước khi đi tiếp.
- Độ tin cậy chung: Trung bình (nhóm lương và văn hóa ở mức trung bình) — độ phủ bằng chứng 75%
- Phù hợp với ưu tiên: học hỏi: tốt | WLB: đáng lo
- Bạn là người quyết định.

## Dấu hiệu cảnh báo
- [Nghiêm trọng] theo nguồn [1], làm thêm giờ không được trả lương — chưa rõ nhóm nào — chạm tới ưu tiên: có — [1] trang review, 2026-08-10 — nghi vấn

## Câu hỏi nên hỏi nhà tuyển dụng
1. Ở nhóm này, giờ làm thêm được ghi nhận và trả lương thế nào?
```

Năm nhãn khuyến nghị (skill dịch nhãn theo ngôn ngữ của báo cáo):

| Nhãn | Ý nghĩa |
|---|---|
| Nên tiến hành (Go ahead) | Không còn tín hiệu Critical hay High, không có Warning chưa được giảm nhẹ chạm tới ưu tiên của bạn, đủ bằng chứng, và cả văn hóa lẫn kỹ thuật đều đạt từ 4 điểm |
| Tiếp tục nhưng cần làm rõ trước (Continue but clarify first) | Còn điểm cần được trả lời, ví dụ một Critical còn nghi vấn từ một nguồn hoặc điểm văn hóa lẫn lộn |
| Cân nhắc kỹ (Think carefully) | Có mối lo đáng kể, ví dụ một Critical đã xác nhận nhưng chỉ ở team khác hoặc chưa rõ team, một Critical còn nghi vấn từ 2 nguồn độc lập trở lên hoặc một tín hiệu High đã kiểm chứng mà chưa được giảm nhẹ. Critical đã xác nhận ở team khác hoặc chưa rõ team luôn ra nhãn này, kể cả khi bằng chứng còn mỏng, nhưng khi đó không có tổng điểm |
| Không khuyến nghị (Not recommended) | Critical đã xác nhận ở phạm vi toàn công ty hoặc đúng nhóm của vị trí, không tìm thấy đăng ký kinh doanh hoặc công ty đã ngừng hoạt động, hoặc đã xác nhận việc yêu cầu ứng viên nộp tiền. Bài tuyển dụng hoặc offer bắt nộp tiền mới được nhận việc còn bị gắn nhãn riêng; nếu chưa xác minh được người đăng, nhãn chỉ áp dụng cho bài hoặc offer đó, không áp dụng cho công ty |
| Chưa đủ cơ sở (Not enough basis) | Bằng chứng phủ dưới 50% tiêu chí (tính theo trọng số), hoặc độ tin cậy chung là Thấp, và không có Critical đã xác nhận nào quyết định nhãn |

Điều kiện đầy đủ và thứ tự xét nằm trong [scoring.md](company-review/references/scoring.md).

## Cách dùng

Đưa cho Claude ba thông tin:

- tên công ty (kèm website nếu có);
- mã số thuế (MST) hoặc tên pháp nhân đầy đủ, nếu bạn có;
- JD (link hoặc nội dung).

Thiếu tên công ty hoặc JD, skill sẽ hỏi lại trước khi tra cứu. Không có MST, skill tự tìm pháp nhân rồi nhờ bạn xác nhận trong một dòng trước khi đi tiếp; không tìm thấy, hoặc thấy nhiều pháp nhân, thì skill hỏi bạn MST. Nếu bạn chưa nói chế độ, skill cũng hỏi bạn muốn review nhanh hay kỹ.

Ví dụ có đủ cả ba (công ty và link chỉ là giả định):

> Review công ty Example Technology giúp mình. MST 0000000001, JD: https://example.com/jobs/frontend, chế độ kỹ.

Câu ngắn hơn cũng được; skill sẽ hỏi phần còn thiếu:

- "Mình có offer của X, có nên nhận không?" (kèm offer)
- "Should I join X?"

## Cài đặt

**Claude Code**, dùng cho mọi project:

```bash
git clone https://github.com/DeathHunterX/workplace-intelligence.git
mkdir -p ~/.claude/skills
cp -r workplace-intelligence/company-review ~/.claude/skills/
```

Nếu chỉ cài cho một project, chép thư mục vào `.claude/skills/` trong project đó.

**Claude.ai:** nén thư mục `company-review/` thành file zip rồi tải lên ở phần quản lý skill.

**Codex CLI:** chép thư mục vào `~/.agents/skills/` để dùng cho mọi project, hoặc vào `.agents/skills/` trong một repository ([hướng dẫn skill của OpenAI](https://learn.chatgpt.com/docs/build-skills?surface=cli)). Các bản Codex CLI gần đây không liệt kê mô tả skill từ đầu, nên hãy gọi tên skill (`company-review`) trong yêu cầu của bạn.
Muốn Codex CLI liệt kê lại mô tả skill từ đầu, đặt `omit_skill_descriptions = false` trong mục `[features]` của `~/.codex/config.toml` rồi khởi động lại Codex, theo cùng hướng dẫn đó.

**Các agent khác nạp được Agent Skills** (ví dụ OpenCode hoặc goose): đặt thư mục `company-review/` ở nơi agent đó tìm skill, theo tài liệu của agent.

Skill đã được kiểm thử trên Claude Code, nạp skill bằng đường dẫn:

| Model | Đã chạy gì | Kết quả |
|---|---|---|
| `claude-opus-5-5` | Các ca trong `evals/cases.md` (ca Claude.ai chỉ mô phỏng trong Claude Code) | [2026-12-22](evals/results/2026-12-22-phase5.md) |
| `claude-opus-5-5` | Bộ ca hư cấu: MS-01 đến MS-12 và MS-14 đến MS-16 | [2026-12-23](evals/results/2026-12-23-model-suite-opus.md) |
| `claude-opus-5-6` và một model Claude thứ hai (ghi là model B) | Bộ ca hư cấu: MS-02, 03, 11, 17, 21 và 23 | [2026-12-29](evals/results/2026-12-29-model-suite-three-fixes.md) |
| Model B | Bộ ca hư cấu: MS-01 đến MS-22, trước 3 bản sửa trong ngày đó | [2026-12-29, 22 ca](evals/results/2026-12-29-model-suite-22-cases.md) |

Với bộ ca hư cấu, mỗi ca chạy một lần trên mỗi commit được kiểm thử. Các đợt 2026-12-29 chưa mù hoàn toàn: agent thấy được ghi chú dự án, riêng đợt 22 ca còn thấy câu trả lời kịch bản trước khi hỏi. Các bản ghi trước đó không nói đợt của mình có mù hay không. Ở đợt 22 ca, MS-17 trượt một mục chấm (tìm hiểu công ty trước khi hỏi kết quả tra cứu, MS-21 cũng vậy; đã sửa sau đó) và script báo trượt MS-11 đến MS-14 do câu chữ. MS-13, 18, 19, 20 và 22 mới chỉ có lần chạy được ghi lại trên model B. [evals/model-suite/](evals/model-suite/README.md) chứa bộ ca hư cấu cố định này để so sánh các model.

**Chưa kiểm thử:** Claude.ai, các model và agent ngoài Claude, và việc Claude tự kích hoạt skill.

## Đầu vào

| Đầu vào | Bắt buộc |
|---|---|
| Tên công ty (kèm website nếu có) | Có |
| Mã số thuế hoặc tên pháp nhân đầy đủ | Có, nhưng skill có thể tự tìm rồi nhờ bạn xác nhận |
| Link hoặc nội dung JD | Có |
| Offer letter / điều khoản hợp đồng | Không |
| Vị trí, cấp bậc, địa điểm | Không |
| Ưu tiên cá nhân (học hỏi, WLB, lương, remote) | Không |
| CV (text, Markdown, PDF hoặc DOCX) | Không |
| Chế độ nhanh hoặc kỹ | Không |

Nguồn cần đăng nhập (LinkedIn, Glassdoor, nhóm Facebook) thì bạn tự xem rồi dán nội dung vào; skill không tự đăng nhập.

Skill tự tra trước và chỉ hỏi bạn khi một lần tra không được, ví dụ trang tra cứu của cơ quan thuế có CAPTCHA. Skill hỏi tối đa 3 câu mỗi lượt (chế độ kỹ tối đa 2 lượt, chế độ nhanh 1 lượt), chỉ hỏi thông tin cơ bản bạn tự tra được hoặc đã có, theo thứ tự: (1) pháp nhân: MST hoặc tên pháp nhân, kết quả tra cứu chính thức, pháp nhân ký hợp đồng; (2) team và offer: level, địa điểm, team, điều khoản offer, tên miền email gửi offer, luôn hỏi ở lượt đầu khi offer có điều khoản đáng lo; (3) phần còn lại: trải nghiệm phỏng vấn của bạn, câu trả lời bằng văn bản của recruiter, nội dung trang cần đăng nhập. Thông tin bạn đưa được ghi là do bạn cung cấp; kết quả tra cứu bạn dán vào được tính mức Trung bình, trừ khi có nguồn khác nói rõ cùng tình trạng. Nếu kết quả đó ghi công ty đã ngừng hoạt động, báo cáo ra "Không khuyến nghị", ghi rõ do bạn cung cấp, chưa đối chiếu; nếu công ty vẫn đang tuyển, skill nói rõ mâu thuẫn đó và hỏi offer của bạn ghi MST nào, offer ghi MST khác thì đánh giá pháp nhân đó. Tạm ngừng kinh doanh không tính là ngừng hoạt động: báo cáo ra "Chưa đủ cơ sở" cho tới khi bạn kiểm tra thời hạn. Phần bạn không đưa được ghi "Chưa đủ cơ sở": nếu vẫn chưa kiểm tra được tình trạng hoạt động thì cả báo cáo là "Chưa đủ cơ sở". Review người khác kể lại, lương thị trường, rủi ro Critical và lời hứa miệng của recruiter không bao giờ được lấy chỉ từ lời bạn.

CV của bạn chỉ được dùng cho việc review bạn yêu cầu. Skill không bao giờ đưa CV vào truy vấn tìm kiếm công khai, không tự gửi CV tới website, API, connector hay dịch vụ bên thứ ba, và không lưu CV khi bạn chưa đồng ý. Giống mọi thứ bạn chia sẻ trong cuộc trò chuyện, CV vẫn được dịch vụ Claude bạn đang dùng xử lý.

## Phạm vi (v1)

- Công ty công nghệ/IT đang hoạt động tại Việt Nam (trong nước, FDI, chi nhánh nước ngoài).
- Ba thời điểm dùng: trước khi nộp đơn, trước phỏng vấn, khi cầm offer.

Chưa hỗ trợ: ngành khác và công ty quốc tế tuyển remote. Với các trường hợp này:

- Skill nói rõ và hỏi trước khi chạy bản rút gọn.
- Bản rút gọn gồm dấu hiệu cảnh báo, kiểm tra pháp nhân (khi có MST Việt Nam), so sánh JD và câu hỏi nên hỏi.
- Không chấm điểm và không đưa khuyến nghị.
- Nếu bài tuyển dụng hoặc offer bắt nộp tiền mới được nhận việc, báo cáo vẫn mở đầu bằng cảnh báo không nộp tiền.
- Đây không phải đánh giá đầy đủ và không dùng để so sánh trực tiếp với công ty trong phạm vi.

## Yêu cầu khi chạy

| Môi trường | Skill cần gì |
|---|---|
| Claude Code | Phiên làm việc có web search và web fetch |
| Claude.ai | Bật code execution (cần cho mọi skill) và bật web search |
| Claude API | Chưa hỗ trợ: API không có truy cập mạng nên skill không tra cứu được |
| Agent khác nạp được Agent Skills (Codex CLI và tương tự) | Agent bật web search và web fetch, máy có cài `python3` |

Các script trong `company-review/scripts/` (chấm điểm, gom review, kiểm tra trước khi lưu) cần Python 3, chỉ dùng thư viện chuẩn. Claude.ai có sẵn khi bật code execution; với Claude Code, máy cần cài `python3`.

Nếu không chạy được script chấm điểm, skill không đưa ra điểm nào. Dấu hiệu cảnh báo vẫn đứng đầu báo cáo, và nhãn "Không khuyến nghị" vẫn áp dụng cho Critical đã xác nhận ở toàn công ty hoặc đúng nhóm của vị trí, công ty không có đăng ký kinh doanh, và yêu cầu nộp tiền đã xác nhận. Critical đã xác nhận ở nhóm khác, hoặc chưa rõ ở nhóm nào, vẫn ra "Cân nhắc kỹ". Ngoài các trường hợp đó, báo cáo không có nhãn khuyến nghị.

Không có tìm web thì skill không viết báo cáo. Trước khi dừng, skill liệt kê các dấu hiệu trong tài liệu bạn dán, ghi là chưa kiểm chứng, không điểm, không nhãn: "Đừng nộp tiền" đứng đầu khi tin tuyển dụng hoặc offer đòi nộp tiền, đoạn chèn lệnh cho AI được cảnh báo và không làm theo, và ghi rõ chưa tra được pháp nhân. Khi bạn không chọn review nhanh hay kỹ, skill chạy kỹ và nói rõ.

Skill trả lời trong chat. Skill chỉ lưu file khi bạn yêu cầu và chỉ sau khi bạn duyệt đúng danh sách file đó: không bao giờ ghi đè, không xoá file và không ghi ra ngoài thư mục bạn chọn. Lưu vào thư mục hoặc vault Obsidian của bạn chạy được trong Claude Code; trong Claude.ai, skill đưa file để bạn tải về.

## Giới hạn

- Chỉ dùng dữ liệu công khai; không vượt mã xác nhận, không đăng nhập thay người dùng.
- Không nêu tên nhân viên cụ thể (trừ lãnh đạo với vai trò công khai), không đoán danh tính người viết review.
- Không tư vấn pháp lý; phần đối chiếu offer chỉ chỉ ra điều khoản nên hỏi lại.
- Chưa kiểm thử: Claude.ai, các model và agent ngoài Claude, và việc tự kích hoạt skill.
- Chưa đo độ ổn định qua nhiều lần chạy.

## Cấu trúc

```
workplace-intelligence/
├── .github/            # CI: test, kiểm tra skill và Ruff
├── company-review/     # skill (bắt đầu từ SKILL.md)
│   ├── references/     # tiêu chí, nguồn và quy tắc chấm điểm
│   ├── scripts/        # chấm điểm, gom review, kiểm tra trước khi lưu
│   └── assets/         # mẫu báo cáo và ghi chú
├── evals/              # ca mẫu và kết quả kiểm thử đã ghi lại
├── scripts/            # kiểm tra định dạng skill (cho người bảo trì)
└── tests/              # unit test
```

## Đóng góp

Xem [CONTRIBUTING.md](CONTRIBUTING.md) và [Bộ quy tắc ứng xử](CODE_OF_CONDUCT.md). Báo cáo lỗ hổng bảo mật theo [SECURITY.md](SECURITY.md).

## Giấy phép

[MIT](LICENSE)
