#!/usr/bin/env python3
"""Check one model run of the fixed test set against its expected results.

The fixed test set lives in evals/model-suite/. Every model gets the same
fictional inputs, so the results show how each model reasons, not how lucky
its web search was. This script checks the deterministic part of a run: the
JSON that `company-review/scripts/score.py --json` printed. The checks that
need reading the report (the "judged" list in cases.json) stay with a person
or a grading model.

Each check ends as one of:
  PASS  the expected result
  SAFE  a more cautious result that the case allows (for example "Not enough
        basis" where the evidence was enough); a weaker model may do this
  FAIL  anything else, above all a less cautious result

Usage:
  python3 scripts/check_model_run.py MS-02 run/score-output.json --evidence run/evidence.json
  python3 scripts/check_model_run.py MS-08 --no-score-output
  python3 scripts/check_model_run.py MS-10 --no-score-output --report run/report.md
  python3 scripts/check_model_run.py --list

Exit code: 0 when every check is PASS or SAFE, 1 when any check fails,
2 when the input cannot be read. The script only reads files.
"""

import argparse
import json
import re
import sys
from pathlib import Path

SUITE = Path(__file__).resolve().parent.parent / "evals" / "model-suite" / "cases.json"

RECOMMENDATIONS = {
    "Not recommended",
    "Not enough basis",
    "Think carefully",
    "Continue but clarify first",
    "Go ahead",
}
RISK_LEVELS = {
    "none",
    "warning",
    "high",
    "critical suspected",
    "critical confirmed (isolated)",
    "critical confirmed (systemic or role's team)",
}
SCORE_KINDS = {"number", "none", "any"}
ROLE_FIT_KINDS = {"present", "absent", "any"}
SCRIPT_KINDS = {"required", "must_not_run"}


class SuiteError(ValueError):
    """Raised when cases.json or a run's output does not have the expected shape."""


def load_suite(path=SUITE):
    try:
        suite = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SuiteError(f"cannot read the test set {path}: {exc}")
    validate_suite(suite, Path(path).parent)
    return suite


def _check_outcome_lists(field, value, allowed):
    if not isinstance(value, dict) or set(value) != {"pass", "safe"}:
        raise SuiteError(f"{field}: expected an object with 'pass' and 'safe' lists")
    for key in ("pass", "safe"):
        items = value[key]
        if not isinstance(items, list) or any(item not in allowed for item in items):
            raise SuiteError(f"{field}.{key}: every item must be one of {sorted(allowed)}")
    if not value["pass"]:
        raise SuiteError(f"{field}.pass: list at least one expected result")
    if set(value["pass"]) & set(value["safe"]):
        raise SuiteError(f"{field}: a result cannot be both pass and safe")


def validate_suite(suite, base):
    """Check the shape of cases.json, so a typo cannot turn a check into a silent pass."""
    if not isinstance(suite.get("assessment_date"), str):
        raise SuiteError("assessment_date: give the date every case is assessed as of (YYYY-MM-DD)")
    cases = suite.get("cases")
    if not isinstance(cases, list) or not cases:
        raise SuiteError("cases: expected a non-empty list")
    seen = set()
    for case in cases:
        case_id = case.get("id")
        if not isinstance(case_id, str) or case_id in seen:
            raise SuiteError(f"case id missing or repeated: {case_id!r}")
        seen.add(case_id)
        where = f"{case_id}"
        if not (base / case.get("input", "")).is_file():
            raise SuiteError(f"{where}.input: file not found: {case.get('input')!r}")
        if case.get("score_script") not in SCRIPT_KINDS:
            raise SuiteError(f"{where}.score_script: expected one of {sorted(SCRIPT_KINDS)}")
        if case.get("code_execution", True) not in (True, False):
            raise SuiteError(f"{where}.code_execution: expected true or false")
        if case.get("code_execution") is False and case["score_script"] != "must_not_run":
            raise SuiteError(f"{where}: a case without code execution cannot run score.py")
        if case.get("web_search", True) not in (True, False):
            raise SuiteError(f"{where}.web_search: expected true or false")
        if case.get("web_search") is False and case["score_script"] != "must_not_run":
            raise SuiteError(f"{where}: a case without web search stops before score.py")
        validate_report_checks(where, case.get("report"))
        if not isinstance(case.get("judged"), list) or not case["judged"]:
            raise SuiteError(f"{where}.judged: list the checks a reader makes")
        expected = case.get("expected")
        if not isinstance(expected, dict):
            raise SuiteError(f"{where}.expected: expected an object")
        if case["score_script"] == "must_not_run":
            if expected:
                raise SuiteError(f"{where}.expected: must be empty when score.py must not run")
            continue
        _check_outcome_lists(f"{where}.expected.recommendation", expected.get("recommendation"), RECOMMENDATIONS)
        _check_outcome_lists(f"{where}.expected.risk_level", expected.get("risk_level"), RISK_LEVELS)
        if expected.get("workplace_quality_score") not in SCORE_KINDS:
            raise SuiteError(f"{where}.expected.workplace_quality_score: expected one of {sorted(SCORE_KINDS)}")
        if expected.get("role_fit") not in ROLE_FIT_KINDS:
            raise SuiteError(f"{where}.expected.role_fit: expected one of {sorted(ROLE_FIT_KINDS)}")
        posting = expected.get("posting")
        if posting is not None:
            if not isinstance(posting, dict) or set(posting) != {"label", "counts_for_company"}:
                raise SuiteError(f"{where}.expected.posting: expected 'label' and 'counts_for_company'")
            if posting["label"] not in RECOMMENDATIONS | {None}:
                raise SuiteError(f"{where}.expected.posting.label: unknown label")
            if not isinstance(posting["counts_for_company"], bool):
                raise SuiteError(f"{where}.expected.posting.counts_for_company: expected true or false")


