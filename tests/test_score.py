"""Tests for company-review/scripts/score.py (run: python3 -m unittest discover -s tests)."""

import copy
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

# Keep __pycache__ out of the skill folder, which users zip and upload.
sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "company-review", "scripts"))

import score

BASE = {
    "assessment_date": "2026-12-21",
    "mode": "thorough",
    "registration_found": True,
    "operating": True,
    "role_team_known": True,
    "groups": {
        "1": {"confidence": "High"},
        "2": {"confidence": "Medium", "score": 4},
        "3": {"confidence": "Medium", "score": 4},
        "4": {"confidence": "High", "score": 4},
        "5": {"confidence": "High", "score": 4},
        "6": {"confidence": "Medium", "score": 4},
        "7": {"confidence": "High", "score": 5},
    },
    "risks": [],
}


def case(**changes):
    data = copy.deepcopy(BASE)
    for key, value in changes.items():
        data[key] = value
    return data


def risk(flag, status="confirmed", scope="systemic", same_team=None, sources=2, date="2026-06-01", **extra):
    item = {
        "id": f"r{flag}",
        "flag": flag,
        "status": status,
        "scope": scope,
        "same_team_as_role": same_team,
        "independent_sources": sources,
        "latest_evidence_date": date,
    }
    item.update(extra)
    return item


class WeightsTest(unittest.TestCase):
    def test_weights_sum_to_100(self):
        self.assertEqual(sum(score.WEIGHTS.values()), 100)

    def test_core_groups_carry_half_the_weight(self):
        self.assertEqual(score.WEIGHTS["5"] + score.WEIGHTS["7"], 50)


class TotalScoreTest(unittest.TestCase):
    def test_good_company_goes_ahead(self):
        result = score.evaluate(case())
        self.assertEqual(result["recommendation"], "Go ahead")
        self.assertEqual(result["evidence_coverage"], 100)
        # (10*4 + 15*4 + 15*4 + 25*4 + 10*4 + 25*5) / 100 / 5 * 100 = 85
        self.assertEqual(result["workplace_quality_score"], [85, 85])
        self.assertIsNone(result["cap_applied"])

    def test_low_confidence_score_is_ignored(self):
        data = case()
        data["groups"]["3"] = {"confidence": "Low", "score": 5}
        result = score.evaluate(data)
        self.assertIsNone(result["group_scores"]["3"])
        self.assertEqual(result["evidence_coverage"], 85)
        self.assertTrue(any("Group 3" in n for n in result["notes"]))

    def test_few_reviews_gives_not_enough_basis_but_keeps_group_scores(self):
        data = case()
        for key in ("2", "3", "4", "6"):
            data["groups"][key] = {"confidence": "Low"}
        result = score.evaluate(data)
        self.assertEqual(result["recommendation"], "Not enough basis")
        self.assertIsNone(result["workplace_quality_score"])
        self.assertEqual(result["group_scores"]["5"], [4.0, 4.0])
        self.assertEqual(result["group_scores"]["7"], [5.0, 5.0])

    def test_quick_mode_caps_confidence_at_medium(self):
        result = score.evaluate(case(mode="quick"))
        self.assertEqual(result["overall_confidence"], "Medium")

    def test_contradictory_feedback_gives_a_range(self):
        data = case()
        data["groups"]["5"] = {"confidence": "High", "score_range": [2, 4]}
        result = score.evaluate(data)
        self.assertEqual(result["overall_confidence"], "Medium")
        low, high = result["workplace_quality_score"]
        self.assertLess(low, high)
        self.assertEqual(result["recommendation"], "Continue but clarify first")

    def test_coverage_between_50_and_70_needs_clarifying(self):
        data = case()
        data["groups"]["2"] = {"confidence": "Low"}
        data["groups"]["3"] = {"confidence": "Low"}
        data["groups"]["6"] = {"confidence": "Low"}
        result = score.evaluate(data)
        self.assertEqual(result["evidence_coverage"], 65)
        self.assertEqual(result["recommendation"], "Continue but clarify first")
        self.assertTrue(any("below 70%" in r for r in result["recommendation_reasons"]))


