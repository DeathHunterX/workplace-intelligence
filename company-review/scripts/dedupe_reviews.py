#!/usr/bin/env python3
"""Group near-identical reviews into clusters, so copies count once.

This script only reads its input and prints a report. It never fetches,
saves or changes anything. It points out candidates: the agent still reads the
reviews and decides, using references/confidence-rubric.md.

Usage:
  python3 scripts/dedupe_reviews.py reviews.json
  python3 scripts/dedupe_reviews.py reviews.json --json

Input example ("date", "rating" and "rating_max" are optional; "threshold"
is optional, default 0.85, allowed 0.6 to 1.0; "rating_scales" gives the
highest possible rating of a source, so each review need not repeat it):

{
  "threshold": 0.85,
  "rating_scales": {"ITviec": 5},
  "reviews": [
    {"id": "r1", "source": "ITviec", "date": "2026-05-04", "rating": 5, "text": "..."},
    {"id": "r2", "source": "Other site", "date": "2026-05-05", "rating": 9, "rating_max": 10, "text": "..."},
    {"id": "r3", "source": "Facebook group", "date": "2026-05-06", "text": "..."}
  ]
}

What it reports:
- clusters of reviews whose wording is near-identical (word-level difflib ratio
  at or above the threshold, after lowercasing, removing accents, links and
  punctuation). Only pairs whose 3-word sequences overlap enough are
  compared, so heavily reworded copies are not found; the limit is 500
  reviews per run. After 5,000 pair comparisons the script stops comparing,
  marks the result incomplete ("complete": false) and says so in the report.
  A cluster spread over several sources is a likely copy or cross-post; a
  cluster on one source within 7 days is a possible batch.
- top-rating bursts: 5 or more reviews on one source within 7 days that all
  have the highest possible rating of that source's scale (for example 5 of
  5 stars). The scale must be given ("rating_max" or "rating_scales"); the
  script never guesses it from the ratings it sees. Source names are matched
  ignoring case and extra spaces; one source given two scales is an input
  error. NaN and Infinity are refused. A source with ratings but no known
  scale is listed as "burst check not possible". A burst is a reason to
  check the reviews, not proof that they are fake.
- reviews too short to compare (under 30 letters after normalizing); they are
  never clustered, because two people can write the same short phrase.

The report shows review ids only, never the review text.

Exit code: 0 on success, 2 on input errors.
"""

import argparse
import datetime as dt
import difflib
import json
import math
import re
import sys
import unicodedata
import zlib

MAX_REVIEWS = 500
MAX_TEXT_CHARS = 20000
COMPARE_CHARS = 5000
MIN_COMPARE_CHARS = 30
MIN_SHARED = 0.2
SKETCH_SIZE = 32
DEFAULT_THRESHOLD = 0.85
BATCH_DAYS = 7
BATCH_MIN = 3
BURST_MIN = 5
MAX_COMPARISONS = 5000
URL = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
NON_WORD = re.compile(r"[\W_]+", re.UNICODE)


class InputError(ValueError):
    """Raised when the input cannot be used."""


def normalize(text):
    """Lowercase, drop links, accents and punctuation, and collapse spaces."""
    text = URL.sub(" ", unicodedata.normalize("NFC", text).lower())
    text = text.replace("đ", "d")
    text = "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))
    return NON_WORD.sub(" ", text).strip()


def parse_date(value, where):
    if value is None:
        return None
    if not isinstance(value, str):
        raise InputError(f"{where}.date: expected YYYY-MM-DD")
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        raise InputError(f"{where}.date: expected YYYY-MM-DD") from None


def _number(value):
    """True for a finite int or float (not a bool, NaN or Infinity)."""
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def _positive_number(value):
    return _number(value) and value > 0


def source_key(name):
    """Normalize a source name for matching: Unicode NFC, spaces collapsed, case ignored."""
    return " ".join(unicodedata.normalize("NFC", name).split()).casefold()


