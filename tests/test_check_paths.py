"""Tests for company-review/scripts/check_paths.py (run: python3 -m unittest discover -s tests)."""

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
SCRIPT = os.path.join(HERE, "..", "company-review", "scripts", "check_paths.py")
sys.path.insert(0, os.path.dirname(SCRIPT))

import check_paths

COMPANY_DIR = "companies/0000000000-example-co"
COMPANY_NOTE = "---\ncompany_id: 0000000000\nlegal_name: Example Technology Co., Ltd\ntags: [company]\n---\nnotes"


def f(path, action="create", kind="other", **extra):
    item = {"path": path, "action": action, "kind": kind}
    item.update(extra)
    return item


def write(root, rel, text):
    path = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


def snapshot(root):
    """Return {relative path: content or link target} for every entry under root."""
    result = {}
    for folder, dirs, files in os.walk(root):
        for name in files + dirs:
            path = os.path.join(folder, name)
            rel = os.path.relpath(path, root)
            if os.path.islink(path):
                result[rel] = "link -> " + os.readlink(path)
            elif os.path.isfile(path):
                with open(path, encoding="utf-8") as handle:
                    result[rel] = handle.read()
    return result


class VaultTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, files, final=False, **extra):
        plan = {"root": self.root, "files": files}
        plan.update(extra)
        return check_paths.check_plan(plan, final=final)

    def entry(self, report, index=0):
        return report["files"][index]


class PathRulesTest(VaultTestCase):
    def test_plain_relative_path_is_allowed(self):
        report = self.check([f(f"{COMPANY_DIR}/evidence-log.md", "append", "evidence_log")])
        self.assertTrue(report["all_allowed"])

    def test_dot_dot_is_blocked(self):
        self.assertIn("..", self.entry(self.check([f("../outside.md")]))["reason"])

    def test_absolute_path_is_blocked(self):
        self.assertIn("absolute", self.entry(self.check([f("/etc/hosts", "append")]))["reason"])

    def test_windows_path_is_blocked(self):
        for raw in ("C:/Users/me/vault/a.md", "C:\\Users\\me\\vault\\a.md", "notes\\a.md"):
            self.assertIn("Windows", self.entry(self.check([f(raw)]))["reason"])

    def test_symlink_out_of_root_is_blocked(self):
        with tempfile.TemporaryDirectory() as outside:
            os.symlink(outside, os.path.join(self.root, "escape"))
            self.assertIn("outside", self.entry(self.check([f("escape/note.md")]))["reason"])

    def test_symlink_inside_root_is_blocked_too(self):
        os.makedirs(os.path.join(self.root, "real"))
        os.symlink(os.path.join(self.root, "real"), os.path.join(self.root, "alias"))
        self.assertIn("symlink", self.entry(self.check([f("alias/note.md")]))["reason"])

    def test_dangling_symlink_counts_as_existing(self):
        os.symlink(os.path.join(self.root, "missing.md"), os.path.join(self.root, "note.md"))
        report = self.check([f("note.md")])
        self.assertFalse(report["all_allowed"])
        self.assertTrue(self.entry(report)["exists"] or "symlink" in self.entry(report)["reason"])

    def test_dangling_symlink_pointing_outside_is_blocked(self):
        os.symlink("/nonexistent-outside/target.md", os.path.join(self.root, "note.md"))
        self.assertIn("outside", self.entry(self.check([f("note.md")]))["reason"])

    def test_append_to_a_symlinked_file_is_blocked(self):
        write(self.root, "real.md", "text")
        os.symlink(os.path.join(self.root, "real.md"), os.path.join(self.root, "link.md"))
        self.assertIn("symlink", self.entry(self.check([f("link.md", "append")]))["reason"])

    def test_overwrite_and_delete_are_not_actions(self):
        for action in ("overwrite", "delete", "replace"):
            with self.assertRaises(check_paths.InputError):
                self.check([f("a.md", action)])

    def test_kind_is_required(self):
        with self.assertRaises(check_paths.InputError):
            self.check([{"path": "a.md", "action": "create"}])

    def test_missing_root_is_an_input_error(self):
        with self.assertRaises(check_paths.InputError):
            check_paths.check_plan({"root": os.path.join(self.root, "nope"), "files": [f("a.md")]})


