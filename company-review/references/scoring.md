# Scoring, risk and recommendation

Use in step 6, after evidence is logged and rated (steps 3–5). The report keeps three things separate: the quality score, the risk level and the confidence of the conclusion. Scores come only from logged evidence, through `scripts/score.py`, so the same evidence always gives the same result. When data is not enough, say so instead of producing a total score.

## Contents
- The three axes
- Group scores and weights
- Workplace Quality Score and evidence coverage
- Critical risks: confirmed, suspected, historical
- Isolated or systemic
- Score caps
- Recommendation
- Running the script
- What goes in the report

## The three axes

| Axis | Question it answers | Values |
|---|---|---|
| Quality score | How good is the workplace, on the evidence found? | Workplace Quality Score 0–100, group scores 0–5 |
| Risk level | Is there a serious risk, and is it confirmed or only suspected? | none, warning, critical suspected, critical confirmed (isolated), critical confirmed (systemic) |
| Confidence of the conclusion | How far can the conclusion be trusted? | High, Medium, Low, plus evidence coverage in % |

Never merge them into one number, and never let a score hide a risk.

## Group scores and weights

Group 1 (legal) is a gate and adds no points. Groups 2–7 carry these weights:

| Group | Weight |
|---|---|
| 5. Culture and management | 25 |
| 7. Engineering and career growth | 25 |
| 4. Pay, benefits and compensation | 15 |
| 3. Staff stability | 15 |
| 2. Business and leadership | 10 |
| 6. Hiring process | 10 |

- Score a group (0–5) only when its confidence is Medium or High; otherwise mark it "not enough data". 5 = clearly positive evidence; 3 = mixed or neutral; 1 = a Warning-level signal in the group; 0 = a confirmed Critical in the group that is systemic or in the role's team.
- When evidence in a group conflicts and the conflict is not explained by scope or time, give a range (for example 2–4) and keep the group's confidence at Medium at most.
- Use evidence up to 36 months old if it is relevant and meets the quality rules in the confidence rubric; evidence 12–36 months old counts at half weight within the group. Evidence older than 36 months never counts towards a score; keep it in the risk history.
- **No double counting:** one piece of evidence about one issue counts in one group only. Group 3 covers staff turnover and stability only (reposted roles, resignations, layoffs). Business activity, the ability to keep operating, strategy and leadership belong to group 2. Overtime and work-life balance belong to group 5; overtime pay belongs to group 4.
- A team-level issue lowers a group score only when the role is in that team. If the role's team is unknown, keep the company-level score, note the team issue and add a recruiter question.

## Workplace Quality Score and evidence coverage

- **Evidence coverage** = the sum of weights of the groups that were scored (0–100%).
- **Overall confidence** follows the confidence rubric: the lowest of groups 1, 4 and 5; at most Medium when 4 or more groups are Low; at most Medium in quick mode.
- **Workplace Quality Score** = weighted average of the scored groups, rescaled to 0–100, with weights renormalised over the scored groups.
- **No total score** when evidence coverage is below 50% or overall confidence is Low. Write "Not enough basis for an overall score", and still show each group score that has enough evidence of its own.
- **No total score** when no business registration is found or the company has stopped operating.
- A Critical risk is never used to create a total score.

## Critical risks: confirmed, suspected, historical

Critical risks are warning signs 1–6 in `references/red-flags.md`.

A Critical risk is **confirmed** when at least one of these holds, and at least one piece of its evidence is from the last 24 months:

1. **An authoritative official source:** issued by a competent body (court, tax authority, business registration, labour inspectorate, social insurance agency), matching the legal entity by tax code or exact name and address, and about this issue directly.
2. **Two clusters independent in origin:** 2 or more independent clusters (as the confidence rubric defines them), from at least 2 different publishers, at least one of them tier B, each with specific details (date, amount or team). Copies, reposts and articles retelling the same story are one cluster.
3. **A company-issued document the user provides,** such as an offer or contract with a deposit clause. Only this type of user-provided document can confirm a risk on its own:

| User-provided document | Example | How it counts |
|---|---|---|
| Issued by the company to the user | Offer, contract, interview email, JD sent directly | Confirms what the document itself says; label it "provided by the user" |
| Copy of a third-party source | Screenshot or pasted review, post, group message | Keeps the tier of the original place; label "provided by the user, origin not verified"; cannot confirm a Critical alone |
| The user's own account | Their interview experience, notes | One firsthand report (one cluster); cannot confirm a Critical alone |

Every other credible Critical is **suspected**: label it "Suspected", write it as "according to source X, ...", and never state it as fact.

A Critical whose newest evidence is older than 24 months is **historical**: treat it as suspected and needing re-verification, counted by its number of independent sources like any other suspected risk. Not finding evidence of a fix does not mean the problem continues: write "remediation not verified".

## Isolated or systemic

- **Systemic:** evidence from 2 or more teams or roles, or from 2 periods at least 6 months apart (older evidence included), or a company-level policy (for example contracts saying "salary includes OT"). Legal-entity signals (no registration, court rulings on unpaid wages or social insurance) are always systemic.
- **Isolated:** one team, one period or one person. Still listed at the top of the report, with its scope.

## Score caps

| Risk state | Total score | Recommendation levels blocked |
|---|---|---|
| Confirmed Critical, systemic or in the role's team | At most 40 | All except "Not recommended" |
| Confirmed Critical, isolated in another or unknown team | At most 60 | "Go ahead", "Continue but clarify first" |
| Suspected Critical from 2 or more independent sources | Not capped | "Go ahead", "Continue but clarify first" |
| Suspected Critical from 1 source | Not capped | "Go ahead" |
| No business registration found, or stopped operating | No score | All except "Not recommended" |

A suspected risk never leads to "Not recommended" on its own. It always appears at the top of the report and always adds a required recruiter question.

## Recommendation

The total score is not part of any condition. Check the levels in this order and stop at the first one whose condition holds:

| Order | Level | Condition |
|---|---|---|
| 1 | Not recommended | A confirmed Critical that is systemic or in the role's team; or no business registration found, or the company stopped operating; or a confirmed request for candidates to pay money. This holds whatever the evidence coverage |
| 2 | Not enough basis | Evidence coverage below 50%, or overall confidence Low |
| 3 | Think carefully | At least one of: a confirmed Critical isolated in another or unknown team; a suspected Critical from 2 or more independent sources; 2 or more Warning signs; group 5 or group 7 with clearly negative evidence (score 2 or lower) |
| 4 | Continue but clarify first | No confirmed Critical, and at least one point to clarify: a suspected Critical from 1 source, one Warning sign, group 5 or 7 not scored, mixed (score 3 or a range), or the role's team unknown |
| 5 | Go ahead | No Critical of any kind, no Warning sign, overall confidence Medium or High, evidence coverage 70% or more, and groups 5 and 7 both scored 4 or higher |

If no level matches (for example coverage between 50% and 70% with nothing else to clarify), use "Continue but clarify first" and say which "Go ahead" condition is not met. Warning sign 11 (instructions aimed at AI tools in a source) is about the source, not the company, so it does not count here.

The script returns the level from these rules. You may choose a more cautious level only with a stated reason; never a less cautious one.

Every recommendation in the report has four parts: the reason (which condition held), the supporting evidence (source numbers), the risks (level and state), the limits of the review (groups without enough data, sources not checked), and ends with "You are the one who decides."

## Running the script

Write the evidence summary as JSON (see the example at the top of `scripts/score.py`), then run:

```bash
python3 scripts/score.py evidence.json
```

Add `--json` for machine-readable output. The script only reads the file and prints results; it writes nothing. If it reports input errors, fix the JSON and run it again. If code execution is not available, apply the rules in this file by hand and say so in the report.

## What goes in the report

In the Summary: the recommendation with its four parts, the Workplace Quality Score (or "Not enough basis"), any cap applied and why, the risk level, overall confidence and evidence coverage. In each group section: the group score or "not enough data". In Warning signs: each Critical with its state (confirmed, suspected, historical), scope and source numbers.
