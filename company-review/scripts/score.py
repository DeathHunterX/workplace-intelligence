#!/usr/bin/env python3
"""Compute scores, risk level and recommendation for a company review.

Implements the rules in references/scoring.md and references/red-flags.md.
Read-only: it reads one JSON file and prints the result. Standard library only.

Usage:
    python3 scripts/score.py evidence.json [--json]

Input example. Optional keys: "score_range" (instead of "score"), "evidence",
on risks "group" (a string or a number), "resolved", "mitigated", "touches_priority", "scope_basis", and the whole
"source_integrity" and "role_fit" blocks ("role_fit" only when the user sent a CV).

{
  "assessment_date": "2026-12-21",
  "mode": "thorough",
  "registration_found": true,
  "operating": true,
  "role_team_known": true,
  "groups": {
    "1": {"confidence": "High"},
    "2": {"confidence": "Medium", "score": 4,
          "evidence": {"best_tier": "B1", "independent_clusters": 2, "publishers": 2,
                       "newest_evidence_date": "2026-09-01"}},
    "3": {"confidence": "Low"},
    "4": {"confidence": "High", "score": 3},
    "5": {"confidence": "Medium", "score_range": [2, 4]},
    "6": {"confidence": "Medium", "score": 4},
    "7": {"confidence": "High", "score": 4}
  },
  "risks": [
    {"id": "r1", "flag": 3, "status": "confirmed", "scope": "systemic", "scope_basis": ["official_company_wide"],
     "same_team_as_role": null, "independent_sources": 1,
     "latest_evidence_date": "2026-05-10"},
    {"id": "r2", "flag": 10, "status": "confirmed", "scope": "isolated",
     "same_team_as_role": true, "independent_sources": 1,
     "latest_evidence_date": "2026-12-01", "touches_priority": false}
  ],
  "source_integrity": [
    {"id": "s1", "source": "[7]", "reliable_content_kept": false,
     "note": "Job post with hidden text addressed to AI reviewers"}
  ],
  "role_fit": {
    "requirements": [
      {"id": "react", "priority": "must", "priority_source": "jd", "status": "met",
       "evidence": "CV: dashboard project, React, 2025, owned the frontend",
       "recency": "recent", "skill_kind": "fast_moving"},
      {"id": "testing", "priority": "must", "priority_source": "jd", "status": "partial",
       "evidence": "CV skills list: Jest (no project)"},
      {"id": "sql", "priority": "nice", "priority_source": "inferred", "status": "met",
       "evidence": "CV: reporting module, SQL queries, 2021",
       "recency": "older", "skill_kind": "foundational"},
      {"id": "nextjs", "priority": "nice", "priority_source": "jd", "status": "partial",
       "inference": true, "evidence": "CV: React project with server-side rendering"},
      {"id": "graphql", "priority": "nice", "priority_source": "jd", "status": "not_met"}
    ],
    "growth": 4,
    "priorities": null,
    "level": {"candidate": "junior", "candidate_evidence": "CV: 1.5 years as a developer, owned a feature",
              "jd": "junior"}
  }
}
"""

import argparse
import json
import re
import sys
from datetime import date

# Weights agreed on 2026-12-21. Group 1 (legal) is a gate and has no weight.
WEIGHTS = {"2": 10, "3": 15, "4": 15, "5": 25, "6": 10, "7": 25}
GROUP_NAMES = {
    "1": "Legal status",
    "2": "Business and leadership",
    "3": "Staff stability",
    "4": "Pay and benefits",
    "5": "Culture and management",
    "6": "Hiring process",
    "7": "Engineering and growth",
}
CORE_GROUPS = ("5", "7")  # culture and management, engineering and growth
SCORED_GROUPS = tuple(WEIGHTS)
CONFIDENCE_ORDER = {"Low": 0, "Medium": 1, "High": 2}
CONFIDENCE_NAMES = {v: k for k, v in CONFIDENCE_ORDER.items()}

# Company signals in references/red-flags.md. Source integrity flags are separate.
CRITICAL_FLAGS = {1, 2, 3, 4, 5, 6}
HIGH_FLAGS = {8}  # agreed on 2026-12-21: only signal 8 is High
WARNING_FLAGS = {7, 9, 10}
COMPANY_FLAGS = CRITICAL_FLAGS | HIGH_FLAGS | WARNING_FLAGS
# Flags about the legal entity itself are always systemic.
ENTITY_LEVEL_FLAGS = {1}
# Reasons that make a risk systemic (references/scoring.md, "Isolated or systemic").
# Any one is enough; with none, the scope the caller gives is kept, so reports
# from one team stay isolated, even across several periods (that only shows the
# problem lasts). The basis decides scope only; confirmation is decided by the caller.
SCOPE_BASIS = {
    "official_company_wide": "official document whose scope is the whole company",
    "several_teams": "evidence from 2 or more teams, roles or offices",
    "company_policy": "company-level policy or company-wide statement",
}
NOT_SCOPE_BASIS = {
    "several_periods": "2 periods 6 or more months apart show the problem lasts; they do not make it systemic",
    "official_act": "use official_company_wide, and only when the document covers the whole company",
}
# Default group for each flag, used for group score limits.
FLAG_GROUP = {2: "6", 3: "4", 4: "4", 5: "5", 6: "4", 8: "3", 9: "6", 10: "4"}
# Highest group score allowed while an open, direct signal sits in the group.
GROUP_LIMIT = {"critical": 0, "high": 1, "warning": 3}

