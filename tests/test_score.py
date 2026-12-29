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
        data = case(risks=[risk(3, scope_basis=["official_company_wide"])])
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

    def thin_evidence(self, **changes):
        data = case(**changes)
        for key in ("2", "3", "6", "7"):
            data["groups"][key] = {"confidence": "Low"}
        return data

    def test_isolated_confirmed_critical_beats_low_coverage(self):
        result = score.evaluate(self.thin_evidence(risks=[risk(5, scope="isolated", same_team=False)]))
        self.assertLess(result["evidence_coverage"], 50)
        self.assertEqual(result["recommendation"], "Think carefully")
        self.assertIsNone(result["workplace_quality_score"])
        self.assertIsNone(result["cap_applied"])
        self.assertTrue(any("no overall score" in r for r in result["recommendation_reasons"]))

    def test_isolated_confirmed_critical_in_unknown_team_beats_low_confidence(self):
        data = case(risks=[risk(5, scope="isolated", same_team=None)], role_team_known=False)
        data["groups"]["5"] = {"confidence": "Low"}
        result = score.evaluate(data)
        self.assertEqual(result["overall_confidence"], "Low")
        self.assertEqual(result["recommendation"], "Think carefully")
        self.assertIsNone(result["workplace_quality_score"])

    def test_suspected_critical_with_thin_evidence_keeps_not_enough_basis(self):
        for sources in (1, 2):
            data = self.thin_evidence(risks=[risk(5, status="suspected", scope="isolated", same_team=False, sources=sources)])
            result = score.evaluate(data)
            self.assertEqual(result["recommendation"], "Not enough basis", sources)

    def test_direct_critical_still_beats_isolated_one(self):
        risks = [risk(5, scope="isolated", same_team=False), risk(3, scope="systemic")]
        result = score.evaluate(self.thin_evidence(risks=risks))
        self.assertEqual(result["recommendation"], "Not recommended")

    def test_isolated_problem_in_the_role_team(self):
        result = score.evaluate(case(risks=[risk(5, scope="isolated", same_team=True)]))
        self.assertEqual(result["recommendation"], "Not recommended")
        self.assertEqual(result["cap_applied"], 40)

    def test_court_ruling_is_systemic_whatever_the_given_scope(self):
        result = score.evaluate(case(risks=[risk(3, scope="isolated", same_team=False, scope_basis=["official_company_wide"])]))
        self.assertEqual(result["risks"][0]["scope"], "systemic")
        self.assertTrue(result["risks"][0]["scope_raised"])
        self.assertEqual(result["recommendation"], "Not recommended")

    def test_each_scope_basis_makes_a_risk_systemic(self):
        for basis in ("several_teams", "company_policy"):
            result = score.evaluate(case(risks=[risk(4, scope="isolated", same_team=False, scope_basis=[basis])]))
            self.assertEqual(result["risks"][0]["scope"], "systemic", basis)
            self.assertEqual(result["recommendation"], "Not recommended", basis)

    def test_one_team_late_twice_six_months_apart_stays_a_team_issue(self):
        # Late pay in one team in 2025-03 and again in 2026-01: lasting, not company-wide.
        result = score.evaluate(case(risks=[risk(3, scope="isolated", same_team=False, date="2026-01-15")]))
        self.assertEqual(result["risks"][0]["scope"], "isolated")
        self.assertEqual(result["risk_level"], "critical confirmed (isolated)")
        self.assertEqual(result["recommendation"], "Think carefully")
        with self.assertRaises(score.InputError) as caught:
            score.evaluate(case(risks=[risk(3, scope="isolated", same_team=False, scope_basis=["several_periods"])]))
        self.assertIn("lasts", str(caught.exception))

    def test_official_document_about_one_unit_keeps_its_scope(self):
        # A ruling about 2 workers of one centre confirms the risk but does not cover the whole company.
        result = score.evaluate(case(risks=[risk(3, scope="isolated", same_team=False)]))
        self.assertEqual(result["risks"][0]["scope"], "isolated")
        with self.assertRaises(score.InputError):
            score.evaluate(case(risks=[risk(3, scope_basis=["official_act"])]))

    def test_unknown_scope_basis_is_rejected(self):
        with self.assertRaises(score.InputError):
            score.evaluate(case(risks=[risk(4, scope_basis=["many_reviews"])]))

    def test_no_registration_flag_is_always_systemic(self):
        result = score.evaluate(case(risks=[risk(1, scope="isolated", same_team=False)]))
        self.assertEqual(result["risks"][0]["scope"], "systemic")

    def test_wage_reports_from_another_team_keep_their_scope(self):
        # Regression: employee reports of late wages in another team are not a legal-entity signal.
        result = score.evaluate(case(risks=[risk(3, scope="isolated", same_team=False)]))
        self.assertEqual(result["risks"][0]["scope"], "isolated")
        self.assertEqual(result["risk_level"], "critical confirmed (isolated)")
        self.assertEqual(result["recommendation"], "Think carefully")
        self.assertEqual(result["cap_applied"], 60)

    def test_wage_reports_in_the_role_team_still_block(self):
        result = score.evaluate(case(risks=[risk(3, scope="isolated", same_team=True)]))
        self.assertEqual(result["recommendation"], "Not recommended")
        self.assertEqual(result["cap_applied"], 40)

    def test_signal_3_without_scope_basis_keeps_given_scope(self):
        result = score.evaluate(case(risks=[risk(3, scope="systemic")]))
        self.assertEqual(result["risks"][0]["scope"], "systemic")
        self.assertEqual(result["risks"][0]["scope_basis"], [])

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