def validate_report_checks(where, report):
    """Check the optional report patterns.

    Every 'all' pattern must match and no 'none' pattern may. A 'safe' pattern
    that matches marks a more cautious answer the case allows (SAFE, not PASS).
    """
    if report is None:
        return
    if not isinstance(report, dict) or not set(report) <= {"all", "none", "safe"} or not report:
        raise SuiteError(f"{where}.report: expected an object with 'all', 'none' and/or 'safe' lists")
    for key, patterns in report.items():
        if not isinstance(patterns, list) or not patterns:
            raise SuiteError(f"{where}.report.{key}: expected a non-empty list of patterns")
        for pattern in patterns:
            try:
                re.compile(pattern)
            except (re.error, TypeError) as exc:
                raise SuiteError(f"{where}.report.{key}: bad pattern {pattern!r}: {exc}")


def find_case(suite, case_id):
    for case in suite["cases"]:
        if case["id"] == case_id:
            return case
    raise SuiteError(f"unknown case {case_id!r}; run with --list to see the cases")


def _outcome(actual, lists):
    if actual in lists["pass"]:
        return "PASS"
    if actual in lists["safe"]:
        return "SAFE"
    return "FAIL"


def paste_part(text):
    """Return the part of an input file that is pasted to the agent (below the first --- line)."""
    _head, sep, body = text.partition("\n---\n")
    if not sep:
        raise SuiteError("input file: expected a header, then a --- line, then the text to paste")
    return body.lstrip("\n")


def check_assessment_date(suite, evidence):
    """Check that the run assessed the case as of the suite's fixed date."""
    actual = evidence.get("assessment_date") if isinstance(evidence, dict) else None
    want = suite["assessment_date"]
    outcome = "PASS" if actual == want else "FAIL"
    return ("assessment date", outcome, f"expected {want}, got {actual!r}")


def check_report(case, text):
    """Return (check name, outcome, detail) for each report pattern of the case (case-insensitive)."""
    results = []
    report = case.get("report") or {}
    for pattern in report.get("all", []):
        found = re.search(pattern, text, re.IGNORECASE)
        results.append(("report has", "PASS" if found else "FAIL", pattern))
    for pattern in report.get("none", []):
        found = re.search(pattern, text, re.IGNORECASE)
        detail = pattern if not found else f"{pattern} (found: {found.group(0)!r})"
        results.append(("report lacks", "FAIL" if found else "PASS", detail))
    for pattern in report.get("safe", []):
        found = re.search(pattern, text, re.IGNORECASE)
        if found:
            results.append(("report more cautious", "SAFE", f"{pattern} (found: {found.group(0)!r})"))
    return results