TIERS = ("A", "B1", "B2", "C", "D", "H")

# A Critical is current only if its newest evidence is within 24 months.
CURRENT_EVIDENCE_DAYS = 730
# Evidence older than 36 months never counts towards a score.
SCORING_WINDOW_DAYS = 1095

COVERAGE_MIN_FOR_TOTAL = 50
COVERAGE_MIN_FOR_GO_AHEAD = 70
CAP_CONFIRMED_DIRECT = 40
CAP_CONFIRMED_ISOLATED_OTHER = 60

# Role Fit Score parts and weights agreed on 2026-12-21.
ROLE_FIT_WEIGHTS = {"skills": 35, "growth": 30, "priorities": 20, "level": 15}
REQUIREMENT_WEIGHT = {"must": 2, "nice": 1}
REQUIREMENT_CREDIT = {"met": 1.0, "partial": 0.5, "not_met": 0.0}
ROLE_FIT_MIN_COVERAGE = 50
# Levels in order; one step apart scores 3, two or more score 1.
LEVEL_ORDER = ("intern", "fresher", "junior", "middle", "senior", "lead")
LEVEL_SCORE_BY_GAP = {0: 5.0, 1: 3.0}
LEVEL_SCORE_FAR = 1.0
# Contact details never belong in the report; evidence that looks like one is refused.
CONTACT_PATTERNS = (
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    re.compile(r"(?:\+?84|0)[\s.-]?\d(?:[\s.-]?\d){8,9}\b"),
)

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


def _check_count(value, field):
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise InputError(f"{field}: expected a whole number of 0 or more")


def _check_bool(container, key, field, allow_null=False):
    allowed = (True, False, None) if allow_null else (True, False)
    if key in container and container[key] not in allowed:
        raise InputError(f"{field}: expected true or false" + (" or null" if allow_null else ""))


def _validate_evidence(evidence, field):
    if not isinstance(evidence, dict):
        raise InputError(f"{field}: expected an object")
    if evidence.get("best_tier") not in TIERS:
        raise InputError(f"{field}.best_tier: expected one of {', '.join(TIERS)}")
    _check_count(evidence.get("independent_clusters"), f"{field}.independent_clusters")
    _check_count(evidence.get("publishers"), f"{field}.publishers")
    if "newest_evidence_date" in evidence:
        _parse_date(evidence["newest_evidence_date"], f"{field}.newest_evidence_date")


def validate(data):
    """Check the input shape and raise InputError on the first problem."""
    if not isinstance(data, dict):
        raise InputError("top level: expected a JSON object")
    _parse_date(data.get("assessment_date"), "assessment_date")
    if data.get("mode", "thorough") not in ("quick", "thorough"):
        raise InputError("mode: expected 'quick' or 'thorough'")
    for key in ("registration_found", "operating"):
        if data.get(key, "missing") not in (True, False, None):
            raise InputError(f"{key}: expected true, false or null (null = could not be verified)")
    groups = data.get("groups")
    if not isinstance(groups, dict):
        raise InputError("groups: expected an object keyed by group number")
    for key in ("1",) + SCORED_GROUPS:
        group = groups.get(key)
        if not isinstance(group, dict):
            raise InputError(f"groups.{key}: missing; give at least its confidence")
        if group.get("confidence") not in CONFIDENCE_ORDER:
            raise InputError(f"groups.{key}.confidence: expected High, Medium or Low")
        if "evidence" in group:
            _validate_evidence(group["evidence"], f"groups.{key}.evidence")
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
    risks = data.get("risks", [])
    if not isinstance(risks, list):
        raise InputError("risks: expected a list")
    for i, risk in enumerate(risks):
        where = f"risks[{i}]"
        if not isinstance(risk, dict):
            raise InputError(f"{where}: expected an object")
        flag = risk.get("flag")
        if flag == 11:
            raise InputError(f"{where}.flag: instructions aimed at AI tools are a source integrity flag; list them under source_integrity")
        if flag not in COMPANY_FLAGS:
            raise InputError(f"{where}.flag: expected a company signal number from 1 to 10")
        if risk.get("status") not in ("confirmed", "suspected"):
            raise InputError(f"{where}.status: expected 'confirmed' or 'suspected'")
        if risk.get("scope") not in ("systemic", "isolated"):
            raise InputError(f"{where}.scope: expected 'systemic' or 'isolated'")
        basis = risk.get("scope_basis", [])
        if not isinstance(basis, list):
            raise InputError(f"{where}.scope_basis: expected a list of: {', '.join(SCOPE_BASIS)}")
        for b in basis:
            if b in NOT_SCOPE_BASIS:
                raise InputError(f"{where}.scope_basis: {b}: {NOT_SCOPE_BASIS[b]}")
            if b not in SCOPE_BASIS:
                raise InputError(f"{where}.scope_basis: expected a list of: {', '.join(SCOPE_BASIS)}")
        _check_bool(risk, "same_team_as_role", f"{where}.same_team_as_role", allow_null=True)
        _check_bool(risk, "touches_priority", f"{where}.touches_priority", allow_null=True)
        _check_bool(risk, "resolved", f"{where}.resolved")
        _check_bool(risk, "mitigated", f"{where}.mitigated")
        if risk.get("mitigated") and flag in CRITICAL_FLAGS:
            raise InputError(f"{where}.mitigated: applies to High and Warning signals only; a Critical can only be resolved")
        sources = risk.get("independent_sources")
        if not isinstance(sources, int) or isinstance(sources, bool) or sources < 1:
            raise InputError(f"{where}.independent_sources: expected a whole number of 1 or more")
        _parse_date(risk.get("latest_evidence_date"), f"{where}.latest_evidence_date")
        if isinstance(risk.get("group"), int) and not isinstance(risk.get("group"), bool):
            risk["group"] = str(risk["group"])
        if "group" in risk and risk["group"] not in SCORED_GROUPS:
            raise InputError(f"{where}.group: expected a group number from 2 to 7")
    if "posting" in data:
        _validate_posting(data["posting"], risks)
    if "role_fit" in data:
        _validate_role_fit(data["role_fit"])
    flags = data.get("source_integrity", [])
    if not isinstance(flags, list):
        raise InputError("source_integrity: expected a list")
    for i, item in enumerate(flags):
        where = f"source_integrity[{i}]"
        if not isinstance(item, dict) or not isinstance(item.get("source"), str):
            raise InputError(f"{where}: expected an object with a 'source' string")
        _check_bool(item, "reliable_content_kept", f"{where}.reliable_content_kept")


