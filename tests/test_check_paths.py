"""Tests for company-review/scripts/check_paths.py (run: python3 -m unittest discover -s tests)."""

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
SCRIPT = os.path.join(HERE, "..", "company-review", "scripts", "check_paths.py")
sys.path.insert(0, os.path.dirname(SCRIPT))

import check_paths

COMPANY_DIR = "companies/0000000000-example-co"


def write(root, rel, text):
    path = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


def snapshot(root):
    """Return {relative path: content} for every file under root."""
    result = {}
    for folder, _dirs, files in os.walk(root):
        for name in files:
            path = os.path.join(folder, name)
            with open(path, encoding="utf-8") as handle:
                result[os.path.relpath(path, root)] = handle.read()
    return result


class VaultTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, files, **extra):
        plan = {"root": self.root, "files": files}
        plan.update(extra)
        return check_paths.check_plan(plan)

    def entry(self, report, index=0):
        return report["files"][index]


class PathRulesTest(VaultTestCase):
    def test_plain_relative_path_is_allowed(self):
        report = self.check([{"path": f"{COMPANY_DIR}/company.md", "action": "create"}])
        self.assertTrue(report["all_allowed"])
        self.assertEqual(self.entry(report)["write_to"], f"{COMPANY_DIR}/company.md")

    def test_dot_dot_is_blocked(self):
        report = self.check([{"path": "../outside.md", "action": "create"}])
        self.assertFalse(report["all_allowed"])
        self.assertIn("..", self.entry(report)["reason"])

    def test_absolute_path_is_blocked(self):
        report = self.check([{"path": "/etc/passwd", "action": "append"}])
        self.assertIn("absolute", self.entry(report)["reason"])

    def test_windows_path_is_blocked(self):
        for raw in ("C:/Users/me/vault/a.md", "C:\\\\Users\\\\me\\\\vault\\\\a.md", "notes\\\\a.md"):
            report = self.check([{"path": raw, "action": "create"}])
            self.assertIn("Windows", self.entry(report)["reason"])

    def test_symlink_out_of_root_is_blocked(self):
        with tempfile.TemporaryDirectory() as outside:
            os.symlink(outside, os.path.join(self.root, "escape"))
            report = self.check([{"path": "escape/note.md", "action": "create"}])
            self.assertIn("symlink", self.entry(report)["reason"])

    def test_overwrite_and_delete_are_not_actions(self):
        for action in ("overwrite", "delete", "replace"):
            with self.assertRaises(check_paths.InputError):
                self.check([{"path": "a.md", "action": action}])

    def test_missing_root_is_an_input_error(self):
        with self.assertRaises(check_paths.InputError):
            check_paths.check_plan({"root": os.path.join(self.root, "nope"), "files": [{"path": "a.md", "action": "create"}]})


class NoOverwriteTest(VaultTestCase):
    def test_existing_report_is_never_overwritten(self):
        write(self.root, f"{COMPANY_DIR}/assessments/2026-12-21.md", "old report")
        report = self.check([{"path": f"{COMPANY_DIR}/assessments/2026-12-21.md", "action": "create"}])
        self.assertFalse(report["all_allowed"])
        self.assertIn("never overwritten", self.entry(report)["reason"])
        self.assertIn("2026-12-21-2.md", self.entry(report)["reason"])

    def test_new_version_takes_the_next_free_dated_name(self):
        write(self.root, f"{COMPANY_DIR}/assessments/2026-12-21.md", "first")
        write(self.root, f"{COMPANY_DIR}/assessments/2026-12-21-2.md", "second")
        report = self.check([{"path": f"{COMPANY_DIR}/assessments/2026-12-21.md", "action": "new_version"}])
        self.assertEqual(self.entry(report)["write_to"], f"{COMPANY_DIR}/assessments/2026-12-21-3.md")

    def test_new_cv_version_never_reuses_a_number(self):
        write(self.root, "cv/cv-v1.md", "v1")
        write(self.root, "cv/cv-v2.md", "v2")
        report = self.check([{"path": "cv/cv-v1.md", "action": "new_version"}])
        self.assertEqual(self.entry(report)["write_to"], "cv/cv-v3.md")

    def test_first_cv_version(self):
        report = self.check([{"path": "cv/cv-v1.md", "action": "new_version"}])
        self.assertEqual(self.entry(report)["write_to"], "cv/cv-v1.md")

    def test_new_version_needs_a_versioned_name(self):
        report = self.check([{"path": "notes/report.md", "action": "new_version"}])
        self.assertFalse(report["all_allowed"])

    def test_append_to_existing_evidence_log_is_allowed(self):
        write(self.root, f"{COMPANY_DIR}/evidence-log.md", "| 1 | ... |")
        report = self.check([{"path": f"{COMPANY_DIR}/evidence-log.md", "action": "append"}])
        self.assertTrue(report["all_allowed"])
        self.assertTrue(self.entry(report)["exists"])

    def test_same_file_twice_in_one_plan_is_blocked(self):
        report = self.check([
            {"path": "a/2026-12-21.md", "action": "create"},
            {"path": "a/2026-12-21.md", "action": "append"},
        ])
        self.assertFalse(self.entry(report, 1)["allowed"])