def load(data):
    """Validate the input and return (threshold, reviews)."""
    if isinstance(data, list):
        data = {"reviews": data}
    if not isinstance(data, dict) or not isinstance(data.get("reviews"), list):
        raise InputError("expected an object with a 'reviews' list")
    threshold = data.get("threshold", DEFAULT_THRESHOLD)
    if not _number(threshold) or not 0.6 <= threshold <= 1.0:
        raise InputError("threshold: expected a number from 0.6 to 1.0")
    scales = data.get("rating_scales", {})
    if not isinstance(scales, dict):
        raise InputError("rating_scales: expected an object of source: highest rating")
    scale_by_source, scale_names = {}, {}
    for name, value in scales.items():
        if not isinstance(name, str) or not name.strip() or not _positive_number(value):
            raise InputError("rating_scales: expected source names with a positive, finite number each")
        key = source_key(name)
        if key in scale_by_source and scale_by_source[key] != value:
            raise InputError(f"rating_scales: '{scale_names[key]}' and '{name}' are the same source"
                             " with different scales")
        scale_by_source[key], scale_names[key] = value, name
    reviews = data["reviews"]
    if len(reviews) > MAX_REVIEWS:
        raise InputError(f"too many reviews ({len(reviews)}); the limit is {MAX_REVIEWS}, split the input")
    seen, out = set(), []
    for i, item in enumerate(reviews):
        where = f"reviews[{i}]"
        if not isinstance(item, dict):
            raise InputError(f"{where}: expected an object")
        rid, source, text = item.get("id"), item.get("source"), item.get("text")
        if not isinstance(rid, str) or not rid.strip():
            raise InputError(f"{where}.id: expected non-empty text")
        if rid in seen:
            raise InputError(f"{where}.id: '{rid}' is used twice")
        seen.add(rid)
        if not isinstance(source, str) or not source.strip():
            raise InputError(f"{where}.source: expected non-empty text")
        if not isinstance(text, str):
            raise InputError(f"{where}.text: expected text")
        if len(text) > MAX_TEXT_CHARS:
            raise InputError(f"{where}.text: longer than {MAX_TEXT_CHARS} characters")
        rating, rating_max = item.get("rating"), item.get("rating_max")
        if rating is not None and (not _number(rating) or rating < 0):
            raise InputError(f"{where}.rating: expected a finite number from 0")
        key = source_key(source)
        if rating_max is not None:
            if not _positive_number(rating_max):
                raise InputError(f"{where}.rating_max: expected a positive, finite number")
            if scale_by_source.setdefault(key, rating_max) != rating_max:
                raise InputError(f"{where}.rating_max: '{source.strip()}' is the same source as one given"
                                 f" another scale ({scale_by_source[key]})")
        out.append({
            "id": rid,
            "source": source.strip(),
            "source_key": key,
            "date": parse_date(item.get("date"), where),
            "rating": rating,
            "norm": normalize(text)[:COMPARE_CHARS],
        })
    for r in out:
        r["rating_max"] = scale_by_source.get(r["source_key"])
        if r["rating"] is not None and r["rating_max"] is not None and r["rating"] > r["rating_max"]:
            raise InputError(f"review {r['id']}: rating {r['rating']} is above the scale's highest rating {r['rating_max']}")
    return float(threshold), out


def similar(a, b, threshold):
    """Return the word-level similarity of two normalized texts if it reaches the threshold, else None."""
    if a == b:
        return 1.0
    wa, wb = a.split(), b.split()
    shorter, longer = sorted((len(wa), len(wb)))
    if 2.0 * shorter / (shorter + longer) < threshold:
        return None
    matcher = difflib.SequenceMatcher(None, wa, wb, autojunk=False)
    if matcher.real_quick_ratio() < threshold or matcher.quick_ratio() < threshold:
        return None
    ratio = matcher.ratio()
    return ratio if ratio >= threshold else None


def _find(parent, i):
    while parent[i] != i:
        parent[i] = parent[parent[i]]
        i = parent[i]
    return i