class RegistrationFieldTest(unittest.TestCase):
    def test_registration_fields_are_required(self):
        data = case()
        del data["registration_found"]
        with self.assertRaises(score.InputError):
            score.evaluate(data)

    def test_unverified_registration_is_noted_not_treated_as_missing(self):
        result = score.evaluate(case(registration_found=None))
        self.assertNotEqual(result["recommendation"], "Not recommended")
        self.assertTrue(any("could not be verified" in n for n in result["notes"]))

    def test_unverified_registration_with_high_legal_confidence_is_flagged(self):
        result = score.evaluate(case(operating=None))
        self.assertTrue(any("Group 1 confidence is High" in n for n in result["notes"]))


class PostingLabelTest(unittest.TestCase):
    """The pay-to-apply label applies to the post or offer under review, not to the company."""

    def test_unverified_post_that_requires_payment_is_labelled_alone(self):
        # True case: a pasted post says candidates must pay a deposit to be hired; who posted it is unknown.
        result = score.evaluate(case(posting={"payment": "condition", "issuer_verified": False}))
        self.assertEqual(result["posting"]["label"], "Not recommended")
        self.assertNotEqual(result["recommendation"], "Not recommended")
        self.assertEqual(result["risk_level"], "none")
        self.assertIn("not counted in the company assessment", result["posting"]["reasons"][0])

    def test_unverified_post_does_not_change_company_result(self):
        without = score.evaluate(case())
        with_post = score.evaluate(case(posting={"payment": "condition", "issuer_verified": False}))
        for key in ("recommendation", "workplace_quality_score", "risk_level", "group_scores"):
            self.assertEqual(without[key], with_post[key])

    def test_unverified_post_next_to_a_flag_2_risk_asks_to_check_the_basis(self):
        result = score.evaluate(case(
            risks=[risk(2, status="suspected", sources=1)],
            posting={"payment": "condition", "issuer_verified": False},
        ))
        self.assertTrue(any("does not rest on the unverified post" in n for n in result["notes"]))

    def test_company_issued_offer_that_requires_payment_confirms_signal_2(self):
        # True case: the company's own offer letter asks for a deposit before the start date.
        result = score.evaluate(case(
            risks=[risk(2, sources=1)],
            posting={"payment": "condition", "issuer_verified": True},
        ))
        self.assertEqual(result["posting"]["label"], "Not recommended")
        self.assertEqual(result["recommendation"], "Not recommended")
        self.assertIn("counts it as confirmed signal 2", result["posting"]["reasons"][0])

    def test_company_issued_payment_condition_needs_the_confirmed_risk(self):
        for risks in ([], [risk(2, status="suspected", sources=1)], [risk(2, resolved=True)]):
            with self.assertRaises(score.InputError):
                score.evaluate(case(risks=risks, posting={"payment": "condition", "issuer_verified": True}))

    def test_unclear_payment_gives_no_label_and_asks_first(self):
        # Easy false positive: "chuẩn bị 500k chi phí hồ sơ" without saying it is required or who gets it.
        result = score.evaluate(case(posting={"payment": "unclear", "issuer_verified": False}))
        self.assertIsNone(result["posting"]["label"])
        self.assertNotEqual(result["recommendation"], "Not recommended")
        self.assertTrue(any("not clear that paying is a condition" in n for n in result["notes"]))
        self.assertIn("no label yet", score.render(result))

    def test_payment_that_is_not_a_hiring_condition_gives_no_label(self):
        # Easy false positives: an optional paid course, a certification the company pays for,
        # a health check paid at a clinic for the hiring paperwork.
        for verified in (True, False):
            result = score.evaluate(case(posting={"payment": "not_condition", "issuer_verified": verified}))
            self.assertIsNone(result["posting"]["label"])
            self.assertEqual(result["recommendation"], score.evaluate(case())["recommendation"])
            self.assertTrue(any("not signal 2" in n for n in result["notes"]))
            self.assertNotIn("Post or offer under review", score.render(result))

    def test_posting_label_is_shown_apart_from_the_company_recommendation(self):
        text = score.render(score.evaluate(case(posting={"payment": "condition", "issuer_verified": False})))
        self.assertIn("- Post or offer under review: Not recommended (this post or offer only", text)
        self.assertIn("- Recommendation: Go ahead", text)

    def test_no_posting_block_means_no_posting_output(self):
        result = score.evaluate(case())
        self.assertIsNone(result["posting"])
        self.assertNotIn("Post or offer under review", score.render(result))

    def test_posting_fields_are_checked(self):
        bad = [
            "condition",
            {"payment": "yes", "issuer_verified": False},
            {"payment": "condition"},
            {"payment": "condition", "issuer_verified": "no"},
            {"issuer_verified": False},
        ]
        for posting in bad:
            with self.assertRaises(score.InputError):
                score.evaluate(case(posting=posting))


