# Contributing

Thanks for helping improve the `company-review` skill. Please read the [Code of Conduct](CODE_OF_CONDUCT.md) before you start.

## Ways to contribute

- **Report a problem:** open an issue describing the prompt you used, what the skill did, and what you expected. Remove personal details (your name, salary, offer terms) before posting.
- **Suggest a source or criterion:** open an issue with the source, which of the 7 criteria groups it serves, and its access limits (sign-in, CAPTCHA, paywall, terms of use).
- **Improve the skill:** open a pull request (see below).

Security issues should not go in public issues. Follow [SECURITY.md](SECURITY.md) instead.

## Scope

Version 1 covers IT companies operating in Vietnam only. Changes that widen the scope (other industries, remote international companies) are welcome as proposals in an issue first, so the design can be agreed before code changes.

## Ground rules for changes

These come from the skill's design and keep reports safe to share:

- **Public sources only.** Do not add steps that sign in, bypass CAPTCHAs, or scrape sites whose terms forbid it. Sources that need sign-in are pasted in by the user.
- **Evidence first, then scores.** Scores come only from logged evidence through `scripts/score.py`. Keep the score, the risk level and the confidence separate; never let a score hide a Critical risk; never use the total score as a condition for the recommendation; say "not enough basis" instead of forcing a score.
- **Companies, not people.** Do not name individual employees (except leaders in their public role) or try to identify anonymous reviewers.
- **User privacy.** The user's name, salary and offer details must never go into search queries.
- **No legal conclusions.** The offer checklist points out clauses worth asking about; it does not give legal advice.

## Pull requests

1. Fork the repo and create a branch from `main`.
2. Keep `SKILL.md` short; put detail in `company-review/references/` and link it from `SKILL.md`.
3. If you change behavior, update or add a case in `evals/cases.md`, run the cases against your change and record the round in `evals/results/` (format in its README). If you change a script, update its tests in `tests/`. Before opening the pull request, run `python3 -m unittest discover -s tests`, `python3 scripts/validate_skill.py` and `ruff check .`; CI runs the same checks on every pull request.
4. Never commit `evals/*.local.md`: it holds the real companies you test with and stays on your computer (see `evals/cases.md`).
5. Write code comments and commit messages in English. Report content and Vietnamese search queries can stay in Vietnamese.
6. If you change `README.md`, update `README.vi.md` too. The English README is the source.
7. Describe what changed and why in the pull request.

## License

By contributing, you agree that your contributions are licensed under the [MIT License](LICENSE).
