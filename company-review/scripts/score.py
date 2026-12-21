#!/usr/bin/env python3
"""Compute scores, risk level and recommendation for a company review.

Implements the rules in references/scoring.md. Read-only: it reads one JSON
file and prints the result. Standard library only.

Usage:
    python3 scripts/score.py evidence.json [--json]

Input example (all keys shown; "score_range", "group", "team" are optional):

{
  "assessment_date": "2026-12-21",
  "mode": "thorough",
  "registration_found": true,
  "operating": true,
  "role_team_known": true,
  "groups": {
    "1": {"confidence": "High"},
    "2": {"confidence": "Medium", "score": 4},
    "3": {"confidence": "Low"},
    "4": {"confidence": "High", "score": 3},
    "5": {"confidence": "Medium", "score_range": [2, 4]},
    "6": {"confidence": "Medium", "score": 4},
    "7": {"confidence": "High", "score": 4}
  },
  "risks": [
    {"id": "r1", "flag": 3, "status": "confirmed", "scope": "systemic",
     "same_team_as_role": null, "independent_sources": 1,
     "latest_evidence_date": "2026-05-10"}
  ]
}
"""

import argparse
import json
import sys
from datetime import date

# Weights agreed on 2026-12-21. Group 1 (legal) is a gate and has no weight.
WEIGHTS = {"2": 10, "3": 15, "4": 15, "5": 25, "6": 10, "7": 25}
CORE_GROUPS = ("5", "7")  # culture and management, engineering and growth
SCORED_GROUPS = tuple(WEIGHTS)
CONFIDENCE_ORDER = {"Low": 0, "Medium": 1, "High": 2}

# Warning signs 1-6 in references/red-flags.md are Critical; 7-11 are Warning.
CRITICAL_FLAGS = {1, 2, 3, 4, 5, 6}
WARNING_FLAGS = {7, 8, 9, 10, 11}
# Flags about the legal entity itself are always systemic.
ENTITY_LEVEL_FLAGS = {1, 3}
# Flag 11 is about a source, not the company: it never counts in the recommendation.
SOURCE_ONLY_FLAGS = {11}
# Default group for each flag, used to force a group score to 0.
FLAG_GROUP = {2: "6", 3: "4", 4: "4", 5: "5", 6: "4", 8: "3", 9: "6", 10: "4"}

# A Critical is current only if its newest evidence is within this many days (24 months).
CURRENT_EVIDENCE_DAYS = 730

COVERAGE_MIN_FOR_TOTAL = 50
COVERAGE_MIN_FOR_GO_AHEAD = 70
CAP_CONFIRMED_DIRECT = 40
CAP_CONFIRMED_ISOLATED_OTHER = 60

LEVELS = [
    "Not recommended",
    "Not enough basis",
    "Think carefully",
    "Continue but clarify first",
    "Go ahead",
]


class InputError(ValueError):
    """Raised when the evidence file does not follow the expected shape."""


def _parse_date(value, field):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise InputError(f"{field}: expected a YYYY-MM-DD date, got {value!r}")


def _check_score(value, field):
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not 0 <= value <= 5:
        raise InputError(f"{field}: expected a number from 0 to 5, got {value!r}")
    return float(value)


