#!/usr/bin/env python3
"""Check a write plan before any file is saved.

Implements the safe writing rules in references/storage.md. Read-only: it reads
the plan and looks at the chosen folder, prints a report and writes nothing.
No script in this skill writes files; the agent writes them after the user
approves the plan. Standard library only.

Usage:
    python3 scripts/check_paths.py plan.json [--json]          # before asking for approval
    python3 scripts/check_paths.py plan.json --final [--json]  # again, right before writing

Plan example. "company_id" and "legal_name" identify the company for the
duplicate check; "cv_consent" must be true for a CV; "write_to" is the exact
file the first check proposed for a new version (needed with --final);
"manual_duplicate_check" is added only after an incomplete scan, once the
notes were searched by hand and the user confirmed there is no note for this
company. It copies the company, folder and plan fingerprint from that check's
report, so it is valid only for that company, that folder and that exact plan;
any change needs a new confirmation:

  "manual_duplicate_check": {"confirmed_by_user": true, "company_id": "0000000000",
    "legal_name": "Example Technology Co., Ltd", "root": "/real/path/of/folder",
    "plan_fingerprint": "<from the report>"}

Plan:

{
  "root": "/path/to/vault-or-job-review-folder",
  "company_id": "0000000000",
  "legal_name": "Example Technology Co., Ltd",
  "files": [
    {"path": "companies/0000000000-example-co/company.md", "kind": "company", "action": "create"},
    {"path": "companies/0000000000-example-co/evidence-log.md", "kind": "evidence_log", "action": "append"},
    {"path": "companies/0000000000-example-co/assessments/2026-12-21.md", "kind": "assessment",
     "action": "new_version", "write_to": "companies/0000000000-example-co/assessments/2026-12-21.md"},
    {"path": "cv/cv-v1.md", "kind": "cv", "action": "new_version", "cv_consent": true,
     "write_to": "cv/cv-v1.md"}
  ]
}

A vault may store the tax code or legal name under its own frontmatter keys
(for example "mst"). List them in "tax_code_fields" and "legal_name_fields";
"company_id" and "legal_name" are always read as well:

  "tax_code_fields": ["mst"], "legal_name_fields": ["ten_phap_nhan"]

Frontmatter parser limits (duplicate check): it reads only simple "key: value"
lines inside a leading "---" block, within the first 40 lines of a note. It does
not understand nested YAML, multi-line values or block lists ("- item" lines).
Notes with no frontmatter, or with the tax code only in the body, are not found.
Unreadable notes (dangling symlinks included), symlinked folders it does not
enter and a scan that stops early make the scan incomplete, which blocks
creating a new company note.

Exit code: 0 when every file is allowed, 1 when any file is blocked, 2 on input errors.
"""

import argparse
import hashlib
import json
import os
import re
import sys

ACTIONS = ("create", "append", "new_version")
KINDS = ("company", "assessment", "evidence_log", "application", "jd", "cv", "report", "other")
SKIP_DIRS = {".obsidian", ".trash", ".git"}
# Notes of these kinds also carry company_id but are not the company note.
NOT_COMPANY = ("assessment", "evidence-log", "evidence_log", "application", "jd", "cv", "report")
MAX_SCAN_FILES = 5000
MAX_FRONTMATTER_LINES = 40
WINDOWS_PATH = re.compile(r"^[A-Za-z]:|\\")
CV_VERSION = re.compile(r"^cv-v(?P<n>\d+)\.md$")
FIELD_NAME = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
DATED = re.compile(r"^(?P<stem>\d{4}-\d{2}-\d{2})(?:-(?P<n>\d+))?\.md$")


class InputError(ValueError):
    """Raised when the plan does not follow the expected shape."""