class CriticalRulesTest(unittest.TestCase):
    def test_positive_reviews_with_confirmed_unpaid_overtime(self):
        result = score.evaluate(case(risks=[risk(4)]))
        self.assertEqual(result["recommendation"], "Not recommended")
        self.assertEqual(result["cap_applied"], 40)
        self.assertLessEqual(result["workplace_quality_score"][1], 40)
        self.assertEqual(result["group_scores"]["4"], [0.0, 0.0])

    def test_confirmed_critical_with_too_little_data(self):
        data = case(risks=[risk(3)])
        for key in ("2", "3", "6", "7"):
            data["groups"][key] = {"confidence": "Low"}
        result = score.evaluate(data)
        self.assertEqual(result["recommendation"], "Not recommended")
        self.assertIsNone(result["workplace_quality_score"])

    def test_no_registration(self):
        result = score.evaluate(case(registration_found=False))
        self.assertEqual(result["recommendation"], "Not recommended")
        self.assertIsNone(result["workplace_quality_score"])

    def test_isolated_problem_in_another_team(self):
        result = score.evaluate(case(risks=[risk(5, scope="isolated", same_team=False)]))
        self.assertEqual(result["recommendation"], "Think carefully")
        self.assertEqual(result["cap_applied"], 60)
        self.assertEqual(result["group_scores"]["5"], [4.0, 4.0])

    def test_isolated_problem_in_the_role_team(self):
        result = score.evaluate(case(risks=[risk(5, scope="isolated", same_team=True)]))
        self.assertEqual(result["recommendation"], "Not recommended")
        self.assertEqual(result["cap_applied"], 40)

    def test_entity_level_flag_is_always_systemic(self):
        result = score.evaluate(case(risks=[risk(3, scope="isolated", same_team=False)]))
        self.assertEqual(result["risks"][0]["scope"], "systemic")
        self.assertEqual(result["recommendation"], "Not recommended")

    def test_suspected_single_source_does_not_cut_score(self):
        result = score.evaluate(case(risks=[risk(4, status="suspected", sources=1)]))
        self.assertEqual(result["recommendation"], "Continue but clarify first")
        self.assertIsNone(result["cap_applied"])
        self.assertEqual(result["workplace_quality_score"], [85, 85])

    def test_suspected_multi_source_blocks_two_levels_only(self):
        result = score.evaluate(case(risks=[risk(5, status="suspected", sources=3)]))
        self.assertEqual(result["recommendation"], "Think carefully")
        self.assertIsNone(result["cap_applied"])

    def test_historical_critical_is_treated_as_suspected(self):
        result = score.evaluate(case(risks=[risk(4, date="2024-06-01", sources=1)]))
        classified = result["risks"][0]
        self.assertTrue(classified["historical"])
        self.assertEqual(classified["status"], "suspected")
        self.assertIsNone(result["cap_applied"])
        self.assertEqual(result["recommendation"], "Continue but clarify first")
        self.assertTrue(any("remediation not verified" in r for r in result["recommendation_reasons"]))

    def test_confirmed_request_to_pay_is_not_recommended(self):
        result = score.evaluate(case(risks=[risk(2, scope="isolated", same_team=False)]))
        self.assertEqual(result["recommendation"], "Not recommended")


class RecommendationTest(unittest.TestCase):
    def test_good_benefits_poor_mentoring(self):
        data = case()
        data["groups"]["4"]["score"] = 5
        data["groups"]["7"]["score"] = 2
        result = score.evaluate(data)
        self.assertEqual(result["recommendation"], "Think carefully")

    def test_unknown_role_team(self):
        result = score.evaluate(case(role_team_known=False))
        self.assertEqual(result["recommendation"], "Continue but clarify first")

    def test_total_score_does_not_decide(self):
        # A high total but an unscored core group still needs clarifying.
        data = case()
        data["groups"]["7"] = {"confidence": "Low"}
        result = score.evaluate(data)
        self.assertGreaterEqual(result["workplace_quality_score"][0], 75)
        self.assertEqual(result["recommendation"], "Continue but clarify first")