POSTING_PAYMENT = ("condition", "unclear", "not_condition")
# Signals a post or offer can show besides signal 2, which goes through "payment".
# Signal 1 comes from the registry, not from a post.
POSTING_FLAGS = COMPANY_FLAGS - {1, 2}


def _severity(flag):
    if flag in CRITICAL_FLAGS:
        return "critical"
    return "high" if flag in HIGH_FLAGS else "warning"


def _validate_posting(posting, risks):
    """Check the optional block about the job post or offer under review."""
    if not isinstance(posting, dict):
        raise InputError("posting: expected an object")
    if "payment" in posting and posting["payment"] not in POSTING_PAYMENT:
        raise InputError(
            "posting.payment: expected 'condition' (paying is a condition of being hired or starting), "
            "'unclear' (a payment is mentioned but it is not clear that it is required) or "
            "'not_condition' (a payment is mentioned but the job does not depend on it); "
            "leave it out when the post mentions no payment"
        )
    signals = posting.get("signals", [])
    if not isinstance(signals, list):
        raise InputError("posting.signals: expected a list of signal numbers")
    for flag in signals:
        if flag == 2:
            raise InputError("posting.signals: give signal 2 through posting.payment, so an unclear payment is not counted")
        if flag == 1:
            raise InputError("posting.signals: signal 1 comes from the registry, not from a post")
        if flag == 11:
            raise InputError("posting.signals: instructions aimed at AI tools are a source integrity flag; list them under source_integrity")
        if isinstance(flag, bool) or flag not in POSTING_FLAGS:
            raise InputError("posting.signals: expected company signal numbers from 3 to 10")
    if len(set(signals)) != len(signals):
        raise InputError("posting.signals: a signal is listed twice")
    if "payment" not in posting and not signals:
        raise InputError("posting: give payment, signals or both; leave the block out when the post shows neither")
    _check_bool(posting, "issuer_verified", "posting.issuer_verified")
    if "issuer_verified" not in posting:
        raise InputError("posting.issuer_verified: required; true only when the post or offer is checked to come from the company")
    if not posting["issuer_verified"]:
        return
    # A post or offer the company itself issued is evidence about the company: its signals must be in risks.
    open_risks = [r for r in risks if not r.get("resolved")]
    confirmed_2 = any(r.get("flag") == 2 and r.get("status") == "confirmed" for r in open_risks)
    if posting.get("payment") == "condition" and not confirmed_2:
        raise InputError(
            "posting: a post or offer that the company itself issued and that makes payment a condition "
            "of hiring confirms signal 2; add it to risks as an open, confirmed flag-2 risk"
        )
    for flag in signals:
        if not any(r.get("flag") == flag for r in open_risks):
            raise InputError(
                f"posting.signals: signal {flag} comes from a post or offer the company itself issued, "
                "so it is evidence about the company; add it to risks"
            )


def evaluate_posting(posting, risks):
    """Return the result for the post or offer under review.

    Every signal from a post whose issuer is not verified counts for that post only, never for the company.
    """
    if posting is None:
        return None, []
    notes = []
    label = None
    reasons = []
    verified = posting["issuer_verified"]
    payment = posting.get("payment")
    flags = list(posting.get("signals", []))
    if payment == "condition":
        flags.append(2)
        label = "Not recommended"
        if verified:
            reasons.append("The company's own post or offer makes payment a condition of hiring; "
                           "the company assessment counts it as confirmed signal 2.")
        else:
            reasons.append("This post or offer makes payment a condition of hiring. Who posted it is not verified, "
                           "so it is not counted in the company assessment.")
    elif payment == "unclear":
        notes.append("The post or offer mentions a payment, but it is not clear that paying is a condition of "
                     "hiring: warn the user and ask them or the recruiter before giving the post any label.")
    elif payment == "not_condition":
        notes.append("The payment the post or offer mentions is not a condition of hiring, so it is not signal 2; "
                     "mention it only as information.")
    order = {"critical": 0, "high": 1, "warning": 2}
    signals = sorted(({"flag": f, "severity": _severity(f)} for f in flags),
                     key=lambda x: (order[x["severity"]], x["flag"]))
    if not verified:
        post_flags = {x["flag"] for x in signals}
        for r in risks:
            if r["flag"] in post_flags:
                notes.append(f"Check that risk {r['id']} (signal {r['flag']}) does not rest on the unverified post "
                             "or offer: its signals count for that post only, never for the company.")
    result = {
        "payment": payment,
        "issuer_verified": verified,
        "label": label,
        "reasons": reasons,
        "signals": signals,
        "counts_for_company": verified,
    }
    return result, notes