class ExistingVaultTest(VaultTestCase):
    def setUp(self):
        super().setUp()
        write(self.root, "CLAUDE.md", "Company notes live in Work/Companies. Use wikilinks.")
        write(self.root, ".obsidian/app.json", "{}")
        write(self.root, "Work/Companies/Example Co.md",
              "---\ncompany_id: 0000000000\nlegal_name: Example Technology Co., Ltd\ntags: [company]\n---\nnotes")
        write(self.root, "Work/Companies/Example Co - assessment.md",
              "---\ncompany_id: 0000000000\ntags: [assessment]\n---\nold")

    def test_duplicate_company_note_is_blocked_by_tax_code(self):
        report = self.check([{"path": f"{COMPANY_DIR}/company.md", "action": "create"}], company_id="0000000000")
        self.assertFalse(report["all_allowed"])
        self.assertIn("Work/Companies/Example Co.md", self.entry(report)["reason"])

    def test_duplicate_company_note_is_found_by_legal_name(self):
        report = self.check([{"path": f"{COMPANY_DIR}/company.md", "action": "create"}],
                            legal_name="example technology co., ltd")
        self.assertEqual(report["existing_company_notes"], ["Work/Companies/Example Co.md"])

    def test_assessment_notes_are_not_mistaken_for_company_notes(self):
        report = self.check([{"path": "Work/Companies/2026-12-21.md", "action": "new_version"}],
                            company_id="0000000000")
        self.assertEqual(report["existing_company_notes"], ["Work/Companies/Example Co.md"])
        self.assertTrue(report["all_allowed"])

    def test_updating_the_existing_company_note_is_allowed(self):
        report = self.check([{"path": "Work/Companies/Example Co.md", "action": "append"}], company_id="0000000000")
        self.assertTrue(report["all_allowed"])


class ReadOnlyTest(VaultTestCase):
    def test_checking_a_plan_changes_nothing_in_the_vault(self):
        write(self.root, "Work/Companies/Example Co.md", "---\ncompany_id: 0000000000\n---\nnotes")
        write(self.root, f"{COMPANY_DIR}/assessments/2026-12-21.md", "old")
        before = snapshot(self.root)
        self.check([
            {"path": f"{COMPANY_DIR}/assessments/2026-12-21.md", "action": "create"},
            {"path": f"{COMPANY_DIR}/evidence-log.md", "action": "append"},
            {"path": "../escape.md", "action": "create"},
        ], company_id="0000000000")
        self.assertEqual(snapshot(self.root), before)

    def test_script_has_no_write_or_network_code(self):
        with open(SCRIPT, encoding="utf-8") as handle:
            source = handle.read()
        for banned in ("import urllib", "import http", "import socket", "import shutil", "import subprocess",
                       "os.remove", "os.unlink", "os.rename", "os.replace", "os.makedirs", "os.mkdir", "rmtree"):
            self.assertNotIn(banned, source)
        self.assertNotRegex(source, r"open\([^)]*['\"][wax]b?\+?['\"]")


class SampleVaultWriteTest(VaultTestCase):
    """Follow the storage rules end to end in a temporary sample vault."""

    def apply(self, report, contents):
        # Stand-in for Claude writing an approved plan: create or append only.
        for entry in report["files"]:
            self.assertTrue(entry["allowed"])
            path = os.path.join(report["root"], *entry["write_to"].split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            mode = "a" if entry["action"] == "append" else "x"
            with open(path, mode, encoding="utf-8") as handle:
                handle.write(contents[entry["path"]])

    def test_second_review_adds_files_and_keeps_the_first(self):
        plan = [
            {"path": f"{COMPANY_DIR}/company.md", "action": "create"},
            {"path": f"{COMPANY_DIR}/evidence-log.md", "action": "append"},
            {"path": f"{COMPANY_DIR}/assessments/2026-12-21.md", "action": "new_version"},
        ]
        first = {p["path"]: f"first {p['path']}\n" for p in plan}
        self.apply(self.check(plan, company_id="0000000000"), first)
        after_first = snapshot(self.root)

        second_plan = [
            {"path": f"{COMPANY_DIR}/company.md", "action": "append"},
            {"path": f"{COMPANY_DIR}/evidence-log.md", "action": "append"},
            {"path": f"{COMPANY_DIR}/assessments/2026-12-21.md", "action": "new_version"},
        ]
        report = self.check(second_plan, company_id="0000000000")
        self.assertEqual(report["files"][2]["write_to"], f"{COMPANY_DIR}/assessments/2026-12-21-2.md")
        self.apply(report, {p["path"]: f"second {p['path']}\n" for p in second_plan})

        after_second = snapshot(self.root)
        for path, text in after_first.items():
            self.assertTrue(after_second[path].startswith(text), path)
        self.assertEqual(len(after_second), len(after_first) + 1)


class CliTest(VaultTestCase):
    def run_cli(self, plan, *args):
        path = os.path.join(self.root, "plan.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(plan if isinstance(plan, str) else json.dumps(plan))
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = check_paths.main([path, *args])
        return code, out.getvalue(), err.getvalue()

    def test_allowed_plan_exits_0(self):
        code, out, _ = self.run_cli({"root": self.root, "files": [{"path": "a/company.md", "action": "create"}]})
        self.assertEqual(code, 0)
        self.assertIn("wait for approval", out)

    def test_blocked_plan_exits_1(self):
        code, out, _ = self.run_cli({"root": self.root, "files": [{"path": "../a.md", "action": "create"}]}, "--json")
        self.assertEqual(code, 1)
        self.assertFalse(json.loads(out)["all_allowed"])

    def test_bad_json_exits_2(self):
        code, _, err = self.run_cli("{oops")
        self.assertEqual(code, 2)
        self.assertIn("not valid JSON", err)


if __name__ == "__main__":
    unittest.main()