def load_plan(data, final):
    if not isinstance(data, dict):
        raise InputError("top level: expected a JSON object")
    root = data.get("root")
    if not isinstance(root, str) or not root.strip():
        raise InputError("root: expected the path of the chosen folder")
    files = data.get("files")
    if not isinstance(files, list) or not files:
        raise InputError("files: expected a non-empty list")
    for key in ("company_id", "legal_name"):
        if key in data and not isinstance(data[key], str):
            raise InputError(f"{key}: expected text")
    for key in ("tax_code_fields", "legal_name_fields"):
        fields = data.get(key, [])
        if not (isinstance(fields, list) and all(isinstance(f, str) and FIELD_NAME.match(f) for f in fields)):
            raise InputError(f"{key}: expected a list of frontmatter keys (letters, digits, _ or -)")
    manual = data.get("manual_duplicate_check")
    if manual is not None:
        if not isinstance(manual, dict) or manual.get("confirmed_by_user") is not True:
            raise InputError("manual_duplicate_check: expected an object with confirmed_by_user: true, "
                             "company_id, legal_name, root and plan_fingerprint")
        for key in ("company_id", "legal_name", "root", "plan_fingerprint"):
            if key in manual and not isinstance(manual[key], str):
                raise InputError(f"manual_duplicate_check.{key}: expected text")
    for i, item in enumerate(files):
        where = f"files[{i}]"
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            raise InputError(f"{where}: expected an object with a 'path' string")
        if item.get("action") not in ACTIONS:
            raise InputError(f"{where}.action: expected one of {', '.join(ACTIONS)} (there is no overwrite or delete)")
        if item.get("kind") not in KINDS:
            raise InputError(f"{where}.kind: expected one of {', '.join(KINDS)}")
        if "write_to" in item and not isinstance(item["write_to"], str):
            raise InputError(f"{where}.write_to: expected a path")
        if final and item["action"] == "new_version" and "write_to" not in item:
            raise InputError(f"{where}.write_to: --final needs the exact file the first check proposed")
        if "cv_consent" in item and item["cv_consent"] not in (True, False):
            raise InputError(f"{where}.cv_consent: expected true or false")
    return data


def _inside(path, root):
    try:
        return os.path.commonpath([path, root]) == root
    except ValueError:
        return False


def check_path(raw, root_real):
    """Return (absolute path or None, reason or None) for one relative path."""
    if WINDOWS_PATH.search(raw):
        return None, "Windows-style path; use a path relative to the chosen folder (without local file access, use the export package)"
    if os.path.isabs(raw):
        return None, "absolute path; use a path relative to the chosen folder"
    parts = raw.split("/")
    if ".." in parts:
        return None, "path contains '..'"
    if any(p in ("", ".") for p in parts):
        return None, "path has empty or '.' segments"
    target = os.path.join(root_real, *parts)
    # realpath follows every symlink in the path, dangling ones included.
    if not _inside(os.path.realpath(target), root_real):
        return None, "a symlink takes this path outside the chosen folder"
    # A symlinked folder inside the root is refused too: it can be repointed after the check.
    probe = root_real
    for part in parts[:-1]:
        probe = os.path.join(probe, part)
        if os.path.islink(probe):
            return None, "path goes through a symlinked folder; write to a real folder"
    return target, None


def next_version(target):
    """Return the next free file name for a dated or numbered file, or None."""
    folder, name = os.path.split(target)
    if CV_VERSION.match(name):
        taken = set()
        if os.path.isdir(folder):
            for other in os.listdir(folder):
                m = CV_VERSION.match(other)
                if m:
                    taken.add(int(m.group("n")))
        n = max(taken) + 1 if taken else int(CV_VERSION.match(name).group("n"))
        return os.path.join(folder, f"cv-v{n}.md")
    dated = DATED.match(name)
    if dated:
        stem = dated.group("stem")
        candidate = os.path.join(folder, f"{stem}.md")
        n = 2
        # lexists also counts a dangling symlink as taken.
        while os.path.lexists(candidate):
            candidate = os.path.join(folder, f"{stem}-{n}.md")
            n += 1
        return candidate
    return None


def read_frontmatter(path):
    """Return (dict of simple 'key: value' frontmatter lines, readable)."""
    try:
        with open(path, encoding="utf-8") as handle:
            if handle.readline().strip() != "---":
                return {}, True
            result = {}
            for _ in range(MAX_FRONTMATTER_LINES):
                line = handle.readline()
                if not line or line.strip() == "---":
                    break
                if ":" in line:
                    key, value = line.split(":", 1)
                    result[key.strip()] = value.strip().strip("'\"")
            return result, True
    except (OSError, UnicodeDecodeError):
        return {}, False


def _norm(text):
    return " ".join((text or "").split()).casefold()


