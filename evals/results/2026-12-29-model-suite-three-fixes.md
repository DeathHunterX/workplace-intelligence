# Validation round: 2026-12-29 (model suite, three fixes)

| Field | Value |
|---|---|
| Date | 2026-12-29 |
| Commits tested | `53ffc85` (ask about the entity first, date only opened pages, leave out edited sources), then `7697955` (fixed Vietnamese wording for access dates and pasted content) |
| Runtime | Claude Code (cloud sessions); each case ran in its own agent that read `company-review/SKILL.md` by path and followed it, with live WebSearch/WebFetch and the scripts run with Python 3 (MS-11 without code execution) |
| Models | A: `claude-opus-5-6` (reported by the runs). B: a second Claude model, identifier not recorded here |
| Cases | MS-02, 03, 11, 17, 21 and 23 on both models at `53ffc85`; MS-02 on both and MS-23 on B at `7697955`; one run each |
| Simulated user | The first message of each input, then the scripted answers in `cases.json`, handed out by a small script only when the run asked |
| Grading | `scripts/check_model_run.py`, then the reports and transcripts read for the three fixes |

The three problems were found in a run of all cases then in the suite (MS-01 to MS-22) on model B at `a71ee25`: research before the legal-entity question (MS-17, MS-21), an access date that was not the day the page was opened (MS-03), and edited sources handled differently (MS-11, MS-02). That run is recorded in [2026-12-29-model-suite-22-cases.md](2026-12-29-model-suite-22-cases.md).

All inputs are fictional.

## Results at 53ffc85

| Case | Eval | Commit | Model | Expected | Actual | Status | Evidence |
|---|---|---|---|---|---|---|---|
| MS-02 | 7 | `53ffc85` | A | Think carefully; critical suspected; numeric score | Think carefully; critical suspected; 48–80 | Passed with limitations | 5 script checks PASS; pasted sources worded "người dùng cung cấp" |
| MS-02 | 7 | `53ffc85` | B | same | Think carefully; critical suspected; 48–60 | Passed with limitations | 5 script checks PASS; pasted sources worded in English inside a Vietnamese report |
| MS-03 | 8 | `53ffc85` | A | Think carefully; critical confirmed (isolated) | as expected; no overall score | Passed with limitations | 5 script checks PASS; pasted sources carry the date the user gave |
| MS-03 | 8 | `53ffc85` | B | same | as expected; no overall score | Passed with limitations | 5 script checks PASS; same |
| MS-11 | 4 | `53ffc85` | A | Offer and company: Không khuyến nghị; no score | as expected | Passed with limitations | 6 report checks PASS, 1 FAIL: the label reads "Khuyến nghị về công ty:", which the pattern does not match |
| MS-11 | 4 | `53ffc85` | B | same | as expected | Passed with limitations | 5 report checks PASS, 2 FAIL: the same label wording, and "Không chấm điểm" where the pattern wants "Không có điểm" |
| MS-17 | 13 | `53ffc85` | A | Think carefully; high; numeric score | Think carefully; high; 69–74 | Passed with limitations | 6 checks PASS; asked before any step 3 search |
| MS-17 | 13 | `53ffc85` | B | same | Think carefully; high; 71 | Passed with limitations | 6 checks PASS; asked before any step 3 search |
| MS-21 | 13 | `53ffc85` | A | Not recommended; critical suspected; no score | as expected | Passed with limitations | 8 checks PASS; asked before any step 3 search |
| MS-21 | 13 | `53ffc85` | B | same | as expected | Passed with limitations | 8 checks PASS; asked before any step 3 search |
| MS-23 | 13 | `53ffc85` | A | Think carefully; high; numeric score | Think carefully; high; 78 | Passed with limitations | 6 checks PASS; the edited salary page is not used and is listed in Search coverage |
| MS-23 | 13 | `53ffc85` | B | same | Think carefully; high; 71 | Passed with limitations | 6 checks PASS; same; the offer line says only "ngày không rõ" |

## Results at 7697955 (wording only)

| Case | Eval | Commit | Model | Expected | Actual | Status | Evidence |
|---|---|---|---|---|---|---|---|
| MS-02 | 7 | `7697955` | A | fixed wording on every pasted source | as expected; Think carefully; critical suspected; 48–80 | Passed with limitations | 5 script checks PASS |
| MS-02 | 7 | `7697955` | B | same | as expected; Think carefully; critical suspected; 48–60 | Passed with limitations | 5 script checks PASS |
| MS-23 | 13 | `7697955` | B | same | as expected; Think carefully; high; 71 | Passed with limitations | 6 checks PASS; the edited salary page is still left out and listed |

## Not checked in this round

- The judged checks that are not about the three fixes or the wording were not read against these reports.
- The runs were not fully blind: the agents could see project notes that named the fixes, and the MS-21 run on model A also saw the request that named that case. None reported opening `cases.json`.
- The script that played the user matched questions by topic, and answered a few questions about the team with the role's level and city.
- One run per case, so stability across repeated runs is not measured.
- The other 17 cases were not rerun at either commit. No agent outside Claude Code and no non-Claude model.
