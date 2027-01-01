"""Validate bibliography page references against the Zotero library.

Behaviour, report JSON and exit codes match the original
scripts/validate-bibliography-references.py (now a thin wrapper):

  0 - no confirmed unmatched references (possible matches may still need review)
  1 - unmatched references found (non-blocking; report written)
  2 - script error (API failure, auth misconfiguration, unhandled exception)

Environment:
  ZOTERO_API_KEY, ZOTERO_USER_ID, ZOTERO_BASE_URL (optional)  - cloud mode
  ZOTERO_COLLECTION_KEYS  - comma-separated keys to index (overrides lookup)
  VALIDATION_REPORT_PATH  - report path (default bibliography-validation-report.json)
"""

from __future__ import annotations

import json
import os
import re
import sys
import traceback
from pathlib import Path
from typing import NamedTuple

from . import client as zclient
from .client import fetch_all, item_key
from .collections import find_collection_keys_by_name
from .references import (
    extract_references_from_tsx,
    find_repo_root,
    list_bibliography_pages,
)

DEFAULT_COLLECTION_NAMES = ["Bibliography Series", "Website Citations"]
# Last-resort keys if name lookup finds nothing; warn so operators update them.
DEFAULT_COLLECTION_KEYS = [
    "CW5CU2Z2",  # Bibliography Branch 1
    "QRAH48GW",  # Bibliography Branch 2
    "4N7NAXWR",  # Website Citations (parent)
    "BIM6DVJ5",  # Individual Technology Adoption Models (source)
    "D3RV9FU5",  # Organizational Technology Adoption Models (source)
]
DEFAULT_REPORT_PATH = "bibliography-validation-report.json"


class PageResult(NamedTuple):
    slug: str
    total: int
    unmatched_count: int
    unmatched: list
    possible_count: int
    possible: list


def build_zotero_index(zot, collection_keys: list[str]) -> tuple[dict, int, list[str]]:
    """Index items as (first author last name lower, year) -> item data.

    Items are de-duplicated by key across overlapping parent/child collections.
    Returns (index, ingested_count, fetch_warnings); any warning means the
    index may be incomplete.
    """
    index: dict[tuple[str, str], dict] = {}
    seen: set[str] = set()
    ingested = 0
    warnings: list[str] = []

    for key in collection_keys:
        try:
            items = fetch_all(zot.collection_items, key)
        except Exception as exc:  # noqa: BLE001
            msg = f"could not fetch collection {key}: {exc}"
            print(f"  Warning: {msg}")
            warnings.append(msg)
            continue
        for item in items:
            data = item.get("data", {})
            if not zclient.is_regular_item(item):
                continue
            k = item_key(item)
            if k in seen:
                continue
            seen.add(k)
            ingested += 1

            year_match = re.search(r"(\d{4})", data.get("date", ""))
            year = year_match.group(1) if year_match else ""
            creators = data.get("creators", [])
            # Prefer typed authors so a leading editor doesn't cause false misses.
            authors = [c for c in creators if c.get("creatorType") == "author"] or creators
            for creator in authors:
                raw = creator.get("lastName") or creator.get("name", "")
                last = raw.rstrip(".;:,").lower()
                if last and year:
                    index.setdefault((last, year), data)
                    break  # first author only
    return index, ingested, warnings


def validate_page(refs: list[dict], zotero_index: dict) -> tuple[list[dict], list[dict]]:
    """Split refs into (unmatched, possible_matches); exact matches are dropped.

    A possible match is a same-year entry sharing a 4-character name prefix. It
    is reported for manual review rather than counted as validated.
    """
    unmatched, possible = [], []
    for ref in refs:
        author = ref["first_author"].lower()
        year = ref["year"]
        if (author, year) in zotero_index:
            continue
        fuzzy = any(
            yr == year and (name.startswith(author[:4]) or author.startswith(name[:4]))
            for (name, yr) in zotero_index
        )
        (possible if fuzzy else unmatched).append(ref)
    return unmatched, possible


def write_error_report(
    report_path: str,
    total_pages: int,
    pages_with_refs: int,
    pages_without_refs: int,
    total_refs: int,
    error: str,
) -> None:
    """Minimal report so downstream CI steps can always read something."""
    report = {
        "total_pages": total_pages,
        "pages_with_refs": pages_with_refs,
        "pages_without_refs": pages_without_refs,
        "total_refs": total_refs,
        "matched": 0,
        "unmatched": 0,
        "error": error,
        "unmatched_details": [],
    }
    try:
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
    except OSError as exc:
        print(f"Warning: could not write error report to {report_path}: {exc}", file=sys.stderr)


def resolve_collection_keys(zot) -> list[str]:
    env_keys = os.environ.get("ZOTERO_COLLECTION_KEYS", "")
    if env_keys:
        keys = [k.strip() for k in env_keys.split(",") if k.strip()]
        print(f"Using {len(keys)} collection key(s) from ZOTERO_COLLECTION_KEYS")
        return keys
    keys = find_collection_keys_by_name(zot, DEFAULT_COLLECTION_NAMES)
    if keys:
        print(f"  Resolved {len(keys)} collection(s) by name")
        return keys
    print("  Warning: name-based collection lookup returned no results; using hard-coded default keys")
    print("  If keys have changed, set ZOTERO_COLLECTION_KEYS to override")
    return list(DEFAULT_COLLECTION_KEYS)


def _details(results: list[PageResult], attr: str) -> list[dict]:
    return [
        {
            "page": r.slug,
            "ref": f"{ref['first_author']} ({ref['year']})",
            "text": ref["full_text"][:100],
        }
        for r in results
        for ref in getattr(r, attr)
    ]