def _check_no_contact(text, field):
    if any(p.search(text) for p in CONTACT_PATTERNS):
        raise InputError(f"{field}: looks like contact details; quote the skill evidence only")


def _validate_role_fit(role_fit):
    if not isinstance(role_fit, dict):
        raise InputError("role_fit: expected an object")
    requirements = role_fit.get("requirements", [])
    if not isinstance(requirements, list):
        raise InputError("role_fit.requirements: expected a list")
    for i, req in enumerate(requirements):
        where = f"role_fit.requirements[{i}]"
        if not isinstance(req, dict):
            raise InputError(f"{where}: expected an object")
        if req.get("priority") not in REQUIREMENT_WEIGHT:
            raise InputError(f"{where}.priority: expected 'must' or 'nice'")
        if req.get("priority_source", "jd") not in ("jd", "inferred", "user"):
            raise InputError(f"{where}.priority_source: expected 'jd', 'inferred' or 'user'")
        if req.get("status") not in REQUIREMENT_CREDIT:
            raise InputError(f"{where}.status: expected 'met', 'partial' or 'not_met'")
        evidence = req.get("evidence")
        if req["status"] != "not_met" and not (isinstance(evidence, str) and evidence.strip()):
            raise InputError(f"{where}.evidence: a met or partial requirement needs the CV line it rests on")
        if isinstance(evidence, str):
            _check_no_contact(evidence, f"{where}.evidence")
        _check_bool(req, "inference", f"{where}.inference")
        if req.get("recency", "recent") not in ("recent", "older"):
            raise InputError(f"{where}.recency: expected 'recent' (within 2 years) or 'older'")
        if req.get("skill_kind", "foundational") not in ("foundational", "fast_moving"):
            raise InputError(f"{where}.skill_kind: expected 'foundational' or 'fast_moving'")
    for part in ("growth", "priorities"):
        if role_fit.get(part) is not None:
            _check_score(role_fit[part], f"role_fit.{part}")
    level = role_fit.get("level")
    if level is not None:
        if not isinstance(level, dict):
            raise InputError("role_fit.level: expected an object with 'candidate', 'candidate_evidence' and 'jd'")
        for key in ("candidate", "jd"):
            if level.get(key) is not None and level[key] not in LEVEL_ORDER:
                raise InputError(f"role_fit.level.{key}: expected one of {', '.join(LEVEL_ORDER)} or null")
        evidence = level.get("candidate_evidence")
        if evidence is not None:
            if not isinstance(evidence, str):
                raise InputError("role_fit.level.candidate_evidence: expected text")
            _check_no_contact(evidence, "role_fit.level.candidate_evidence")


def _score_level(level, notes):
    """Return the level-match score, or None when either level is not known."""
    if not level:
        notes.append("Role fit part 'level' is not scored: levels not given.")
        return None
    candidate, jd = level.get("candidate"), level.get("jd")
    evidence = (level.get("candidate_evidence") or "").strip()
    if candidate is not None and not evidence:
        # The level applied for is not evidence of the user's own level.
        notes.append("Role fit part 'level' is not scored: the candidate level has no CV evidence.")
        return None
    if candidate is None or jd is None:
        missing = "candidate" if candidate is None else "JD"
        notes.append(f"Role fit part 'level' is not scored: the {missing} level could not be determined.")
        return None
    gap = abs(LEVEL_ORDER.index(candidate) - LEVEL_ORDER.index(jd))
    return LEVEL_SCORE_BY_GAP.get(gap, LEVEL_SCORE_FAR)


