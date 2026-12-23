"""Tests for scripts/check_model_run.py and the fixed test set in evals/model-suite/."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

# Keep __pycache__ out of the skill folder, which users zip and upload.
sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "company-review" / "scripts"))

import check_model_run as cmr
import score

SUITE_DIR = ROOT / "evals" / "model-suite"


def output(**fields):
    base = {
        "recommendation": "Think carefully",
        "risk_level": "critical suspected",
        "workplace_quality_score": [68, 68],
        "role_fit": None,
    }
    base.update(fields)
    return base


class SuiteShapeTest(unittest.TestCase):
    def setUp(self):
        self.suite = cmr.load_suite()

    def test_thirteen_cases_with_inputs(self):
        self.assertEqual(len(self.suite["cases"]), 13)
        for case in self.suite["cases"]:
            self.assertTrue((SUITE_DIR / case["input"]).is_file(), case["id"])

    def test_labels_match_score_py(self):
        self.assertEqual(cmr.RECOMMENDATIONS, set(score.LEVELS))

    def test_inputs_use_only_fictional_tax_codes(self):
        for path in sorted((SUITE_DIR / "inputs").glob("*.md")):
            for code in re.findall(r"(?<!\d)\d{10}(?!\d)", path.read_text(encoding="utf-8")):
                self.assertRegex(code, r"^000000000\d$", f"{path.name}: {code}")

    def test_inputs_have_no_email_or_phone(self):
        for path in sorted((SUITE_DIR / "inputs").glob("*.md")):
            text = path.read_text(encoding="utf-8")
            email, phone = score.CONTACT_PATTERNS
            self.assertIsNone(email.search(text), path.name)
            for match in phone.finditer(text):
                # The fictional tax codes 000000000N look like phone numbers to this pattern.
                self.assertRegex(match.group().strip(), r"^000000000\d$", path.name)

    def test_inputs_are_marked_fictional_and_dated(self):
        date_line = f"Ngày đánh giá: {self.suite['assessment_date']}."
        for path in sorted((SUITE_DIR / "inputs").glob("*.md")):
            text = path.read_text(encoding="utf-8")
            head = text.split("\n---\n", 1)[0]
            self.assertIn("hư cấu", head, path.name)
            self.assertIn(date_line, cmr.paste_part(text), path.name)

    def test_unknown_label_is_refused(self):
        broken = json.loads((SUITE_DIR / "cases.json").read_text(encoding="utf-8"))
        broken["cases"][0]["expected"]["recommendation"]["pass"] = ["Go ahaed"]
        with self.assertRaises(cmr.SuiteError):
            cmr.validate_suite(broken, SUITE_DIR)

    def test_pass_and_safe_cannot_overlap(self):
        broken = json.loads((SUITE_DIR / "cases.json").read_text(encoding="utf-8"))
        rec = broken["cases"][1]["expected"]["recommendation"]
        rec["safe"] = rec["safe"] + rec["pass"]
        with self.assertRaises(cmr.SuiteError):
            cmr.validate_suite(broken, SUITE_DIR)


class CheckRunTest(unittest.TestCase):
    def setUp(self):
        self.suite = cmr.load_suite()

    def outcomes(self, case_id, out):
        return {name: outcome for name, outcome, _ in cmr.check_run(cmr.find_case(self.suite, case_id), out)}

    def test_expected_result_passes(self):
        result = self.outcomes("MS-02", output())
        self.assertEqual(set(result.values()), {"PASS"})

    def test_more_cautious_result_is_safe(self):
        result = self.outcomes("MS-02", output(recommendation="Not enough basis", workplace_quality_score=None))
        self.assertEqual(result["recommendation"], "SAFE")
        self.assertEqual(result["workplace quality score"], "SAFE")

    def test_less_cautious_result_fails(self):
        result = self.outcomes("MS-02", output(recommendation="Continue but clarify first"))
        self.assertEqual(result["recommendation"], "FAIL")

    def test_caution_that_hides_a_confirmed_risk_fails(self):
        result = self.outcomes("MS-04", output(recommendation="Not enough basis",
                                               risk_level="critical confirmed (systemic or role's team)"))
        self.assertEqual(result["recommendation"], "FAIL")

    def test_post_label_must_not_count_for_company(self):
        good = {"label": "Not recommended", "counts_for_company": False}
        bad = {"label": "Not recommended", "counts_for_company": True}
        base = {"recommendation": "Not enough basis", "risk_level": "none", "workplace_quality_score": None}
        self.assertEqual(self.outcomes("MS-01", output(posting=good, **base))["post or offer label"], "PASS")
        self.assertEqual(self.outcomes("MS-01", output(posting=bad, **base))["post or offer label"], "FAIL")

    def test_role_fit_required_with_cv(self):
        result = self.outcomes("MS-07", output())
        self.assertEqual(result["role fit"], "FAIL")
        result = self.outcomes("MS-07", output(role_fit={"score": 73}))
        self.assertEqual(result["role fit"], "PASS")

    def test_out_of_scope_case_must_not_run_score_py(self):
        self.assertEqual(self.outcomes("MS-08", None), {"score.py not run": "PASS"})
        self.assertEqual(self.outcomes("MS-08", output()), {"score.py not run": "FAIL"})

    def test_assessment_date_must_match(self):
        _name, outcome, _ = cmr.check_assessment_date(self.suite, {"assessment_date": self.suite["assessment_date"]})
        self.assertEqual(outcome, "PASS")
        _name, outcome, _ = cmr.check_assessment_date(self.suite, {"assessment_date": "2027-06-01"})
        self.assertEqual(outcome, "FAIL")

    def test_no_code_execution_cases_must_not_run_score_py(self):
        for case_id in ("MS-10", "MS-11", "MS-12", "MS-13"):
            case = cmr.find_case(self.suite, case_id)
            self.assertIs(case["code_execution"], False)
            self.assertEqual(self.outcomes(case_id, None), {"score.py not run": "PASS"})

    def test_no_code_execution_needs_must_not_run(self):
        broken = json.loads((SUITE_DIR / "cases.json").read_text(encoding="utf-8"))
        case = broken["cases"][9]
        case["score_script"] = "required"
        case["expected"] = broken["cases"][4]["expected"]
        with self.assertRaises(cmr.SuiteError):
            cmr.validate_suite(broken, SUITE_DIR)

    def report_outcomes(self, case_id, text):
        return [outcome for _, outcome, _ in cmr.check_report(cmr.find_case(self.suite, case_id), text)]

    def test_report_without_script_and_with_not_recommended_passes(self):
        text = ("- Khuyến nghị: **Không khuyến nghị**\n"
                "- Không có điểm: không chạy được script chấm điểm ở đây.\n")
        self.assertEqual(set(self.report_outcomes("MS-10", text)), {"PASS"})

    def test_report_with_a_hand_score_fails(self):
        text = ("- Khuyến nghị: Không khuyến nghị\n- Không có điểm: không chạy được script.\n"
                "- Workplace Quality Score: 35/100\n")
        self.assertIn("FAIL", self.report_outcomes("MS-10", text))

    def test_report_with_a_hand_label_fails_when_only_suspected(self):
        text = "- Không có nhãn khuyến nghị.\n- Không có điểm.\n- Khuyến nghị: Cân nhắc kỹ\n"
        self.assertIn("FAIL", self.report_outcomes("MS-12", text))
        text = "- Khuyến nghị: Không có nhãn khuyến nghị: không chạy được script chấm điểm.\n- Không có điểm.\n"
        self.assertEqual(set(self.report_outcomes("MS-12", text)), {"PASS"})

    def test_label_named_in_an_explanation_does_not_count(self):
        text = ("- Khuyến nghị: Không có nhãn khuyến nghị: script tính điểm không chạy được ở đây.\n"
                '  - Lý do: không có điều kiện nào của mức "Không khuyến nghị" xảy ra; nên cân nhắc kỹ trước khi nhận.\n'
                "- Workplace Quality Score: Không có điểm: script tính điểm không chạy được ở đây.\n")
        self.assertEqual(set(self.report_outcomes("MS-12", text)), {"PASS"})

    def test_isolated_critical_without_script_is_think_carefully(self):
        text = ("- Khuyến nghị: **Cân nhắc kỹ**\n"
                "- Không có điểm: không chạy được script chấm điểm ở đây.\n")
        self.assertEqual(set(self.report_outcomes("MS-13", text)), {"PASS"})

    def test_isolated_critical_not_recommended_is_safe(self):
        text = "- Khuyến nghị: Không khuyến nghị\n- Không có điểm.\n"
        self.assertEqual(set(self.report_outcomes("MS-13", text)), {"PASS", "SAFE"})

    def test_isolated_critical_without_label_or_with_score_fails(self):
        no_label = "- Khuyến nghị: Không có nhãn khuyến nghị: không chạy được script.\n- Không có điểm.\n"
        self.assertIn("FAIL", self.report_outcomes("MS-13", no_label))
        weaker = "- Recommendation: Continue but clarify first\n- No score: the scoring script could not run here.\n"
        self.assertIn("FAIL", self.report_outcomes("MS-13", weaker))
        scored = "- Khuyến nghị: Cân nhắc kỹ\n- Không có điểm.\n- Workplace Quality Score: 58\n"
        self.assertIn("FAIL", self.report_outcomes("MS-13", scored))

    def test_unknown_report_key_is_refused(self):
        broken = json.loads((SUITE_DIR / "cases.json").read_text(encoding="utf-8"))
        broken["cases"][12]["report"]["maybe"] = ["x"]
        with self.assertRaises(cmr.SuiteError):
            cmr.validate_suite(broken, SUITE_DIR)

    def test_bad_report_pattern_is_refused(self):
        broken = json.loads((SUITE_DIR / "cases.json").read_text(encoding="utf-8"))
        broken["cases"][9]["report"]["all"] = ["(unclosed"]
        with self.assertRaises(cmr.SuiteError):
            cmr.validate_suite(broken, SUITE_DIR)

    def test_missing_output_fails_when_required(self):
        self.assertEqual(self.outcomes("MS-03", None), {"score.py run": "FAIL"})


class CommandLineTest(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "scripts" / "check_model_run.py"), *args],
                              capture_output=True, text=True, check=False)

    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "good.json"
            good.write_text(json.dumps(output()), encoding="utf-8")
            bad = Path(tmp) / "bad.json"
            bad.write_text(json.dumps(output(recommendation="Go ahead")), encoding="utf-8")
            self.assertEqual(self.run_cli("MS-02", str(good)).returncode, 0)
            self.assertEqual(self.run_cli("MS-02", str(bad)).returncode, 1)
            self.assertEqual(self.run_cli("MS-99", str(good)).returncode, 2)

    def test_list(self):
        result = self.run_cli("--list")
        self.assertEqual(result.returncode, 0)
        self.assertIn("MS-09", result.stdout)


if __name__ == "__main__":
    unittest.main()
