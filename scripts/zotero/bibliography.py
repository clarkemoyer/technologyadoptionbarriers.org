"""Generate src/data/bibliography.json from the "Website Citations" collection.

APA 7 strings come from Zotero's own CSL engine (``include=bib&style=apa``),
so the site shows exactly what Zotero would export. A small local formatter
is used only when Zotero returns no ``bib`` for an item.

The output is deterministic (sorted, no timestamps) so the weekly sync only
opens a PR when the library actually changed.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

from .client import fetch_all, item_key, regular_items
from .collections import (
    WEBSITE_CITATIONS,
    all_collections,
    descendants,
    find_top_collection,
)
from .references import find_repo_root, normalize_doi

DEFAULT_OUTPUT = Path("src/data/bibliography.json")
SCHEMA_VERSION = 1

_CONTAINER_FIELDS = (
    "publicationTitle",
    "bookTitle",
    "proceedingsTitle",
    "websiteTitle",
    "blogTitle",
    "university",
    "institution",
    "publisher",
)


def _bib_entry_html(bib: str) -> str:
    """Inner HTML of Zotero's csl-entry div, keeping only <i> tags."""
    m = re.search(r'<div class="csl-entry"[^>]*>(.*?)</div>', bib, re.DOTALL)
    inner = m.group(1) if m else bib
    inner = re.sub(r"</?(?!i\b)[a-zA-Z][^>]*>", "", inner)  # drop all tags except <i>
    inner = re.sub(r"<i\b[^>]*>", "<i>", inner)
    return re.sub(r"\s+", " ", inner).strip()


def _html_to_text(fragment: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def _year(date: str) -> str:
    m = re.search(r"(\d{4})", date or "")
    return m.group(1) if m else ""


def _creator_name(c: dict) -> str:
    if c.get("name"):
        return c["name"]
    last = c.get("lastName", "")
    initials = " ".join(f"{p[0]}." for p in re.split(r"[\s-]+", c.get("firstName", "")) if p)
    return f"{last}, {initials}".strip().rstrip(",")


def fallback_apa(data: dict) -> str:
    """Minimal APA-style string for items Zotero returned without a bib."""
    authors = [_creator_name(c) for c in data.get("creators", []) if c.get("creatorType") == "author"]
    if not authors:
        authors = [_creator_name(c) for c in data.get("creators", [])]
    if len(authors) > 1:
        author_str = ", ".join(authors[:-1]) + ", & " + authors[-1]
    else:
        author_str = authors[0] if authors else ""
    year = _year(data.get("date", "")) or "n.d."
    parts = [f"{author_str} ({year})." if author_str else f"({year}).", f"{data.get('title', '').rstrip('.')}."]
    container = next((data.get(f) for f in _CONTAINER_FIELDS if data.get(f)), "")
    if container:
        tail = container
        if data.get("volume"):
            tail += f", {data['volume']}"
            if data.get("issue"):
                tail += f"({data['issue']})"
        if data.get("pages"):
            tail += f", {data['pages']}"
        parts.append(f"{tail}.")
    doi = normalize_doi(data.get("DOI"))
    if doi:
        parts.append(f"https://doi.org/{doi}")
    elif data.get("url"):
        parts.append(data["url"])
    return " ".join(p for p in parts if p).strip()


def to_entry(item: dict) -> dict:
    data = item.get("data", {})
    bib = item.get("bib") or ""
    apa_html = _bib_entry_html(bib) if bib else ""
    apa = _html_to_text(apa_html) if apa_html else fallback_apa(data)
    authors = [
        _creator_name(c)
        for c in data.get("creators", [])
        if c.get("creatorType", "author") == "author"
    ]
    container = next((data.get(f) for f in _CONTAINER_FIELDS if data.get(f)), "")
    return {
        "key": item_key(item),
        "itemType": data.get("itemType", ""),
        "title": data.get("title", ""),
        "authors": authors,
        "year": _year(data.get("date", "")),
        "container": container,
        "volume": data.get("volume", ""),
        "issue": data.get("issue", ""),
        "pages": data.get("pages", ""),
        "doi": normalize_doi(data.get("DOI")),
        "url": data.get("url", ""),
        "apa": apa,
        "apaHtml": apa_html or html.escape(apa),
        "apaSource": "zotero" if apa_html else "fallback",
    }


def _sort_key(entry: dict) -> tuple:
    return (entry["apa"].lower(), entry["key"])


def build_bibliography(zot, root_name: str = WEBSITE_CITATIONS) -> dict:
    """Read the collection tree and return the bibliography document."""
    root_key = find_top_collection(zot, root_name)
    if not root_key:
        raise RuntimeError(f"Top-level collection '{root_name}' not found in Zotero")

    tree = [{"key": root_key, "data": {"name": root_name, "parentCollection": False}}]
    tree += descendants(all_collections(zot), root_key)

    entries: dict[str, dict] = {}
    groups = []
    for coll in tree:
        ckey = item_key(coll)
        items = regular_items(
            fetch_all(zot.collection_items_top, ckey, include="data,bib", style="apa")
        )
        keys = []
        for it in items:
            entry = entries.get(item_key(it)) or to_entry(it)
            entries[entry["key"]] = entry
            keys.append(entry["key"])
        groups.append(
            {
                "key": ckey,
                "name": coll["data"]["name"],
                "parentKey": coll["data"].get("parentCollection") or None,
                "itemKeys": sorted(set(keys), key=lambda k: _sort_key(entries[k])),
            }
        )

    ordered = sorted(entries.values(), key=_sort_key)
    return {
        "schemaVersion": SCHEMA_VERSION,
        "source": {"collection": root_name, "collectionKey": root_key},
        "itemCount": len(ordered),
        "collections": groups,
        "items": ordered,
    }


def write_bibliography(doc: dict, output: Path | None = None) -> Path:
    path = output or (find_repo_root() / DEFAULT_OUTPUT)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path
