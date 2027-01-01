"""Shared fixtures: a fake pyzotero client with start/limit paging, no network."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def make_item(key, title, year="2020", last="Davis", doi="", item_type="journalArticle",
              children=0, bib=None, collections=(), **extra):
    data = {
        "key": key,
        "itemType": item_type,
        "title": title,
        "date": year,
        "creators": [{"creatorType": "author", "lastName": last, "firstName": "Fred D."}] if last else [],
        "DOI": doi,
        "collections": list(collections),
        "tags": [],
        **extra,
    }
    item = {"key": key, "data": data, "meta": {"numChildren": children}}
    if bib is not None:
        item["bib"] = bib
    return item


class FakeZotero:
    def __init__(self, collections=None, items=None):
        self._collections = collections or []
        self._items = items or []
        self.calls: list[tuple] = []
        self.created: list[dict] = []
        self.updated: list[dict] = []

    @staticmethod
    def _page(rows, limit=100, start=0, **_):
        return rows[start : start + limit]

    def collections(self, **kw):
        return self._page(self._collections, **kw)

    def collections_top(self, **kw):
        return self._page([c for c in self._collections if not c["data"].get("parentCollection")], **kw)

    def collections_sub(self, key, **kw):
        return self._page([c for c in self._collections if c["data"].get("parentCollection") == key], **kw)

    def collection_items(self, key, **kw):
        self.calls.append(("collection_items", key, kw))
        return self._page([i for i in self._items if key in i["data"]["collections"]], **kw)

    def collection_items_top(self, key, **kw):
        self.calls.append(("collection_items_top", key, kw))
        return self.collection_items(key, **kw)

    def top(self, **kw):
        return self._page(self._items, **kw)

    def item(self, key):
        return next(i for i in self._items if i["key"] == key)

    def update_item(self, data):
        self.updated.append(data)
        return True

    def create_collections(self, payload):
        result = {"successful": {}}
        for idx, c in enumerate(payload):
            key = f"NEW{len(self._collections):05d}"
            coll = {"key": key, "data": {"key": key, "name": c["name"],
                                         "parentCollection": c.get("parentCollection", False)}}
            self._collections.append(coll)
            self.created.append(c)
            result["successful"][str(idx)] = coll
        return result


def coll(key, name, parent=False):
    return {"key": key, "data": {"key": key, "name": name, "parentCollection": parent}}


@pytest.fixture
def fake_factory():
    return FakeZotero
