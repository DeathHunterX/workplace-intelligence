# workplace-intelligence

[English](README.md) | **Tiếng Việt**

> Bản dịch tiếng Việt. Bản gốc là [README.md](README.md) bằng tiếng Anh; nếu hai bản khác nhau, theo bản tiếng Anh.

Claude skill giúp review một công ty IT tại Việt Nam trước khi ứng tuyển, phỏng vấn hoặc nhận offer. Kết quả là một báo cáo có dẫn nguồn, nêu rõ điều gì đã kiểm chứng, điều gì chỉ là lời đồn, các dấu hiệu cảnh báo và những câu nên hỏi lại nhà tuyển dụng.

Skill chấm điểm môi trường làm việc từ bằng chứng đã ghi lại, tách riêng điểm, mức rủi ro và độ tin cậy của kết luận, và không bao giờ để điểm số che rủi ro nghiêm trọng. Khi bằng chứng quá mỏng, skill ghi "chưa đủ cơ sở" thay vì cố tạo điểm. Người dùng tự quyết.

## Phạm vi (v1)

- Công ty công nghệ/IT đang hoạt động tại Việt Nam (trong nước, FDI, chi nhánh nước ngoài).
- Ba thời điểm dùng: trước khi nộp đơn, trước phỏng vấn, khi cầm offer.
- Chưa hỗ trợ: ngành khác, công ty quốc tế tuyển remote. Với các trường hợp này, skill nói rõ và hỏi trước khi chạy bản rút gọn (dấu hiệu cảnh báo, kiểm tra pháp nhân, so sánh JD, câu hỏi nên hỏi), không chấm điểm và không đưa khuyến nghị; đây không phải đánh giá đầy đủ và không dùng để so sánh trực tiếp với công ty trong phạm vi.

## Đầu vào

| Đầu vào | Bắt buộc |
|---|---|
| Tên công ty (kèm website nếu có) | Có |
| Mã số thuế hoặc tên pháp nhân đầy đủ | Có |
| Link hoặc nội dung JD | Có |
| Offer letter / điều khoản hợp đồng | Không |
| Vị trí, cấp bậc, địa điểm | Không |
| Ưu tiên cá nhân (học hỏi, WLB, lương, remote) | Không |
| CV (text, Markdown, PDF hoặc DOCX) | Không |
| Chế độ nhanh hoặc kỹ | Không |

Nguồn cần đăng nhập (LinkedIn, Glassdoor, nhóm Facebook) thì bạn tự xem rồi dán nội dung vào; skill không tự đăng nhập.

CV của bạn chỉ được dùng cho việc review bạn yêu cầu. Skill không bao giờ đưa CV vào truy vấn tìm kiếm công khai, không tự gửi CV tới website, API, connector hay dịch vụ bên thứ ba, và không lưu CV khi bạn chưa đồng ý. Giống mọi thứ bạn chia sẻ trong cuộc trò chuyện, CV vẫn được dịch vụ Claude bạn đang dùng xử lý.

## Cấu trúc

```
workplace-intelligence/
├── README.md                     # bản gốc tiếng Anh
├── README.vi.md                  # bản tiếng Việt
├── CODE_OF_CONDUCT.md
├── CONTRIBUTING.md
├── LICENSE
├── SECURITY.md
├── .github/
│   └── workflows/
│       └── ci.yml                # runs the tests, the skill check and Ruff on every push and pull request
├── company-review/
│   ├── SKILL.md                  # 8-step workflow, confidence rules, boundaries
│   ├── references/
│   │   ├── criteria.md           # 7 criteria groups, questions, signals, search queries
│   │   ├── red-flags.md          # warning signs (Critical, High, Warning) and source integrity flags
│   │   ├── sources-vn.md         # Vietnamese sources, how to look up, limits
│   │   ├── sources-global.md     # international sources (FDI / multinational)
│   │   ├── confidence-rubric.md  # source tiers, claim types, scope, independence, conflicts
│   │   ├── compensation-vn.md    # pay and benefits, legal minimums, intern pay, gross/net
│   │   ├── engineering-career.md # engineering signals, outsourcing models, career path
│   │   ├── career-fit.md         # CV against the JD: gaps, Role Fit Score, interview preparation
│   │   ├── offer-checklist-vn.md # offer clauses worth asking about
│   │   ├── scoring.md            # weights, group rubric, Critical states, caps, recommendation rules
│   │   └── storage.md            # saving: export, job review folder, Obsidian, safe writing rules
│   ├── scripts/
│   │   ├── score.py              # computes scores and the recommendation (read-only)
│   │   ├── dedupe_reviews.py     # groups near-identical reviews into clusters (read-only)
│   │   └── check_paths.py        # checks a write plan before saving (read-only)
│   └── assets/
│       ├── report-template.md
│       └── templates/            # default notes: company, assessment, evidence log, application, JD, CV
├── evals/
│   ├── cases.md                  # sample cases and expected results
│   └── results/                  # recorded validation runs (no real company names)
├── scripts/
│   └── validate_skill.py         # maintainer check of the skill format (not part of the skill)
└── tests/
    ├── test_score.py             # unit tests for score.py
    ├── test_dedupe_reviews.py    # unit tests for dedupe_reviews.py
    ├── test_check_paths.py       # unit tests for check_paths.py
    └── test_validate_skill.py    # unit tests for validate_skill.py
```

## Cài đặt

- **Claude Code:** chép thư mục `company-review/` vào `~/.claude/skills/` (dùng cho mọi project) hoặc `.claude/skills/` trong một project.
- **Claude.ai:** nén thư mục `company-review/` thành file zip rồi tải lên ở phần quản lý skill.

## Yêu cầu khi chạy

| Môi trường | Skill cần gì |
|---|---|
| Claude Code | Phiên làm việc có web search và web fetch |
| Claude.ai | Bật code execution (cần cho mọi skill) và bật web search |
| Claude API | Chưa hỗ trợ: API không có truy cập mạng nên skill không tra cứu được |

Các script trong `company-review/scripts/` (chấm điểm, gom review, kiểm tra trước khi lưu) cần Python 3, chỉ dùng thư viện chuẩn. Claude.ai có sẵn khi bật code execution; với Claude Code, máy cần cài `python3`.

Skill trả lời trong chat. Skill chỉ lưu file khi bạn yêu cầu và chỉ sau khi bạn duyệt đúng danh sách file đó: không bao giờ ghi đè, không xoá file và không ghi ra ngoài thư mục bạn chọn. Lưu vào thư mục hoặc vault Obsidian của bạn chạy được trong Claude Code; trong Claude.ai, skill đưa file để bạn tải về.

## Cách dùng

Hỏi Claude kiểu:

- "Review công ty X giúp mình, MST 0123456789, JD ở link này"
- "Mình có offer của X, có nên nhận không?" (kèm offer và JD)
- "Should I join X?"

## Giới hạn

- Chỉ dùng dữ liệu công khai; không vượt mã xác nhận, không đăng nhập thay người dùng.
- Không nêu tên nhân viên cụ thể (trừ lãnh đạo với vai trò công khai), không đoán danh tính người viết review.
- Không tư vấn pháp lý; phần đối chiếu offer chỉ chỉ ra điều khoản nên hỏi lại.

## Đóng góp

Xem [CONTRIBUTING.md](CONTRIBUTING.md) và [Bộ quy tắc ứng xử](CODE_OF_CONDUCT.md). Báo cáo lỗ hổng bảo mật theo [SECURITY.md](SECURITY.md).

## Giấy phép

[MIT](LICENSE)
