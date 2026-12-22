#!/usr/bin/env python3
"""Check the company-review skill against the Agent Skills format.

A maintainer and CI tool: it only reads files and prints a report. It is not
part of the skill and is not uploaded with it.

Usage:
  python3 scripts/validate_skill.py            # the repo this script is in
  python3 scripts/validate_skill.py /path/to/repo

Checks (FAIL makes the exit code 1; WARN and INFO do not):
- SKILL.md frontmatter: delimiters, simple "key: value" lines, allowed keys,
  name (1-64 chars, lowercase letters, digits and single hyphens, matches the
  folder, no reserved words), description (1-1024 chars, no XML tags),
  compatibility (at most 500 chars).
- SKILL.md body under 500 lines.
- Every `references/...`, `assets/...` or `scripts/...` path named in SKILL.md
  exists, and every file in the skill folder is named in SKILL.md.
- Markdown files in the skill longer than 100 lines have a "## Contents" section.
- Skill scripts import only the Python standard library.
- No cache folders (__pycache__, .ruff_cache) inside the skill folder.
- The folder trees in README.md and README.vi.md match each other and the repo.
- No *.local.md file (local data such as the real companies used for evals)
  is tracked by git, even one committed before the ignore rule existed.
- WARN: backslash paths, open TODO(Loi) notes. INFO: links between reference files.

Limits: the frontmatter parser reads single-line "key: value" entries only,
which is all this skill uses; a multi-line YAML value is reported as FAIL.

Exit code: 0 when nothing fails, 1 when a check fails, 2 when the skill
folder is missing.
"""

import argparse
import ast
import os
import re
import subprocess
import sys

SKILL_NAME = "company-review"
ALLOWED_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
PATH_IN_BACKTICKS = re.compile(r"`((?:references|assets|scripts)/[^`\s]+)")
TREE_LINE = re.compile(r"^((?:[│ ] {3})*)[├└]── ([^\s#]+)")
CACHE_DIRS = {"__pycache__", ".ruff_cache", ".pytest_cache", ".mypy_cache"}
SKIP_WALK = {".git", *CACHE_DIRS}


class Report:
    """Collects results as (status, check, detail)."""

    def __init__(self):
        self.rows = []

    def check(self, name, ok, detail=""):
        self.rows.append(("PASS" if ok else "FAIL", name, detail))

    def add(self, status, name, detail=""):
        self.rows.append((status, name, detail))

    @property
    def failed(self):
        return [r for r in self.rows if r[0] == "FAIL"]


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def parse_frontmatter(text):
    """Return (fields, body, problem). Only single-line 'key: value' entries are supported."""
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.DOTALL)
    if not match:
        return None, text, "SKILL.md must start with a '---' frontmatter block"
    fields = {}
    for line in match.group(1).splitlines():
        if not line.strip():
            continue
        entry = re.match(r"^([A-Za-z][\w-]*):\s*(.*)$", line)
        if not entry or not entry.group(2):
            return None, match.group(2), f"unsupported frontmatter line: {line[:60]!r}"
        value = entry.group(2).strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        fields[entry.group(1)] = value
    return fields, match.group(2), None


def check_frontmatter(report, fields, skill_dir):
    name = fields.get("name", "")
    description = fields.get("description", "")
    compatibility = fields.get("compatibility")
    report.check("frontmatter keys are allowed", set(fields) <= ALLOWED_KEYS,
                 ", ".join(sorted(set(fields) - ALLOWED_KEYS)))
    report.check("name is 1-64 characters", 1 <= len(name) <= 64, str(len(name)))
    report.check("name uses lowercase letters, digits and single hyphens", bool(NAME.fullmatch(name)), name)
    report.check("name matches the skill folder", name == os.path.basename(skill_dir), name)
    report.check("name has no reserved words", not re.search(r"anthropic|claude", name), name)
    report.check("description is 1-1024 characters", 1 <= len(description) <= 1024, f"{len(description)} chars")
    report.check("description has no XML tags", not re.search(r"<[^>]+>", description))
    if compatibility is not None:
        report.check("compatibility is at most 500 characters", 1 <= len(compatibility) <= 500,
                     f"{len(compatibility)} chars")


def skill_files(skill_dir):
    """Return every file in the skill folder (relative paths with '/'), cache folders included."""
    found = []
    for dirpath, dirnames, filenames in os.walk(skill_dir):
        dirnames[:] = sorted(d for d in dirnames if d != ".git")
        for name in sorted(filenames):
            found.append(os.path.relpath(os.path.join(dirpath, name), skill_dir).replace(os.sep, "/"))
    return found


def check_references(report, body, skill_dir, files):
    named = {p.rstrip(".,;:)") for p in PATH_IN_BACKTICKS.findall(body)}
    for path in sorted(named):
        report.check(f"named path exists: {path}", os.path.exists(os.path.join(skill_dir, path)))
    for path in files:
        if path == "SKILL.md" or set(path.split("/")) & CACHE_DIRS:
            continue
        if path not in named:
            report.check(f"file is named in SKILL.md: {path}", False, "not referenced")


def check_markdown(report, skill_dir, files):
    for path in files:
        if not path.endswith(".md") or path == "SKILL.md":
            continue
        text = read(os.path.join(skill_dir, path))
        lines = text.count("\n")
        if lines > 100:
            report.check(f"contents section in {path}", "## Contents" in text, f"{lines} lines")
        linked = sorted(set(re.findall(r"`([a-z0-9-]+\.md)`", text)) - {os.path.basename(path)})
        if linked:
            report.add("INFO", f"links to other files in {path}", ", ".join(linked))