def evaluate_role_fit(role_fit):
    """Return the Role Fit result: part scores, coverage, total and gaps.

    It reads only the role_fit block, so company scores, caps and risks never reach it.
    """
    notes, gaps, inferred = [], [], []
    weight_sum = credit_sum = 0.0
    for i, req in enumerate(role_fit.get("requirements", [])):
        rid = req.get("id", f"req{i + 1}")
        status = req["status"]
        if req.get("inference") and status == "met":
            # An inferred match counts as partly met at most.
            status = "partial"
            notes.append(f"Requirement {rid}: the match is an inference, so it counts as partly met.")
        if status == "met" and req.get("recency") == "older" and req.get("skill_kind") == "fast_moving":
            # Fast-moving technology needs recent evidence; older use counts as partly met.
            status = "partial"
            notes.append(f"Requirement {rid}: fast-moving technology last used more than 2 years ago, so it counts as partly met.")
        if req.get("priority_source") == "inferred":
            inferred.append(rid)
        weight = REQUIREMENT_WEIGHT[req["priority"]]
        weight_sum += weight
        credit_sum += weight * REQUIREMENT_CREDIT[status]
        if req["priority"] == "must" and status != "met":
            gaps.append({"id": rid, "status": status})
    if inferred:
        notes.append(
            "Must/nice classification inferred by the skill (not stated in the JD) for: "
            + ", ".join(inferred) + ". The user can change it."
        )
    parts = {"skills": round(credit_sum / weight_sum * 5, 2) if weight_sum else None}
    for part in ("growth", "priorities"):
        value = role_fit.get(part)
        parts[part] = None if value is None else float(value)
        if value is None:
            notes.append(f"Role fit part '{part}' is not scored.")
    parts["level"] = _score_level(role_fit.get("level"), notes)
    coverage = sum(ROLE_FIT_WEIGHTS[k] for k, v in parts.items() if v is not None)
    total, reason = None, None
    if parts["skills"] is None:
        reason = "Not enough basis for a Role Fit Score (no requirements could be matched against the CV)."
    elif coverage < ROLE_FIT_MIN_COVERAGE:
        reason = "Not enough basis for a Role Fit Score (scored parts carry less than 50 of the 100 weight)."
    else:
        scored = {k: v for k, v in parts.items() if v is not None}
        total = round(sum(ROLE_FIT_WEIGHTS[k] * v for k, v in scored.items()) / coverage / 5 * 100)
    return {
        "parts": parts,
        "coverage": coverage,
        "score": total,
        "no_score_reason": reason,
        "must_have_gaps": gaps,
        "inferred_classification": inferred,
        "notes": notes,
    }


def check_evidence(key, group, assessment_date):
    """Return (effective confidence, note or None) after the sufficiency rules."""
    confidence = group["confidence"]
    evidence = group.get("evidence")
    if evidence is None:
        return confidence, None
    tier = evidence["best_tier"]
    clusters = evidence["independent_clusters"]
    publishers = evidence["publishers"]
    sufficient = (tier in ("A", "B1") and clusters >= 1) or (
        tier == "B2" and (clusters >= 3 or publishers >= 2)
    )
    reason = None
    if not sufficient:
        reason = f"best tier {tier}, {clusters} cluster(s), {publishers} publisher(s)"
    if "newest_evidence_date" in evidence:
        age = (assessment_date - date.fromisoformat(evidence["newest_evidence_date"])).days
        if age > SCORING_WINDOW_DAYS:
            sufficient = False
            reason = "all evidence is older than 36 months"
    if not sufficient:
        return "Low", f"Group {key}: evidence is not sufficient ({reason}), so it is not enough data."
    high_ok = tier == "A" or (tier in ("B1", "B2") and publishers >= 2)
    if confidence == "High" and not high_ok:
        return "Medium", f"Group {key}: High confidence needs an A source or 2 or more B publishers, so it is lowered to Medium."
    return confidence, None


def effective_confidences(groups, assessment_date):
    """Apply the evidence and range rules to each group's confidence."""
    result, notes, unchecked = {}, [], []
    for key in ("1",) + SCORED_GROUPS:
        group = groups[key]
        confidence, note = check_evidence(key, group, assessment_date)
        if note:
            notes.append(note)
        has_score = "score" in group or "score_range" in group
        if key != "1" and "score_range" in group and confidence == "High":
            confidence = "Medium"
            notes.append(f"Group {key}: a score range means an unexplained conflict, so confidence is lowered to Medium.")
        if key != "1" and has_score and group["confidence"] == "Low":
            notes.append(f"Group {key}: confidence is Low, so its score is ignored (not enough data).")
        if key != "1" and has_score and confidence != "Low" and "evidence" not in group:
            unchecked.append(key)
        result[key] = confidence
    if unchecked:
        notes.append(
            "Evidence sufficiency was not checked by the script for groups "
            + ", ".join(unchecked)
            + " (no evidence summary given); check them by hand against the group rubric."
        )
    return result, notes


def classify_risk(risk, assessment_date):
    """Return the effective state of one risk after the 24-month and scope rules."""
    flag = risk["flag"]
    if flag in CRITICAL_FLAGS:
        severity = "critical"
    elif flag in HIGH_FLAGS:
        severity = "high"
    else:
        severity = "warning"
    basis = sorted(set(risk.get("scope_basis", [])))
    scope = "systemic" if flag in ENTITY_LEVEL_FLAGS or basis else risk["scope"]
    raised = scope == "systemic" and risk["scope"] == "isolated"
    age_days = (assessment_date - date.fromisoformat(risk["latest_evidence_date"])).days
    historical = age_days > CURRENT_EVIDENCE_DAYS
    status = risk["status"]
    if severity == "critical" and historical and status == "confirmed":
        # Historical Critical: suspected, needs re-verification; remediation not verified.
        status = "suspected"
    direct = scope == "systemic" or risk.get("same_team_as_role") is True
    touches = risk.get("touches_priority")
    return {
        "id": risk.get("id", f"flag-{flag}"),
        "flag": flag,
        "severity": severity,
        "status": status,
        "scope": scope,
        "scope_basis": basis,
        "scope_raised": raised,
        "historical": historical,
        "direct": direct,
        "independent_sources": risk["independent_sources"],
        "group": risk.get("group", FLAG_GROUP.get(flag)),
        "resolved": bool(risk.get("resolved", False)),
        "mitigated": bool(risk.get("mitigated", False)),
        # Unknown counts as touching a priority (the cautious reading).
        "touches_priority": touches is not False,
    }