def find_company_notes(root_real, company_id, legal_name, id_fields=(), name_fields=()):
    """Return (matching notes, incomplete reasons). Matches use frontmatter, never file names."""
    matches, problems, scanned = [], [], 0
    wanted_id, wanted_name = (company_id or "").strip(), _norm(legal_name)
    id_keys = ["company_id"] + [f for f in id_fields if f != "company_id"]
    name_keys = ["legal_name"] + [f for f in name_fields if f != "legal_name"]

    def on_error(err):
        problems.append(f"could not read folder {err.filename}")

    for folder, dirs, files in os.walk(root_real, onerror=on_error):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for d in [d for d in dirs if os.path.islink(os.path.join(folder, d))]:
            # os.walk does not follow symlinked folders, so notes inside them are not scanned.
            problems.append(f"did not scan symlinked folder {os.path.relpath(os.path.join(folder, d), root_real)}")
        for name in sorted(files):
            if not name.endswith(".md"):
                continue
            scanned += 1
            if scanned > MAX_SCAN_FILES:
                problems.append(f"stopped after {MAX_SCAN_FILES} notes")
                return matches, problems
            path = os.path.join(folder, name)
            rel = os.path.relpath(path, root_real)
            meta, readable = read_frontmatter(path)
            if not readable:
                problems.append(f"could not read {rel}")
                continue
            kind_text = (meta.get("kind", "") + " " + meta.get("tags", "")).casefold()
            if any(re.search(rf"(?<![\w-]){re.escape(k)}(?![\w-])", kind_text) for k in NOT_COMPANY):
                continue
            same_id = wanted_id and any(meta.get(k, "").strip() == wanted_id for k in id_keys)
            same_name = wanted_name and any(_norm(meta.get(k)) == wanted_name for k in name_keys)
            if same_id or same_name:
                matches.append(rel)
    return matches, problems


def plan_fingerprint(root_real, plan):
    """Return a fingerprint of the folder, the company and the planned files.

    write_to and the confirmation itself are left out, so the first check and
    --final give the same fingerprint for the same plan.
    """
    files = sorted((item["path"], item["kind"], item["action"]) for item in plan["files"])
    payload = {
        "root": root_real,
        "company_id": (plan.get("company_id") or "").strip(),
        "legal_name": _norm(plan.get("legal_name")),
        "files": files,
    }
    for key in ("tax_code_fields", "legal_name_fields"):
        if plan.get(key):
            payload[key] = sorted(plan[key])
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def confirmation_problem(manual, root_real, plan, fingerprint):
    """Return why a manual confirmation does not cover this check, or None."""
    if manual is None:
        return "no confirmation"
    checks = (
        ("company_id", (manual.get("company_id") or "").strip(), (plan.get("company_id") or "").strip(), "tax code"),
        ("legal_name", _norm(manual.get("legal_name")), _norm(plan.get("legal_name")), "legal name"),
        ("root", manual.get("root") or "", root_real, "folder"),
        ("plan_fingerprint", manual.get("plan_fingerprint") or "", fingerprint, "write plan"),
    )
    changed = [label for _key, given, current, label in checks if given != current]
    if changed:
        return "the confirmation was for a different " + ", ".join(changed) + "; ask the user again"
    return None


