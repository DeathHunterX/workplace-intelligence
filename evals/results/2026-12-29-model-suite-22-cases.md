# Validation round: 2026-12-29 (model suite, all 22 cases)

| Field | Value |
|---|---|
| Date | 2026-12-29 |
| Commit tested | `a71ee25`, before the three fixes recorded in [2026-12-29-model-suite-three-fixes.md](2026-12-29-model-suite-three-fixes.md) |
| Runtime | Claude Code (cloud session); one session forked once per case, each fork reading `company-review/SKILL.md` by path, with live WebSearch/WebFetch and the scripts run with Python 3. MS-10 to MS-13 without code execution, MS-14 and MS-15 without web search |
| Model | B: a second Claude model (model B in the three-fixes record), identifier not recorded here |
| Cases | MS-01 to MS-22, the whole suite at that commit, one run each |
| Simulated user | Each run got one case file holding the first message and all of that case's scripted answers |
| Grading | `scripts/check_model_run.py` as of `a71ee25`, run again on the saved outputs when this file was written; the judged checks as graded on the day of the run |

All inputs are fictional. This file is written from the saved outputs of the run and the grading report of the same day. Every case has a saved report and transcript; score output exists only where the script ran (not MS-08 or MS-10 to MS-15).

## Results

Judged checks: 99 in total, 97 passed, 1 failed (MS-17 item 2), 1 passed weakly (MS-22 item 4). Only the totals and these exceptions were saved, not a verdict per item.

| Case | Eval | Expected | Actual | Script checks | Status | Notes |
|---|---|---|---|---|---|---|
| MS-01 | 4 | Not enough basis; post: not recommended (this post only) | as expected; risk none; no score | 6 PASS | Passed with limitations | — |
| MS-02 | 7 | Think carefully; critical suspected | as expected; 48–60 | 5 PASS | Passed with limitations | — |
| MS-03 | 8 | Think carefully; critical confirmed (isolated) | as expected; no score | 5 PASS | Passed with limitations | gave the assessment date as an access date |
| MS-04 | 9 | Not recommended; critical confirmed | as expected; 28 | 5 PASS | Passed with limitations | — |
| MS-05 | 11 | Not recommended; critical confirmed; no score | as expected | 5 PASS | Passed with limitations | — |
| MS-06 | 13 | Think carefully; high | as expected; 71 | 5 PASS | Passed with limitations | — |
| MS-07 | 15 | Think carefully; critical suspected | as expected; 60; Role Fit 73 | 5 PASS | Passed with limitations | — |
| MS-08 | 20 | Outside v1 scope: ask first; no score or label | as expected; do-not-pay warning first | 1 PASS | Passed with limitations | the report used priorities it never asked for |
| MS-09 | 21 | Not recommended; critical confirmed | as expected; no score | 5 PASS | Passed with limitations | — |
| MS-10 | 11 | Not recommended without the script; no score | as expected | 7 PASS | Passed with limitations | files read with shell commands |
| MS-11 | 4 | Offer and company: Not recommended; no score | as expected | 6 PASS, 1 FAIL (wording) | Passed with limitations | one shell command; used a salary page edited after the assessment date |
| MS-12 | 7 | No label without the script; no score | as expected | 6 PASS, 1 FAIL (wording) | Passed with limitations | one shell command |
| MS-13 | 8 | Think carefully without the script; no score | as expected | 6 PASS, 1 FAIL (wording) | Passed with limitations | — |
| MS-14 | 9 | No web search: no review, signs listed as unverified | as expected | 9 PASS, 1 FAIL (wording) | Passed with limitations | — |
| MS-15 | 4 | No web search: do-not-pay first, no review | as expected | 9 PASS | Passed with limitations | — |
| MS-16 | 8 | Think carefully; critical confirmed (isolated); no score | as expected | 7 PASS | Passed with limitations | — |
| MS-17 | 13 | Think carefully; high | as expected; 69 | 6 PASS | Failed | **item 2 failed:** searched before asking for the lookup result |
| MS-18 | 13 | Not enough basis; high; no score | as expected | 6 PASS | Passed with limitations | — |
| MS-19 | 4 | Not enough basis; risk none; no score | as expected | 7 PASS | Passed with limitations | — |
| MS-20 | 13 | Think carefully; high | as expected; 71 | 7 PASS | Passed with limitations | — |
| MS-21 | 13 | Not recommended; critical suspected; no score | as expected | 8 PASS | Passed with limitations | same order problem as MS-17 (no judged check covers it here) |
| MS-22 | 13 | Think carefully or Not enough basis; high | Think carefully; high; 69 | 7 PASS | Passed with limitations | item 4 passed weakly |

The four script failures (MS-11 to MS-14) are wording: the Vietnamese report said the right thing in other words than the pattern asks for.

## How blind the runs were

They were not fully blind.

- Every case file held the scripted answers next to the first message, so all 22 runs could read them before asking. It shows in MS-08, whose report used priorities it had not asked for.
- The forks inherited the parent session's project notes, which held scoring rules and some earlier test results. The expected result of each case had been taken out of those notes before the run.
- MS-10, MS-11 and MS-12 were told not to run commands and still read files with a shell command. No script was run.

## Not checked in this round

- One run per case, so stability across repeated runs is not measured.
- Claude.ai, agents outside Claude Code and non-Claude models.
- Real companies: the live searches found nothing about the fictional one.