class HighAndWarningTest(unittest.TestCase):
    def test_verified_high_not_mitigated_thinks_carefully(self):
        result = score.evaluate(case(risks=[risk(8, scope="isolated")]))
        self.assertEqual(result["risk_level"], "high")
        self.assertEqual(result["recommendation"], "Think carefully")

    def test_unverified_high_needs_clarifying(self):
        result = score.evaluate(case(risks=[risk(8, status="suspected", scope="isolated", sources=1)]))
        self.assertEqual(result["recommendation"], "Continue but clarify first")

    def test_mitigated_high_still_blocks_go_ahead(self):
        result = score.evaluate(case(risks=[risk(8, scope="isolated", mitigated=True)]))
        self.assertEqual(result["recommendation"], "Continue but clarify first")

    def test_resolved_high_does_not_block(self):
        result = score.evaluate(case(risks=[risk(8, scope="isolated", resolved=True)]))
        self.assertEqual(result["recommendation"], "Go ahead")
        self.assertEqual(result["risk_level"], "none")
        self.assertEqual(len(result["risks"]), 1)

    def test_minor_warning_allows_go_ahead_and_is_disclosed(self):
        result = score.evaluate(case(risks=[risk(9, scope="isolated", touches_priority=False)]))
        self.assertEqual(result["recommendation"], "Go ahead")
        self.assertEqual(result["risk_level"], "warning")
        disclosed = result["open_warnings_disclosed"]
        self.assertEqual([d["id"] for d in disclosed], ["r9"])
        self.assertIn("does not touch", disclosed[0]["why"])

    def test_mitigated_priority_warning_allows_go_ahead(self):
        result = score.evaluate(case(risks=[risk(10, scope="isolated", touches_priority=True, mitigated=True)]))
        self.assertEqual(result["recommendation"], "Go ahead")
        self.assertEqual(result["open_warnings_disclosed"][0]["why"], "mitigated")

    def test_one_priority_warning_needs_clarifying(self):
        result = score.evaluate(case(risks=[risk(9, scope="isolated", touches_priority=True)]))
        self.assertEqual(result["recommendation"], "Continue but clarify first")

    def test_unknown_priority_counts_as_touching(self):
        result = score.evaluate(case(risks=[risk(9, scope="isolated")]))
        self.assertEqual(result["recommendation"], "Continue but clarify first")

    def test_two_priority_warnings_think_carefully(self):
        risks = [risk(9, scope="isolated", touches_priority=True), risk(10, scope="isolated", touches_priority=True)]
        result = score.evaluate(case(risks=risks))
        self.assertEqual(result["recommendation"], "Think carefully")

    def test_many_minor_warnings_do_not_block(self):
        risks = [risk(9, scope="isolated", touches_priority=False), risk(10, scope="isolated", touches_priority=False)]
        result = score.evaluate(case(risks=risks))
        self.assertEqual(result["recommendation"], "Go ahead")
        self.assertEqual(len(result["open_warnings_disclosed"]), 2)

    def test_only_signal_8_is_high(self):
        self.assertEqual(score.HIGH_FLAGS, {8})

    def test_signal_7_is_a_warning(self):
        minor = score.evaluate(case(risks=[risk(7, scope="isolated", touches_priority=False)]))
        self.assertEqual(minor["risks"][0]["severity"], "warning")
        self.assertEqual(minor["recommendation"], "Go ahead")
        priority = score.evaluate(case(risks=[risk(7, scope="isolated", touches_priority=True)]))
        self.assertEqual(priority["recommendation"], "Continue but clarify first")

    def test_resolved_critical_no_cap(self):
        result = score.evaluate(case(risks=[risk(4, resolved=True)]))
        self.assertIsNone(result["cap_applied"])
        self.assertEqual(result["group_scores"]["4"], [4.0, 4.0])
        self.assertEqual(result["recommendation"], "Go ahead")


