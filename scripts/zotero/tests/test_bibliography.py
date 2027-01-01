import json

from scripts.zotero.bibliography import (
    build_bibliography,
    fallback_apa,
    to_entry,
    write_bibliography,
)
from scripts.zotero.tests.conftest import FakeZotero, coll, make_item

BIB = (
    '<div class="csl-bib-body" style="line-height: 2;">'
    '<div class="csl-entry">Davis, F. D. (1989). Perceived usefulness. '
    '<i>MIS Quarterly</i>, <i>13</i>(3), 319&#x2013;340. '
    '<a href="https://doi.org/10.2307/249008">https://doi.org/10.2307/249008</a></div></div>'
)


def _zot():
    return FakeZotero(
        [
            coll("WC", "Website Citations"),
            coll("B1", "Bibliography Series - Branch 1", "WC"),
            coll("B2", "Bibliography Series - Branch 2", "WC"),
            coll("X", "Unrelated"),
        ],
        [
            make_item("I1", "Perceived usefulness", "1989", "Davis", doi="10.2307/249008", bib=BIB, collections=["B1", "B2"]),
            make_item("I2", "Zeta paper", "2001", "Adams", collections=["B2"], publicationTitle="Journal Z"),
            make_item("I3", "Outside", "2010", "Other", collections=["X"]),
            make_item("A1", "file.pdf", item_type="attachment", collections=["B1"]),
        ],
    )


def test_build_bibliography_structure():
    doc = build_bibliography(_zot())
    assert doc["source"]["collectionKey"] == "WC"
    assert doc["itemCount"] == 2  # I3 outside the tree, A1 is an attachment
    assert [g["name"] for g in doc["collections"]] == [
        "Website Citations",
        "Bibliography Series - Branch 1",
        "Bibliography Series - Branch 2",
    ]
    b2 = doc["collections"][2]
    assert b2["parentKey"] == "WC"
    assert b2["itemKeys"] == ["I2", "I1"]  # sorted by APA string: Adams before Davis
    assert [i["key"] for i in doc["items"]] == ["I2", "I1"]


def test_requests_apa_bib_from_zotero():
    zot = _zot()
    build_bibliography(zot)
    kw = [c[2] for c in zot.calls if c[0] == "collection_items_top"]
    assert kw and all(k["include"] == "data,bib" and k["style"] == "apa" for k in kw)


def test_entry_uses_zotero_bib_and_keeps_only_italics():
    e = to_entry(make_item("I1", "Perceived usefulness", "1989", "Davis", doi="https://doi.org/10.2307/249008", bib=BIB))
    assert e["apaSource"] == "zotero"
    assert e["apa"].startswith("Davis, F. D. (1989). Perceived usefulness. MIS Quarterly, 13(3), 319–340.")
    assert "<a" not in e["apaHtml"] and "<div" not in e["apaHtml"]
    assert "<i>MIS Quarterly</i>" in e["apaHtml"]
    assert e["doi"] == "10.2307/249008"


def test_fallback_apa_when_no_bib():
    item = make_item("I2", "Zeta paper", "2001", "Adams", publicationTitle="Journal Z", volume="4", issue="2", pages="1-9", doi="10.1/z")
    e = to_entry(item)
    assert e["apaSource"] == "fallback"
    assert e["apa"] == "Adams, F. D. (2001). Zeta paper. Journal Z, 4(2), 1-9. https://doi.org/10.1/z"
    assert fallback_apa({"title": "Untitled"}) == "(n.d.). Untitled."


def test_output_is_deterministic(tmp_path):
    out1, out2 = tmp_path / "a.json", tmp_path / "b.json"
    write_bibliography(build_bibliography(_zot()), out1)
    write_bibliography(build_bibliography(_zot()), out2)
    assert out1.read_text() == out2.read_text()
    assert "generated" not in json.loads(out1.read_text())
