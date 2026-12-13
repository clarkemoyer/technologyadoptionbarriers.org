"""The "Website Citations" collection tree: lookup and find-or-create."""

from __future__ import annotations

from .client import fetch_all, item_key, with_retries

WEBSITE_CITATIONS = "Website Citations"
SUBCOLLECTIONS = [
    "Bibliography Series - Branch 1 (User Adoption Models)",
    "Bibliography Series - Branch 2 (Organizational Frameworks)",
    "Article Series",
    "Concept Maps",
    "Results & Analysis",
    "Software & Tools",
]


def all_collections(zot) -> list[dict]:
    return fetch_all(zot.collections)


def find_collection_keys_by_name(zot, target_names: list[str]) -> list[str]:
    """Keys of collections whose names contain any target (case-insensitive).

    Returns [] if the listing fails, so callers can fall back to other sources.
    """
    try:
        colls = all_collections(zot)
    except Exception as exc:  # noqa: BLE001
        print(f"  Warning: could not list Zotero collections: {exc}")
        return []
    lowered = [t.lower() for t in target_names]
    found = []
    for coll in colls:
        name = coll.get("data", {}).get("name", "").lower()
        key = item_key(coll)
        if key and any(t in name for t in lowered):
            found.append(key)
    return found


def find_top_collection(zot, name: str) -> str | None:
    for coll in fetch_all(zot.collections_top):
        if coll.get("data", {}).get("name") == name:
            return item_key(coll)
    return None


def descendants(colls: list[dict], root_key: str) -> list[dict]:
    """All collections below ``root_key`` (any depth), parents before children."""
    children: dict[str, list[dict]] = {}
    for c in colls:
        parent = c.get("data", {}).get("parentCollection") or None
        if parent:
            children.setdefault(parent, []).append(c)
    out: list[dict] = []
    queue = [root_key]
    seen = {root_key}
    while queue:
        key = queue.pop(0)
        for child in sorted(children.get(key, []), key=lambda c: c["data"]["name"]):
            ck = item_key(child)
            if ck in seen:
                continue
            seen.add(ck)
            out.append(child)
            queue.append(ck)
    return out


def _created_key(result: dict) -> str | None:
    for obj in (result or {}).get("successful", {}).values():
        return obj.get("key") or obj.get("data", {}).get("key")
    return None


def ensure_website_citations_tree(zot, dry_run: bool = False) -> dict:
    """Find or create "Website Citations" and its subcollections.

    Only creates; never renames, moves or deletes. Returns a summary dict.
    """
    parent_key = find_top_collection(zot, WEBSITE_CITATIONS)
    created: list[str] = []

    if not parent_key:
        if dry_run:
            return {"parent": None, "created": [WEBSITE_CITATIONS, *SUBCOLLECTIONS], "dry_run": True}
        parent_key = _created_key(with_retries(zot.create_collections, [{"name": WEBSITE_CITATIONS}]))
        if not parent_key:
            raise RuntimeError(f"Could not create '{WEBSITE_CITATIONS}' collection")
        created.append(WEBSITE_CITATIONS)

    existing = {c["data"]["name"] for c in fetch_all(zot.collections_sub, parent_key)}
    missing = [n for n in SUBCOLLECTIONS if n not in existing]
    if missing and not dry_run:
        with_retries(
            zot.create_collections,
            [{"name": n, "parentCollection": parent_key} for n in missing],
        )
    created.extend(missing)
    return {"parent": parent_key, "created": created, "dry_run": dry_run}
