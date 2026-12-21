# The 7 criteria groups

Each group has a key question, signals to look for, suggested sources (see `sources-vn.md`, `sources-global.md`) and a set of search queries. Replace `<name>` with both the brand name and the legal entity name; run both, because reviews usually use the brand while legal documents use the entity name.

The Vietnamese queries are kept in Vietnamese on purpose: they are what finds Vietnamese pages.

Never put the user's name, salary or offer details into a search query.

Count each piece of evidence about one issue in one group only. Group 3 covers staff turnover and stability; business activity, strategy and leadership belong to group 2; overtime and work-life balance belong to group 5, overtime pay to group 4.

## 1. Legal status and existence

- **Key question:** Does the company exist, is it operating, and is it the right legal entity?
- **Signals:** tax code, operating status, year founded, charter capital, frequent changes of name or address, labour-dispute court rulings.
- **Sources:** national business registration portal, taxpayer lookup, tax-code aggregator sites, court ruling portal.
- **Search queries:**
  - `"<tax code>"`
  - `"<legal entity name>" mã số thuế`
  - `"<legal entity name>" bản án tranh chấp lao động`
  - `"<legal entity name>" thay đổi đăng ký kinh doanh`

## 2. Business, finances and leadership

- **Key question:** Can the company afford to pay salaries and keep growing over the next 1–2 years, and who runs it?
- **Signals:** financial statements (if listed), funding rounds, major clients, news of losses or cutbacks; who the legal representative, founders, CEO and CTO or head of engineering are, how long they have been in post, frequent leadership changes, their public track record (earlier companies, public statements, press).
- **Leadership boundary:** research leaders only in their public role, from official records, press, company pages and their own public professional profiles. Do not look into their private lives, family or personal social media.
- **Sources:** financial statements on HOSE/HNX, business registration (legal representative), Crunchbase, business press, the company's About and leadership pages.
- **Search queries:**
  - `"<name>" doanh thu lợi nhuận`
  - `"<name>" gọi vốn` / `"<name>" funding round`
  - `"<name>" thua lỗ` / `"<name>" cắt giảm`
  - `"<name>" Vietnam layoffs`
  - `"<name>" CEO` / `"<name>" CTO` / `"<name>" nhà sáng lập`
  - `"<name>" bổ nhiệm` / `"<name>" từ nhiệm` (leadership changes)

## 3. Staff stability

- **Key question:** Do people stay for long?
- **Signals:** the same role advertised over and over, tenure on LinkedIn, waves of resignations, layoffs.
- **Sources:** job posts on TopCV, VietnamWorks, TopDev, ITviec; LinkedIn (public search results only, or content the user views and pastes); press.
- **Search queries:**
  - `"<name>" tuyển dụng "<position>"` (check how many times the same role was posted and how far apart)
  - `"<name>" layoff` / `"<name>" sa thải`
  - `"<name>" nghỉ việc hàng loạt`

## 4. Pay and benefits

- **Key question:** How does pay compare with the market, is it paid on time, and which benefits are real extras rather than legal minimums?
- **Signals:** salary range by role and level (gross or net), 13th-month salary, allowances, leave, salary reviews, training budget, intern and probation pay, social insurance (BHXH) paid on the real salary, overtime pay, late salary. The compensation file lists every item, where each claim comes from, and which items are required by law.
- **Sources:** ITviec and Glassdoor reviews; annual salary reports (ITviec, TopDev); Levels.fyi; court ruling portal (unpaid wages, social insurance).
- **Search queries:**
  - `"<name>" lương "<position>"`
  - `"<name>" chậm lương` / `"<name>" nợ lương`
  - `"<name>" nợ BHXH` / `"<name>" đóng bảo hiểm`
  - `"<name>" salary Vietnam`
  - `"<name>" phụ cấp thực tập` / `"<name>" lương thử việc`
  - `"<name>" tháng 13` / `"<name>" tăng lương`

## 5. Culture and environment

- **Key question:** What is day-to-day work like there?
- **Signals:** overtime, work-life balance, management style, learning opportunities, how reviews trend over time (getting better or worse).
- **Sources:** ITviec and Glassdoor reviews; free anonymous review sites, Facebook groups and public pages, Threads, Reddit, Voz (tier C).
- **Search queries:**
  - `"<name>" review`
  - `"<name>" OT` / `"<name>" môi trường làm việc`
  - `"<name>" reviews employees`
  - `site:voz.vn "<name>"`
  - `site:reddit.com "<name>" Vietnam`
  - `site:threads.net "<name>"` / `site:facebook.com "<name>" review`

Social search is never exhaustive: public search only reaches some posts, and private groups need the user to paste content. Log every query and platform you tried in the report's "Search coverage" section, with what each returned, and never describe social coverage as complete.

## 6. Hiring process

- **Key question:** How does the company treat candidates?
- **Signals:** number of rounds, long unpaid take-home tests, silence after interviews, offers changed at the last minute.
- **Sources:** interview reviews on ITviec and Glassdoor; communities (tier C).
- **Search queries:**
  - `"<name>" phỏng vấn`
  - `"<name>" interview process`
  - `"<name>" bài test` / `"<name>" take-home`

## 7. Engineering and career growth (IT only)

- **Key question:** Will the work help the user grow professionally?
- **Signals:** outsourcing model or product, mentoring, code review, testing and CI/CD, ownership, architecture exposure, technical debt, team shape, career path from intern to junior, AI-tool policy. The engineering and career file has the good and warning signs for each, and the questions to ask.
- **Sources:** the company's website, careers page, engineering blog, GitHub (tier D: only to learn the stack and processes, not to judge culture); employee reviews for how processes work in practice.
- **Search queries:**
  - `"<name>" engineering blog`
  - `"<name>" github`
  - `"<name>" tech stack`
  - `"<name>" outsource hay product`
  - `"<name>" mentor` / `"<name>" code review`
  - `"<name>" fresher` / `"<name>" thực tập sinh lên chính thức`
