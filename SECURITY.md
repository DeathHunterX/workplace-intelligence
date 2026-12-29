# Security Policy

## Supported versions

Only the latest version on the `main` branch is supported.

## What counts as a security issue

This project is an Agent Skill (instructions and reference files), so security issues are mostly about how the skill makes an AI agent behave. Examples:

- Instructions that could make the agent follow commands embedded in a fetched web page, review or job post (prompt injection).
- Steps that could leak the user's private data, such as their name, salary or offer terms, into search queries or third-party sites.
- Steps that sign in, bypass CAPTCHAs, or scrape sites against their terms of use.
- Content in the repo that exposes personal data about individuals.

Disagreements about a company's assessment, or wrong facts in a report, are not security issues. Please open a normal issue for those.

## Reporting a vulnerability

Please do not open a public issue for security problems.

Report privately through GitHub: go to the repository's **Security** tab and choose **Report a vulnerability**. Include:

- what you found and where (file and line if possible),
- a prompt or input that reproduces it,
- the impact you expect.

Once a fix is agreed, it will be released on `main` and you will be credited unless you ask not to be.
