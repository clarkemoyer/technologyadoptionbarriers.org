import json

from scripts.zotero import cli
from scripts.zotero.tests.conftest import FakeZotero, make_item


def test_dedup_apply_refused_in_ci(monkeypatch, tmp_path):
    zot = FakeZotero(items=[make_item("A", "Duplicate title for testing", "2020"),
                            make_item("B", "Duplicate title for testing", "2020")])
    monkeypatch.setattr(cli.client, "get_client", lambda local=False: zot)
    monkeypatch.setenv("CI", "true")
    out = tmp_path / "r.json"
    assert cli.main(["dedup", "--apply", "--output", str(out)]) == 2
    assert zot.updated == []
    assert json.loads(out.read_text())["duplicateGroups"] == 1


def test_validate_passes_flags_through(monkeypatch):
    seen = {}
    monkeypatch.setattr(cli.validate, "main", lambda argv: seen.setdefault("argv", argv) and 0)
    cli.main(["validate", "--dry-run", "-v"])
    assert seen["argv"] == ["--dry-run", "-v"]


def test_missing_credentials_exit_2(monkeypatch, capsys):
    def boom(local=False):
        raise RuntimeError("Required environment variable(s) not set: ZOTERO_API_KEY")

    monkeypatch.setattr(cli.client, "get_client", boom)
    assert cli.main(["smoke"]) == 2
    assert "ZOTERO_API_KEY" in capsys.readouterr().err