def sketch(norm):
    """Return the 32 smallest hashes of the text's 3-word sequences (single words for very short texts).

    Near copies share most of these hashes, so comparing sketches finds the
    pairs worth checking with difflib without comparing every pair in full.
    """
    words = norm.split()
    parts = words if len(words) < 3 else [" ".join(words[k:k + 3]) for k in range(len(words) - 2)]
    return frozenset(sorted({zlib.crc32(p.encode("utf-8")) for p in parts})[:SKETCH_SIZE])


def cluster(reviews, threshold):
    """Return (clusters, too_short, comparisons, complete).

    Each cluster lists member indexes and the lowest linking ratio. Pairs are
    compared with difflib only when their sketches share at least a fifth of
    their hashes, and never when they are already in one cluster. After
    MAX_COMPARISONS comparisons the run stops comparing and complete is False.
    """
    comparable = [i for i, r in enumerate(reviews) if len(r["norm"].replace(" ", "")) >= MIN_COMPARE_CHARS]
    kept = set(comparable)
    too_short = [r["id"] for i, r in enumerate(reviews) if i not in kept]
    sets = {i: sketch(reviews[i]["norm"]) for i in comparable}
    index = {}
    for i in comparable:
        for sh in sets[i]:
            index.setdefault(sh, []).append(i)
    parent = {i: i for i in comparable}
    lowest = {}
    comparisons, complete = 0, True
    for i in comparable:
        if not complete:
            break
        shared = {}
        for sh in sets[i]:
            for j in index[sh]:
                if j > i:
                    shared[j] = shared.get(j, 0) + 1
        for j in sorted(shared):
            if shared[j] < max(1.0, MIN_SHARED * min(len(sets[i]), len(sets[j]))):
                continue
            ri, rj = _find(parent, i), _find(parent, j)
            if ri == rj:
                continue
            if comparisons >= MAX_COMPARISONS:
                complete = False
                break
            comparisons += 1
            ratio = similar(reviews[i]["norm"], reviews[j]["norm"], threshold)
            if ratio is None:
                continue
            parent[rj] = ri
            lowest[ri] = min(lowest.get(ri, 1.0), lowest.get(rj, 1.0), ratio)
    groups = {}
    for i in comparable:
        groups.setdefault(_find(parent, i), []).append(i)
    clusters = [(members, lowest.get(root, 1.0)) for root, members in groups.items() if len(members) > 1]
    return clusters, too_short, comparisons, complete


def _within(dates, days):
    return bool(dates) and (max(dates) - min(dates)).days <= days


def describe(reviews, members, lowest):
    """Describe one cluster: representative, sources, date span and what it suggests."""
    items = [reviews[i] for i in members]
    dated = sorted((r for r in items if r["date"]), key=lambda r: r["date"])
    first = dated[0] if dated else items[0]
    sources = sorted({r["source"] for r in items}, key=str.casefold)
    dates = [r["date"] for r in items if r["date"]]
    notes = []
    if len({r["source_key"] for r in items}) > 1:
        notes.append("same wording on several sources: likely a copy or cross-post, count once")
    else:
        notes.append("same wording on one source: count as one cluster")
        if len(items) >= BATCH_MIN and len(dates) == len(items) and _within(dates, BATCH_DAYS):
            notes.append(f"{len(items)} posted within {BATCH_DAYS} days: possible review batch, flag as suspicious")
    return {
        "ids": [r["id"] for r in items],
        "earliest": first["id"],
        "sources": sources,
        "first_date": min(dates).isoformat() if dates else None,
        "last_date": max(dates).isoformat() if dates else None,
        "lowest_similarity": round(lowest, 3),
        "notes": notes,
    }


