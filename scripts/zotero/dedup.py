"""Find duplicate items in the Zotero library.

Report-only by default. ``--apply`` (manual runs only, never in CI) adds a
``tabs:duplicate-of:<KEY>`` tag to each non-canonical copy so they can be
merged in Zotero desktop's Duplicate Items view, which keeps attachments,
notes and collections. Nothing is ever deleted or merged by this script.
"""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

from .client import fetch_all, item_key, regular_items, with_retries
from .references import normalize_doi

TITLE_THRESHOLD = 0.92
TAG_PREFIX = "tabs:duplicate-of:"


def normalize_title(title: str) -> str:
    t = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-z0-9 ]+", " ", t.lower())
    return " ".join(t.split())


def token_sort_ratio(a: str, b: str) -> float:
    """Similarity of two normalized titles with word order ignored (0..1)."""
    sa, sb = " ".join(sorted(a.split())), " ".join(sorted(b.split()))
    if not sa or not sb:
        return 0.0
    m = SequenceMatcher(None, sa, sb)
    # Cheap upper bounds first; they can only over-estimate the real ratio.
    if m.real_quick_ratio() < TITLE_THRESHOLD or m.quick_ratio() < TITLE_THRESHOLD:
        return 0.0
    return m.ratio()


def _year(data: dict) -> str:
    m = re.search(r"(\d{4})", data.get("date", ""))
    return m.group(1) if m else ""


def completeness(item: dict) -> int:
    """Higher is better: attachments/notes, DOI, then basic metadata."""
    data = item.get("data", {})
    score = 0
    if item.get("meta", {}).get("numChildren", 0):
        score += 4
    if data.get("DOI"):
        score += 2
        if normalize_doi(data["DOI"]).startswith("10.2307/"):
            score -= 1  # JSTOR DOIs are often a reprint of the publisher DOI
    for field in ("creators", "date", "abstractNote", "url"):
        if data.get(field):
            score += 1
    return score


class _UnionFind:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def find_duplicate_groups(items: list[dict], threshold: float = TITLE_THRESHOLD) -> list[dict]:
    """Group items that share a DOI or have near-identical titles in the same year."""
    items = regular_items(items)
    by_key = {item_key(i): i for i in items}
    uf = _UnionFind()
    reasons: dict[frozenset, str] = {}

    by_doi: dict[str, list[str]] = {}
    for k, it in by_key.items():
        doi = normalize_doi(it["data"].get("DOI"))
        if doi:
            by_doi.setdefault(doi, []).append(k)
    for keys in by_doi.values():
        for other in keys[1:]:
            uf.union(keys[0], other)
            reasons[frozenset((keys[0], other))] = "doi"

    # Block by year so comparisons stay small (a 3k-item library is ~1-2s).
    by_year: dict[str, list[tuple[str, str]]] = {}
    for k, it in by_key.items():
        title = normalize_title(it["data"].get("title", ""))
        if len(title) >= 12:  # skip very short titles; too ambiguous
            by_year.setdefault(_year(it["data"]), []).append((k, title))
    for bucket in by_year.values():
        for i, (ka, ta) in enumerate(bucket):
            for kb, tb in bucket[i + 1 :]:
                if ta == tb or token_sort_ratio(ta, tb) >= threshold:
                    uf.union(ka, kb)
                    reasons.setdefault(frozenset((ka, kb)), "title")

    clusters: dict[str, list[str]] = {}
    for k in by_key:
        clusters.setdefault(uf.find(k), []).append(k)

    groups = []
    for members in clusters.values():
        if len(members) < 2:
            continue
        ranked = sorted(
            members,
            key=lambda k: (-completeness(by_key[k]), by_key[k]["data"].get("dateAdded", ""), k),
        )
        member_set = set(members)
        match = "doi" if any(
            r == "doi" and pair <= member_set for pair, r in reasons.items()
        ) else "title"
        groups.append(
            {
                "canonical": ranked[0],
                "match": match,
                "items": [
                    {
                        "key": k,
                        "title": by_key[k]["data"].get("title", ""),
                        "year": _year(by_key[k]["data"]),
                        "itemType": by_key[k]["data"].get("itemType", ""),
                        "doi": normalize_doi(by_key[k]["data"].get("DOI")),
                        "children": by_key[k].get("meta", {}).get("numChildren", 0),
                        "score": completeness(by_key[k]),
                    }
                    for k in ranked
                ],
            }
        )
    groups.sort(key=lambda g: (g["items"][0]["title"].lower(), g["canonical"]))
    return groups


def build_report(zot) -> dict:
    items = fetch_all(zot.top)
    groups = find_duplicate_groups(items)
    return {
        "itemsScanned": len(regular_items(items)),
        "duplicateGroups": len(groups),
        "duplicateItems": sum(len(g["items"]) - 1 for g in groups),
        "groups": groups,
    }


def apply_tags(zot, report: dict) -> int:
    """Tag each non-canonical copy with tabs:duplicate-of:<canonical>. Returns count."""
    tagged = 0
    for group in report["groups"]:
        tag = f"{TAG_PREFIX}{group['canonical']}"
        for member in group["items"][1:]:
            item = with_retries(zot.item, member["key"])
            tags = item["data"].get("tags", [])
            if any(t.get("tag") == tag for t in tags):
                continue
            item["data"]["tags"] = tags + [{"tag": tag}]
            with_retries(zot.update_item, item["data"])
            tagged += 1
    return tagged