class UnverifiedPostSignalsTest(unittest.TestCase):
    """Every warning sign taken from a post whose issuer is not verified counts for that post only."""

    def test_signals_from_an_unverified_post_stay_with_the_post(self):
        # Contact only through social media (9) and an unusual offer clause (10) in a post nobody verified.
        without = score.evaluate(case())
        result = score.evaluate(case(posting={"signals": [9, 10], "issuer_verified": False}))
        self.assertEqual([x["flag"] for x in result["posting"]["signals"]], [9, 10])
        self.assertFalse(result["posting"]["counts_for_company"])
        self.assertIsNone(result["posting"]["label"])
        for key in ("recommendation", "risk_level", "group_scores", "open_warnings_disclosed", "risks"):
            self.assertEqual(without[key], result[key])

    def test_unverified_scam_post_lists_payment_first_and_keeps_all_signs_off_the_company(self):
        result = score.evaluate(case(posting={"payment": "condition", "signals": [9], "issuer_verified": False}))
        self.assertEqual([x["flag"] for x in result["posting"]["signals"]], [2, 9])
        self.assertEqual(result["posting"]["signals"][0]["severity"], "critical")
        self.assertEqual(result["risk_level"], "none")
        text = score.render(result)
        self.assertIn("counted for this post or offer only, not for the company): signal 2 (critical), signal 9 (warning)", text)

    def test_company_risk_with_the_same_signal_asks_to_check_its_basis(self):
        result = score.evaluate(case(
            risks=[risk(9, status="suspected", scope="isolated", sources=1)],
            posting={"signals": [9], "issuer_verified": False},
        ))
        self.assertTrue(any("r9 (signal 9) does not rest on the unverified post" in n for n in result["notes"]))

    def test_unrelated_company_risk_gets_no_check_note(self):
        result = score.evaluate(case(
            risks=[risk(8, status="suspected", sources=1)],
            posting={"signals": [9], "issuer_verified": False},
        ))
        self.assertFalse(any("does not rest on the unverified post" in n for n in result["notes"]))

    def test_signals_from_a_verified_post_must_be_company_risks(self):
        posting = {"signals": [9], "issuer_verified": True}
        with self.assertRaises(score.InputError):
            score.evaluate(case(posting=posting))
        result = score.evaluate(case(risks=[risk(9, scope="isolated", same_team=True)], posting=posting))
        self.assertTrue(result["posting"]["counts_for_company"])
        self.assertIn("also counted in the company risks", score.render(result))

    def test_post_signal_values_are_checked(self):
        for signals in ([2], [1], [11], [0], ["9"], [True], [9, 9], "9"):
            with self.assertRaises(score.InputError):
                score.evaluate(case(posting={"signals": signals, "issuer_verified": False}))


