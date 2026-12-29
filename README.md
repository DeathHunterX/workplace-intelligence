# workplace-intelligence

**English** | [Tiếng Việt](README.vi.md)

A Claude skill that reviews an IT company in Vietnam before you apply, interview or accept an offer. It produces a sourced report that separates what has been verified from what is only rumour, lists warning signs, and suggests questions to ask the recruiter.

The skill follows the open [Agent Skills](https://agentskills.io/specification) format (`SKILL.md`), so other AI agents that support that format can load it too. [Runtime requirements](#runtime-requirements) says what has been tested.

- The skill scores the workplace from logged evidence only.
- The score, the risk level and the confidence of the conclusion are kept separate.
- A score never hides a serious risk.
- When the evidence is too thin, it says "not enough basis" instead of forcing a score.
- You decide.

## Example result

An illustration with a fictional company and invented evidence, not a real review. It is an excerpt in the format of [report-template.md](company-review/assets/report-template.md); a full report has more sections, including the sources behind each number.

```markdown
# Review: Example Technology Co., Ltd — 2026-12-22

## Summary
- Recommendation: Continue but clarify first
  - Reason: a suspected Critical from 1 source; culture and management is mixed (3)
  - Supporting evidence: [1], [2]
  - Risks: critical suspected (unpaid overtime)
  - Limits: not enough data on staff stability and hiring process
- Workplace Quality Score: 69
- Risk level: critical suspected
- Conclusion: the team's work looks good for learning, but ask about overtime pay before going further.
- Overall confidence: Medium (pay and culture groups are Medium) — evidence coverage 75%
- Fit with priorities: learning: good | WLB: concerning
- You are the one who decides.

## Warning signs
- [Critical] according to source [1], overtime is not paid — team unknown — touches priority: yes — [1] review platform, 2026-08-10 — suspected

## Questions to ask the recruiter
1. How is overtime recorded and paid in this team?
```

The five recommendation labels:

| Label | Meaning |
|---|---|
| Go ahead | No open Critical or High signal, no unmitigated Warning on your priorities, enough evidence, and both culture and engineering score 4 or higher |
| Continue but clarify first | Something needs an answer first, such as a suspected Critical from one source or a mixed culture score |
| Think carefully | A substantial concern, such as a confirmed Critical limited to another or an unknown team, a suspected Critical from 2 or more independent sources or a verified High signal that is not mitigated. A confirmed Critical in another or an unknown team gives this label even when evidence is thin, but then there is no overall score |
| Not recommended | A confirmed Critical that is company-wide or in the role's team, no business registration or a closed company, or a confirmed request for candidates to pay money. A job post or offer that makes paying a condition of hiring is also labelled on its own; if its issuer is not verified, the label covers that post or offer only, not the company |
| Not enough basis | Evidence covers less than 50% of the weighted criteria, or overall confidence is Low, and no confirmed Critical decides the label |

The full conditions and their order are in [scoring.md](company-review/references/scoring.md).

## Usage

Give Claude three things:

- the company name (with its website if available);
- the tax code (MST) or full legal entity name, if you have it;
- the job description (link or text).

If the company name or the job description is missing, the skill asks for it before researching. Without a tax code, the skill looks for the legal entity itself and asks you to confirm it in one line before going on; if it finds none, or more than one, it asks you for the tax code. It also asks whether you want a quick or thorough review if you have not said.

An example with all three (the company and link are placeholders):

> Review công ty Example Technology giúp mình. MST 0000000001, JD: https://example.com/jobs/frontend, chế độ kỹ.

Shorter prompts work too; the skill then asks for what is missing:

- "Mình có offer của X, có nên nhận không?" (with the offer attached)
- "Should I join X?"

## Installation

**Claude Code**, for all projects:

```bash
git clone https://github.com/DeathHunterX/workplace-intelligence.git
mkdir -p ~/.claude/skills
cp -r workplace-intelligence/company-review ~/.claude/skills/
```

To install for one project only, copy the folder into `.claude/skills/` inside that project instead.

**Claude.ai:** zip the `company-review/` folder and upload it where you manage skills.

**Codex CLI:** copy the folder into `~/.agents/skills/` for all projects, or into `.agents/skills/` inside a repository ([OpenAI's skills guide](https://learn.chatgpt.com/docs/build-skills?surface=cli)). Recent Codex CLI versions do not list skill descriptions up front, so name the skill (`company-review`) in your request.
To have Codex CLI list skill descriptions up front again, set `omit_skill_descriptions = false` under `[features]` in `~/.codex/config.toml` and restart Codex, as the same guide says.

**Other agents that load Agent Skills** (for example OpenCode or goose): put the `company-review/` folder where that agent looks for skills, as its documentation says.

The skill has been tested in Claude Code, loading it by path:

| Model | What was run | Record |
|---|---|---|
| `claude-opus-5-5` | The cases in `evals/cases.md` (the Claude.ai case emulated in Claude Code only) | [2026-12-22](evals/results/2026-12-22-phase5.md) |
| `claude-opus-5-5` | Model suite: MS-01 to MS-12 and MS-14 to MS-16 | [2026-12-23](evals/results/2026-12-23-model-suite-opus.md) |
| `claude-opus-5-6` and a second Claude model (model B in the record) | Model suite: MS-02, 03, 11, 17, 21 and 23 | [2026-12-29](evals/results/2026-12-29-model-suite-three-fixes.md) |
| Model B | Model suite: MS-01 to MS-22, before the three fixes of that day | [2026-12-29, 22 cases](evals/results/2026-12-29-model-suite-22-cases.md) |

In the model-suite runs each case was run once per commit tested. The 2026-12-29 runs were not fully blind: the agents could see project notes, and in the 22-case run also the scripted answers before asking. The earlier records do not say whether theirs were. In the 22-case run MS-17 failed one judged check (it researched the company before asking for the lookup result, as MS-21 also did; changed afterwards) and the script check failed MS-11 to MS-14 on wording. MS-13, 18, 19, 20 and 22 have a recorded run on model B only. [evals/model-suite/](evals/model-suite/README.md) holds these fixed, fictional cases for comparing models.

**Not tested yet:** Claude.ai, models and agents outside Claude, and Claude picking up the skill on its own (automatic triggering).

## Inputs

| Input | Required |
|---|---|
| Company name (with website if available) | Yes |
| Tax code (MST) or full legal entity name | Yes, but the skill can find it and ask you to confirm |
| Job description (link or text) | Yes |
| Offer letter / contract terms | No |
| Position, level, location | No |
| Personal priorities (learning, WLB, salary, remote) | No |
| CV (text, Markdown, PDF or DOCX) | No |
| Mode: quick or thorough | No |

For sources that require sign-in (LinkedIn, Glassdoor, Facebook groups), view them yourself and paste the content in; the skill never signs in.

The skill looks things up first and asks you only when a lookup fails, for example when the tax office's lookup page shows a CAPTCHA. It asks at most 3 questions per round (2 rounds in thorough mode, 1 in quick mode), only for basic items you can look up or already have, in this order: (1) the legal entity: tax code or legal name, the official lookup result, the entity that signs the contract; (2) the role's team and your offer: level, location, team, offer terms, the email domain the offer came from, asked in the first round whenever the offer shows a worrying clause; (3) the rest: your own interview, a recruiter's written answer, content behind a sign-in. Whatever you give is marked as provided by you; a pasted lookup result counts as Medium confidence unless another source states the same status. If it says the company stopped operating, the report is "Not recommended", marked as provided by you and not cross-checked; if the company still hires, the skill also says so and asks which tax code your offer names, and an offer under another tax code is assessed as that entity. A temporary suspension is not "stopped": it gives "Not enough basis" until you check its dates. What you cannot give is marked "Not enough basis": if the operating status stays unchecked, the whole report is "Not enough basis". Other people's reviews retold, market pay, a Critical risk and a verbal promise from a recruiter are never taken from your word alone.

Your CV is used only for the review you ask for. The skill never puts it into a public web search, never sends it on its own to a website, API, connector or other third-party service, and never saves it without your consent. Like everything you share in the conversation, it is processed by the Claude service you use.

## Scope (v1)

- Technology/IT companies operating in Vietnam (domestic, FDI, branches of foreign companies).
- Three moments of use: before applying, before an interview, and when holding an offer.

Not supported yet: other industries, and international companies hiring remotely. For these:

- The skill says so and asks before running a limited review.
- The limited review covers warning signs, a legal entity check (with a Vietnamese tax code), JD comparison and questions to ask.
- It gives no score or recommendation.
- If a job post or offer makes paying a condition of hiring, the report still opens with a warning not to pay.
- It is not a full assessment and cannot be compared directly with an in-scope review.

## Runtime requirements

| Runtime | What the skill needs |
|---|---|
| Claude Code | Web search and web fetch available in the session |
| Claude.ai | Code execution turned on (needed for any skill) and web search turned on |
| Claude API | Not supported: the API has no network access, so the skill cannot research |
| Other agents that load Agent Skills (Codex CLI and similar) | Web search and web fetch turned on in the agent, and `python3` installed |

The scripts in `company-review/scripts/` (scoring, review clusters, save checks) need Python 3, standard library only. Claude.ai's code execution provides it; in Claude Code, `python3` must be installed.

If the scoring script cannot run, the skill gives no score of any kind. Warning signs still come first, and "Not recommended" still applies to a confirmed Critical that is company-wide or in the role's team, to a company with no business registration, and to a confirmed request to pay. A confirmed Critical in another team, or in a team the evidence does not name, still gets "Think carefully". Otherwise the report has no recommendation label.

Without web search the skill writes no review. Before it stops, it lists the signs in the material you pasted, marked unverified, with no score and no label: "Do not pay" comes first when a post or offer asks you to pay, text aimed at AI tools is flagged and not followed, and it says the legal entity was not looked up. When you do not choose quick or thorough, it runs thorough and says so.

The skill answers in chat. It saves files only when you ask, and only after you approve the exact list of files: it never overwrites or deletes a file and never writes outside the folder you chose. Saving to your own folders or Obsidian vault works in Claude Code; in Claude.ai the skill gives you files to download instead.

## Limitations

- Uses public data only; never bypasses CAPTCHAs or signs in on the user's behalf.
- Does not name individual employees (except leaders in their public role) and does not guess who wrote an anonymous review.
- Not legal advice; the offer review only points out clauses worth asking about.
- Not tested yet: Claude.ai, models and agents outside Claude, and automatic skill triggering.
- Stability across repeated runs has not been measured.

## Structure

```
workplace-intelligence/
├── .github/            # CI: tests, skill check and Ruff
├── company-review/     # the skill (SKILL.md is the entry point)
│   ├── references/     # criteria, sources and scoring rules
│   ├── scripts/        # scoring, review clusters, save checks
│   └── assets/         # report and note templates
├── evals/              # sample cases and recorded validation runs
├── scripts/            # maintainer check of the skill format
└── tests/              # unit tests
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). To report a security issue, follow [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