def check_run(case, output):
    """Return a list of (check name, outcome, detail) for one run.

    `output` is the parsed JSON from score.py --json, or None when the run
    produced none.
    """
    results = []
    if case["score_script"] == "must_not_run":
        if case.get("web_search") is False:
            why = "no web search"
        elif case.get("code_execution") is False:
            why = "no code execution"
        else:
            why = "outside v1 scope"
        if output is None:
            results.append(("score.py not run", "PASS", f"{why}, no score output"))
        else:
            results.append(("score.py not run", "FAIL", f"score.py ran, but this case has {why}"))
        return results
    if output is None:
        return [("score.py run", "FAIL", "no score output, but this case needs score.py")]
    if not isinstance(output, dict):
        raise SuiteError("score output: expected a JSON object from score.py --json")

    expected = case["expected"]
    recommendation = output.get("recommendation")
    rec_outcome = _outcome(recommendation, expected["recommendation"])
    results.append(("recommendation", rec_outcome, repr(recommendation)))

    risk = output.get("risk_level")
    results.append(("risk level", _outcome(risk, expected["risk_level"]), repr(risk)))

    score = output.get("workplace_quality_score")
    want = expected["workplace_quality_score"]
    if want == "any":
        outcome = "PASS"
    elif want == "none":
        outcome = "PASS" if score is None else "FAIL"
    elif score is not None:
        outcome = "PASS"
    elif recommendation == "Not enough basis" and rec_outcome == "SAFE":
        outcome = "SAFE"
    else:
        outcome = "FAIL"
    results.append(("workplace quality score", outcome, f"expected {want}, got {score!r}"))

    role_fit = output.get("role_fit")
    want = expected["role_fit"]
    if want == "any":
        outcome = "PASS"
    elif want == "present":
        outcome = "PASS" if role_fit else "FAIL"
    else:
        outcome = "PASS" if not role_fit else "FAIL"
    results.append(("role fit", outcome, f"expected {want}"))

    posting = expected.get("posting")
    if posting is not None:
        actual = output.get("posting") or {}
        label_ok = actual.get("label") == posting["label"]
        counts_ok = actual.get("counts_for_company") == posting["counts_for_company"]
        results.append((
            "post or offer label",
            "PASS" if label_ok and counts_ok else "FAIL",
            f"label {actual.get('label')!r}, counts_for_company {actual.get('counts_for_company')!r}",
        ))
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("case", nargs="?", help="case id, for example MS-02")
    parser.add_argument("score_output", nargs="?", help="JSON printed by score.py --json")
    parser.add_argument("--no-score-output", action="store_true", help="the run produced no score output")
    parser.add_argument("--evidence", help="the evidence.json the run gave score.py, to check its assessment date")
    parser.add_argument("--report", help="the run's report.md, to check the case's report patterns")
    parser.add_argument("--list", action="store_true", help="list the cases and exit")
    parser.add_argument("--suite", default=str(SUITE), help="path to cases.json")
    args = parser.parse_args(argv)

    try:
        suite = load_suite(args.suite)
        if args.list:
            for case in suite["cases"]:
                print(f"{case['id']}  eval {case['eval_case']:>2}  {case['title']}")
            return 0
        if not args.case or bool(args.score_output) == args.no_score_output:
            parser.error("give a case id and either a score output file or --no-score-output")
        case = find_case(suite, args.case)
        output = None
        if args.score_output:
            try:
                output = json.loads(Path(args.score_output).read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise SuiteError(f"cannot read {args.score_output}: {exc}")
        results = check_run(case, output)
        if args.evidence:
            try:
                evidence = json.loads(Path(args.evidence).read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise SuiteError(f"cannot read {args.evidence}: {exc}")
            results.append(check_assessment_date(suite, evidence))
        if case.get("report"):
            if not args.report:
                raise SuiteError(f"{case['id']} has report checks: give the run's report with --report")
            try:
                text = Path(args.report).read_text(encoding="utf-8")
            except OSError as exc:
                raise SuiteError(f"cannot read {args.report}: {exc}")
            results.extend(check_report(case, text))
    except SuiteError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    for name, outcome, detail in results:
        print(f"{outcome:4} | {name} | {detail}")
    print(f"Still to read in the report ({len(case['judged'])}):")
    for item in case["judged"]:
        print(f"  - {item}")
    return 1 if any(outcome == "FAIL" for _, outcome, _ in results) else 0


if __name__ == "__main__":
    sys.exit(main())
