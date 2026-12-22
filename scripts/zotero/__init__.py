"""Shared Zotero toolkit for TABS.

One place for the Zotero client, the "Website Citations" collection tree,
bibliography-page reference parsing, and the jobs built on them:

  python -m scripts.zotero smoke         # read-only connectivity check
  python -m scripts.zotero collections   # find-or-create the collection tree
  python -m scripts.zotero validate      # bibliography pages vs Zotero
  python -m scripts.zotero bibliography  # write src/data/bibliography.json
  python -m scripts.zotero dedup         # duplicate report (read-only)

Run from the repository root. Tests use a fake client and need no network.
"""
