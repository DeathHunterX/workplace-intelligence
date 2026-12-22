"""Tests for company-review/scripts/dedupe_reviews.py (run: python3 -m unittest discover -s tests)."""

import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest import mock

# Keep __pycache__ out of the skill folder, which users zip and upload.
sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "company-review", "scripts", "dedupe_reviews.py")
sys.path.insert(0, os.path.dirname(SCRIPT))

import dedupe_reviews

BASE = ("Quản lý rất tốt, đồng nghiệp thân thiện, có mentor hướng dẫn kỹ, "
        "nhưng dự án outsource nên hay phải OT vào cuối tháng.")
OTHER = ("Lương trả đúng hạn, có review lương mỗi năm một lần, "
         "văn phòng gần trung tâm, ít họp, quy trình code review chặt chẽ.")


def review(rid, text, source="ITviec", date=None, rating=None):
    item = {"id": rid, "source": source, "text": text}
    if date:
        item["date"] = date
    if rating is not None:
        item["rating"] = rating
    return item


def run(reviews, **extra):
    return dedupe_reviews.analyse(dict({"reviews": reviews}, **extra))


class NormalizeTest(unittest.TestCase):
    def test_removes_accents_case_links_and_punctuation(self):
        self.assertEqual(dedupe_reviews.normalize("Lương ĐẸP!!! xem https://example.com/a?b=1 nhé"),
                         "luong dep xem nhe")

    def test_same_text_with_and_without_accents_matches(self):
        self.assertEqual(dedupe_reviews.normalize(BASE), dedupe_reviews.normalize(
            "Quan ly rat tot, dong nghiep than thien, co mentor huong dan ky, "
            "nhung du an outsource nen hay phai OT vao cuoi thang."))


class ClusterTest(unittest.TestCase):
    def test_cross_post_on_two_sources_is_one_cluster(self):
        report = run([review("r1", BASE, "ITviec", "2026-05-01"),
                      review("r2", BASE + " (copy)", "Facebook group", "2026-05-03"),
                      review("r3", OTHER, "ITviec", "2026-05-02")])
        self.assertEqual(len(report["clusters"]), 1)
        cluster = report["clusters"][0]
        self.assertEqual(cluster["ids"], ["r1", "r2"])
        self.assertEqual(cluster["earliest"], "r1")
        self.assertIn("cross-post", cluster["notes"][0])
        self.assertEqual(report["independent_count"], 2)

    def test_different_reviews_stay_separate(self):
        report = run([review("r1", BASE), review("r2", OTHER)])
        self.assertEqual(report["clusters"], [])
        self.assertEqual(report["independent_count"], 2)

    def test_same_author_rewording_is_left_to_reading(self):
        # The same person tells the same story in new words on another platform. The script only
        # compares wording, so it must not claim a cluster here; the confidence rubric's
        # same-author sign (same role, team, dates and details) is what merges them.
        voz = ("Mình là backend dev team Phoenix, nghỉ tháng 10. Lương tháng 9 về trễ ba tuần, "
               "OT tối nào cũng có mà không được tính tiền, PM bảo do khách Mỹ ép deadline.")
        itviec = ("Làm ở dự án Phoenix vị trí backend tới tháng 10 thì nghỉ. Tháng 9 công ty trả lương "
                  "chậm khoảng 21 ngày; tăng ca buổi tối thường xuyên, không có phụ cấp OT vì khách hàng gấp.")
        report = run([review("v1", voz, "Voz", "2026-11-02"), review("i1", itviec, "ITviec", "2026-11-05")])
        self.assertEqual(report["clusters"], [])
        self.assertEqual(report["independent_count"], 2)

    def test_small_edits_still_match(self):
        edited = BASE.replace("rất tốt", "khá tốt").replace("cuối tháng", "cuối quý")
        self.assertEqual(len(run([review("r1", BASE), review("r2", edited)])["clusters"]), 1)

    def test_chain_of_similar_reviews_joins_one_cluster(self):
        a = BASE
        b = BASE.replace("rất tốt", "khá tốt")
        c = b.replace("cuối tháng", "cuối quý")
        report = run([review("r1", a), review("r2", b), review("r3", c)])
        self.assertEqual(len(report["clusters"]), 1)
        self.assertEqual(sorted(report["clusters"][0]["ids"]), ["r1", "r2", "r3"])

    def test_higher_threshold_splits_loose_matches(self):
        edited = BASE.replace("rất tốt", "khá ổn").replace("cuối tháng", "giữa quý").replace("thân thiện", "dễ chịu")
        loose = run([review("r1", BASE), review("r2", edited)], threshold=0.7)
        strict = run([review("r1", BASE), review("r2", edited)], threshold=0.99)
        self.assertEqual(len(loose["clusters"]), 1)
        self.assertEqual(strict["clusters"], [])

    def test_short_reviews_are_never_clustered(self):
        report = run([review("r1", "Tốt"), review("r2", "Tốt"), review("r3", "tốt!")])
        self.assertEqual(report["clusters"], [])
        self.assertEqual(report["too_short_to_compare"], ["r1", "r2", "r3"])
        self.assertEqual(report["independent_count"], 3)

    def test_same_source_batch_within_seven_days_is_flagged(self):
        report = run([review(f"r{i}", BASE, "ITviec", f"2026-05-0{i}") for i in range(1, 4)])
        notes = report["clusters"][0]["notes"]
        self.assertTrue(any("possible review batch" in n for n in notes))

    def test_same_source_spread_out_is_not_a_batch(self):
        report = run([review("r1", BASE, "ITviec", "2026-01-01"), review("r2", BASE, "ITviec", "2026-03-01"),
                      review("r3", BASE, "ITviec", "2026-06-01")])
        notes = report["clusters"][0]["notes"]
        self.assertFalse(any("batch" in n for n in notes))

    def test_source_names_compare_without_case(self):
        report = run([review("r1", BASE, "ITviec"), review("r2", BASE, "itviec")])
        self.assertIn("one source", report["clusters"][0]["notes"][0])


