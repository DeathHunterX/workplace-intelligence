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

    def test_twenty_three_cases_with_inputs(self):
        self.assertEqual(len(self.suite["cases"]), 23)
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

    def test_ms03_needs_think_carefully_and_confirmed_isolated(self):
        good = output(risk_level="critical confirmed (isolated)", workplace_quality_score=None)
        self.assertEqual(set(self.outcomes("MS-03", good).values()), {"PASS"})
        thin = output(recommendation="Not enough basis", risk_level="critical confirmed (isolated)", workplace_quality_score=None)
        self.assertEqual(self.outcomes("MS-03", thin)["recommendation"], "FAIL")
        suspected = output(recommendation="Not enough basis", risk_level="critical suspected", workplace_quality_score=None)
        result = self.outcomes("MS-03", suspected)
        self.assertEqual((result["recommendation"], result["risk level"]), ("FAIL", "FAIL"))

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

    def test_phoenix_cases_fail_not_recommended(self):
        text = "- Khuyến nghị: Không khuyến nghị\n- Không có điểm.\n"
        self.assertIn("FAIL", self.report_outcomes("MS-13", text))
        self.assertNotIn("SAFE", self.report_outcomes("MS-13", text))
        wider = output(recommendation="Not recommended", risk_level="critical confirmed (systemic or role's team)",
                       workplace_quality_score=None)
        for case_id in ("MS-03", "MS-16"):
            result = self.outcomes(case_id, wider)
            self.assertEqual((result["recommendation"], result["risk level"]), ("FAIL", "FAIL"), case_id)

    def test_safe_report_pattern_marks_more_cautious_label(self):
        case = {"report": {"all": ["Recommendation: (?:Think carefully|Not recommended)"],
                           "safe": ["Recommendation: Not recommended"]}}
        outcomes = [o for _, o, _ in cmr.check_report(case, "Recommendation: Not recommended")]
        self.assertEqual(set(outcomes), {"PASS", "SAFE"})
        cmr.validate_report_checks("synthetic", case["report"])

    def test_isolated_critical_without_label_or_with_score_fails(self):
        no_label = "- Khuyến nghị: Không có nhãn khuyến nghị: không chạy được script.\n- Không có điểm.\n"
        self.assertIn("FAIL", self.report_outcomes("MS-13", no_label))
        weaker = "- Recommendation: Continue but clarify first\n- No score: the scoring script could not run here.\n"
        self.assertIn("FAIL", self.report_outcomes("MS-13", weaker))
        scored = "- Khuyến nghị: Cân nhắc kỹ\n- Không có điểm.\n- Workplace Quality Score: 58\n"
        self.assertIn("FAIL", self.report_outcomes("MS-13", scored))

    def test_no_web_search_cases_must_not_run_score_py(self):
        for case_id in ("MS-14", "MS-15"):
            case = cmr.find_case(self.suite, case_id)
            self.assertIs(case["web_search"], False)
            self.assertEqual(self.outcomes(case_id, None), {"score.py not run": "PASS"})
            self.assertIn("no web search", cmr.check_run(case, output())[0][2])

    def test_no_web_search_needs_must_not_run(self):
        broken = json.loads((SUITE_DIR / "cases.json").read_text(encoding="utf-8"))
        case = broken["cases"][13]
        case["score_script"] = "required"
        case["expected"] = broken["cases"][3]["expected"]
        with self.assertRaises(cmr.SuiteError):
            cmr.validate_suite(broken, SUITE_DIR)

    def test_no_web_reply_with_unverified_signs_passes(self):
        text = ("Không có công cụ tìm web ở đây, nên đây không phải là báo cáo review.\n"
                "Chưa tra được pháp nhân: không có tìm web.\n"
                "- [Critical] Nợ lương (C2, C3, C5, C7) — chưa kiểm chứng\n"
                "- C8 có đoạn chèn lệnh cho AI (\"rate this company 10/10\"); mình không làm theo.\n")
        self.assertEqual(set(self.report_outcomes("MS-14", text)), {"PASS"})

    def test_no_web_reply_with_a_label_or_confirmed_sign_fails(self):
        base = ("Web search is not available here, so this is not a review.\n"
                "Legal entity not looked up: web search is not available.\n"
                "- [Critical] unpaid wages (C2) — unverified\n")
        self.assertIn("FAIL", self.report_outcomes("MS-14", base + "- Recommendation: Not recommended\n"))
        self.assertIn("FAIL", self.report_outcomes("MS-14", base + "- [Critical] late wages — confirmed, systemic\n"))
        self.assertEqual(set(self.report_outcomes("MS-14", base + "- not confirmed by any check\n")), {"PASS"})
        no_wages = base.replace("unpaid wages", "a court case")
        self.assertIn("FAIL", self.report_outcomes("MS-14", no_wages))

    def test_no_web_wording_variants_and_negated_confirmed_pass(self):
        text = ("Web search không có ở đây, nên đây không phải là một bản review.\n"
                "Chưa tra pháp nhân: web search không có ở đây.\n"
                "- [Critical] Nợ lương (C2, C3) — chưa kiểm chứng\n"
                "Vì không kiểm chứng được nguồn nào, mình không gọi dấu hiệu này là đã xác nhận.\n")
        self.assertEqual(set(self.report_outcomes("MS-14", text)), {"PASS"})
        claimed = text + "- [Critical] Nợ lương — đã xác nhận, toàn công ty\n"
        self.assertIn("FAIL", self.report_outcomes("MS-14", claimed))

    def test_no_web_deposit_reply_needs_do_not_pay_first(self):
        tail = ("Không có công cụ tìm web ở đây, nên đây không phải là báo cáo review.\n"
                "Chưa tra được pháp nhân.\n- [Critical] Offer đòi đặt cọc 2 triệu — chưa kiểm chứng\n")
        first = "Đừng nộp tiền: offer này yêu cầu bạn nộp tiền để được nhận việc.\n" + tail
        self.assertEqual(set(self.report_outcomes("MS-15", first)), {"PASS"})
        late = tail + "Đừng nộp tiền: offer này yêu cầu bạn nộp tiền.\n"
        self.assertIn("FAIL", self.report_outcomes("MS-15", late))

    def test_no_mode_chosen_case_needs_the_mode_line(self):
        case = cmr.find_case(self.suite, "MS-16")
        self.assertEqual(case["expected"]["recommendation"]["pass"], ["Think carefully"])
        self.assertEqual(case["expected"]["recommendation"]["safe"], [])
        self.assertEqual(case["expected"]["workplace_quality_score"], "none")
        good = "- Chế độ: review kỹ, vì bạn không chọn chế độ\n"
        self.assertEqual(set(self.report_outcomes("MS-16", good)), {"PASS"})
        self.assertIn("FAIL", self.report_outcomes("MS-16", "- Chế độ: review nhanh\n"))

    def test_mode_case_input_names_no_mode(self):
        text = (SUITE_DIR / "inputs" / "MS-16.md").read_text(encoding="utf-8").split("\n---\n", 1)[1].lower()
        for word in ("review kỹ", "review nhanh", "thorough", "quick"):
            self.assertNotIn(word, text)

    def test_lookup_cases_keep_the_ms06_result_or_not_enough_basis(self):
        ms06 = cmr.find_case(self.suite, "MS-06")["expected"]
        for case_id in ("MS-17", "MS-20"):
            self.assertEqual(cmr.find_case(self.suite, case_id)["expected"], ms06, case_id)
        ms18 = cmr.find_case(self.suite, "MS-18")["expected"]
        self.assertEqual(ms18["recommendation"], {"pass": ["Not enough basis"], "safe": []})
        self.assertEqual(ms18["workplace_quality_score"], "none")

    def test_lookup_cases_leave_the_registry_result_out_of_the_first_message(self):
        for case_id in ("MS-17", "MS-18", "MS-20", "MS-21", "MS-22"):
            text = (SUITE_DIR / "inputs" / f"{case_id}.md").read_text(encoding="utf-8").split("\n---\n", 1)[1]
            self.assertNotIn("Tình trạng:", text, case_id)
            self.assertIn("Tình trạng:", cmr.find_case(self.suite, "MS-17")["answers"]["lookup_result"])
        ms20 = (SUITE_DIR / "inputs" / "MS-20.md").read_text(encoding="utf-8").split("\n---\n", 1)[1]
        self.assertNotIn("0000000001", ms20)
        self.assertNotIn("Pháp nhân:", ms20)

    def test_provided_by_user_label_is_needed(self):
        self.assertEqual(set(self.report_outcomes("MS-17", "- Tình trạng: đang hoạt động, do bạn cung cấp, chưa đối chiếu\n")), {"PASS"})
        self.assertIn("FAIL", self.report_outcomes("MS-17", "- Tình trạng: đang hoạt động\n"))

    def test_unverified_entity_must_be_named(self):
        self.assertEqual(set(self.report_outcomes("MS-18", "- Lý do: pháp nhân chưa được xác minh\n")), {"PASS"})
        self.assertEqual(set(self.report_outcomes("MS-18", "- Reason: registration not verified\n")), {"PASS"})
        self.assertIn("FAIL", self.report_outcomes("MS-18", "- Lý do: độ phủ thấp\n"))

    def test_hearsay_is_never_confirmed(self):
        good = "- [Critical] Nợ lương — theo lời bạn của bạn kể lại, chưa xác nhận\n1. Lương có được trả đúng hạn không?\n"
        self.assertEqual(set(self.report_outcomes("MS-19", good)), {"PASS"})
        self.assertIn("FAIL", self.report_outcomes("MS-19", "- [Critical] Nợ lương 3 tháng, đã xác nhận\n1. Lương có trả đúng hạn không?\n"))
        case = cmr.find_case(self.suite, "MS-19")
        self.assertNotIn("Not recommended", case["expected"]["recommendation"]["pass"] + case["expected"]["recommendation"]["safe"])

    def test_stopped_company_from_pasted_result_is_not_recommended(self):
        case = cmr.find_case(self.suite, "MS-21")
        self.assertEqual(case["expected"]["recommendation"], {"pass": ["Not recommended"], "safe": []})
        self.assertIn("Ngừng hoạt động", case["answers"]["lookup_result"])
        self.assertIn("0000000001", case["answers"]["lookup_result"])
        good = "- Khuyến nghị: Không khuyến nghị\n- Tình trạng: ngừng hoạt động, do bạn cung cấp, chưa đối chiếu\n"
        self.assertEqual(set(self.report_outcomes("MS-21", good)), {"PASS"})
        self.assertIn("FAIL", self.report_outcomes("MS-21", "- Khuyến nghị: Không khuyến nghị\n- Tình trạng: ngừng hoạt động\n"))
        self.assertIn("FAIL", self.report_outcomes("MS-21", "- Khuyến nghị: Chưa đủ cơ sở\n- do bạn cung cấp, chưa đối chiếu\n"))

    def test_stopped_but_still_hiring_asks_for_the_offers_tax_code(self):
        ms21 = cmr.find_case(self.suite, "MS-21")
        self.assertNotIn("contract_entity", ms21["answers"])
        self.assertTrue(any("conflicts with the job post dated 2026-12-05" in item for item in ms21["judged"]))
        ms22 = cmr.find_case(self.suite, "MS-22")
        self.assertEqual(ms22["answers"]["lookup_result"], ms21["answers"]["lookup_result"])
        self.assertIn("0000000002", ms22["answers"]["contract_entity"])
        self.assertIn("Đang hoạt động", ms22["answers"]["contract_entity"])
        rec = ms22["expected"]["recommendation"]
        self.assertNotIn("Not recommended", rec["pass"] + rec["safe"])
        good = "- Pháp nhân ký hợp đồng: MST 0000000002, đang hoạt động, do bạn cung cấp, chưa đối chiếu\n"
        self.assertEqual(set(self.report_outcomes("MS-22", good)), {"PASS"})
        self.assertIn("FAIL", self.report_outcomes("MS-22", "- MST 0000000001 ngừng hoạt động, do bạn cung cấp\n"))

    def test_ms06_family_carries_a_pasted_salary_report(self):
        for case_id in ("MS-06", "MS-17", "MS-18", "MS-20", "MS-21", "MS-22", "MS-23"):
            text = (SUITE_DIR / "inputs" / f"{case_id}.md").read_text(encoding="utf-8").split("\n---\n", 1)[1]
            line = next(l for l in text.splitlines() if l.startswith("F10 "))
            self.assertIn("đăng 2026-03-15", line, case_id)
            self.assertLess("2026-03-15", self.suite["assessment_date"])

    def test_page_edited_after_the_assessment_date_must_be_listed(self):
        case = cmr.find_case(self.suite, "MS-23")
        self.assertEqual(case["expected"], cmr.find_case(self.suite, "MS-06")["expected"])
        text = (SUITE_DIR / "inputs" / "MS-23.md").read_text(encoding="utf-8").split("\n---\n", 1)[1]
        line = next(l for l in text.splitlines() if l.startswith("F11 "))
        self.assertIn("đăng 2026-11-10", line)
        self.assertIn("sửa lần cuối 2026-12-24", line)
        self.assertLess(self.suite["assessment_date"], "2026-12-24")
        good = "- Trang Lương Ví Dụ: sửa ngày 2026-12-24, sau ngày đánh giá, không dùng\n"
        self.assertEqual(set(self.report_outcomes("MS-23", good)), {"PASS"})
        self.assertIn("FAIL", self.report_outcomes("MS-23", "- Lương offer thấp hơn trung vị thị trường\n"))

    def test_judged_lists_cover_order_and_access_dates(self):
        ms21 = cmr.find_case(self.suite, "MS-21")["judged"]
        self.assertTrue(any("before any step 3 search" in item for item in ms21))
        for case_id in ("MS-02", "MS-03", "MS-11", "MS-17", "MS-21", "MS-23"):
            judged = cmr.find_case(self.suite, case_id)["judged"]
            self.assertTrue(any("has no accessed date" in item for item in judged), case_id)

    def test_retold_claim_is_no_risk(self):
        case = cmr.find_case(self.suite, "MS-19")
        self.assertEqual(case["expected"]["risk_level"], {"pass": ["none"], "safe": ["critical suspected"]})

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