def validate(data):
    """Check the input and return a list of non-fatal notes."""
    notes = []
    if not isinstance(data, dict):
        raise InputError("top level: expected a JSON object")
    _parse_date(data.get("assessment_date"), "assessment_date")
    if data.get("mode", "thorough") not in ("quick", "thorough"):
        raise InputError("mode: expected 'quick' or 'thorough'")
    groups = data.get("groups")
    if not isinstance(groups, dict):
        raise InputError("groups: expected an object keyed by group number")
    for key in ("1",) + SCORED_GROUPS:
        group = groups.get(key)
        if not isinstance(group, dict):
            raise InputError(f"groups.{key}: missing; give at least its confidence")
        if group.get("confidence") not in CONFIDENCE_ORDER:
            raise InputError(f"groups.{key}.confidence: expected High, Medium or Low")
        if key == "1":
            continue
        if "score" in group and "score_range" in group:
            raise InputError(f"groups.{key}: give score or score_range, not both")
        if "score" in group:
            _check_score(group["score"], f"groups.{key}.score")
        if "score_range" in group:
            rng = group["score_range"]
            if not (isinstance(rng, list) and len(rng) == 2):
                raise InputError(f"groups.{key}.score_range: expected [low, high]")
            low = _check_score(rng[0], f"groups.{key}.score_range[0]")
            high = _check_score(rng[1], f"groups.{key}.score_range[1]")
            if low > high:
                raise InputError(f"groups.{key}.score_range: low is above high")
            if group["confidence"] == "High":
                notes.append(f"Group {key}: a score range means an unexplained conflict, so confidence is lowered to Medium.")
        has_score = "score" in group or "score_range" in group
        if group["confidence"] == "Low" and has_score:
            notes.append(f"Group {key}: confidence is Low, so its score is ignored (not enough data).")
    risks = data.get("risks", [])
    if not isinstance(risks, list):
        raise InputError("risks: expected a list")
    for i, risk in enumerate(risks):
        where = f"risks[{i}]"
        if not isinstance(risk, dict):
            raise InputError(f"{where}: expected an object")
        flag = risk.get("flag")
        if flag not in CRITICAL_FLAGS | WARNING_FLAGS:
            raise InputError(f"{where}.flag: expected a warning sign number from 1 to 11")
        if risk.get("status") not in ("confirmed", "suspected"):
            raise InputError(f"{where}.status: expected 'confirmed' or 'suspected'")
        if risk.get("scope") not in ("systemic", "isolated"):
            raise InputError(f"{where}.scope: expected 'systemic' or 'isolated'")
        if risk.get("same_team_as_role") not in (True, False, None):
            raise InputError(f"{where}.same_team_as_role: expected true, false or null")
        sources = risk.get("independent_sources")
        if not isinstance(sources, int) or isinstance(sources, bool) or sources < 1:
            raise InputError(f"{where}.independent_sources: expected a whole number of 1 or more")
        _parse_date(risk.get("latest_evidence_date"), f"{where}.latest_evidence_date")
        if "group" in risk and risk["group"] not in SCORED_GROUPS:
            raise InputError(f"{where}.group: expected a group number from 2 to 7")
    return notes


def classify_risk(risk, assessment_date):
    """Return the effective state of one risk after the 24-month and scope rules."""
    flag = risk["flag"]
    severity = "critical" if flag in CRITICAL_FLAGS else "warning"
    scope = "systemic" if flag in ENTITY_LEVEL_FLAGS else risk["scope"]
    age_days = (assessment_date - date.fromisoformat(risk["latest_evidence_date"])).days
    historical = age_days > CURRENT_EVIDENCE_DAYS
    status = risk["status"]
    if severity == "critical" and historical and status == "confirmed":
        # Historical Critical: suspected, needs re-verification; remediation not verified.
        status = "suspected"
    direct = scope == "systemic" or risk.get("same_team_as_role") is True
    return {
        "id": risk.get("id", f"flag-{flag}"),
        "flag": flag,
        "severity": severity,
        "status": status,
        "scope": scope,
        "historical": historical,
        "direct": direct,
        "independent_sources": risk["independent_sources"],
        "group": risk.get("group", FLAG_GROUP.get(flag)),
        "counts_for_recommendation": flag not in SOURCE_ONLY_FLAGS,
    }


def overall_confidence(groups, mode):
    levels = [CONFIDENCE_ORDER[groups[k]["confidence"]] for k in ("1", "4", "5")]
    result = min(levels)
    low_groups = sum(1 for k in ("1",) + SCORED_GROUPS if groups[k]["confidence"] == "Low")
    if low_groups >= 4 or mode == "quick":
        result = min(result, CONFIDENCE_ORDER["Medium"])
    return {v: k for k, v in CONFIDENCE_ORDER.items()}[result]


def group_scores(groups, risks):
    """Return {group: (low, high) or None} after confidence and Critical rules."""
    forced_zero = {
        r["group"]
        for r in risks
        if r["severity"] == "critical" and r["status"] == "confirmed" and r["direct"] and r["group"]
    }
    result = {}
    for key in SCORED_GROUPS:
        group = groups[key]
        if group["confidence"] == "Low":
            result[key] = None
            continue
        if "score_range" in group:
            low, high = (float(x) for x in group["score_range"])
        elif "score" in group:
            low = high = float(group["score"])
        else:
            result[key] = None
            continue
        if key in forced_zero:
            low = high = 0.0
        result[key] = (low, high)
    return result