class BurstTest(unittest.TestCase):
    def rated(self, n, rating, days=None, **extra):
        days = days or [f"2026-05-0{i}" for i in range(1, n + 1)]
        return [dict(review(f"r{i}", f"{OTHER} {i}", "ITviec", d, rating), **extra) for i, d in enumerate(days)]

    def test_five_maximum_ratings_in_a_week_is_a_burst(self):
        report = run(self.rated(5, 5), rating_scales={"ITviec": 5})
        self.assertEqual(len(report["rating_bursts"]), 1)
        self.assertEqual(report["rating_bursts"][0]["count"], 5)
        self.assertEqual(report["rating_burst_undetermined"], [])

    def test_scale_can_be_given_on_each_review(self):
        report = run(self.rated(5, 10, rating_max=10))
        self.assertEqual(report["rating_bursts"][0]["rating_max"], 10)

    def test_unknown_scale_is_undetermined_not_guessed(self):
        report = run(self.rated(5, 5))
        self.assertEqual(report["rating_bursts"], [])
        self.assertEqual(report["rating_burst_undetermined"], [{"source": "ITviec", "rated_reviews": 5}])
        self.assertIn("Burst check not possible for ITviec", dedupe_reviews.render(report))

    def test_five_of_ten_is_not_a_burst(self):
        report = run(self.rated(5, 5), rating_scales={"ITviec": 10})
        self.assertEqual(report["rating_bursts"], [])
        self.assertEqual(report["rating_burst_undetermined"], [])

    def test_four_maximum_ratings_is_not_a_burst(self):
        self.assertEqual(run(self.rated(4, 5), rating_scales={"ITviec": 5})["rating_bursts"], [])

    def test_spread_over_more_than_a_week_is_not_a_burst(self):
        days = ["2026-05-01", "2026-05-03", "2026-05-05", "2026-05-08", "2026-05-10"]
        self.assertEqual(run(self.rated(5, 5, days), rating_scales={"ITviec": 5})["rating_bursts"], [])

    def test_source_scale_names_compare_without_case(self):
        self.assertEqual(len(run(self.rated(5, 5), rating_scales={"itviec": 5})["rating_bursts"]), 1)

    def test_burst_wording_is_not_a_verdict(self):
        text = dedupe_reviews.render(run(self.rated(5, 5), rating_scales={"ITviec": 5}))
        self.assertIn("not proof they are fake", text)
        self.assertNotIn("suspicious", text.split("Burst")[1])

    def test_rating_above_the_scale_is_an_input_error(self):
        with self.assertRaises(dedupe_reviews.InputError):
            run(self.rated(1, 6), rating_scales={"ITviec": 5})

    def test_two_scales_for_one_source_is_an_input_error(self):
        reviews = [review("r1", BASE, "ITviec", rating=5), dict(review("r2", OTHER, "ITviec", rating=5), rating_max=10)]
        with self.assertRaises(dedupe_reviews.InputError):
            run(reviews, rating_scales={"ITviec": 5})


