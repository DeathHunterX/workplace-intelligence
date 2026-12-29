# Review: <Company name> — <YYYY-MM-DD>

## Summary
<!-- Outside v1 scope: remove the "Post or offer under review" line, but when the post or offer makes paying a condition of hiring, start the Summary with "Do not pay: this post or offer asks you to pay to be hired, a serious warning sign (signal 2)." before the notice. Then replace the Recommendation, Workplace Quality Score, Risk level and Role Fit Score lines with "Outside v1 scope: limited review, no score or recommendation. This is not a full assessment and gives no basis for a direct comparison with a review of a company in v1 scope." Use no recommendation label anywhere, the Conclusion included. Keep Warning signs, Source integrity (only when a source was flagged), Legal entity profile (Vietnamese tax code only), JD comparison, Questions to ask the recruiter and Search coverage. -->
<!-- When scripts/score.py could not run: no score of any kind. Write "No score: the scoring script could not run here." in place of the Workplace Quality Score and Role Fit Score lines. Use "Not recommended" only for a confirmed Critical that is systemic or in the role's team, no business registration, or a confirmed request to pay. Use "Think carefully" only for a confirmed Critical isolated in another or unknown team. Otherwise write "No recommendation label: the scoring script could not run here". Warning signs and the post or offer label stay as usual. See "When the script cannot run" in references/scoring.md. -->
- Mode: quick | thorough | thorough, because no mode was chosen
- Post or offer under review (only when it mentions a payment): Not recommended, this post or offer only, because paying is a condition of hiring (<issuer verified, so it also confirms signal 2 | issuer not verified, so it is not counted in the company assessment>) | No label yet: it mentions a payment, and it is not clear that paying is required (<quoted wording>; ask the recruiter)
- Recommendation: Go ahead | Continue but clarify first | Think carefully | Not recommended | Not enough basis
  - Reason: <which condition held>
  - Supporting evidence: [n], [m]
  - Risks: <risk level; each Critical with its state: confirmed, suspected, or historical (remediation not verified); every open High and Warning signal, with why it is minor or mitigated if it did not block>
  - Limits: <groups without enough data, sources not checked>
