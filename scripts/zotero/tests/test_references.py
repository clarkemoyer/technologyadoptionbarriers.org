import os

import pytest

from scripts.zotero.references import (
    extract_references_from_tsx,
    normalize_doi,
    parse_reference,
)

PAGE = """
export default function Page() {
  return (
    <section>
      <h2 className="x">References</h2>
      <ol className="list">
        <li id="ref-1">
          Davis, F. D. (1989). Perceived usefulness. <em>MIS Quarterly</em>, 13(3), 319&ndash;340.
        </li>
        <li>Microsoft. (2023). Some report.{' '}</li>
        <li>No year here, just text</li>
      </ol>
    </section>
  )
}
"""


def test_extracts_author_year(tmp_path):
    page = tmp_path / "page.tsx"
    page.write_text(PAGE, encoding="utf-8")
    refs = extract_references_from_tsx(page, tmp_path)
    assert [(r["first_author"], r["year"]) for r in refs] == [
        ("Davis", "1989"),
        ("Microsoft", "2023"),
        ("No year here", "????"),
    ]
    assert "319-340" in refs[0]["full_text"]


def test_page_without_references(tmp_path):
    page = tmp_path / "page.tsx"
    page.write_text("<h2>Intro</h2>", encoding="utf-8")
    assert extract_references_from_tsx(page, tmp_path) == []


@pytest.mark.skipif(os.name == "nt", reason="symlinks need admin on Windows")
def test_refuses_symlink(tmp_path):
    target = tmp_path / "real.tsx"
    target.write_text(PAGE, encoding="utf-8")
    link = tmp_path / "page.tsx"
    link.symlink_to(target)
    with pytest.raises(ValueError, match="symlink"):
        extract_references_from_tsx(link, tmp_path)


def test_refuses_path_outside_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    outside = tmp_path / "secret.tsx"
    outside.write_text(PAGE, encoding="utf-8")
    with pytest.raises(ValueError, match="outside"):
        extract_references_from_tsx(outside, repo)


def test_parse_reference_multi_author():
    r = parse_reference("Venkatesh, V., & Davis, F. D. (2000). A theoretical extension.")
    assert (r["first_author"], r["year"]) == ("Venkatesh", "2000")


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("https://doi.org/10.2307/249008", "10.2307/249008"),
        ("doi:10.1287/MNSC.35.8.982.", "10.1287/mnsc.35.8.982"),
        ("http://dx.doi.org/10.1/abc", "10.1/abc"),
        ("", ""),
        (None, ""),
    ],
)
def test_normalize_doi(raw, expected):
    assert normalize_doi(raw) == expected
