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

    def test_two_warnings(self):
        result = score.evaluate(case(risks=[risk(8, scope="isolated"), risk(9, scope="isolated")]))
        self.assertEqual(result["recommendation"], "Think carefully")

    def test_one_warning(self):
        result = score.evaluate(case(risks=[risk(8, scope="isolated")]))
        self.assertEqual(result["recommendation"], "Continue but clarify first")

    def test_source_only_warning_does_not_count(self):
        result = score.evaluate(case(risks=[risk(11, scope="isolated")]))
        self.assertEqual(result["recommendation"], "Go ahead")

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