class GroupNumberTest(unittest.TestCase):
    def test_risk_group_may_be_a_number(self):
        as_number = score.evaluate(case(risks=[risk(10, scope="isolated", same_team=True, group=4)]))
        as_text = score.evaluate(case(risks=[risk(10, scope="isolated", same_team=True, group="4")]))
        self.assertEqual(as_number["group_scores"], as_text["group_scores"])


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


def level(candidate="junior", jd="junior", evidence="CV: 1.5 years as a developer, owned a feature"):
    return {"candidate": candidate, "candidate_evidence": evidence, "jd": jd}


SAME_LEVEL = level()


class RoleFitTest(unittest.TestCase):
    def test_weights_sum_to_100(self):
        self.assertEqual(sum(score.ROLE_FIT_WEIGHTS.values()), 100)

    def test_must_have_counts_twice(self):
        role_fit = {"requirements": [req("a", "must", "met"), req("b", "nice", "not_met", evidence=None)],
                    "growth": 5, "priorities": 5, "level": SAME_LEVEL}
        result = score.evaluate(case(role_fit=role_fit))["role_fit"]
        # skills = 2 / 3 of full credit = 3.33 / 5
        self.assertAlmostEqual(result["parts"]["skills"], 3.33, places=2)
        self.assertEqual(result["score"], round((35 * 3.33 + 30 * 5 + 20 * 5 + 15 * 5) / 100 / 5 * 100))

    def test_keyword_only_is_partial_and_listed_as_gap(self):
        role_fit = {"requirements": [req("jest", "must", "partial", evidence="CV skills list: Jest")],
                    "growth": 4, "level": SAME_LEVEL}
        result = score.evaluate(case(role_fit=role_fit))["role_fit"]
        self.assertEqual(result["parts"]["skills"], 2.5)
        self.assertEqual(result["must_have_gaps"], [{"id": "jest", "status": "partial"}])

    def test_inferred_match_counts_as_partial(self):
        role_fit = {"requirements": [req("next", "must", "met", inference=True)], "growth": 4, "level": SAME_LEVEL}
        result = score.evaluate(case(role_fit=role_fit))["role_fit"]
        self.assertEqual(result["parts"]["skills"], 2.5)
        self.assertTrue(any("inference" in n for n in result["notes"]))

    def test_missing_priorities_are_not_scored_not_guessed(self):
        role_fit = {"requirements": [req("a")], "growth": 4, "level": SAME_LEVEL}
        result = score.evaluate(case(role_fit=role_fit))["role_fit"]
        self.assertIsNone(result["parts"]["priorities"])
        self.assertEqual(result["coverage"], 80)
        self.assertIsNotNone(result["score"])

    def test_no_requirements_means_not_enough_basis(self):
        result = score.evaluate(case(role_fit={"requirements": [], "growth": 4, "level": SAME_LEVEL}))["role_fit"]
        self.assertIsNone(result["score"])
        self.assertIn("Not enough basis", result["no_score_reason"])

    def test_low_coverage_means_not_enough_basis(self):
        result = score.evaluate(case(role_fit={"requirements": [req("a")]}))["role_fit"]
        self.assertEqual(result["coverage"], 35)
        self.assertIsNone(result["score"])
        self.assertEqual(result["parts"]["skills"], 5.0)

    def test_role_fit_never_changes_recommendation(self):
        weak = {"requirements": [req("a", "must", "not_met", evidence=None)], "growth": 0, "priorities": 0,
                "level": level("intern", "senior")}
        result = score.evaluate(case(role_fit=weak))
        self.assertLessEqual(result["role_fit"]["score"], 5)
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
        role_fit = {"requirements": [req("ts", "must", "not_met", evidence=None)], "growth": 3, "level": level("fresher", "junior")}
        text = score.render(score.evaluate(case(role_fit=role_fit)))
        self.assertIn("Role Fit Score", text)
        self.assertIn("priorities (20): not scored", text)
        self.assertIn("Must-have gap: ts (not met)", text)