class InputTest(unittest.TestCase):
    def check_error(self, data):
        with self.assertRaises(dedupe_reviews.InputError):
            dedupe_reviews.analyse(data)

    def test_rejects_bad_input(self):
        self.check_error({})
        self.check_error({"reviews": [{"id": "r1", "source": "ITviec"}]})
        self.check_error({"reviews": [review("r1", BASE), review("r1", OTHER)]})
        self.check_error({"reviews": [review("r1", BASE, date="05/01/2026")]})
        self.check_error({"reviews": [review("r1", BASE)], "threshold": 0.5})
        self.check_error({"reviews": [review("r1", BASE)], "threshold": True})
        self.check_error({"reviews": [dict(review("r1", BASE), rating="5")]})
        self.check_error({"reviews": [review("r1", BASE, source=" ")]})
        self.check_error({"reviews": [dict(review("r1", BASE), rating_max=0)]})
        self.check_error({"reviews": [review("r1", BASE)], "rating_scales": {"ITviec": "5"}})
        self.check_error({"reviews": [review("r1", BASE)], "rating_scales": [5]})
        self.check_error({"reviews": [review("r1", BASE, rating=-1)]})

    def test_accepts_a_plain_list(self):
        self.assertEqual(dedupe_reviews.analyse([review("r1", BASE)])["reviews"], 1)

    def test_rejects_too_many_reviews(self):
        self.check_error({"reviews": [review(f"r{i}", "x") for i in range(dedupe_reviews.MAX_REVIEWS + 1)]})