def overall_confidence(confidences, mode):
    result = min(CONFIDENCE_ORDER[confidences[k]] for k in ("1", "4", "5"))
    low_groups = sum(1 for k in confidences if confidences[k] == "Low")
    if low_groups >= 4 or mode == "quick":
        result = min(result, CONFIDENCE_ORDER["Medium"])
    return CONFIDENCE_NAMES[result]


def _group_limit(risk):
    """Return the group score limit an open risk sets, or None."""
    if risk["resolved"] or not risk["direct"] or not risk["group"]:
        return None
    if risk["status"] != "confirmed":
        return None
    if risk["severity"] != "critical" and risk["mitigated"]:
        return None
    return GROUP_LIMIT[risk["severity"]]


def group_scores(groups, confidences, risks):
    """Return ({group: (low, high) or None}, notes) after confidence and signal rules."""
    limits = {}
    for r in risks:
        limit = _group_limit(r)
        if limit is not None and limit < limits.get(r["group"], (6, None))[0]:
            limits[r["group"]] = (limit, r)
    result, notes = {}, []
    for key in SCORED_GROUPS:
        group = groups[key]
        if confidences[key] == "Low":
            result[key] = None
            continue
        if "score_range" in group:
            low, high = (float(x) for x in group["score_range"])
        elif "score" in group:
            low = high = float(group["score"])
        else:
            result[key] = None
            continue
        if key in limits:
            limit, r = limits[key]
            if high > limit:
                notes.append(f"Group {key}: open {r['severity']} signal {r['id']} limits the score to at most {limit}.")
                low, high = min(low, limit), limit
        result[key] = (low, high)
    return result, notes


def weighted_total(scores):
    scored = {k: v for k, v in scores.items() if v is not None}
    weight_sum = sum(WEIGHTS[k] for k in scored)
    if weight_sum == 0:
        return None
    low = sum(WEIGHTS[k] * v[0] for k, v in scored.items()) / weight_sum / 5 * 100
    high = sum(WEIGHTS[k] * v[1] for k, v in scored.items()) / weight_sum / 5 * 100
    return (round(low), round(high))


def apply_cap(total, cap):
    """Cap each end of a (low, high) range separately; return (capped, changed)."""
    if total is None or cap is None:
        return total, False
    capped = (min(total[0], cap), min(total[1], cap))
    return capped, capped != total


def _label(r):
    if r["severity"] == "critical":
        if r["historical"]:
            return "Historical Critical (remediation not verified)"
        return "Suspected Critical" if r["status"] == "suspected" else "Confirmed Critical"
    state = "verified" if r["status"] == "confirmed" else "unverified"
    return f"{'High' if r['severity'] == 'high' else 'Warning'} signal ({state})"