def rating_bursts(reviews):
    """Return (bursts, unknown): bursts of 5 or more maximum ratings on one source within 7 days,
    and the sources whose rating scale is unknown, so no burst can be judged there.
    """
    by_source, unknown = {}, {}
    for r in reviews:
        if r["rating"] is None or not r["date"]:
            continue
        if r["rating_max"] is None:
            unknown.setdefault(r["source_key"], {"source": r["source"], "rated_reviews": 0})["rated_reviews"] += 1
        else:
            by_source.setdefault(r["source_key"], []).append(r)
    bursts = []
    for items in by_source.values():
        top = items[0]["rating_max"]
        best = sorted((r for r in items if r["rating"] == top), key=lambda r: r["date"])
        start, found = 0, None
        for end in range(len(best)):
            while (best[end]["date"] - best[start]["date"]).days > BATCH_DAYS - 1:
                start += 1
            if end - start + 1 >= BURST_MIN and (found is None or end - start + 1 > len(found)):
                found = best[start:end + 1]
        if found:
            bursts.append({
                "source": found[0]["source"],
                "rating": top,
                "rating_max": top,
                "count": len(found),
                "first_date": found[0]["date"].isoformat(),
                "last_date": found[-1]["date"].isoformat(),
                "ids": [r["id"] for r in found],
            })
    return bursts, sorted(unknown.values(), key=lambda u: u["source"].casefold())


def analyse(data):
    """Return the report for an input object."""
    threshold, reviews = load(data)
    clusters, too_short, comparisons, complete = cluster(reviews, threshold)
    described = sorted((describe(reviews, m, low) for m, low in clusters), key=lambda c: (-len(c["ids"]), c["earliest"]))
    in_clusters = sum(len(c["ids"]) for c in described)
    bursts, unknown = rating_bursts(reviews)
    return {
        "threshold": threshold,
        "reviews": len(reviews),
        "complete": complete,
        "comparisons": comparisons,
        "comparison_limit": MAX_COMPARISONS,
        "clusters": described,
        "independent_count": len(reviews) - in_clusters + len(described),
        "too_short_to_compare": too_short,
        "rating_bursts": bursts,
        "rating_burst_undetermined": unknown,
    }


def render(report):
    lines = [
        (f"Reviews: {report['reviews']}; after merging near-identical wording: {report['independent_count']}"
         f" (threshold {report['threshold']})"),
        "",
    ]
    if not report["complete"]:
        lines += [
            (f"WARNING: incomplete. The comparison limit ({report['comparison_limit']}) was reached, so some"
             " near-identical reviews may not be grouped and the merged count may be too high. Split the"
             " reviews (for example by source or period) and run again."),
            "",
        ]
    if report["clusters"]:
        lines += ["| Reviews | Earliest | Sources | Dates | Lowest similarity | Notes |", "|---|---|---|---|---|---|"]
        for c in report["clusters"]:
            dates = f"{c['first_date']} to {c['last_date']}" if c["first_date"] else "no dates"
            lines.append(f"| {', '.join(c['ids'])} | {c['earliest']} | {', '.join(c['sources'])} | {dates} |"
                         f" {c['lowest_similarity']} | {'; '.join(c['notes'])} |")
    else:
        lines.append("No near-identical reviews found.")
    for b in report["rating_bursts"]:
        lines.append(f"- Burst: {b['count']} reviews rated {b['rating']} of {b['rating_max']} on {b['source']} from"
                     f" {b['first_date']} to {b['last_date']} ({', '.join(b['ids'])}); a reason to check them,"
                     " not proof they are fake")
    for u in report["rating_burst_undetermined"]:
        lines.append(f"- Burst check not possible for {u['source']}: the rating scale is unknown"
                     f" ({u['rated_reviews']} rated reviews); add rating_max or rating_scales")
    if report["too_short_to_compare"]:
        lines.append("- Too short to compare: " + ", ".join(report["too_short_to_compare"]))
    lines += ["", "These are candidates only: read the reviews before counting them as copies."]
    return "\n".join(lines)


def _reject_constant(name):
    raise InputError(f"{name} is not allowed; use a finite number")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Group near-identical reviews (read-only).")
    parser.add_argument("input", help="JSON file with the reviews, or - for standard input")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    args = parser.parse_args(argv)
    try:
        if args.input == "-":
            data = json.load(sys.stdin, parse_constant=_reject_constant)
        else:
            with open(args.input, encoding="utf-8") as handle:
                data = json.load(handle, parse_constant=_reject_constant)
        report = analyse(data)
    except (OSError, json.JSONDecodeError, InputError) as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else render(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
