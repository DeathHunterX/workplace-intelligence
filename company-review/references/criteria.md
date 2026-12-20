# The 7 criteria groups

Each group has a key question, signals to look for, suggested sources (see `sources-vn.md`, `sources-global.md`) and a set of search queries. Replace `<name>` with both the brand name and the legal entity name; run both, because reviews usually use the brand while legal documents use the entity name.

The Vietnamese queries are kept in Vietnamese on purpose: they are what finds Vietnamese pages.

Never put the user's name, salary or offer details into a search query.

## 1. Legal status and existence

- **Key question:** Does the company exist, is it operating, and is it the right legal entity?
- **Signals:** tax code, operating status, year founded, charter capital, frequent changes of name or address, labour-dispute court rulings.
- **Sources:** national business registration portal, taxpayer lookup, tax-code aggregator sites, court ruling portal.
- **Search queries:**
  - `"<tax code>"`
  - `"<legal entity name>" mã số thuế`
  - `"<legal entity name>" bản án tranh chấp lao động`
  - `"<legal entity name>" thay đổi đăng ký kinh doanh`

## 2. Business and finances

- **Key question:** Can the company afford to pay salaries and keep growing over the next 1–2 years?
- **Signals:** financial statements (if listed), funding rounds, major clients, news of losses or cutbacks.
- **Sources:** financial statements on HOSE/HNX, Crunchbase, business press.
- **Search queries:**
  - `"<name>" doanh thu lợi nhuận`
  - `"<name>" gọi vốn` / `"<name>" funding round`
  - `"<name>" thua lỗ` / `"<name>" cắt giảm`
  - `"<name>" Vietnam layoffs`

## 3. Staff stability

- **Key question:** Do people stay for long?
- **Signals:** the same role advertised over and over, tenure on LinkedIn, waves of resignations, layoffs.
- **Sources:** job posts on TopCV, VietnamWorks, TopDev, ITviec; LinkedIn (public search results only, or content the user views and pastes); press.
- **Search queries:**
  - `"<name>" tuyển dụng "<position>"` (check how many times the same role was posted and how far apart)
  - `"<name>" layoff` / `"<name>" sa thải`
  - `"<name>" nghỉ việc hàng loạt`

## 4. Pay and benefits

- **Key question:** How does pay compare with the market, and is it paid on time?
- **Signals:** salary range by role, 13th-month salary, social insurance (BHXH) paid on the real salary, overtime pay, late salary.
- **Sources:** ITviec and Glassdoor reviews; annual salary reports (ITviec, TopDev); Levels.fyi; court ruling portal (unpaid wages, social insurance).
- **Search queries:**
  - `"<name>" lương "<position>"`
  - `"<name>" chậm lương` / `"<name>" nợ lương`
  - `"<name>" nợ BHXH` / `"<name>" đóng bảo hiểm`
  - `"<name>" salary Vietnam`

## 5. Culture and environment

- **Key question:** What is day-to-day work like there?
- **Signals:** overtime, work-life balance, management style, learning opportunities, how reviews trend over time (getting better or worse).
- **Sources:** ITviec and Glassdoor reviews; free anonymous review sites, Facebook groups, Voz (tier C).
- **Search queries:**
  - `"<name>" review`
  - `"<name>" OT` / `"<name>" môi trường làm việc`
  - `"<name>" reviews employees`
  - `site:voz.vn "<name>"`

## 6. Hiring process

- **Key question:** How does the company treat candidates?
- **Signals:** number of rounds, long unpaid take-home tests, silence after interviews, offers changed at the last minute.
- **Sources:** interview reviews on ITviec and Glassdoor; communities (tier C).
- **Search queries:**
  - `"<name>" phỏng vấn`
  - `"<name>" interview process`
  - `"<name>" bài test` / `"<name>" take-home`

## 7. Engineering (IT only)

- **Key question:** Will the work help the user grow professionally?
- **Signals:** outsourcing or product, tech stack, engineering blog, open source, processes (code review, CI/CD).
- **Sources:** the company's website, careers page, engineering blog, GitHub (tier D: only to learn the stack and processes, not to judge culture); employee reviews for how processes work in practice.
- **Search queries:**
  - `"<name>" engineering blog`
  - `"<name>" github`
  - `"<name>" tech stack`
  - `"<name>" outsource hay product`