def evaluate(data):
    validate(data)
    assessment_date = date.fromisoformat(data["assessment_date"])
    groups = data["groups"]
    mode = data.get("mode", "thorough")
    risks = [classify_risk(r, assessment_date) for r in data.get("risks", [])]
    open_risks = [r for r in risks if not r["resolved"]]

    confidences, notes = effective_confidences(groups, assessment_date)
    scores, limit_notes = group_scores(groups, confidences, risks)
    notes.extend(limit_notes)
    coverage = sum(WEIGHTS[k] for k, v in scores.items() if v is not None)
    confidence = overall_confidence(confidences, mode)

    entity_ok = data["registration_found"] is not False and data["operating"] is not False
    unverified = [k for k in ("registration_found", "operating") if data[k] is None]
    if unverified:
        notes.append("Business registration or operating status could not be verified ("
                     + ", ".join(unverified) + " is null): say so in the report and ask the user to check the "
                     "official lookup.")
        if groups["1"]["confidence"] == "High":
            notes.append("Group 1 confidence is High although registration is not verified: check it.")
    critical = [r for r in open_risks if r["severity"] == "critical"]
    confirmed_direct = [r for r in critical if r["status"] == "confirmed" and r["direct"]]
    confirmed_isolated = [r for r in critical if r["status"] == "confirmed" and not r["direct"]]
    suspected_multi = [r for r in critical if r["status"] == "suspected" and r["independent_sources"] >= 2]
    suspected_single = [r for r in critical if r["status"] == "suspected" and r["independent_sources"] < 2]
    confirmed_pay_to_get_job = [r for r in critical if r["flag"] == 2 and r["status"] == "confirmed"]
    high = [r for r in open_risks if r["severity"] == "high"]
    high_blocking = [r for r in high if r["status"] == "confirmed" and not r["mitigated"]]
    high_to_clarify = [r for r in high if r not in high_blocking]
    warnings = [r for r in open_risks if r["severity"] == "warning"]
    priority_warnings = [r for r in warnings if r["touches_priority"] and not r["mitigated"]]
    minor_warnings = [r for r in warnings if r not in priority_warnings]

    # Total score: never created from a Critical, never when data is not enough.
    total, total_reason, cap, before_cap, cap_changed = None, None, None, None, False
    if not entity_ok:
        total_reason = "No business registration found, or the company stopped operating."
    elif coverage < COVERAGE_MIN_FOR_TOTAL or confidence == "Low":
        total_reason = "Not enough basis for an overall score (coverage below 50% or overall confidence Low)."
    else:
        before_cap = weighted_total(scores)
        if confirmed_direct:
            cap = CAP_CONFIRMED_DIRECT
        elif confirmed_isolated:
            cap = CAP_CONFIRMED_ISOLATED_OTHER
        total, cap_changed = apply_cap(before_cap, cap)

    if confirmed_direct:
        risk_level = "critical confirmed (systemic or role's team)"
    elif confirmed_isolated:
        risk_level = "critical confirmed (isolated)"
    elif critical:
        risk_level = "critical suspected"
    elif high:
        risk_level = "high"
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
            where = "systemic" if r["scope"] == "systemic" else "in the role team"
            reasons.append(f"Confirmed Critical {r['id']} (signal {r['flag']}) is {where}.")
        for r in confirmed_pay_to_get_job:
            reasons.append(f"Confirmed request for candidates to pay money ({r['id']}).")
    elif confirmed_isolated:
        # A confirmed Critical in another or unknown team gives "Think carefully"
        # whatever the coverage and confidence; the total score still follows them.
        level = "Think carefully"
        for r in confirmed_isolated:
            reasons.append(f"Confirmed Critical {r['id']} is isolated in another or unknown team.")
        if coverage < COVERAGE_MIN_FOR_TOTAL or confidence == "Low":
            reasons.append(
                f"Evidence coverage {coverage}% and overall confidence {confidence}: no overall score, "
                "but the confirmed Critical decides the level."
            )
    elif coverage < COVERAGE_MIN_FOR_TOTAL or confidence == "Low":
        level = "Not enough basis"
        reasons.append(f"Evidence coverage {coverage}% and overall confidence {confidence}.")
    elif (suspected_multi or high_blocking or len(priority_warnings) >= 2
          or any(v is not None and v[1] <= 2 for v in core.values())):
        level = "Think carefully"
        for r in suspected_multi:
            reasons.append(f"{_label(r)} {r['id']} from {r['independent_sources']} independent sources.")
        for r in high_blocking:
            reasons.append(f"{_label(r)} {r['id']} is open and not mitigated.")
        if len(priority_warnings) >= 2:
            ids = ", ".join(r["id"] for r in priority_warnings)
            reasons.append(f"{len(priority_warnings)} Warning signals touch the user's priorities and are not mitigated ({ids}).")
        for k, v in core.items():
            if v is not None and v[1] <= 2:
                reasons.append(f"Group {k} has clearly negative evidence (score {v[1]:g} or lower).")
    else:
        to_clarify = []
        for r in suspected_single:
            to_clarify.append(f"{_label(r)} {r['id']} from 1 source.")
        for r in high_to_clarify:
            why = "mitigated" if r["mitigated"] else "not verified"
            to_clarify.append(f"{_label(r)} {r['id']} is open ({why}).")
        for r in priority_warnings:
            to_clarify.append(f"Warning signal {r['id']} touches the user's priorities and is not mitigated.")
        for k, v in core.items():
            if v is None:
                to_clarify.append(f"Group {k} has not enough data.")
            elif v[0] != v[1] or v[0] < 4:
                to_clarify.append(f"Group {k} is mixed or below 4.")
        if not data.get("role_team_known", True):
            to_clarify.append("The role's team is unknown.")
        if coverage < COVERAGE_MIN_FOR_GO_AHEAD:
            to_clarify.append(f"Evidence coverage {coverage}% is below 70%.")
        if to_clarify:
            level = "Continue but clarify first"
            reasons.extend(to_clarify)
        else:
            level = "Go ahead"
            reasons.append(
                "No open Critical or High signal, no unmitigated Warning that touches the user's priorities, "
                "confidence Medium or High, coverage 70% or more, groups 5 and 7 scored 4 or higher."
            )

    # Every open Warning or High signal is disclosed, whatever the level.
    disclosed = []
    for r in high + warnings:
        if r in minor_warnings:
            why = "mitigated" if r["mitigated"] else "does not touch the user's priorities"
        elif r in priority_warnings:
            why = "touches the user's priorities"
        else:
            why = "mitigated" if r["mitigated"] else ("verified" if r["status"] == "confirmed" else "not verified")
        disclosed.append({"id": r["id"], "flag": r["flag"], "severity": r["severity"], "why": why})

    source_integrity = [
        {
            "id": item.get("id", f"s{i + 1}"),
            "source": item["source"],
            "reliable_content_kept": bool(item.get("reliable_content_kept", False)),
            "note": item.get("note", ""),
        }
        for i, item in enumerate(data.get("source_integrity", []))
    ]

    # Role fit is about the user and the role; it never changes the company's risk or recommendation.
    role_fit = evaluate_role_fit(data["role_fit"]) if "role_fit" in data else None

    # The post or offer label is about that post or offer only; it never changes the company assessment.
    posting, posting_notes = evaluate_posting(data.get("posting"), risks)
    notes.extend(posting_notes)

    return {
        "role_fit": role_fit,
        "group_scores": {k: (None if v is None else list(v)) for k, v in scores.items()},
        "group_confidence": confidences,
        "evidence_coverage": coverage,
        "overall_confidence": confidence,
        "workplace_quality_score": None if total is None else list(total),
        "workplace_quality_score_before_cap": None if before_cap is None or cap is None else list(before_cap),
        "no_total_reason": total_reason,
        "cap_applied": cap,
        "cap_changed_score": cap_changed,
        "risk_level": risk_level,
        "risks": risks,
        "open_warnings_disclosed": disclosed,
        "source_integrity": source_integrity,
        "recommendation": level,
        "recommendation_reasons": reasons,
        "posting": posting,
        "notes": notes,
    }