class NoOverwriteTest(VaultTestCase):
    def test_existing_report_is_never_overwritten(self):
        write(self.root, f"{COMPANY_DIR}/assessments/2026-12-21.md", "old report")
        entry = self.entry(self.check([f(f"{COMPANY_DIR}/assessments/2026-12-21.md", "create", "assessment")]))
        self.assertIn("never overwritten", entry["reason"])
        self.assertIn("2026-12-21-2.md", entry["reason"])

    def test_new_version_takes_the_next_free_dated_name(self):
        write(self.root, f"{COMPANY_DIR}/assessments/2026-12-21.md", "first")
        write(self.root, f"{COMPANY_DIR}/assessments/2026-12-21-2.md", "second")
        entry = self.entry(self.check([f(f"{COMPANY_DIR}/assessments/2026-12-21.md", "new_version", "assessment")]))
        self.assertEqual(entry["write_to"], f"{COMPANY_DIR}/assessments/2026-12-21-3.md")

    def test_new_version_skips_a_dangling_symlink_name(self):
        folder = os.path.join(self.root, "a")
        os.makedirs(folder)
        os.symlink(os.path.join(folder, "gone.md"), os.path.join(folder, "2026-12-21.md"))
        entry = self.entry(self.check([f("a/2026-12-21.md", "new_version", "assessment")]))
        self.assertEqual(entry["write_to"], "a/2026-12-21-2.md")

    def test_new_cv_version_never_reuses_a_number(self):
        write(self.root, "cv/cv-v1.md", "v1")
        write(self.root, "cv/cv-v2.md", "v2")
        entry = self.entry(self.check([f("cv/cv-v1.md", "new_version", "cv", cv_consent=True)]))
        self.assertEqual(entry["write_to"], "cv/cv-v3.md")

    def test_new_version_needs_a_versioned_name(self):
        self.assertFalse(self.check([f("notes/report.md", "new_version", "report")])["all_allowed"])

    def test_append_to_existing_evidence_log_is_allowed(self):
        write(self.root, f"{COMPANY_DIR}/evidence-log.md", "| 1 | ... |")
        report = self.check([f(f"{COMPANY_DIR}/evidence-log.md", "append", "evidence_log")])
        self.assertTrue(report["all_allowed"])
        self.assertTrue(self.entry(report)["exists"])

    def test_same_file_twice_in_one_plan_is_blocked(self):
        report = self.check([f("a/2026-12-21.md"), f("a/2026-12-21.md", "append")])
        self.assertFalse(self.entry(report, 1)["allowed"])


class CvConsentTest(VaultTestCase):
    def test_cv_without_consent_is_blocked(self):
        entry = self.entry(self.check([f("cv/cv-v1.md", "new_version", "cv")]))
        self.assertIn("explicitly agrees", entry["reason"])

    def test_cv_with_consent_false_is_blocked(self):
        self.assertFalse(self.check([f("cv/cv-v1.md", "new_version", "cv", cv_consent=False)])["all_allowed"])

    def test_cv_with_consent_is_allowed(self):
        entry = self.entry(self.check([f("cv/cv-v1.md", "new_version", "cv", cv_consent=True)]))
        self.assertEqual(entry["write_to"], "cv/cv-v1.md")