class GroupLimitTest(unittest.TestCase):
    def test_direct_verified_high_limits_group_to_one(self):
        result = score.evaluate(case(risks=[risk(8, scope="systemic")]))
        self.assertEqual(result["group_scores"]["3"], [1.0, 1.0])
        self.assertTrue(any("limits the score" in n for n in result["notes"]))

    def test_direct_verified_warning_limits_group_to_three(self):
        data = case(risks=[risk(10, scope="isolated", same_team=True, touches_priority=False)])
        data["groups"]["4"]["score"] = 5
        result = score.evaluate(data)
        self.assertEqual(result["group_scores"]["4"], [3.0, 3.0])

    def test_mitigated_warning_does_not_limit_group(self):
        data = case(risks=[risk(10, scope="isolated", same_team=True, mitigated=True)])
        data["groups"]["4"]["score"] = 5
        result = score.evaluate(data)
        self.assertEqual(result["group_scores"]["4"], [5.0, 5.0])

    def test_other_team_warning_does_not_limit_group(self):
        data = case(risks=[risk(10, scope="isolated", same_team=False)])
        data["groups"]["4"]["score"] = 5
        result = score.evaluate(data)
        self.assertEqual(result["group_scores"]["4"], [5.0, 5.0])


class CapRangeTest(unittest.TestCase):
    def test_cap_keeps_a_range(self):
        self.assertEqual(score.apply_cap((30, 70), 40), ((30, 40), True))

    def test_cap_on_both_ends(self):
        self.assertEqual(score.apply_cap((50, 70), 40), ((40, 40), True))

    def test_cap_that_changes_nothing(self):
        self.assertEqual(score.apply_cap((30, 35), 40), ((30, 35), False))

    def test_format_keeps_range_and_says_capped(self):
        result = {"workplace_quality_score": [30, 40], "workplace_quality_score_before_cap": [30, 70],
                  "cap_applied": 40, "cap_changed_score": True, "no_total_reason": None}
        self.assertEqual(score.format_total(result), "30–40 (risk-capped at 40; before cap 30–70)")

    def test_format_single_number_only_when_ends_equal(self):
        result = {"workplace_quality_score": [40, 40], "workplace_quality_score_before_cap": [50, 70],
                  "cap_applied": 40, "cap_changed_score": True, "no_total_reason": None}
        self.assertEqual(score.format_total(result), "40 (risk-capped at 40; before cap 50–70)")

    def test_evaluate_keeps_range_under_cap(self):
        # Isolated confirmed Critical caps at 60; a wide range in group 5 crosses it.
        data = case(risks=[risk(5, scope="isolated", same_team=False)])
        data["groups"]["5"] = {"confidence": "Medium", "score_range": [0, 5]}
        data["groups"]["7"]["score"] = 1
        result = score.evaluate(data)
        low, high = result["workplace_quality_score"]
        before = result["workplace_quality_score_before_cap"]
        self.assertLess(low, high)
        self.assertEqual(high, 60)
        self.assertGreater(before[1], 60)
        self.assertTrue(result["cap_changed_score"])
        self.assertIn("risk-capped at 60", score.render(result))

    def test_cap_noted_even_when_score_is_lower(self):
        data = case(risks=[risk(5, scope="isolated", same_team=False)])
        for key in score.SCORED_GROUPS:
            data["groups"][key]["score"] = 2
        result = score.evaluate(data)
        self.assertFalse(result["cap_changed_score"])
        self.assertIn("risk cap 60 applies", score.format_total(result))


class SourceIntegrityTest(unittest.TestCase):
    def test_flag_11_is_rejected_as_company_risk(self):
        with self.assertRaises(score.InputError):
            score.evaluate(case(risks=[risk(11, scope="isolated")]))

    def test_source_integrity_is_listed_but_does_not_count(self):
        data = case(source_integrity=[{"id": "s1", "source": "[7]", "reliable_content_kept": False}])
        result = score.evaluate(data)
        self.assertEqual(result["recommendation"], "Go ahead")
        self.assertEqual(result["risk_level"], "none")
        self.assertEqual(result["source_integrity"][0]["source"], "[7]")
        self.assertIn("not company risk", score.render(result))