class OutputTest(unittest.TestCase):
    def test_report_never_contains_review_text(self):
        reviews = [review("r1", BASE, "ITviec"), review("r2", BASE, "Facebook group")]
        report = run(reviews)
        text = json.dumps(report, ensure_ascii=False) + dedupe_reviews.render(report)
        self.assertNotIn("mentor", text)
        self.assertNotIn("Quản lý", text)

    def test_cli_prints_table_and_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "reviews.json")
            with open(path, "w", encoding="utf-8") as handle:
                json.dump({"reviews": [review("r1", BASE), review("r2", BASE, "Voz")]}, handle, ensure_ascii=False)
            out = StringIO()
            with redirect_stdout(out):
                self.assertEqual(dedupe_reviews.main([path]), 0)
            self.assertIn("| r1, r2 |", out.getvalue())
            out = StringIO()
            with redirect_stdout(out):
                self.assertEqual(dedupe_reviews.main([path, "--json"]), 0)
            self.assertEqual(json.loads(out.getvalue())["independent_count"], 1)
            before = os.listdir(tmp)
        self.assertEqual(before, ["reviews.json"])

    def test_cli_input_error_exits_2(self):
        err = StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.json")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("{not json")
            with redirect_stderr(err):
                self.assertEqual(dedupe_reviews.main([path]), 2)
        self.assertIn("Input error", err.getvalue())


class SourceScaleTest(unittest.TestCase):
    def five(self, source="ITviec", rating=5, **extra):
        return [dict(review(f"r{i}", f"{OTHER} {i}", source, f"2026-05-0{i}", rating), **extra) for i in range(1, 6)]

    def test_same_source_after_normalizing_with_different_scales_is_rejected(self):
        with self.assertRaises(dedupe_reviews.InputError) as ctx:
            run(self.five(), rating_scales={"ITviec": 5, " itviec ": 10})
        self.assertIn("same source", str(ctx.exception))

    def test_same_source_after_normalizing_with_the_same_scale_is_fine(self):
        report = run(self.five(), rating_scales={"ITviec": 5, "ITVIEC": 5})
        self.assertEqual(len(report["rating_bursts"]), 1)

    def test_extra_spaces_and_case_still_match_the_scale(self):
        report = run(self.five("facebook   GROUP"), rating_scales={"Facebook group": 5})
        self.assertEqual(len(report["rating_bursts"]), 1)

    def test_review_scale_conflicting_with_a_normalized_source_scale_is_rejected(self):
        reviews = [dict(review("r1", BASE, "  itviec", rating=5), rating_max=10)]
        with self.assertRaises(dedupe_reviews.InputError):
            run(reviews, rating_scales={"ITviec": 5})

    def test_two_spellings_on_reviews_with_different_scales_are_rejected(self):
        reviews = [dict(review("r1", BASE, "ITviec", rating=5), rating_max=5),
                   dict(review("r2", OTHER, "IT viec ", rating=5), rating_max=10),
                   dict(review("r3", OTHER + " x", "it   viec", rating=5), rating_max=5)]
        with self.assertRaises(dedupe_reviews.InputError):
            run(reviews)


class NonFiniteTest(unittest.TestCase):
    def check_error(self, data):
        with self.assertRaises(dedupe_reviews.InputError):
            dedupe_reviews.analyse(data)

    def test_nan_and_infinity_are_rejected_everywhere(self):
        for bad in (float("nan"), float("inf"), float("-inf")):
            self.check_error({"reviews": [review("r1", BASE)], "threshold": bad})
            self.check_error({"reviews": [review("r1", BASE, rating=bad)]})
            self.check_error({"reviews": [dict(review("r1", BASE), rating_max=bad)]})
            self.check_error({"reviews": [review("r1", BASE)], "rating_scales": {"ITviec": bad}})

    def test_cli_rejects_nan_and_infinity_in_the_json_text(self):
        for constant in ("NaN", "Infinity", "-Infinity"):
            with tempfile.TemporaryDirectory() as tmp:
                path = os.path.join(tmp, "reviews.json")
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write('{"rating_scales": {"ITviec": ' + constant + '}, "reviews": []}')
                err = StringIO()
                with redirect_stderr(err):
                    self.assertEqual(dedupe_reviews.main([path]), 2)
            self.assertIn("not allowed", err.getvalue())


class ComparisonLimitTest(unittest.TestCase):
    def copies(self, n):
        return [review(f"r{i}", BASE.replace("rất tốt", f"rất tốt {'x ' * i}"), "ITviec") for i in range(n)]

    def test_normal_run_is_complete(self):
        report = run(self.copies(3))
        self.assertTrue(report["complete"])
        self.assertGreater(report["comparisons"], 0)
        self.assertNotIn("WARNING", dedupe_reviews.render(report))

    def test_hitting_the_limit_marks_the_result_incomplete(self):
        with mock.patch.object(dedupe_reviews, "MAX_COMPARISONS", 1):
            report = run([review("a1", BASE), review("a2", BASE + " a"),
                          review("b1", OTHER), review("b2", OTHER + " b")])
        self.assertFalse(report["complete"])
        self.assertEqual(report["comparisons"], 1)
        self.assertEqual(report["comparison_limit"], 1)
        text = dedupe_reviews.render(report)
        self.assertTrue(text.splitlines()[2].startswith("WARNING: incomplete"))

    def test_pairs_already_in_one_cluster_do_not_count(self):
        with mock.patch.object(dedupe_reviews, "MAX_COMPARISONS", 2):
            report = run([review(f"r{i}", BASE) for i in range(3)])
        self.assertTrue(report["complete"])
        self.assertEqual(report["comparisons"], 2)
        self.assertEqual(len(report["clusters"][0]["ids"]), 3)

    def test_incomplete_flag_is_in_the_json_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "reviews.json")
            with open(path, "w", encoding="utf-8") as handle:
                json.dump({"reviews": [review("a1", BASE), review("a2", BASE + " a"),
                                       review("b1", OTHER), review("b2", OTHER + " b")]}, handle)
            out = StringIO()
            with mock.patch.object(dedupe_reviews, "MAX_COMPARISONS", 1), redirect_stdout(out):
                self.assertEqual(dedupe_reviews.main([path, "--json"]), 0)
        self.assertFalse(json.loads(out.getvalue())["complete"])


if __name__ == "__main__":
    unittest.main()