def _check_entry(item, root_real, plan, notes, problems, final, seen, confirmation):
    raw, action, kind = item["path"], item["action"], item["kind"]
    entry = {"path": raw, "kind": kind, "action": action, "allowed": False, "exists": False,
             "write_to": None, "reason": None}
    target, reason = check_path(raw, root_real)
    if reason:
        entry["reason"] = reason
        return entry
    entry["exists"] = os.path.lexists(target)
    if os.path.isdir(target):
        entry["reason"] = "path is a folder, not a file"
        return entry
    if kind == "cv" and item.get("cv_consent") is not True:
        entry["reason"] = "a CV is saved only after the user explicitly agrees to saving the CV (cv_consent: true)"
        return entry

    if action == "create":
        if entry["exists"]:
            proposal = next_version(target)
            entry["reason"] = "file already exists; it is never overwritten"
            if proposal:
                entry["reason"] += f"; use new_version ({os.path.relpath(proposal, root_real)})"
            return entry
        write_to = raw
    elif action == "append":
        if os.path.islink(target) or (entry["exists"] and not os.path.isfile(target)):
            entry["reason"] = "existing entry is a symlink or not a regular file"
            return entry
        write_to = raw
    else:
        if final:
            write_to = item["write_to"]
        else:
            proposal = next_version(target)
            if proposal is None:
                entry["reason"] = "new_version needs a dated name (YYYY-MM-DD.md) or a CV version name (cv-vN.md)"
                return entry
            write_to = os.path.relpath(proposal, root_real).replace(os.sep, "/")
        # Re-check the chosen file itself: inside the folder, no symlink, still free.
        chosen, reason = check_path(write_to, root_real)
        if reason:
            entry["reason"] = f"new version {write_to}: {reason}"
            return entry
        if os.path.lexists(chosen):
            entry["reason"] = f"new version {write_to} already exists; run the first check again"
            return entry

    if write_to in seen:
        entry["reason"] = "the plan writes this file twice"
        return entry
    if kind == "company":
        if not (plan.get("company_id") or plan.get("legal_name")):
            entry["reason"] = "a company note needs company_id or legal_name in the plan for the duplicate check"
            return entry
        others = [n for n in notes if n != write_to]
        if others:
            entry["reason"] = "a note for this company already exists: " + ", ".join(others) + "; update it instead"
            return entry
        if problems and confirmation is not None and not (action == "append" and write_to in notes):
            if action == "append":
                ask = ("search the notes by hand and ask the user to confirm that this note is the note for"
                       " this company before appending to it")
            else:
                ask = ("search the notes by hand and ask the user to confirm there is no note for"
                       " this company before creating one")
            reason = "the duplicate scan is incomplete (" + "; ".join(problems[:3]) + "); " + ask
            if confirmation != "no confirmation":
                reason += " (" + confirmation + ")"
            entry["reason"] = reason
            return entry
    entry["write_to"], entry["allowed"] = write_to, True
    seen.add(write_to)
    return entry


def check_plan(data, final=False):
    plan = load_plan(data, final)
    root = os.path.expanduser(plan["root"])
    if not os.path.isdir(root):
        raise InputError(f"root: folder not found: {plan['root']}")
    root_real = os.path.realpath(root)
    notes, problems = find_company_notes(root_real, plan.get("company_id"), plan.get("legal_name"),
                                         plan.get("tax_code_fields", []), plan.get("legal_name_fields", []))
    seen = set()
    fingerprint = plan_fingerprint(root_real, plan)
    confirmation = confirmation_problem(plan.get("manual_duplicate_check"), root_real, plan, fingerprint)
    results = [_check_entry(item, root_real, plan, notes, problems, final, seen, confirmation)
               for item in plan["files"]]
    return {
        "root": root_real,
        "final": final,
        "existing_company_notes": notes,
        "scan_problems": problems,
        "plan_fingerprint": fingerprint,
        "manual_confirmation_valid": confirmation is None,
        "files": results,
        "all_allowed": all(r["allowed"] for r in results),
    }


def render(report):
    title = "# Final check before writing" if report["final"] else "# Write plan check"
    lines = [title, "", f"- Root: {report['root']}"]
    if report["existing_company_notes"]:
        lines.append("- Existing notes for this company: " + ", ".join(report["existing_company_notes"]))
    for problem in report["scan_problems"]:
        lines.append(f"- Duplicate scan incomplete: {problem}")
    if report["scan_problems"]:
        lines.append(f"- Plan fingerprint (for a manual confirmation of this exact plan): {report['plan_fingerprint']}")
    lines += ["", "| Path | Kind | Action | Exists | Result |", "|---|---|---|---|---|"]
    for r in report["files"]:
        result = f"allowed, write to {r['write_to']}" if r["allowed"] else f"blocked: {r['reason']}"
        lines.append(f"| {r['path']} | {r['kind']} | {r['action']} | {'yes' if r['exists'] else 'no'} | {result} |")
    lines.append("")
    if not report["all_allowed"]:
        lines.append("Some files are blocked. Fix them before asking the user to approve, or before writing.")
    elif report["final"]:
        lines.append("Every file is still allowed. Write them now, creating new files only if they do not exist.")
    else:
        lines.append("Every file is allowed. Show this plan to the user and wait for approval.")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check a write plan against the safe writing rules.")
    parser.add_argument("path", help="path to the plan JSON file")
    parser.add_argument("--final", action="store_true", help="check again right before writing")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    args = parser.parse_args(argv)
    try:
        with open(args.path, encoding="utf-8") as handle:
            report = check_plan(json.load(handle), final=args.final)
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