class EvidenceSufficiencyTest(unittest.TestCase):
    def test_social_only_evidence_is_not_enough(self):
        data = case()
        data["groups"]["5"]["evidence"] = {"best_tier": "C", "independent_clusters": 5, "publishers": 3}
        result = score.evaluate(data)
        self.assertIsNone(result["group_scores"]["5"])
        self.assertEqual(result["group_confidence"]["5"], "Low")

    def test_two_reviews_on_one_platform_are_not_enough(self):
        data = case()
        data["groups"]["6"]["evidence"] = {"best_tier": "B2", "independent_clusters": 2, "publishers": 1}
        result = score.evaluate(data)
        self.assertIsNone(result["group_scores"]["6"])

    def test_three_reviews_on_one_platform_are_enough_but_not_high(self):
        data = case()
        data["groups"]["7"]["evidence"] = {"best_tier": "B2", "independent_clusters": 3, "publishers": 1}
        result = score.evaluate(data)
        self.assertEqual(result["group_scores"]["7"], [5.0, 5.0])
        self.assertEqual(result["group_confidence"]["7"], "Medium")

    def test_evidence_older_than_36_months_is_not_enough(self):
        data = case()
        data["groups"]["2"]["evidence"] = {"best_tier": "B1", "independent_clusters": 2, "publishers": 2,
                                           "newest_evidence_date": "2023-06-01"}
        result = score.evaluate(data)
        self.assertIsNone(result["group_scores"]["2"])

    def test_groups_without_evidence_summary_are_listed(self):
        result = score.evaluate(case())
        self.assertTrue(any("not checked by the script" in n for n in result["notes"]))


def req(rid, priority="must", status="met", evidence="CV: project line", **extra):
    item = {"id": rid, "priority": priority, "status": status}
    if evidence is not None:
        item["evidence"] = evidence
    item.update(extra)
    return item


class RoleFitTest(unittest.TestCase):
    def test_weights_sum_to_100(self):
        self.assertEqual(sum(score.ROLE_FIT_WEIGHTS.values()), 100)

    def test_must_have_counts_twice(self):
        role_fit = {"requirements": [req("a", "must", "met"), req("b", "nice", "not_met", evidence=None)],
                    "growth": 5, "priorities": 5, "level": 5}
        result = score.evaluate(case(role_fit=role_fit))["role_fit"]
        # skills = 2 / 3 of full credit = 3.33 / 5
        self.assertAlmostEqual(result["parts"]["skills"], 3.33, places=2)
        self.assertEqual(result["score"], round((35 * 3.33 + 30 * 5 + 20 * 5 + 15 * 5) / 100 / 5 * 100))

    def test_keyword_only_is_partial_and_listed_as_gap(self):
        role_fit = {"requirements": [req("jest", "must", "partial", evidence="CV skills list: Jest")],
                    "growth": 4, "level": 4}
        result = score.evaluate(case(role_fit=role_fit))["role_fit"]
        self.assertEqual(result["parts"]["skills"], 2.5)
        self.assertEqual(result["must_have_gaps"], [{"id": "jest", "status": "partial"}])

    def test_inferred_match_counts_as_partial(self):
        role_fit = {"requirements": [req("next", "must", "met", inference=True)], "growth": 4, "level": 4}
        result = score.evaluate(case(role_fit=role_fit))["role_fit"]
        self.assertEqual(result["parts"]["skills"], 2.5)
        self.assertTrue(any("inference" in n for n in result["notes"]))

    def test_missing_priorities_are_not_scored_not_guessed(self):
        role_fit = {"requirements": [req("a")], "growth": 4, "level": 5}
        result = score.evaluate(case(role_fit=role_fit))["role_fit"]
        self.assertIsNone(result["parts"]["priorities"])
        self.assertEqual(result["coverage"], 80)
        self.assertIsNotNone(result["score"])

    def test_no_requirements_means_not_enough_basis(self):
        result = score.evaluate(case(role_fit={"requirements": [], "growth": 4, "level": 5}))["role_fit"]
        self.assertIsNone(result["score"])
        self.assertIn("Not enough basis", result["no_score_reason"])

    def test_low_coverage_means_not_enough_basis(self):
        result = score.evaluate(case(role_fit={"requirements": [req("a")]}))["role_fit"]
        self.assertEqual(result["coverage"], 35)
        self.assertIsNone(result["score"])
        self.assertEqual(result["parts"]["skills"], 5.0)

    def test_role_fit_never_changes_recommendation(self):
        weak = {"requirements": [req("a", "must", "not_met", evidence=None)], "growth": 0, "priorities": 0, "level": 0}
        result = score.evaluate(case(role_fit=weak))
        self.assertEqual(result["role_fit"]["score"], 0)
        self.assertEqual(result["recommendation"], "Go ahead")
        self.assertEqual(result["workplace_quality_score"], [85, 85])

    def test_no_cv_means_no_role_fit(self):
        result = score.evaluate(case())
        self.assertIsNone(result["role_fit"])
        self.assertNotIn("Role Fit", score.render(result))

    def test_rejects_met_without_evidence(self):
        with self.assertRaises(score.InputError):
            score.evaluate(case(role_fit={"requirements": [req("a", evidence=None)]}))

    def test_rejects_bad_priority(self):
        with self.assertRaises(score.InputError):
            score.evaluate(case(role_fit={"requirements": [req("a", priority="maybe")]}))

    def test_render_shows_parts_and_gaps(self):
        role_fit = {"requirements": [req("ts", "must", "not_met", evidence=None)], "growth": 3, "level": 3}
        text = score.render(score.evaluate(case(role_fit=role_fit)))
        self.assertIn("Role Fit Score", text)
        self.assertIn("priorities (20): not scored", text)
        self.assertIn("Must-have gap: ts (not met)", text)


