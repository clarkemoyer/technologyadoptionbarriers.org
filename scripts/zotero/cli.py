"""Command-line entry point: python -m scripts.zotero <command> [options]."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import bibliography, client, collections, dedup, validate


def _client(args) -> object:
    return client.get_client(local=args.local)


def cmd_smoke(args) -> int:
    zot = _client(args)
    tops = client.fetch_all(zot.collections_top)
    print(f"Zotero API is working: {len(tops)} top-level collections")
    return 0


def cmd_collections(args) -> int:
    summary = collections.ensure_website_citations_tree(_client(args), dry_run=args.dry_run)
    verb = "Would create" if args.dry_run else "Created"
    print(f"'{collections.WEBSITE_CITATIONS}' key: {summary['parent']}")
    print(f"{verb} {len(summary['created'])} collection(s): {summary['created'] or 'none'}")
    return 0


def cmd_validate(args) -> int:
    return validate.main(args.rest)


def cmd_bibliography(args) -> int:
    doc = bibliography.build_bibliography(_client(args), root_name=args.collection)
    out = bibliography.write_bibliography(doc, Path(args.output) if args.output else None)
    fallback = sum(1 for i in doc["items"] if i["apaSource"] == "fallback")
    print(
        f"Wrote {doc['itemCount']} items in {len(doc['collections'])} collections to {out}"
        + (f" ({fallback} used the local APA fallback)" if fallback else "")
    )
    return 0


def cmd_dedup(args) -> int:
    zot = _client(args)
    report = dedup.build_report(zot)
    Path(args.output).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"Scanned {report['itemsScanned']} items: {report['duplicateGroups']} duplicate groups, "
        f"{report['duplicateItems']} extra copies. Report: {args.output}"
    )
    if args.apply:
        if os.environ.get("CI"):
            print("ERROR: --apply is for manual runs only and is refused in CI.")
            return 2
        print(f"Tagged {dedup.apply_tags(zot, report)} item(s) with '{dedup.TAG_PREFIX}<key>'.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m scripts.zotero", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)

    def add(name: str, fn, help_: str) -> argparse.ArgumentParser:
        sp = sub.add_parser(name, help=help_)
        sp.add_argument("--local", action="store_true", help="use the local Zotero desktop API")
        sp.set_defaults(func=fn)
        return sp

    add("smoke", cmd_smoke, "read-only connectivity check")
    sp = add("collections", cmd_collections, "find or create the Website Citations tree")
    sp.add_argument("--dry-run", action="store_true")
    sp = sub.add_parser("validate", help="bibliography pages vs Zotero (same flags as before)")
    sp.add_argument("rest", nargs=argparse.REMAINDER)
    sp.set_defaults(func=cmd_validate)
    sp = add("bibliography", cmd_bibliography, "write src/data/bibliography.json")
    sp.add_argument("--collection", default=collections.WEBSITE_CITATIONS)
    sp.add_argument("--output", help="default: src/data/bibliography.json")
    sp = add("dedup", cmd_dedup, "duplicate report (read-only unless --apply)")
    sp.add_argument("--output", default="zotero-dedup-report.json")
    sp.add_argument("--apply", action="store_true", help="tag non-canonical copies (manual runs only)")
    return p


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["validate"]:
        # Pass flags straight through; the validator keeps its original CLI.
        return validate.main(argv[1:])
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