class CompanyDuplicateTest(VaultTestCase):
    def setUp(self):
        super().setUp()
        write(self.root, "CLAUDE.md", "Company notes live in Work/Companies. Use wikilinks.")
        write(self.root, ".obsidian/app.json", "{}")
        write(self.root, "Work/Companies/Example Co.md", COMPANY_NOTE)
        write(self.root, "Work/Companies/Example Co - assessment.md",
              "---\ncompany_id: 0000000000\ntags: [assessment]\n---\nold")

    def test_duplicate_by_tax_code_whatever_the_file_name(self):
        for name in (f"{COMPANY_DIR}/company.md", "Notes/Anything.md", "Work/Companies/Other name.md"):
            report = self.check([f(name, "create", "company")], company_id="0000000000")
            self.assertIn("Work/Companies/Example Co.md", self.entry(report)["reason"], name)

    def test_duplicate_by_legal_name(self):
        report = self.check([f("Notes/Example.md", "create", "company")], legal_name="  example technology   co., ltd ")
        self.assertEqual(report["existing_company_notes"], ["Work/Companies/Example Co.md"])
        self.assertFalse(report["all_allowed"])

    def test_company_kind_needs_an_identity(self):
        entry = self.entry(self.check([f("Notes/New Co.md", "create", "company")]))
        self.assertIn("company_id or legal_name", entry["reason"])

    def test_assessment_notes_are_not_mistaken_for_company_notes(self):
        report = self.check([f("Work/Companies/2026-12-21.md", "new_version", "assessment")], company_id="0000000000")
        self.assertEqual(report["existing_company_notes"], ["Work/Companies/Example Co.md"])
        self.assertTrue(report["all_allowed"])

    def test_note_without_tags_is_still_found_by_tax_code(self):
        write(self.root, "Inbox/untagged.md", "---\ncompany_id: 1111111111\n---\nbody")
        report = self.check([f("Notes/X.md", "create", "company")], company_id="1111111111")
        self.assertEqual(report["existing_company_notes"], ["Inbox/untagged.md"])

    def test_appending_to_the_existing_company_note_is_allowed(self):
        report = self.check([f("Work/Companies/Example Co.md", "append", "company")], company_id="0000000000")
        self.assertTrue(report["all_allowed"])

    def test_appending_company_data_to_another_note_is_blocked(self):
        write(self.root, "Notes/Second.md", "plain note")
        report = self.check([f("Notes/Second.md", "append", "company")], company_id="0000000000")
        self.assertFalse(report["all_allowed"])

    def test_vault_specific_tax_code_field_is_found(self):
        write(self.root, "30 Companies/ExTech/ExTech overview.md", "---\nmst: \"3333333333\"\ntype: company\n---\nbody")
        missed = self.check([f("Notes/New.md", "create", "company")], company_id="3333333333")
        self.assertEqual(missed["existing_company_notes"], [])
        found = self.check([f("Notes/New.md", "create", "company")], company_id="3333333333", tax_code_fields=["mst"])
        self.assertEqual(found["existing_company_notes"], ["30 Companies/ExTech/ExTech overview.md"])
        self.assertFalse(found["all_allowed"])

    def test_vault_specific_legal_name_field_is_found(self):
        write(self.root, "Cty/Vi Du.md", "---\nten_phap_nhan: Cong ty TNHH Vi Du\n---\nbody")
        report = self.check([f("Notes/New.md", "create", "company")], legal_name="Cong ty TNHH Vi Du",
                            legal_name_fields=["ten_phap_nhan"])
        self.assertEqual(report["existing_company_notes"], ["Cty/Vi Du.md"])

    def test_bad_field_names_are_rejected(self):
        for bad in ("mst", ["bad key"], [1]):
            with self.assertRaises(check_paths.InputError):
                self.check([f("Notes/New.md", "create", "company")], company_id="1", tax_code_fields=bad)

    def test_field_lists_change_the_plan_fingerprint(self):
        plain = self.check([f("Notes/New.md", "create", "company")], company_id="4444444444")
        with_fields = self.check([f("Notes/New.md", "create", "company")], company_id="4444444444",
                                 tax_code_fields=["mst"])
        self.assertNotEqual(plain["plan_fingerprint"], with_fields["plan_fingerprint"])

    def test_non_company_kind_ignores_duplicates(self):
        report = self.check([f("Notes/Example jd.md", "create", "jd")], company_id="0000000000")
        self.assertTrue(report["all_allowed"])