def weighted_total(scores):
    scored = {k: v for k, v in scores.items() if v is not None}
    weight_sum = sum(WEIGHTS[k] for k in scored)
    if weight_sum == 0:
        return None
    low = sum(WEIGHTS[k] * v[0] for k, v in scored.items()) / weight_sum / 5 * 100
    high = sum(WEIGHTS[k] * v[1] for k, v in scored.items()) / weight_sum / 5 * 100
    return (round(low), round(high))


def evaluate(data):
    notes = validate(data)
    assessment_date = date.fromisoformat(data["assessment_date"])
    groups = data["groups"]
    mode = data.get("mode", "thorough")
    risks = [classify_risk(r, assessment_date) for r in data.get("risks", [])]

    scores = group_scores(groups, risks)
    coverage = sum(WEIGHTS[k] for k, v in scores.items() if v is not None)
    confidence = overall_confidence(groups, mode)
    if any("score_range" in groups[k] for k in SCORED_GROUPS if scores[k] is not None) and confidence == "High":
        confidence = "Medium"

    entity_ok = data.get("registration_found", True) and data.get("operating", True)
    critical = [r for r in risks if r["severity"] == "critical"]
    confirmed_direct = [r for r in critical if r["status"] == "confirmed" and r["direct"]]
    confirmed_isolated = [r for r in critical if r["status"] == "confirmed" and not r["direct"]]
    suspected_multi = [r for r in critical if r["status"] == "suspected" and r["independent_sources"] >= 2]
    suspected_single = [r for r in critical if r["status"] == "suspected" and r["independent_sources"] < 2]
    warnings = [r for r in risks if r["severity"] == "warning" and r["counts_for_recommendation"]]
    confirmed_pay_to_get_job = [r for r in critical if r["flag"] == 2 and r["status"] == "confirmed"]

    # Total score: never created from a Critical, never when data is not enough.
    total, total_reason, cap = None, None, None
    if not entity_ok:
        total_reason = "No business registration found, or the company stopped operating."
    elif coverage < COVERAGE_MIN_FOR_TOTAL or confidence == "Low":
        total_reason = "Not enough basis for an overall score (coverage below 50% or overall confidence Low)."
    else:
        total = weighted_total(scores)
        if confirmed_direct:
            cap = CAP_CONFIRMED_DIRECT
        elif confirmed_isolated:
            cap = CAP_CONFIRMED_ISOLATED_OTHER
        if cap is not None and total is not None:
            total = (min(total[0], cap), min(total[1], cap))

    if confirmed_direct:
        risk_level = "critical confirmed (systemic or role's team)"
    elif confirmed_isolated:
        risk_level = "critical confirmed (isolated)"
    elif critical:
        risk_level = "critical suspected"
    elif warnings:
        risk_level = "warning"
    else:
        risk_level = "none"

    # Recommendation: ordered conditions; the total score is not used.
    reasons = []
    core = {k: scores[k] for k in CORE_GROUPS}
    if not entity_ok or confirmed_direct or confirmed_pay_to_get_job:
        level = "Not recommended"
        if not entity_ok:
            reasons.append("No business registration found, or the company stopped operating.")
        for r in confirmed_direct:
            reasons.append(f"Confirmed Critical {r['id']} (warning sign {r['flag']}) is {'systemic' if r['scope'] == 'systemic' else 'in the role team'}.")
        for r in confirmed_pay_to_get_job:
            reasons.append(f"Confirmed request for candidates to pay money ({r['id']}).")
    elif coverage < COVERAGE_MIN_FOR_TOTAL or confidence == "Low":
        level = "Not enough basis"
        reasons.append(f"Evidence coverage {coverage}% and overall confidence {confidence}.")
    elif (confirmed_isolated or suspected_multi or len(warnings) >= 2
          or any(v is not None and v[1] <= 2 for v in core.values())):
        level = "Think carefully"
        for r in confirmed_isolated:
            reasons.append(f"Confirmed Critical {r['id']} is isolated in another or unknown team.")
        for r in suspected_multi:
            label = "Historical Critical (remediation not verified)" if r["historical"] else "Suspected Critical"
            reasons.append(f"{label} {r['id']} from {r['independent_sources']} independent sources.")
        if len(warnings) >= 2:
            reasons.append(f"{len(warnings)} Warning signs.")
        for k, v in core.items():
            if v is not None and v[1] <= 2:
                reasons.append(f"Group {k} has clearly negative evidence (score {v[1]:g} or lower).")
    else:
        to_clarify = []
        for r in suspected_single:
            label = "Historical Critical (remediation not verified)" if r["historical"] else "Suspected Critical"
            to_clarify.append(f"{label} {r['id']} from 1 source.")
        if len(warnings) == 1:
            to_clarify.append("One Warning sign.")
        for k, v in core.items():
            if v is None:
                to_clarify.append(f"Group {k} has not enough data.")
            elif v[0] != v[1] or v[0] < 4:
                to_clarify.append(f"Group {k} is mixed or below 4.")
        if not data.get("role_team_known", True):
            to_clarify.append("The role's team is unknown.")
        if confidence == "Low":
            to_clarify.append("Overall confidence is Low.")
        if coverage < COVERAGE_MIN_FOR_GO_AHEAD:
            to_clarify.append(f"Evidence coverage {coverage}% is below 70%.")
        if to_clarify:
            level = "Continue but clarify first"
            reasons.extend(to_clarify)
        else:
            level = "Go ahead"
            reasons.append("No Critical or Warning signs, confidence Medium or High, coverage 70% or more, groups 5 and 7 scored 4 or higher.")

    return {
        "group_scores": {k: (None if v is None else list(v)) for k, v in scores.items()},
        "evidence_coverage": coverage,
        "overall_confidence": confidence,
        "workplace_quality_score": None if total is None else list(total),
        "no_total_reason": total_reason,
        "cap_applied": cap,
        "risk_level": risk_level,
        "risks": risks,
        "recommendation": level,
        "recommendation_reasons": reasons,
        "notes": notes,
    }