class InputTest(unittest.TestCase):
    def test_rejects_bad_confidence(self):
        data = case()
        data["groups"]["2"]["confidence"] = "Very high"
        with self.assertRaises(score.InputError):
            score.evaluate(data)

    def test_rejects_score_out_of_range(self):
        data = case()
        data["groups"]["2"]["score"] = 6
        with self.assertRaises(score.InputError):
            score.evaluate(data)

    def test_rejects_missing_group(self):
        data = case()
        del data["groups"]["6"]
        with self.assertRaises(score.InputError):
            score.evaluate(data)

    def test_rejects_unknown_flag(self):
        with self.assertRaises(score.InputError):
            score.evaluate(case(risks=[risk(12)]))

    def test_rejects_mitigated_critical(self):
        with self.assertRaises(score.InputError):
            score.evaluate(case(risks=[risk(4, mitigated=True)]))

    def test_rejects_bad_tier(self):
        data = case()
        data["groups"]["2"]["evidence"] = {"best_tier": "Z", "independent_clusters": 1, "publishers": 1}
        with self.assertRaises(score.InputError):
            score.evaluate(data)

    def test_rejects_bad_date(self):
        with self.assertRaises(score.InputError):
            score.evaluate(case(assessment_date="21/12/2026"))


class CliTest(unittest.TestCase):
    def run_cli(self, content, *args):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "evidence.json")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(content)
            out, err = StringIO(), StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = score.main([path, *args])
            return code, out.getvalue(), err.getvalue()

    def test_markdown_output(self):
        code, out, _ = self.run_cli(json.dumps(case()))
        self.assertEqual(code, 0)
        self.assertIn("Recommendation: Go ahead", out)
        self.assertIn("You are the one who decides.", out)

    def test_json_output(self):
        code, out, _ = self.run_cli(json.dumps(case()), "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["recommendation"], "Go ahead")

    def test_invalid_json(self):
        code, _, err = self.run_cli("{not json")
        self.assertEqual(code, 2)
        self.assertIn("not valid JSON", err)

    def test_input_error_message(self):
        bad = case()
        bad["groups"]["2"]["score"] = 9
        code, _, err = self.run_cli(json.dumps(bad))
        self.assertEqual(code, 2)
        self.assertIn("groups.2.score", err)


if __name__ == "__main__":
    unittest.main()