class IncompleteScanTest(VaultTestCase):
    def test_scan_over_the_limit_blocks_new_company_note(self):
        for i in range(4):
            write(self.root, f"notes/n{i}.md", "plain")
        with mock.patch.object(check_paths, "MAX_SCAN_FILES", 3):
            report = self.check([f("Notes/New Co.md", "create", "company")], company_id="2222222222")
        self.assertTrue(report["scan_problems"])
        self.assertIn("incomplete", self.entry(report)["reason"])

    def test_append_after_incomplete_scan_asks_to_confirm_the_note(self):
        write(self.root, "Work/ExTech.md", "plain note found by hand")
        for i in range(4):
            write(self.root, f"notes/n{i}.md", "plain")
        with mock.patch.object(check_paths, "MAX_SCAN_FILES", 3):
            report = self.check([f("Work/ExTech.md", "append", "company")], company_id="2222222222")
        reason = self.entry(report)["reason"]
        self.assertIn("this note is the note for this company", reason)
        self.assertNotIn("before creating one", reason)

    def test_unreadable_note_blocks_new_company_note(self):
        path = os.path.join(self.root, "bad.md")
        with open(path, "wb") as handle:
            handle.write(b"---\ncompany_id: \xff\xfe\n---\n")
        report = self.check([f("Notes/New Co.md", "create", "company")], company_id="2222222222")
        self.assertIn("could not read bad.md", report["scan_problems"])
        self.assertFalse(report["all_allowed"])

    def test_symlinked_folder_makes_the_scan_incomplete(self):
        with tempfile.TemporaryDirectory() as outside:
            os.symlink(outside, os.path.join(self.root, "linked"))
            report = self.check([f("Notes/New Co.md", "create", "company")], company_id="2222222222")
        self.assertIn("did not scan symlinked folder linked", report["scan_problems"])
        self.assertFalse(report["all_allowed"])

    def test_incomplete_scan_does_not_block_other_kinds(self):
        with mock.patch.object(check_paths, "MAX_SCAN_FILES", 0):
            write(self.root, "x.md", "plain")
            report = self.check([f("a/2026-12-21.md", "new_version", "assessment")], company_id="2222222222")
        self.assertTrue(report["all_allowed"])

    def incomplete(self):
        write(self.root, "x.md", "plain")
        return mock.patch.object(check_paths, "MAX_SCAN_FILES", 0)

    def confirm(self, files, company_id="2222222222", legal_name="New Co Ltd", **overrides):
        """Build a confirmation from a first check, as Claude would after the user's yes."""
        first = self.check(files, company_id=company_id, legal_name=legal_name)
        manual = {"confirmed_by_user": True, "company_id": company_id, "legal_name": legal_name,
                  "root": first["root"], "plan_fingerprint": first["plan_fingerprint"]}
        manual.update(overrides)
        return manual

    def test_confirmation_for_this_company_folder_and_plan_lifts_the_block(self):
        files = [f("Notes/New Co.md", "create", "company")]
        with self.incomplete():
            manual = self.confirm(files)
            report = self.check(files, company_id="2222222222", legal_name="New Co Ltd", manual_duplicate_check=manual)
        self.assertTrue(report["manual_confirmation_valid"])
        self.assertTrue(report["all_allowed"])

    def test_confirmation_still_valid_in_final_check(self):
        files = [f("Notes/New Co.md", "create", "company"), f("a/2026-12-21.md", "new_version", "assessment")]
        with self.incomplete():
            manual = self.confirm(files)
            first = self.check(files, company_id="2222222222", legal_name="New Co Ltd", manual_duplicate_check=manual)
            final_files = [dict(item, write_to=e["write_to"]) for item, e in zip(files, first["files"])]
            final = self.check(final_files, final=True, company_id="2222222222", legal_name="New Co Ltd",
                               manual_duplicate_check=manual)
        self.assertTrue(final["all_allowed"])

    def test_confirmation_for_another_tax_code_is_not_reused(self):
        files = [f("Notes/New Co.md", "create", "company")]
        with self.incomplete():
            manual = self.confirm(files)
            report = self.check(files, company_id="3333333333", legal_name="New Co Ltd", manual_duplicate_check=manual)
        self.assertFalse(report["all_allowed"])
        self.assertIn("different tax code", self.entry(report)["reason"])

    def test_confirmation_for_another_legal_name_is_not_reused(self):
        files = [f("Notes/New Co.md", "create", "company")]
        with self.incomplete():
            manual = self.confirm(files)
            report = self.check(files, company_id="2222222222", legal_name="Other Co Ltd", manual_duplicate_check=manual)
        self.assertIn("different legal name", self.entry(report)["reason"])

    def test_confirmation_for_another_folder_is_not_reused(self):
        files = [f("Notes/New Co.md", "create", "company")]
        with self.incomplete():
            manual = self.confirm(files)
        with tempfile.TemporaryDirectory() as other:
            write(other, "x.md", "plain")
            with mock.patch.object(check_paths, "MAX_SCAN_FILES", 0):
                report = check_paths.check_plan({"root": other, "files": files, "company_id": "2222222222",
                                                 "legal_name": "New Co Ltd", "manual_duplicate_check": manual})
        self.assertFalse(report["all_allowed"])
        self.assertIn("different folder", report["files"][0]["reason"])

    def test_confirmation_for_another_plan_is_not_reused(self):
        files = [f("Notes/New Co.md", "create", "company")]
        changed_plans = [
            [f("Notes/Other name.md", "create", "company")],
            files + [f("cv/cv-v1.md", "new_version", "cv", cv_consent=True)],
            [f("Notes/New Co.md", "create", "other")],
        ]
        with self.incomplete():
            manual = self.confirm(files)
            for changed in changed_plans:
                report = self.check(changed, company_id="2222222222", legal_name="New Co Ltd",
                                    manual_duplicate_check=manual)
                company = [e for e in report["files"] if e["kind"] == "company"]
                if company:
                    self.assertIn("different write plan", company[0]["reason"])
                self.assertFalse(report["manual_confirmation_valid"])

    def test_confirmation_without_a_fingerprint_is_not_accepted(self):
        files = [f("Notes/New Co.md", "create", "company")]
        with self.incomplete():
            manual = self.confirm(files)
            del manual["plan_fingerprint"]
            report = self.check(files, company_id="2222222222", legal_name="New Co Ltd", manual_duplicate_check=manual)
        self.assertFalse(report["all_allowed"])

    def test_old_string_form_is_rejected(self):
        with self.assertRaises(check_paths.InputError):
            self.check([f("a.md")], manual_duplicate_check="confirmed_by_user")

    def test_confirmed_by_user_must_be_true(self):
        with self.assertRaises(check_paths.InputError):
            self.check([f("a.md")], manual_duplicate_check={"confirmed_by_user": "yes"})

    def test_manual_check_never_lifts_a_found_duplicate(self):
        write(self.root, "Work/Example Co.md", COMPANY_NOTE)
        files = [f("Notes/New.md", "create", "company")]
        manual = self.confirm(files, company_id="0000000000", legal_name="Example Technology Co., Ltd")
        report = self.check(files, company_id="0000000000", legal_name="Example Technology Co., Ltd",
                            manual_duplicate_check=manual)
        self.assertFalse(report["all_allowed"])
        self.assertIn("already exists", self.entry(report)["reason"])

    def test_fingerprint_is_shown_when_the_scan_is_incomplete(self):
        with self.incomplete():
            report = self.check([f("Notes/New Co.md", "create", "company")], company_id="2222222222")
        self.assertIn(report["plan_fingerprint"], check_paths.render(report))

    def test_complete_scan_allows_a_new_company_note(self):
        report = self.check([f("Notes/New Co.md", "create", "company")], company_id="2222222222")
        self.assertEqual(report["scan_problems"], [])
        self.assertTrue(report["all_allowed"])