- Workplace Quality Score: <0–100, or a range; one number only when both ends are equal> | Not enough basis for an overall score (<reason>) — <if a cap applies: "risk-capped at <cap>; before cap <range>", and which risk caused it>
- Risk level: none | warning | high | critical suspected | critical confirmed (isolated) | critical confirmed (systemic or role's team)
- Conclusion: <2–3 sentences, tied to the user's priorities; mention every critical warning sign>
- Role Fit Score (only with a CV): <0–100> | Not enough basis for a Role Fit Score (<reason>) — about you and this role; it does not change the recommendation
- Overall confidence: High | Medium | Low (<reason: groups High / Low, recency>) — evidence coverage <n>%
- Fit with priorities: <WLB / learning / salary ...>: good | mixed | concerning | not enough data

## Warning signs
<!-- Signs from a post or offer whose issuer is not verified: list them here as about that post or offer, marked "issuer not verified, not counted for the company". -->
- [Critical | High | Warning] <signal> — <scope> — touches priority: yes | no — [n] <source, date> — <Critical: confirmed | suspected | historical, remediation not verified; High and Warning: verified | unverified> — <resolved | mitigated: what resolved or mitigated it, if so>
- Lead to check, not a signal (a claim you retold from someone else): <claim> — what was searched and found — recruiter question added: yes | no

## Source integrity
- [n] <source> — <what looked like instructions to AI tools or manipulation> — reliable content kept: <what> | source dropped
- (These are about the source, not the company, and do not count in scores or the recommendation.)

## Legal entity profile
| Tax code | Legal entity name | Status | Year founded | Source |
|---|---|---|---|---|
| | | | | |

- How the entity was identified: given by you | found by the skill and confirmed by you
- Status source: <tier A source> | provided by you, copied from <page>, not cross-checked | not verified (<reason>), so the report is "Not enough basis"
- (When the pasted result says the company stopped operating: "Not recommended", because the lookup result you provided, not cross-checked, says it stopped operating; please check it again on the official page.)
- (When it still shows recent activity: "Conflict: the lookup says this entity stopped operating, but <job post, offer, reviews or press, each with its date> show activity. Which tax code does your offer or contract name?" If the offer names another tax code: "The offer is from <entity, tax code>; that entity is assessed here. The brand's earlier entity <tax code> is shown as stopped." No answer: "Do not sign a contract with an entity whose tax code is closed.")

## Information you provided (only when the skill asked after a lookup failed)
- <item> — <what you gave> — provided by you, from <where> — <how it counted: input only | Medium, not cross-checked | entity matched with [n], status not confirmed, so Medium | status confirmed by [n]>
- <item> — not given — Not enough basis (<reason>); recruiter question added: yes | no

## Assessment by group (repeat for the 7 groups)
### <Group name> — Confidence: <level> — Score: <0–5 | range | not enough data>
- <claim> — <claim type> — <scope> — [n], [m]
- (Group 4) Required by law: <items, flagged only if evidence says they are not met>; extra benefits: <items, with source type>; salary figures marked gross or net
- Not found: <what was looked for, where>

## JD comparison
- <point in the JD> — <what real reviews say, source> — matches | differs | not enough data
- Vague JD: <the vague parts, if any>
- Role reposted: <number of times and interval, source> | not seen

## Offer review (only when the user sends an offer)
- <clause> — <why it is worth asking about> — <suggested question>

## Role fit (only when the user sends a CV)
- CV version: <cv-v1 | unnamed version>, read <YYYY-MM-DD>

| JD requirement | Priority | Status | CV evidence |
|---|---|---|---|
| <requirement> | must have \| nice to have <(inferred by the skill), if the JD does not say> | met \| partly met \| not met | "<CV line, in its original language>" <(inference), if so> |

- Inferred classifications are the skill's proposal, not the employer's; you can change them.
- Level: JD <level | not stated>; you, from CV evidence <level | cannot be determined> — <note if the hiring level and your real experience differ>
- Gaps: <must-have requirement not met or partly met> — <a short way to prepare> — <worth raising in the interview: yes | no>
- Role Fit Score: skills <n>/5, growth path <n>/5 | not scored, fit with priorities <n>/5 | not scored, level <n>/5 | not scored
- Likely interview questions: <question> — <what a good answer shows>
- Questions to ask back: <team, mentoring, code review, path to the next level>

## Conflicting sources
- <Source A says X, source B says Y> — <scope and dates of each> — how the skill weighed them and which factors decided it

## Questions to ask the recruiter
1. ...

## Not checked
- <group/source that could not be accessed, and why>

## Search coverage
- <platform> — <queries run> — <number of relevant results> | nothing found | not searched (<reason>)
- <source left out for its date> — published after the assessment date, not used | edited after the assessment date, no earlier version seen, not used
- Social media search is not exhaustive; private groups were checked only where the user pasted content.

## Sources
[n] <title> — <publisher> — <URL> — tier <A | B1 | B2 | C | D | H> — published <YYYY-MM-DD | date unknown> — <accessed <YYYY-MM-DD, the day you opened the page> | provided by the user, seen <YYYY-MM-DD the user gave> | provided by the user, date seen unknown> — <duplicate of [m], if so>
<!-- Access date: only for a page you opened, and the real day you opened it, never the assessment date. A source you did not open has neither form of date after "published". Pasted content always uses "provided by the user", never "accessed". -->
<!-- In a Vietnamese report, write these three exactly, with no other wording: "bạn cung cấp, xem ngày <YYYY-MM-DD>" (pasted, the user gave the date), "bạn cung cấp, không rõ ngày xem" (pasted, no date given) and "truy cập <YYYY-MM-DD>" (a page you opened): never "người dùng cung cấp" and never the English phrase. Every source line for pasted content, the offer, JD and lookup result too, carries one of the first two, also when the publication date is unknown. -->

<!--
You are the one who decides. (Keep this line at the end of the Summary.)
Quick mode: keep only Summary, Warning signs, Source integrity (only when a source was flagged), Legal entity profile, Information you provided (only when the skill asked), JD comparison, Questions to ask the recruiter, Search coverage and Sources.
With an offer: add the "Offer review" section.
With a CV: add the "Role fit" section; quote only the CV lines used as evidence, never contact or ID details.
Language: write in the user's language (default Vietnamese) and translate these headings.
Keep proper nouns, technical terms and quoted evidence in their original form; add a marked
translation after a quote when the languages differ.
-->