INDEPENDENT_ROLE_FIT = {"requirements": [req("react"), req("testing", status="partial")], "growth": 4,
                        "priorities": 3, "level": SAME_LEVEL}


class RoleFitIndependenceTest(unittest.TestCase):

    def company_part(self, result):
        return {k: v for k, v in result.items() if k != "role_fit"}

    def test_company_result_is_the_same_with_or_without_role_fit(self):
        scenarios = [
            case(),
            case(risks=[risk(4)]),
            case(risks=[risk(5, scope="isolated", same_team=False)]),
            case(risks=[risk(8, scope="isolated"), risk(9, scope="isolated", touches_priority=True)]),
            case(registration_found=False),
        ]
        for data in scenarios:
            with_cv = copy.deepcopy(data)
            with_cv["role_fit"] = copy.deepcopy(INDEPENDENT_ROLE_FIT)
            self.assertEqual(self.company_part(score.evaluate(data)), self.company_part(score.evaluate(with_cv)))

    def test_role_fit_is_the_same_whatever_the_company_risks(self):
        calm = score.evaluate(case(role_fit=copy.deepcopy(INDEPENDENT_ROLE_FIT)))["role_fit"]
        capped = score.evaluate(case(risks=[risk(4)], role_fit=copy.deepcopy(INDEPENDENT_ROLE_FIT)))["role_fit"]
        closed = score.evaluate(case(registration_found=False, role_fit=copy.deepcopy(INDEPENDENT_ROLE_FIT)))["role_fit"]
        self.assertEqual(calm, capped)
        self.assertEqual(calm, closed)
        # No company cap (40) reaches the Role Fit Score.
        self.assertGreater(capped["score"], 40)

    def test_weights_are_separate(self):
        self.assertEqual(set(score.ROLE_FIT_WEIGHTS) & set(score.WEIGHTS), set())
        self.assertEqual(sum(score.WEIGHTS.values()), 100)
        self.assertEqual(sum(score.ROLE_FIT_WEIGHTS.values()), 100)


class LevelTest(unittest.TestCase):
    def level_part(self, lvl):
        role_fit = {"requirements": [req("a")], "growth": 4, "level": lvl}
        return score.evaluate(case(role_fit=role_fit))["role_fit"]

    def test_scale_5_3_1(self):
        self.assertEqual(self.level_part(level("junior", "junior"))["parts"]["level"], 5.0)
        self.assertEqual(self.level_part(level("fresher", "junior"))["parts"]["level"], 3.0)
        self.assertEqual(self.level_part(level("intern", "middle"))["parts"]["level"], 1.0)

    def test_unknown_candidate_level_is_not_scored(self):
        result = self.level_part(level(candidate=None, evidence=None))
        self.assertIsNone(result["parts"]["level"])
        self.assertTrue(any("candidate level could not be determined" in n for n in result["notes"]))

    def test_unknown_jd_level_is_not_scored(self):
        result = self.level_part(level(jd=None))
        self.assertIsNone(result["parts"]["level"])
        self.assertTrue(any("JD level could not be determined" in n for n in result["notes"]))

    def test_level_from_applied_title_alone_is_not_scored(self):
        # A candidate level with no CV evidence (for example taken from the title applied for) is not used.
        result = self.level_part(level("junior", "junior", evidence=""))
        self.assertIsNone(result["parts"]["level"])
        self.assertTrue(any("no CV evidence" in n for n in result["notes"]))

    def test_rejects_unknown_level_name(self):
        with self.assertRaises(score.InputError):
            self.level_part(level("principal", "junior"))


