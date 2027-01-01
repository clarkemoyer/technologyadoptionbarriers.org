from scripts.zotero.collections import (
    SUBCOLLECTIONS,
    WEBSITE_CITATIONS,
    descendants,
    ensure_website_citations_tree,
    find_collection_keys_by_name,
)
from scripts.zotero.tests.conftest import FakeZotero, coll


def test_creates_full_tree_when_missing():
    zot = FakeZotero()
    summary = ensure_website_citations_tree(zot)
    assert summary["created"] == [WEBSITE_CITATIONS, *SUBCOLLECTIONS]
    subs = [c for c in zot.created if c.get("parentCollection") == summary["parent"]]
    assert [c["name"] for c in subs] == SUBCOLLECTIONS


def test_only_creates_missing_subcollections():
    zot = FakeZotero([coll("P1", WEBSITE_CITATIONS), coll("S1", SUBCOLLECTIONS[0], "P1")])
    summary = ensure_website_citations_tree(zot)
    assert summary["parent"] == "P1"
    assert summary["created"] == SUBCOLLECTIONS[1:]


def test_idempotent_when_complete():
    zot = FakeZotero([coll("P1", WEBSITE_CITATIONS)] + [coll(f"S{i}", n, "P1") for i, n in enumerate(SUBCOLLECTIONS)])
    assert ensure_website_citations_tree(zot)["created"] == []
    assert zot.created == []


def test_dry_run_creates_nothing():
    zot = FakeZotero()
    summary = ensure_website_citations_tree(zot, dry_run=True)
    assert summary["parent"] is None and zot.created == []


def test_find_by_name_is_case_insensitive_substring():
    zot = FakeZotero([coll("A", "Website Citations"), coll("B", "bibliography series - branch 1", "A"), coll("C", "Other")])
    assert find_collection_keys_by_name(zot, ["Bibliography Series", "Website Citations"]) == ["A", "B"]


def test_find_by_name_returns_empty_on_error():
    class Broken:
        def collections(self, **_):
            raise ValueError("boom")

    assert find_collection_keys_by_name(Broken(), ["x"]) == []


def test_descendants_walks_all_depths():
    colls = [coll("R", "Root"), coll("A", "A", "R"), coll("B", "B", "A"), coll("X", "X")]
    assert [c["key"] for c in descendants(colls, "R")] == ["A", "B"]
