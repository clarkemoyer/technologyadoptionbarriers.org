import json

from scripts.zotero.tests.conftest import FakeZotero, coll, make_item
from scripts.zotero.validate import build_zotero_index, run, validate_page

PAGE = """<h2>References</h2><ol>
<li>Davis, F. D. (1989). PU and PEOU.</li>
<li>Venkatraman, N. (1994). IT-enabled transformation.</li>
<li>Nobody, A. (2001). Missing.</li>
</ol>"""


def _repo(tmp_path):
    (tmp_path / ".git").mkdir()
    page = tmp_path / "src" / "app" / "bibliography-1-1-test" / "page.tsx"
    page.parent.mkdir(parents=True)
    page.write_text(PAGE, encoding="utf-8")
    return tmp_path


def _zot():
    return FakeZotero(
        [coll("WC", "Website Citations"), coll("B1", "Bibliography Series - Branch 1", "WC")],
        [
            make_item("I1", "PU", "1989", "Davis", collections=["WC", "B1"]),
            make_item("I2", "Transformation", "1994", "Venkatesh", collections=["B1"]),
            make_item("N1", "", "", "", item_type="note", collections=["B1"]),
        ],
    )


def test_index_dedupes_across_collections_and_skips_notes():
    index, ingested, warnings = build_zotero_index(_zot(), ["WC", "B1"])
    assert ingested == 2 and warnings == []
    assert ("davis", "1989") in index


def test_validate_page_classifies_refs():
    index, _, _ = build_zotero_index(_zot(), ["WC", "B1"])
    refs = [
        {"first_author": "Davis", "year": "1989"},
        {"first_author": "Venkatraman", "year": "1994"},  # shares "venk" prefix
        {"first_author": "Nobody", "year": "2001"},
    ]
    unmatched, possible = validate_page(refs, index)
    assert [r["first_author"] for r in unmatched] == ["Nobody"]
    assert [r["first_author"] for r in possible] == ["Venkatraman"]


def test_run_writes_report_and_exits_1_on_unmatched(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    report = tmp_path / "report.json"
    monkeypatch.setenv("VALIDATION_REPORT_PATH", str(report))
    monkeypatch.delenv("ZOTERO_COLLECTION_KEYS", raising=False)
    assert run(repo_root=repo, zot=_zot()) == 1
    data = json.loads(report.read_text())
    assert data["total_refs"] == 3
    assert (data["matched"], data["possible_matches"], data["unmatched"]) == (1, 1, 1)
    assert data["unmatched_details"][0]["page"] == "bibliography-1-1-test"


def test_run_errors_when_collection_fetch_fails(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    report = tmp_path / "report.json"
    monkeypatch.setenv("VALIDATION_REPORT_PATH", str(report))
    monkeypatch.setenv("ZOTERO_COLLECTION_KEYS", "B1")

    zot = _zot()

    def broken(*_, **__):
        raise ValueError("403")

    zot.collection_items = broken
    assert run(repo_root=repo, zot=zot) == 2
    assert "could not be fetched" in json.loads(report.read_text())["error"]


def test_run_errors_on_empty_index(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    monkeypatch.setenv("VALIDATION_REPORT_PATH", str(tmp_path / "r.json"))
    monkeypatch.setenv("ZOTERO_COLLECTION_KEYS", "EMPTY")
    assert run(repo_root=repo, zot=_zot()) == 2