def check_scripts(report, skill_dir, files):
    stdlib = set(getattr(sys, "stdlib_module_names", ()))
    local = {os.path.splitext(os.path.basename(p))[0] for p in files if p.startswith("scripts/")}
    for path in files:
        if not (path.startswith("scripts/") and path.endswith(".py")):
            continue
        try:
            tree = ast.parse(read(os.path.join(skill_dir, path)))
        except SyntaxError as exc:
            report.check(f"{path} parses", False, str(exc))
            continue
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                modules.add(node.module.split(".")[0])
        if not stdlib:
            report.add("WARN", f"{path} imports not checked", "needs Python 3.10 or later")
            continue
        outside = sorted(modules - stdlib - local)
        report.check(f"{path} imports only the standard library", not outside, ", ".join(outside))


def check_text(report, root):
    todos = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_WALK]
        for name in filenames:
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if rel == "scripts/validate_skill.py":
                continue
            try:
                text = read(path)
            except (UnicodeDecodeError, OSError):
                continue
            count = text.count("TODO(Loi)")
            todos += count
            if count:
                report.add("WARN", f"open TODO(Loi) in {rel}", str(count))
            if rel.startswith(SKILL_NAME + "/") and re.search(r"\b(?:references|assets|scripts)\\\w", text):
                report.add("WARN", f"backslash path in {rel}")
    return todos


def readme_tree(text):
    """Return the paths in the first folder tree of a README (code block with ├── / └── lines)."""
    paths, stack = [], []
    for line in text.splitlines():
        match = TREE_LINE.match(line)
        if not match:
            continue
        depth = len(match.group(1)) // 4
        name = match.group(2).rstrip("/")
        stack = stack[:depth] + [name]
        paths.append("/".join(stack))
    return paths


def check_readmes(report, root):
    trees = {}
    for name in ("README.md", "README.vi.md"):
        path = os.path.join(root, name)
        if not os.path.exists(path):
            report.check(f"{name} exists", False)
            continue
        trees[name] = readme_tree(read(path))
        report.check(f"{name} has a folder tree", bool(trees[name]))
        for entry in trees[name]:
            report.check(f"{name} tree entry exists: {entry}", os.path.exists(os.path.join(root, entry)))
    if len(trees) == 2:
        en, vi = (set(t) for t in trees.values())
        report.check("README.md and README.vi.md trees match", en == vi,
                     ", ".join(sorted(en ^ vi)))


def check_local_files(report, root):
    """Fail when git tracks any *.local.md file; such files hold local data and must stay out of the repo."""
    try:
        result = subprocess.run(["git", "-C", root, "ls-files", "-z", "--", "*.local.md"],
                                capture_output=True, text=True, check=False, timeout=30)
    except (OSError, subprocess.SubprocessError):
        report.add("INFO", "tracked *.local.md files not checked", "git is not available")
        return
    if result.returncode != 0:
        report.add("INFO", "tracked *.local.md files not checked", "not a git repository")
        return
    tracked = sorted(p for p in result.stdout.split("\0") if p)
    report.check("no *.local.md file is tracked by git", not tracked, ", ".join(tracked))


def validate(root):
    report = Report()
    skill_dir = os.path.join(root, SKILL_NAME)
    skill_md = os.path.join(skill_dir, "SKILL.md")
    if not os.path.isfile(skill_md):
        return None
    fields, body, problem = parse_frontmatter(read(skill_md))
    report.check("frontmatter is readable", problem is None, problem or "")
    if fields is not None:
        check_frontmatter(report, fields, skill_dir)
    lines = body.count("\n")
    report.check("SKILL.md body is under 500 lines", lines < 500, f"{lines} lines")
    files = skill_files(skill_dir)
    caches = sorted({p.split("/")[i] + " in " + "/".join(p.split("/")[:i]) for p in files
                     for i, part in enumerate(p.split("/")) if part in CACHE_DIRS})
    report.check("no cache folders in the skill", not caches, ", ".join(caches))
    check_references(report, body, skill_dir, files)
    check_markdown(report, skill_dir, files)
    check_scripts(report, skill_dir, files)
    check_text(report, root)
    check_readmes(report, root)
    check_local_files(report, root)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check the company-review skill (read-only).")
    parser.add_argument("root", nargs="?", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        help="repository root (default: the repo this script is in)")
    parser.add_argument("--quiet", action="store_true", help="print only FAIL and WARN lines")
    args = parser.parse_args(argv)
    report = validate(os.path.abspath(args.root))
    if report is None:
        print(f"Input error: {SKILL_NAME}/SKILL.md not found under {args.root}", file=sys.stderr)
        return 2
    for status, name, detail in report.rows:
        if args.quiet and status in ("PASS", "INFO"):
            continue
        print(f"{status:4} | {name}" + (f" | {detail}" if detail else ""))
    counts = {s: sum(1 for r in report.rows if r[0] == s) for s in ("PASS", "FAIL", "WARN", "INFO")}
    print(f"\n{counts['PASS']} passed, {counts['FAIL']} failed, {counts['WARN']} warnings, {counts['INFO']} notes")
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
