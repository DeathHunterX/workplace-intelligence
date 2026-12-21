#!/usr/bin/env python3
"""Check a write plan before any file is saved.

Implements the safe writing rules in references/storage.md. Read-only: it reads
the plan and looks at the chosen folder, prints a report and writes nothing.
Standard library only.

Usage:
    python3 scripts/check_paths.py plan.json [--json]

Plan example ("company_id" and "legal_name" are optional but enable the
duplicate check):

{
  "root": "/path/to/vault-or-job-review-folder",
  "company_id": "0000000000",
  "legal_name": "Example Technology Co., Ltd",
  "files": [
    {"path": "companies/0000000000-example-co/company.md", "action": "create"},
    {"path": "companies/0000000000-example-co/evidence-log.md", "action": "append"},
    {"path": "companies/0000000000-example-co/assessments/2026-12-21.md", "action": "new_version"},
    {"path": "cv/cv-v1.md", "action": "new_version"}
  ]
}

Exit code: 0 when every file is allowed, 1 when any file is blocked, 2 on input errors.
"""

import argparse
import json
import os
import re
import sys

ACTIONS = ("create", "append", "new_version")
SKIP_DIRS = {".obsidian", ".trash", ".git"}
# Notes of these kinds also carry company_id but are not the company note.
NOT_COMPANY_TAGS = ("assessment", "evidence-log", "application", "jd", "cv")
MAX_SCAN_FILES = 5000
MAX_FRONTMATTER_LINES = 40
WINDOWS_PATH = re.compile(r"^[A-Za-z]:|\\")
CV_VERSION = re.compile(r"^(?P<stem>cv-v)(?P<n>\d+)(?P<ext>\.md)$")
DATED = re.compile(r"^(?P<stem>\d{4}-\d{2}-\d{2})(?:-(?P<n>\d+))?(?P<ext>\.md)$")


class InputError(ValueError):
    """Raised when the plan does not follow the expected shape."""


def load_plan(data):
    if not isinstance(data, dict):
        raise InputError("top level: expected a JSON object")
    root = data.get("root")
    if not isinstance(root, str) or not root.strip():
        raise InputError("root: expected the path of the chosen folder")
    files = data.get("files")
    if not isinstance(files, list) or not files:
        raise InputError("files: expected a non-empty list")
    for i, item in enumerate(files):
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            raise InputError(f"files[{i}]: expected an object with a 'path' string")
        if item.get("action") not in ACTIONS:
            raise InputError(f"files[{i}].action: expected one of {', '.join(ACTIONS)} (there is no overwrite or delete)")
    for key in ("company_id", "legal_name"):
        if key in data and not isinstance(data[key], str):
            raise InputError(f"{key}: expected text")
    return data


def _inside(path, root):
    try:
        return os.path.commonpath([path, root]) == root
    except ValueError:
        return False


def check_path(raw, root_real):
    """Return (resolved path or None, reason or None) for one relative path."""
    if WINDOWS_PATH.search(raw):
        return None, "Windows-style path; use a path relative to the chosen folder (in Claude.ai, use the export package)"
    if os.path.isabs(raw):
        return None, "absolute path; use a path relative to the chosen folder"
    parts = raw.split("/")
    if ".." in parts:
        return None, "path contains '..'"
    if any(p in ("", ".") for p in parts):
        return None, "path has empty or '.' segments"
    target = os.path.join(root_real, *parts)
    # realpath follows symlinks in every existing part of the path.
    if not _inside(os.path.realpath(target), root_real):
        return None, "a symlink takes this path outside the chosen folder"
    return target, None


def next_version(target):
    """Return the next free file name for a dated or numbered file."""
    folder, name = os.path.split(target)
    cv = CV_VERSION.match(name)
    dated = DATED.match(name)
    if cv:
        taken = set()
        if os.path.isdir(folder):
            for other in os.listdir(folder):
                m = CV_VERSION.match(other)
                if m:
                    taken.add(int(m.group("n")))
        n = max(taken) + 1 if taken else int(cv.group("n"))
        return os.path.join(folder, f"cv-v{n}.md")
    if dated:
        stem = dated.group("stem")
        candidate = os.path.join(folder, f"{stem}.md")
        n = 2
        while os.path.exists(candidate):
            candidate = os.path.join(folder, f"{stem}-{n}.md")
            n += 1
        return candidate
    return None


def read_frontmatter(path):
    """Return a dict of simple 'key: value' frontmatter lines, or {}."""
    try:
        with open(path, encoding="utf-8") as handle:
            if handle.readline().strip() != "---":
                return {}
            result = {}
            for _ in range(MAX_FRONTMATTER_LINES):
                line = handle.readline()
                if not line or line.strip() == "---":
                    break
                if ":" in line:
                    key, value = line.split(":", 1)
                    result[key.strip()] = value.strip().strip("'\"")
            return result
    except (OSError, UnicodeDecodeError):
        return {}