def run(
    local: bool = False,
    dry_run: bool = False,
    verbose: bool = False,
    repo_root: Path | None = None,
    zot=None,
) -> int:
    report_path = os.environ.get("VALIDATION_REPORT_PATH", DEFAULT_REPORT_PATH)
    print("=" * 60)
    print("Bibliography References vs Zotero Validation")
    print("=" * 60)

    root = repo_root or find_repo_root()
    pages = list_bibliography_pages(root)
    if not pages:
        print(
            f"ERROR: No bibliography pages found under {root / 'src' / 'app' / 'bibliography-*'}. "
            "Check that the repo root was detected correctly."
        )
        return 2
    print(f"\nFound {len(pages)} bibliography pages")

    all_page_refs: dict[str, list[dict]] = {}
    for page in pages:
        refs = extract_references_from_tsx(page, root)
        if refs:
            all_page_refs[page.parent.name] = refs
        elif verbose:
            print(f"  WARNING: {page.parent.name} has no References section")
    total_refs = sum(len(r) for r in all_page_refs.values())
    pages_with_refs = len(all_page_refs)
    pages_without_refs = len(pages) - pages_with_refs
    print(f"  {pages_with_refs} pages with References ({total_refs} total entries)")
    if pages_without_refs:
        print(f"  {pages_without_refs} pages WITHOUT References")

    def fail(msg: str) -> int:
        print(f"ERROR: {msg}")
        write_error_report(report_path, len(pages), pages_with_refs, pages_without_refs, total_refs, msg)
        return 2

    if dry_run:
        print("\n--- DRY RUN: Extracted references ---")
        for slug, refs in all_page_refs.items():
            print(f"\n{slug} ({len(refs)} refs):")
            for ref in refs:
                print(f"  [{ref['first_author']}, {ref['year']}] {ref['full_text']}")
        return 0

    if zot is None:
        print(f"\nConnecting to Zotero ({'local' if local else 'cloud'})...")
        try:
            zot = zclient.get_client(local)
        except RuntimeError as exc:
            return fail(f"Could not connect to Zotero: {exc}")

    collection_keys = resolve_collection_keys(zot)
    print("Building Zotero reference index...")
    try:
        zotero_index, item_count, warnings = build_zotero_index(zot, collection_keys)
    except Exception as exc:  # noqa: BLE001
        return fail(f"building Zotero index: {exc}")
    if warnings:
        return fail(
            f"{len(warnings)} collection(s) could not be fetched; "
            f"the Zotero index may be incomplete. {' | '.join(warnings)}"
        )
    if item_count == 0:
        return fail(
            f"No items fetched from any of the {len(collection_keys)} configured "
            "collection(s). Verify ZOTERO_COLLECTION_KEYS or the default collection keys "
            "are correct for this Zotero library."
        )
    print(f"  Indexed {len(zotero_index)} unique (author, year) pairs from {item_count} items")

    print("\nValidating references...\n")
    results: list[PageResult] = []
    for slug, refs in sorted(all_page_refs.items()):
        unmatched, possible = validate_page(refs, zotero_index)
        results.append(PageResult(slug, len(refs), len(unmatched), unmatched, len(possible), possible))
        if unmatched or possible or verbose:
            status = "FAIL" if unmatched else "WARN" if possible else "PASS"
            print(f"{status} {slug} ({len(refs)} refs, {len(unmatched)} unmatched, {len(possible)} possible)")
            for ref in unmatched:
                print(f"     NOT IN ZOTERO: [{ref['first_author']}, {ref['year']}] {ref['full_text'][:80]}")
            for ref in possible:
                print(f"     POSSIBLE MATCH: [{ref['first_author']}, {ref['year']}] {ref['full_text'][:80]}")

    total_unmatched = sum(r.unmatched_count for r in results)
    total_possible = sum(r.possible_count for r in results)
    matched = total_refs - total_unmatched - total_possible
    pct = (matched * 100 // total_refs) if total_refs else 0
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Total references: {total_refs}")
    print(f"Matched in Zotero: {matched} ({pct}%)")
    print(f"Possible matches (fuzzy, verify manually): {total_possible}")
    print(f"Unmatched: {total_unmatched}")
    print(f"Pages checked: {len(all_page_refs)}")
    if total_unmatched:
        print(f"\n{'!' * 60}\n  {total_unmatched} references need to be added to Zotero\n{'!' * 60}")

    report = {
        "total_pages": len(pages),
        "pages_with_refs": pages_with_refs,
        "pages_without_refs": pages_without_refs,
        "total_refs": total_refs,
        "matched": matched,
        "possible_matches": total_possible,
        "unmatched": total_unmatched,
        "possible_match_details": _details(results, "possible"),
        "unmatched_details": _details(results, "unmatched"),
    }
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"\nReport written to {report_path}")
    return 1 if total_unmatched else 0


def main(argv: list[str] | None = None) -> int:
    """Entry point that never lets an exception escape without a report."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            # Windows consoles default to cp1252; references contain em-dashes etc.
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:] if argv is None else argv
    try:
        return run(
            local="--local" in args,
            dry_run="--dry-run" in args,
            verbose="--verbose" in args or "-v" in args,
        )
    except Exception as exc:  # noqa: BLE001
        write_error_report(
            os.environ.get("VALIDATION_REPORT_PATH", DEFAULT_REPORT_PATH),
            0, 0, 0, 0, f"Unhandled exception: {exc}",
        )
        traceback.print_exc()
        return 2
