"""Tests for scripts/validate_skill.py (run: python3 -m unittest discover -s tests)."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "scripts"))

import validate_skill


def failures(report):
    return [name for status, name, _detail in report.rows if status == "FAIL"]


class RealRepoTest(unittest.TestCase):
    def test_repo_passes(self):
        report = validate_skill.validate(REPO)
        self.assertEqual(failures(report), [])


class BrokenCopyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.root = os.path.join(self.tmp, "repo")
        shutil.copytree(REPO, self.root, ignore=shutil.ignore_patterns(".git", "__pycache__", ".ruff_cache"))
        self.skill = os.path.join(self.root, "company-review")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def edit(self, rel, old, new):
        path = os.path.join(self.root, rel)
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn(old, text)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text.replace(old, new, 1))

    def add(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def assert_fails(self, fragment):
        names = failures(validate_skill.validate(self.root))
        self.assertTrue(any(fragment in n for n in names), names)

    def test_long_description_fails(self):
        self.edit("company-review/SKILL.md", "description: Review", "description: " + "x" * 1100 + " Review")
        self.assert_fails("description is 1-1024")

    def test_long_compatibility_fails(self):
        self.edit("company-review/SKILL.md", "compatibility: Needs", "compatibility: " + "x" * 500 + " Needs")
        self.assert_fails("compatibility is at most 500")

    def test_bad_name_fails(self):
        self.edit("company-review/SKILL.md", "name: company-review", "name: Company_Review")
        self.assert_fails("lowercase letters")
        self.assert_fails("matches the skill folder")

    def test_unknown_key_fails(self):
        self.edit("company-review/SKILL.md", "name: company-review", "name: company-review\nversion: 1")
        self.assert_fails("frontmatter keys are allowed")

    def test_multiline_frontmatter_fails(self):
        self.edit("company-review/SKILL.md", "name: company-review", "name: company-review\nmetadata:\n  a: b")
        self.assert_fails("frontmatter is readable")

    def test_orphan_file_fails(self):
        self.add("company-review/references/extra.md", "# Extra\n")
        self.assert_fails("file is named in SKILL.md: references/extra.md")

    def test_missing_named_file_fails(self):
        os.remove(os.path.join(self.skill, "references", "storage.md"))
        self.assert_fails("named path exists: references/storage.md")

    def test_long_reference_without_contents_fails(self):
        self.edit("company-review/references/storage.md", "## Contents", "## Sections")
        self.assert_fails("contents section in references/storage.md")

    def test_third_party_import_fails(self):
        self.edit("company-review/scripts/dedupe_reviews.py", "import zlib\n", "import zlib\nimport yaml\n")
        self.assert_fails("dedupe_reviews.py imports only the standard library")

    def test_cache_folder_in_skill_fails(self):
        self.add("company-review/scripts/__pycache__/x.pyc", "")
        self.assert_fails("no cache folders")

    def test_readme_tree_entry_missing_fails(self):
        self.edit("README.md", "│   │   └── storage.md", "│   │   ├── storage.md\n│   │   └── missing.md")
        self.assert_fails("README.md tree entry exists: company-review/references/missing.md")
        self.assert_fails("trees match")

    def test_long_skill_body_fails(self):
        self.edit("company-review/SKILL.md", "# Company review before applying", "# Company review before applying" + "\n" * 500)
        self.assert_fails("under 500 lines")


class LocalFileTest(unittest.TestCase):
    """*.local.md files hold local data (real companies for evals) and must never be tracked."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.root = os.path.join(self.tmp, "repo")
        shutil.copytree(REPO, self.root, ignore=shutil.ignore_patterns(".git", "__pycache__", ".ruff_cache"))
        subprocess.run(["git", "init", "-q", self.root], check=True)
        subprocess.run(["git", "-C", self.root, "add", "-A"], check=True)
        with open(os.path.join(self.root, "evals", "companies.local.md"), "w", encoding="utf-8") as handle:
            handle.write("# local only\n")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_ignored_local_file_is_not_tracked(self):
        subprocess.run(["git", "-C", self.root, "add", "-A"], check=True)
        listed = subprocess.run(["git", "-C", self.root, "ls-files", "evals"], capture_output=True, text=True,
                                check=True).stdout
        self.assertNotIn("companies.local.md", listed)
        self.assertEqual(failures(validate_skill.validate(self.root)), [])

    def test_force_added_local_file_fails(self):
        subprocess.run(["git", "-C", self.root, "add", "-f", "evals/companies.local.md"], check=True)
        names = failures(validate_skill.validate(self.root))
        self.assertIn("no *.local.md file is tracked by git", names)

    def test_local_file_tracked_before_the_ignore_rule_fails(self):
        with open(os.path.join(self.root, ".gitignore"), "w", encoding="utf-8") as handle:
            handle.write("__pycache__/\n")
        subprocess.run(["git", "-C", self.root, "add", "-A"], check=True)
        with open(os.path.join(self.root, ".gitignore"), "a", encoding="utf-8") as handle:
            handle.write("evals/*.local.md\n")
        names = failures(validate_skill.validate(self.root))
        self.assertIn("no *.local.md file is tracked by git", names)

    def test_repo_without_git_is_only_a_note(self):
        shutil.rmtree(os.path.join(self.root, ".git"))
        report = validate_skill.validate(self.root)
        self.assertEqual(failures(report), [])
        self.assertTrue(any(r[0] == "INFO" and "not checked" in r[1] for r in report.rows))


class CliTest(unittest.TestCase):
    def test_exit_codes(self):
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(validate_skill.main([REPO, "--quiet"]), 0)
        self.assertIn("0 failed", out.getvalue())
        with tempfile.TemporaryDirectory() as tmp, redirect_stderr(StringIO()):
            self.assertEqual(validate_skill.main([tmp]), 2)


if __name__ == "__main__":
    unittest.main()
