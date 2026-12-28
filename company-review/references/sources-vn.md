# Vietnamese data sources

Use only public sources that can be read with web search and web fetch. For pages that need sign-in or forbid automated collection, ask the user to view them and paste the content in.

> Maintainer note: during design, only ITviec's review guide and an aggregator page explaining company lookups were opened and checked. The other sources were listed from existing knowledge; check their terms of use and accessibility before relying on them.

The "Groups" column matches the group numbers in `criteria.md`. The "Tier" column follows `confidence-rubric.md`.

| Source | Groups | Tier | How to use it and limits |
|---|---|---|---|
| [National Business Registration Portal (Cổng thông tin quốc gia về đăng ký doanh nghiệp)](https://dangkykinhdoanh.gov.vn/) | 1 | A | Search by name; you must pick the right company from the suggestion list; unclear whether it blocks automated access |
| [Taxpayer lookup of the General Department of Taxation (Tra cứu người nộp thuế)](https://tracuunnt.gdt.gov.vn/tcnnt/mstdn.jsp) | 1 | A | Has a CAPTCHA, which the skill does not bypass; ask the user to look it up and paste the result (SKILL.md, "When a lookup fails"); a pasted result is Medium confidence at most unless an independent source states the status (`confidence-rubric.md`); an aggregator site is only a hint |
| Private tax-code aggregator sites (e.g. [Thư Viện Pháp Luật](https://thuvienphapluat.vn/ma-so-thue/tra-cuu-ma-so-thue-doanh-nghiep)) | 1 | H | Not an official source and may lag behind; use only as a hint to find the official record; never counts towards confidence |
| Court ruling publication portal and [ruling library (thư viện bản án)](https://thuvienphapluat.vn/banan/) | 1, 4 | A | Only published rulings; party names may be abbreviated, so false matches are easy. Treat it as a match only when the legal entity name, address or tax code matches |
| [Company reviews on ITviec](https://itviec.com/blog/huong-dan-danh-gia-cong-ty/) | 4, 5, 6 | B2 | Anonymous, moderated by ITviec, which can remove reviews; satisfied employees write less than unhappy ones |
| TopCV, VietnamWorks, TopDev | 3, 4 | B2 | Job posts show how often a role is reposted; review data is thinner |
| Free anonymous review sites, Facebook groups and pages, Threads, Reddit, Voz | 5, 6 | C | Almost no moderation, very emotional; cross-posts are common, so check for copies before counting; Facebook groups need sign-in, so the user views and pastes |
| Annual salary reports (ITviec, TopDev) | 4 | B1 | Yearly, general market level only; state the report's year |
| Business press (CafeF, VnExpress) | 2, 3 | B1 | Some articles are paywalled |
| Financial statements and listing records on the HOSE, HNX and UPCoM exchanges | 1, 2 | A | Only for listed companies; check them before asking the user for a lookup result, since they can confirm the legal entity and that it operates |
| The company's website, careers page, engineering blog, GitHub | 7 | D | Self-presentation, always positive; use to learn the stack and processes, not to judge culture |

## When a source cannot be accessed

Record it in the report's "Not checked" section: source name, affected group, reason (needs sign-in, CAPTCHA, page failed to load, paywall). Do not look for a way around it through cached copies, archives or mirror sites.
