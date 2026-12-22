# workplace-intelligence

**English** | [Tiếng Việt](README.vi.md)

A Claude skill that reviews an IT company in Vietnam before you apply, interview or accept an offer. It produces a sourced report that separates what has been verified from what is only rumour, lists warning signs, and suggests questions to ask the recruiter.

The skill scores the workplace from logged evidence, keeps the score, the risk level and the confidence of its conclusion separate, and never lets a score hide a serious risk. When the evidence is too thin it says "not enough basis" instead of forcing a score. You decide.

## Scope (v1)

- Technology/IT companies operating in Vietnam (domestic, FDI, branches of foreign companies).
- Three moments of use: before applying, before an interview, and when holding an offer.
- Not supported yet: other industries, international companies hiring remotely. For these, the skill says so and asks before running a limited review (warning signs, legal entity check, JD comparison, questions to ask) with no score or recommendation; it is not a full assessment and cannot be compared directly with an in-scope review.

## Inputs

| Input | Required |
|---|---|
| Company name (with website if available) | Yes |
| Tax code (MST) or full legal entity name | Yes |
| Job description (link or text) | Yes |
| Offer letter / contract terms | No |
| Position, level, location | No |
| Personal priorities (learning, WLB, salary, remote) | No |
| CV (text, Markdown, PDF or DOCX) | No |
| Mode: quick or thorough | No |

For sources that require sign-in (LinkedIn, Glassdoor, Facebook groups), view them yourself and paste the content in; the skill never signs in.

Your CV is used only for the review you ask for. The skill never puts it into a public web search, never sends it on its own to a website, API, connector or other third-party service, and never saves it without your consent. Like everything you share in the conversation, it is processed by the Claude service you use.

## Structure

```
workplace-intelligence/
├── README.md                     # English (source)
├── README.vi.md                  # Vietnamese translation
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

## Installation

- **Claude Code:** copy the `company-review/` folder into `~/.claude/skills/` (for all projects) or into `.claude/skills/` inside a project.
- **Claude.ai:** zip the `company-review/` folder and upload it where you manage skills.

## Runtime requirements

| Runtime | What the skill needs |
|---|---|
| Claude Code | Web search and web fetch available in the session |
| Claude.ai | Code execution turned on (needed for any skill) and web search turned on |
| Claude API | Not supported: the API has no network access, so the skill cannot research |

The scripts in `company-review/scripts/` (scoring, review clusters, save checks) need Python 3, standard library only. Claude.ai's code execution provides it; in Claude Code, `python3` must be installed.

The skill answers in chat. It saves files only when you ask, and only after you approve the exact list of files: it never overwrites or deletes a file and never writes outside the folder you chose. Saving to your own folders or Obsidian vault works in Claude Code; in Claude.ai the skill gives you files to download instead.

## Usage

Ask Claude things like:

- "Review công ty X giúp mình, MST 0123456789, JD ở link này"
- "Mình có offer của X, có nên nhận không?" (with the offer and JD attached)
- "Should I join X?"

## Limitations

- Uses public data only; never bypasses CAPTCHAs or signs in on the user's behalf.
- Does not name individual employees (except leaders in their public role) and does not guess who wrote an anonymous review.
- Not legal advice; the offer review only points out clauses worth asking about.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). To report a security issue, follow [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