class FinalCheckTest(VaultTestCase):
    def test_final_check_passes_when_nothing_changed(self):
        first = self.check([f("a/2026-12-21.md", "new_version", "assessment")])
        write_to = self.entry(first)["write_to"]
        final = self.check([f("a/2026-12-21.md", "new_version", "assessment", write_to=write_to)], final=True)
        self.assertTrue(final["all_allowed"])

    def test_file_created_after_the_first_check_is_caught(self):
        first = self.check([f("a/2026-12-21.md", "new_version", "assessment")])
        write_to = self.entry(first)["write_to"]
        write(self.root, write_to, "someone else wrote this")
        final = self.check([f("a/2026-12-21.md", "new_version", "assessment", write_to=write_to)], final=True)
        self.assertIn("already exists", self.entry(final)["reason"])

    def test_symlink_planted_after_the_first_check_is_caught(self):
        self.assertTrue(self.check([f("b/new.md")])["all_allowed"])
        with tempfile.TemporaryDirectory() as outside:
            os.symlink(outside, os.path.join(self.root, "b"))
            final = self.check([f("b/new.md")], final=True)
        self.assertFalse(final["all_allowed"])

    def test_final_needs_write_to_for_new_versions(self):
        with self.assertRaises(check_paths.InputError):
            self.check([f("a/2026-12-21.md", "new_version", "assessment")], final=True)

    def test_final_write_to_must_stay_inside_the_folder(self):
        final = self.check([f("a/2026-12-21.md", "new_version", "assessment", write_to="../2026-12-21.md")], final=True)
        self.assertIn("..", self.entry(final)["reason"])