class RequirementClassificationTest(unittest.TestCase):
    def test_inferred_classification_is_marked_and_not_forced_to_must(self):
        role_fit = {"requirements": [
            req("react", "must", priority_source="inferred"),
            req("graphql", "nice", "not_met", evidence=None, priority_source="inferred"),
        ], "growth": 4, "level": SAME_LEVEL}
        result = score.evaluate(case(role_fit=role_fit))["role_fit"]
        self.assertEqual(result["inferred_classification"], ["react", "graphql"])
        self.assertTrue(any("inferred by the skill" in n and "can change" in n for n in result["notes"]))
        # graphql stays nice to have: 2 of 3 weight met.
        self.assertAlmostEqual(result["parts"]["skills"], 3.33, places=2)

    def test_user_adjusted_classification_is_not_marked_inferred(self):
        role_fit = {"requirements": [req("react", "nice", priority_source="user")], "growth": 4, "level": SAME_LEVEL}
        result = score.evaluate(case(role_fit=role_fit))["role_fit"]
        self.assertEqual(result["inferred_classification"], [])


class RecencyTest(unittest.TestCase):
    def skills(self, **extra):
        role_fit = {"requirements": [req("x", "must", "met", **extra)], "growth": 4, "level": SAME_LEVEL}
        return score.evaluate(case(role_fit=role_fit))["role_fit"]

    def test_old_foundational_experience_still_counts(self):
        result = self.skills(recency="older", skill_kind="foundational")
        self.assertEqual(result["parts"]["skills"], 5.0)
        self.assertEqual(result["must_have_gaps"], [])

    def test_old_fast_moving_experience_counts_as_partial(self):
        result = self.skills(recency="older", skill_kind="fast_moving")
        self.assertEqual(result["parts"]["skills"], 2.5)
        self.assertTrue(any("fast-moving" in n for n in result["notes"]))

    def test_recent_fast_moving_experience_counts_fully(self):
        self.assertEqual(self.skills(recency="recent", skill_kind="fast_moving")["parts"]["skills"], 5.0)


class CvPrivacyTest(unittest.TestCase):
    def test_rejects_email_in_evidence(self):
        with self.assertRaises(score.InputError):
            score.evaluate(case(role_fit={"requirements": [req("a", evidence="Contact: someone@example.com")]}))

    def test_rejects_phone_number_in_evidence(self):
        with self.assertRaises(score.InputError):
            score.evaluate(case(role_fit={"requirements": [req("a", evidence="Phone 0000 000 000")]}))

    def test_rejects_contact_details_in_level_evidence(self):
        lvl = level(evidence="Reach me at +00 000 000 000")
        with self.assertRaises(score.InputError):
            score.evaluate(case(role_fit={"requirements": [req("a")], "level": lvl}))

    def test_report_has_no_contact_details(self):
        role_fit = {"requirements": [req("react", evidence="CV: dashboard project, React, 2025")],
                    "growth": 4, "level": SAME_LEVEL}
        text = score.render(score.evaluate(case(role_fit=role_fit)))
        self.assertNotIn("@", text)

    def test_script_has_no_network_or_write_code(self):
        path = os.path.join(HERE, "..", "company-review", "scripts", "score.py")
        with open(path, encoding="utf-8") as handle:
            source = handle.read()
        for banned in ("import urllib", "import http", "import socket", "import requests", "import smtplib",
                       "import ftplib", "import subprocess", "import shutil", "os.remove", "os.unlink"):
            self.assertNotIn(banned, source)
        self.assertNotRegex(source, r"open\([^)]*['\"][wax]b?\+?['\"]")

    def test_running_the_script_writes_no_files(self):
        role_fit = {"requirements": [req("react")], "growth": 4, "level": SAME_LEVEL}
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "evidence.json")
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(case(role_fit=role_fit), handle)
            before = sorted(os.listdir(tmp))
            with redirect_stdout(StringIO()):
                code = score.main([path])
            self.assertEqual(code, 0)
            self.assertEqual(sorted(os.listdir(tmp)), before)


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