def find_company_notes(root_real, company_id, legal_name):
    """Return (notes matching the company, whether the scan stopped early)."""
    matches, scanned = [], 0
    wanted_name = (legal_name or "").strip().casefold()
    for folder, dirs, files in os.walk(root_real):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            if not name.endswith(".md"):
                continue
            scanned += 1
            if scanned > MAX_SCAN_FILES:
                return matches, True
            path = os.path.join(folder, name)
            meta = read_frontmatter(path)
            same_id = company_id and meta.get("company_id") == company_id
            same_name = wanted_name and meta.get("legal_name", "").casefold() == wanted_name
            tags = meta.get("tags", "")
            other_kind = any(re.search(rf"\b{t}\b", tags) for t in NOT_COMPANY_TAGS)
            if (same_id or same_name) and not other_kind:
                matches.append(os.path.relpath(path, root_real))
    return matches, False


def check_plan(data):
    plan = load_plan(data)
    root = os.path.expanduser(plan["root"])
    if not os.path.isdir(root):
        raise InputError(f"root: folder not found: {plan['root']}")
    root_real = os.path.realpath(root)
    notes, partial = find_company_notes(root_real, plan.get("company_id"), plan.get("legal_name"))
    results, seen = [], set()
    for item in plan["files"]:
        raw, action = item["path"], item["action"]
        entry = {"path": raw, "action": action, "allowed": False, "exists": False, "write_to": None, "reason": None}
        target, reason = check_path(raw, root_real)
        if reason:
            entry["reason"] = reason
            results.append(entry)
            continue
        entry["exists"] = os.path.exists(target)
        if os.path.isdir(target):
            entry["reason"] = "path is a folder, not a file"
        elif action == "create" and entry["exists"]:
            proposal = next_version(target)
            entry["reason"] = "file already exists; it is never overwritten"
            if proposal:
                entry["reason"] += f"; use new_version ({os.path.relpath(proposal, root_real)})"
        elif action == "new_version":
            proposal = next_version(target)
            if proposal is None:
                entry["reason"] = "new_version needs a dated name (YYYY-MM-DD.md) or a CV version name (cv-vN.md)"
            else:
                entry["write_to"] = os.path.relpath(proposal, root_real)
        else:
            entry["write_to"] = raw
        if entry["write_to"] and entry["write_to"] in seen:
            entry["reason"], entry["write_to"] = "the plan writes this file twice", None
        if entry["write_to"] and os.path.basename(raw) == "company.md" and action == "create":
            others = [n for n in notes if n != entry["write_to"]]
            if others:
                entry["reason"], entry["write_to"] = (
                    "a note for this company already exists: " + ", ".join(others) + "; update it instead", None)
        if entry["write_to"]:
            entry["allowed"] = True
            seen.add(entry["write_to"])
        results.append(entry)
    return {
        "root": root_real,
        "existing_company_notes": notes,
        "scan_incomplete": partial,
        "files": results,
        "all_allowed": all(r["allowed"] for r in results),
    }


def render(report):
    lines = ["# Write plan check", "", f"- Root: {report['root']}"]
    if report["existing_company_notes"]:
        lines.append("- Existing notes for this company: " + ", ".join(report["existing_company_notes"]))
    if report["scan_incomplete"]:
        lines.append(f"- Note: the duplicate scan stopped after {MAX_SCAN_FILES} notes; search the rest by hand.")
    lines += ["", "| Path | Action | Exists | Result |", "|---|---|---|---|"]
    for r in report["files"]:
        result = f"allowed, write to {r['write_to']}" if r["allowed"] else f"blocked: {r['reason']}"
        lines.append(f"| {r['path']} | {r['action']} | {'yes' if r['exists'] else 'no'} | {result} |")
    lines.append("")
    lines.append("Every file is allowed. Show this plan to the user and wait for approval." if report["all_allowed"]
                 else "Some files are blocked. Fix them before asking the user to approve the plan.")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check a write plan against the safe writing rules.")
    parser.add_argument("path", help="path to the plan JSON file")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    args = parser.parse_args(argv)
    try:
        with open(args.path, encoding="utf-8") as handle:
            report = check_plan(json.load(handle))
    except FileNotFoundError:
        print(f"Error: file not found: {args.path}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"Error: not valid JSON: {exc}", file=sys.stderr)
        return 2
    except InputError as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else render(report))
    return 0 if report["all_allowed"] else 1


if __name__ == "__main__":
    sys.exit(main())
