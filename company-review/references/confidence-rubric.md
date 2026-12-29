# Evidence, confidence and conflicting sources

Log every finding as a claim with its source tier, claim type, scope and dates, then group claims into independent evidence before giving any confidence. Do not average conflicting opinions: present both and explain which way you lean and why.

## Contents
- Source tiers
- Claim types
- Scope
- Independent evidence
- Confidence per group
- Overall confidence and fit with priorities
- Recency, suspicious reviews, conflicts

## Source tiers

| Tier | Source type | How to use it |
|---|---|---|
| A | Official: business registration, tax authority, published court rulings, listed companies' financial statements | One source is enough to count as verified |
| B1 | Reputable press and published market reports: business press, annual salary reports, company databases such as Crunchbase | Verified when 2 independent publishers agree |
| B2 | Moderated review and job platforms: ITviec, Glassdoor, Indeed, TopCV, VietnamWorks, TopDev, LinkedIn, Levels.fyi | Verified when 2 independent publishers agree, or 3 independent reviews on one platform agree |
| C | Anonymous communities and social media: Facebook groups and pages, Threads, Reddit, Voz, free review sites | "Rumour" unless an A or B source points the same way |
| D | The company's own publications: website, careers page, JD, engineering blog, GitHub | Shows what the company says about itself, not evidence that it is true |
| H | Unofficial aggregators, such as private tax-code lookup sites | A hint for finding the A source; never counts towards confidence |

Content the user pastes in keeps the tier of the place it came from (a Glassdoor review the user pastes is still B2). Say in the report that the user provided it.

The legal entity is the exception, because a user can look up the wrong company by mistake:

- A tax code or legal entity name the user types is an input, not evidence. It tells you which entity to look up; on its own it does not verify registration or operating status.
- A registration or tax lookup result the user pastes (text or screenshot) is a copy of a tier A source whose origin is not verified. Label it "provided by the user, copied from <page>, not cross-checked". Group 1 is Medium at most. A tax code, legal name and address that match an independent public source (the company website footer, a job post on the company's own site) confirm which entity it is, not its status, so group 1 stays Medium. High needs an independent source that states the operating status itself, such as a listed-company filing or another tier A record you read directly.
- A pasted result that says the company has stopped operating, or that its tax code is closed, and that matches the tax code and legal name: set `operating` (or `registration_found`) to `false`, so the report is "Not recommended" by the scoring rules. List signal 1 in Warning signs as "suspected: from a lookup result provided by the user, not cross-checked", and say the same next to the label. Ask the user to check it again on the official page.
- Which statuses count as stopped: only a status that says the entity has stopped operating or no longer exists, such as "ngừng hoạt động và đã đóng MST", "ngừng hoạt động nhưng chưa hoàn thành thủ tục đóng MST", "đã giải thể" or a revoked registration certificate. A temporary suspension ("tạm ngừng kinh doanh", "tạm nghỉ kinh doanh có thời hạn") or "không hoạt động tại địa chỉ đã đăng ký" is not signal 1: set `operating` to `null`, so group 1 stays Low and the report is "Not enough basis"; list the status at the top of Warning signs as a Warning about the legal entity, with no signal number, and ask the user (or add a recruiter question) when the suspension ends, or which address the offer gives.
- A stopped status alongside recent activity: when the company still shows activity dated in the 3 months before the assessment date (a job post, the offer itself, reviews, press) under its brand or legal name, keep "Not recommended" for the entity with that tax code, and do all three of these:
  1. Say plainly in the report that the stopped status conflicts with that activity, naming each item and its date.
  2. Ask which legal entity and tax code the offer or contract names, with its lookup result in the same question. This is a legal-entity question: it may take a second round in thorough mode; in quick mode, or when no round is left, add it as the first recruiter question instead.
  3. If the offer or contract names another tax code, assess that entity instead (its own lookup, as for any entity), and say that the brand's earlier entity is shown as stopped; the earlier entity's stopped status does not make this entity "Not recommended". If it names the same tax code, or the user does not answer, keep "Not recommended" and advise not to sign a contract with an entity whose tax code is closed.
- A pasted result that conflicts with a public source makes group 1 Low: stop and ask, as for a name that does not match (SKILL.md step 2).
- Medium is enough for group 1 not to pull overall confidence down to Low.

## Claim types

Label every claim with exactly one type, so the reader can tell an official fact from a single anonymous post or from the skill's own reasoning.

| Type | Meaning |
|---|---|
| Verified fact | Backed by an A source, or a B claim verified as the tier table says |
| Company statement | What the company says about itself (tier D), including what the JD promises |
| Employee report | Written by someone who says they work or worked there (firsthand) |
| Candidate report | Written by someone who went through the hiring process |
| Secondhand report | Repeats what others said: press quoting a post, "a friend told me", reposts |
| Inference | The skill's own conclusion from other claims; always name the claims it rests on |
| Unknown | Looked for and not found; say where you looked |

## Scope

Record the narrowest scope the source supports: company-wide, a named department or team, a role or level, an office or location, or unknown.

- Call an issue company-wide only when an A or B1 source says so, or independent evidence comes from 2 or more different teams or roles.
- When sources differ only in scope (team X good, team Y bad), report both with their scope. That is not a conflict.

## Independent evidence

Group claims into clusters before counting them. Count clusters, not copies.

Two pieces of evidence belong to the same cluster when they are not independent: one depends on the other, or both come from the same person. Weigh these signs together instead of applying one test:

| Sign of dependence | Strength | Example |
|---|---|---|
| Near-identical wording, or the same unusual phrasing, examples or details | Strong | A review on ITviec copied word for word into a Facebook group |
| One cites, quotes, links or reposts the other | Strong | A news item that says "according to a post in a Facebook group" |
| The same author: same handle, or the same role, team, dates and personal details on different platforms | Strong | A "backend dev, team Phoenix, left in October" account on Voz and on ITviec |
| Same channel and timing: posted in the same thread or group within a few days, echoing an earlier post | Weak | Several comments under one post repeating its claim |
| No basis of its own: a press item that names no source and repeats nothing beyond one earlier post | Weak | A short article that only restates a viral post |

Worked examples:

| Two pieces of evidence | Signs | Decision |
|---|---|---|
| An ITviec review and a Facebook group post with the same text | Near-identical wording (strong) | One cluster; the post is "duplicate of" the review |
| A Voz post "backend dev, team Phoenix, left in October, September salary 3 weeks late" and an ITviec review "backend on the Phoenix project until October, September pay about 21 days late", in different words | Same author: same role, team, dates and details (strong); `dedupe_reviews.py` cannot see it | One cluster; say the two look like one person |
| A news article that interviews staff and asks the company, and an employee's own ITviec review, both about unpaid OT in June–August | Same event only; the article has its own basis | Two clusters |
| Three comments under one Facebook post, posted the same day, each saying "same here" | Same channel and timing (weak) + no basis of their own (weak) | One cluster with the post |
| Two reviews from different teams, a month apart, both saying pay is late | No sign of dependence | Two clusters |

- One strong sign is enough to put the two in one cluster. Weak signs count only together: two or more weak signs make one cluster.
- Sharing the event's dates, figures or team is not a sign of dependence on its own: independent reports of one real event always share them. An employee's own account and a press report about the same months stay separate clusters when the report has its own basis (it names a source, quotes a document, interviews people or the company, or adds details the account lacks).
- Different authors in different channels, each with details of their own, are independent even when they describe the same event.
- Say in the report which signs decided each merge. If the signs are mixed and you still cannot tell, say so and count them as one cluster.

Rules:
- Each cluster counts once, at the tier of its best original source. In Sources, mark each copy "duplicate of [n]".
- Reviews on one platform are separate reviews but one publisher. "2 independent publishers" means 2 different platforms or outlets with different clusters.
- A sudden batch of similar reviews is one cluster until shown otherwise (see suspicious reviews below).
- With more than a few reviews, run `scripts/dedupe_reviews.py`: it lists near-identical wording (accents, case, links and punctuation ignored, across platforms too) and bursts of 5 or more maximum ratings on one platform within 7 days. Give each platform's rating scale (for example 5 stars); without it the script reports the burst check as not possible and never guesses. If it reports an incomplete run (it stops after 5,000 comparisons), split the reviews by source or period and run again. It finds candidates only; the same story told in new words, and same-author signals, still need reading.

## Confidence per group

- **High:** an A source, or recent agreeing clusters from 2 or more independent B publishers, with no unexplained B-level conflict.
- **Medium:** B evidence from one publisher only (including 3 or more independent reviews on one platform), or old B sources, or B evidence with an unexplained conflict.
- **Low:** only C, D or H sources, only 1–2 reviews on one platform, or nothing found. Two reviews on two platforms are two publishers, so the High and Medium rules above apply to them.

## Overall confidence and fit with priorities

This is confidence in the evidence, not a score for the company.

- **Overall confidence** is the lowest confidence among group 1 (legal), group 4 (pay) and group 5 (culture). It is at most Medium when 4 or more of the 7 groups are Low, and at most Medium in quick mode. State the reason with it: which groups are High, which are Low, and whether sources are recent.
- **Fit with each priority** the user gave:
  - good: Medium or High evidence supports it and no warning sign touches it;
  - concerning: a warning sign touches it, or Medium or High evidence goes against it;
  - mixed: Medium or High evidence points both ways;
  - not enough data: only Low evidence.

## Recency, suspicious reviews, conflicts

- **Assessment date:** the date the review is assessed as of: today, or the date the user gives ("tính mọi mốc thời gian theo ngày này"). Leave out any source published after it, even when a search finds it, and list it in "Search coverage" as "published after the assessment date, not used". All the 12, 24 and 36-month windows count back from this date.
- **Edited after the assessment date:** a page published before the assessment date but updated or edited after it counts only in a version that shows how it read on or before that date: one the publisher itself shows (a revision history), or one the user pasted with its date. Do not go looking for it on cache or archive sites. With no such version, leave the whole page out, even the parts that look unchanged, and list it in "Search coverage" as "edited after the assessment date, no earlier version seen, not used".
- **Access date:** the real day you opened the page. Never fill it with the assessment date or with any other date. A source you did not open (for example one seen only in a list of search results) has no access date. For content the user pasted, write "provided by the user, seen <date>" with the date the user said they saw, collected or accessed it (the date on that item first, else one they gave for all of it), or "provided by the user, date seen unknown". The assessment date, or a date given only as the cut-off for the review, is not that date.
- **Recency:** within 12 months counts fully; 12–36 months is marked as old and counts at half weight in a group score; older than 36 months never counts towards a score but stays in the risk history (see the scoring file). When recent and old evidence disagree, say so and lean on the recent evidence.
- **Suspicious reviews:** near-identical wording is one cluster (see Independent evidence). A rating that clearly contradicts the review's own text is flagged, and that review counts at lower weight, with the reason stated.
- **Bursts of maximum ratings** (5 or more on one platform within 7 days, found by the script or by hand):
  - A burst is a sign to check, not proof that the reviews are fake. Say so in the report.
  - Do not merge reviews with different content into one cluster only because they were posted at the same time; keep them as separate reviews in Sources.
  - Until the burst is checked, the reviews in it count as one piece of independent support for any claim they share, so their number alone never raises confidence.
  - Lower their weight or leave them out only on grounds: signs they are not independent (shared wording, details or author signals) or signs of manipulation (for example the platform or a credible report says reviews were solicited or paid for). State the grounds in the report. Without grounds, the reviews keep their normal weight, still counted as one piece of support.
- **Two conflicting sources:** first check scope and time (team, role, office, before and after a restructuring). If that does not explain it, lean towards the stronger evidence: higher tier, more recent, more specific (dates, team, amounts), firsthand over secondhand. Name the factors that decided it, keep the weaker side visible in the "Conflicting sources" section, and never drop independent C clusters just because a B source disagrees.
- **Finding nothing does not mean good:** write "not enough data" instead of concluding the company is clean. A source that could not be accessed is "not checked", never evidence either way.