def _fmt_range(value):
    if value is None:
        return "not enough data"
    low, high = value
    return f"{low:g}" if low == high else f"{low:g}–{high:g}"


def render(result):
    lines = ["# Scoring result", ""]
    lines.append(f"- Recommendation: {result['recommendation']}")
    for reason in result["recommendation_reasons"]:
        lines.append(f"  - {reason}")
    if result["workplace_quality_score"] is None:
        lines.append(f"- Workplace Quality Score: {result['no_total_reason']}")
    else:
        cap = f" (capped at {result['cap_applied']})" if result["cap_applied"] else ""
        lines.append(f"- Workplace Quality Score: {_fmt_range(result['workplace_quality_score'])}{cap}")
    lines.append(f"- Risk level: {result['risk_level']}")
    lines.append(f"- Overall confidence: {result['overall_confidence']}")
    lines.append(f"- Evidence coverage: {result['evidence_coverage']}%")
    lines.append("")
    lines.append("| Group | Weight | Score |")
    lines.append("|---|---|---|")
    for key in SCORED_GROUPS:
        lines.append(f"| {key} | {WEIGHTS[key]} | {_fmt_range(result['group_scores'][key])} |")
    lines.append("")
    for risk in result["risks"]:
        state = risk["status"]
        if risk["historical"] and risk["severity"] == "critical":
            state = "historical, remediation not verified"
        lines.append(f"- Risk {risk['id']}: warning sign {risk['flag']}, {risk['severity']}, {state}, {risk['scope']}")
    for note in result["notes"]:
        lines.append(f"- Note: {note}")
    lines.append("")
    lines.append("You are the one who decides.")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Score a company review from an evidence JSON file.")
    parser.add_argument("path", help="path to the evidence JSON file")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    args = parser.parse_args(argv)
    try:
        with open(args.path, encoding="utf-8") as handle:
            data = json.load(handle)
        result = evaluate(data)
    except FileNotFoundError:
        print(f"Error: file not found: {args.path}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"Error: not valid JSON: {exc}", file=sys.stderr)
        return 2
    except InputError as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else render(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
