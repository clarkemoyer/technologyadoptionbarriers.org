import pytest

from scripts.zotero.dedup import (
    TAG_PREFIX,
    apply_tags,
    build_report,
    find_duplicate_groups,
    normalize_title,
    token_sort_ratio,
)
from scripts.zotero.tests.conftest import FakeZotero, make_item


def test_normalize_title():
    assert normalize_title("User Acceptance of IT: Toward a Unified View!") == "user acceptance of it toward a unified view"
    assert normalize_title("Café") == "cafe"


def test_token_sort_ratio_ignores_word_order():
    a = normalize_title("unified theory of acceptance and use of technology")
    b = normalize_title("Technology: use and acceptance of, unified theory of")
    assert token_sort_ratio(a, b) == pytest.approx(1.0)
    assert token_sort_ratio(a, normalize_title("diffusion of innovations")) < 0.5


def test_groups_by_doi_and_picks_most_complete():
    items = [
        make_item("SPARSE", "Perceived usefulness", "1989", "", doi="10.2307/249008"),
        make_item("RICH", "Perceived Usefulness, Perceived Ease of Use", "1989", "Davis",
                  doi="https://doi.org/10.2307/249008", children=2, abstractNote="x", url="u"),
        make_item("OTHER", "Something else entirely different", "1989", "Smith"),
    ]
    groups = find_duplicate_groups(items)
    assert len(groups) == 1
    assert groups[0]["canonical"] == "RICH"
    assert groups[0]["match"] == "doi"
    assert [i["key"] for i in groups[0]["items"]] == ["RICH", "SPARSE"]


def test_groups_by_fuzzy_title_within_same_year_only():
    items = [
        make_item("A", "User acceptance of information technology: toward a unified view", "2003"),
        make_item("B", "User acceptance of information technology - toward a unified view.", "2003"),
        make_item("C", "User acceptance of information technology: toward a unified view", "2016"),
    ]
    groups = find_duplicate_groups(items)
    assert len(groups) == 1
    assert {i["key"] for i in groups[0]["items"]} == {"A", "B"}
    assert groups[0]["match"] == "title"


def test_skips_attachments_and_short_titles():
    items = [
        make_item("A", "Intro", "2020"),
        make_item("B", "Intro", "2020"),
        make_item("P", "Long enough attachment title", "2020", item_type="attachment"),
        make_item("Q", "Long enough attachment title", "2020", item_type="attachment"),
    ]
    assert find_duplicate_groups(items) == []


def test_report_and_apply_tags_only_non_canonical():
    zot = FakeZotero(items=[
        make_item("A", "Diffusion of innovations fifth edition", "2003", doi="10.1/x", children=1),
        make_item("B", "Diffusion of innovations fifth edition", "2003"),
    ])
    report = build_report(zot)
    assert (report["itemsScanned"], report["duplicateGroups"], report["duplicateItems"]) == (2, 1, 1)
    assert apply_tags(zot, report) == 1
    assert zot.updated[0]["key"] == "B"
    assert {"tag": f"{TAG_PREFIX}A"} in zot.updated[0]["tags"]
    # Second run is a no-op because the tag is already present.
    assert apply_tags(zot, report) == 0