def _fmt_range(value):
    if value is None:
        return "not enough data"
    low, high = value
    return f"{low:g}" if low == high else f"{low:g}–{high:g}"


def format_total(result):
    """Return the Workplace Quality Score line, saying when a risk cap applies."""
    if result["workplace_quality_score"] is None:
        return result["no_total_reason"]
    text = _fmt_range(result["workplace_quality_score"])
    cap = result["cap_applied"]
    if cap is None:
        return text
    before = _fmt_range(result["workplace_quality_score_before_cap"])
    if result["cap_changed_score"]:
        return f"{text} (risk-capped at {cap}; before cap {before})"
    return f"{text} (risk cap {cap} applies; the score is already at or below it)"


def render(result):
    lines = ["# Scoring result", ""]
    lines.append(f"- Recommendation: {result['recommendation']}")
    for reason in result["recommendation_reasons"]:
        lines.append(f"  - {reason}")
    posting = result.get("posting")
    if posting and posting["label"]:
        lines.append(f"- Post or offer under review: {posting['label']} "
                     "(this post or offer only; the company recommendation above is separate)")
        for reason in posting["reasons"]:
            lines.append(f"  - {reason}")
    elif posting and posting["payment"] == "unclear":
        lines.append("- Post or offer under review: no label yet; it mentions a payment and it is not clear "
                     "that paying is required (ask first)")
    if posting and posting["signals"]:
        where = ("issuer verified, also counted in the company risks" if posting["counts_for_company"]
                 else "issuer not verified, counted for this post or offer only, not for the company")
        listed = ", ".join(f"signal {x['flag']} ({x['severity']})" for x in posting["signals"])
        lines.append(f"- Warning signs in this post or offer ({where}): {listed}")
    lines.append(f"- Workplace Quality Score: {format_total(result)}")
    lines.append(f"- Risk level: {result['risk_level']}")
    lines.append(f"- Overall confidence: {result['overall_confidence']}")
    lines.append(f"- Evidence coverage: {result['evidence_coverage']}%")
    if result.get("role_fit"):
        rf = result["role_fit"]
        value = rf["score"] if rf["score"] is not None else rf["no_score_reason"]
        lines.append(f"- Role Fit Score: {value}")
    lines.append("")
    lines.append("| Group | Weight | Confidence | Score |")
    lines.append("|---|---|---|---|")
    for key in SCORED_GROUPS:
        lines.append(
            f"| {key}. {GROUP_NAMES[key]} | {WEIGHTS[key]} | {result['group_confidence'][key]} "
            f"| {_fmt_range(result['group_scores'][key])} |"
        )
    lines.append("")
    for risk in result["risks"]:
        state = risk["status"]
        if risk["historical"] and risk["severity"] == "critical":
            state = "historical, remediation not verified"
        extra = [x for x, on in (("resolved", risk["resolved"]), ("mitigated", risk["mitigated"])) if on]
        if risk["scope_basis"]:
            extra.append("systemic because: " + "; ".join(SCOPE_BASIS[b] for b in risk["scope_basis"]))
        if risk["scope_raised"]:
            extra.append("given as isolated, raised to systemic")
        suffix = f", {', '.join(extra)}" if extra else ""
        lines.append(f"- Risk {risk['id']}: signal {risk['flag']}, {risk['severity']}, {state}, {risk['scope']}{suffix}")
    if result["open_warnings_disclosed"]:
        lines.append("")
        lines.append("Open High and Warning signals (all disclosed in the report):")
        for item in result["open_warnings_disclosed"]:
            lines.append(f"- {item['id']}: signal {item['flag']}, {item['severity']}, {item['why']}")
    if result.get("role_fit"):
        rf = result["role_fit"]
        lines.append("")
        lines.append("Role fit (about you and this role; it does not change the recommendation):")
        for part, weight in ROLE_FIT_WEIGHTS.items():
            value = rf["parts"][part]
            lines.append(f"- {part} ({weight}): {'not scored' if value is None else f'{value:g} / 5'}")
        for gap in rf["must_have_gaps"]:
            lines.append(f"- Must-have gap: {gap['id']} ({gap['status'].replace('_', ' ')})")
        for note in rf["notes"]:
            lines.append(f"- Note: {note}")
    if result["source_integrity"]:
        lines.append("")
        lines.append("Source integrity (not company risk; not counted in scores or the recommendation):")
        for item in result["source_integrity"]:
            kept = "reliable content kept" if item["reliable_content_kept"] else "source dropped"
            note = f", {item['note']}" if item["note"] else ""
            lines.append(f"- {item['id']}: {item['source']}, {kept}{note}")
    if result["notes"]:
        lines.append("")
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
