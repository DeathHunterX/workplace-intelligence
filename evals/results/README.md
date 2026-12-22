# Validation results

Each file here records one validation round of the skill: real runs of the cases in `evals/cases.md` and of the original audit scenarios.

- File name: `<date>-<round>.md`.
- Every row records the date, the commit tested, the runtime, the model, the case or scenario ID, the expected and actual result, a status, the evidence and what was not checked.
- Statuses: **Passed**, **Passed with limitations**, **Failed**, **Not tested**.
- Company lines stay as descriptions. Runs on real companies are kept outside the repository, in `evals/*.local.md` on the tester's computer (git ignores these files) or in a private folder. Never add real company names, review text about a real company, or a user's offer, salary or CV to these files.
- Passing tests and CI does not mean the skill was validated in practice; these files are where real runs are recorded.