class ReadOnlyTest(VaultTestCase):
    def test_checking_a_plan_changes_nothing_in_the_vault(self):
        write(self.root, "Work/Companies/Example Co.md", COMPANY_NOTE)
        write(self.root, f"{COMPANY_DIR}/assessments/2026-12-21.md", "old")
        os.symlink(os.path.join(self.root, "gone.md"), os.path.join(self.root, "dangling.md"))
        before = snapshot(self.root)
        self.check([
            f(f"{COMPANY_DIR}/assessments/2026-12-21.md", "create", "assessment"),
            f(f"{COMPANY_DIR}/evidence-log.md", "append", "evidence_log"),
            f("Notes/dup.md", "create", "company"),
            f("../escape.md"),
        ], company_id="0000000000")
        self.assertEqual(snapshot(self.root), before)

    def test_script_has_no_write_or_network_code(self):
        with open(SCRIPT, encoding="utf-8") as handle:
            source = handle.read()
        for banned in ("import urllib", "import http", "import socket", "import shutil", "import subprocess",
                       "os.remove", "os.unlink", "os.rename", "os.replace", "os.makedirs", "os.mkdir",
                       "os.symlink", "rmtree", ".write("):
            self.assertNotIn(banned, source)
        self.assertNotRegex(source, r"open\([^)]*['\"][wax]b?\+?['\"]")


class SimulatedWriterTest(VaultTestCase):
    """Simulated writes, for testing the checker only.

    The skill ships no writer script: Claude writes files itself after the user
    approves the plan. This stand-in follows the same rules (create only if the
    file does not exist, append, never overwrite) so the checker's answers can
    be exercised end to end in a temporary sample vault.
    """

    def simulate(self, files, contents, **extra):
        first = self.check(files, **extra)
        self.assertTrue(first["all_allowed"], first)
        final_files = [dict(item, write_to=entry["write_to"]) for item, entry in zip(files, first["files"])]
        final = self.check(final_files, final=True, **extra)
        self.assertTrue(final["all_allowed"], final)
        for entry in final["files"]:
            path = os.path.join(self.root, *entry["write_to"].split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            mode = "a" if entry["action"] == "append" else "x"  # "x" fails if the file appeared meanwhile
            with open(path, mode, encoding="utf-8") as handle:
                handle.write(contents[entry["path"]])
        return final

    def test_second_review_adds_files_and_keeps_the_first(self):
        plan = [
            f(f"{COMPANY_DIR}/company.md", "create", "company"),
            f(f"{COMPANY_DIR}/evidence-log.md", "append", "evidence_log"),
            f(f"{COMPANY_DIR}/assessments/2026-12-21.md", "new_version", "assessment"),
        ]
        self.simulate(plan, {p["path"]: f"first {p['path']}\n" for p in plan}, company_id="0000000000")
        after_first = snapshot(self.root)
        second = [
            f(f"{COMPANY_DIR}/company.md", "append", "company"),
            f(f"{COMPANY_DIR}/evidence-log.md", "append", "evidence_log"),
            f(f"{COMPANY_DIR}/assessments/2026-12-21.md", "new_version", "assessment"),
        ]
        final = self.simulate(second, {p["path"]: f"second {p['path']}\n" for p in second}, company_id="0000000000")
        self.assertEqual(final["files"][2]["write_to"], f"{COMPANY_DIR}/assessments/2026-12-21-2.md")
        after_second = snapshot(self.root)
        for path, text in after_first.items():
            if os.path.isfile(os.path.join(self.root, path)):
                self.assertTrue(after_second[path].startswith(text), path)

    def test_second_company_note_cannot_be_created(self):
        plan = [f(f"{COMPANY_DIR}/company.md", "create", "company")]
        # The written note carries the template's frontmatter, which the duplicate scan reads.
        self.simulate(plan, {plan[0]["path"]: COMPANY_NOTE}, company_id="0000000000")
        report = self.check([f("Other/Example.md", "create", "company")], company_id="0000000000")
        self.assertFalse(report["all_allowed"])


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
        code, out, _ = self.run_cli({"root": self.root, "files": [f("a/note.md")]})
        self.assertEqual(code, 0)
        self.assertIn("wait for approval", out)

    def test_final_mode_says_write_now(self):
        code, out, _ = self.run_cli({"root": self.root, "files": [f("a/note.md")]}, "--final")
        self.assertEqual(code, 0)
        self.assertIn("Final check", out)

    def test_blocked_plan_exits_1(self):
        code, out, _ = self.run_cli({"root": self.root, "files": [f("../a.md")]}, "--json")
        self.assertEqual(code, 1)
        self.assertFalse(json.loads(out)["all_allowed"])

    def test_bad_json_exits_2(self):
        code, _, err = self.run_cli("{oops")
        self.assertEqual(code, 2)
        self.assertIn("not valid JSON", err)


if __name__ == "__main__":
    unittest.main()
