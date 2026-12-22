"""Extract APA references from bibliography page TSX files."""

from __future__ import annotations

import html
import os
import re
import sys
from pathlib import Path

# Client-side redirect pages with no References section (#1553).
EXCLUDE_SLUGS = {
    "bibliography-1-8-personal-computing-acceptance-thompson-1991",
}


def find_repo_root(start: Path | None = None) -> Path:
    """Walk upward from this module until a .git directory is found.

    Falls back to three levels up (scripts/zotero/ -> repo root) with a warning.
    """
    here = (start or Path(__file__)).resolve().parent
    candidate = here
    for _ in range(10):
        if (candidate / ".git").exists():
            return candidate
        if candidate.parent == candidate:
            break
        candidate = candidate.parent
    fallback = Path(__file__).resolve().parents[2]
    print(
        f"Warning: no .git directory found above {here}; assuming repo root is {fallback}",
        file=sys.stderr,
    )
    return fallback


def list_bibliography_pages(repo_root: Path) -> list[Path]:
    pages = sorted((repo_root / "src" / "app").glob("bibliography-*/page.tsx"))
    return [p for p in pages if p.parent.name not in EXCLUDE_SLUGS]


def _safe_read(filepath: str | Path, repo_root: Path) -> str:
    """Read a page, refusing symlinks and paths that escape the repo.

    The validator runs in a pull_request_target workflow with Zotero secrets, so
    a PR must not be able to point it at files outside the checkout.
    """
    if os.path.islink(filepath):
        raise ValueError(f"Refusing to read symlink: {filepath}")
    real_path = Path(filepath).resolve()
    root = repo_root.resolve()
    if os.path.commonpath([str(root), str(real_path)]) != str(root):
        raise ValueError(
            f"Path {str(filepath)!r} resolves to {str(real_path)!r} which is outside "
            f"the repo root {str(root)!r} — refusing to read"
        )
    return real_path.read_text(encoding="utf-8")


def clean_jsx_text(raw: str) -> str:
    text = re.sub(r"<[^>]+>", "", raw)
    text = re.sub(r"\{[^}]*\}", " ", text)  # {' '} and similar JSX expressions
    for entity, repl in (
        ("&amp;", "&"),
        ("&ldquo;", '"'),
        ("&rdquo;", '"'),
        ("&lsquo;", "'"),
        ("&rsquo;", "'"),
        ("&apos;", "'"),
        ("&ndash;", "-"),
        ("&mdash;", "-"),
    ):
        text = text.replace(entity, repl)
    return re.sub(r"\s+", " ", text).strip()


def parse_reference(text: str) -> dict:
    """Split one APA reference into first author and year."""
    author_year = re.match(r"^(.+?)\s*\((\d{4})\)\.", text)
    if author_year:
        authors = author_year.group(1).strip().rstrip(",")
        # Strip trailing punctuation so "Microsoft." matches Zotero's name field.
        first_author = authors.split(",")[0].strip().rstrip(".;:,")
        return {
            "first_author": first_author,
            "year": author_year.group(2),
            "authors_raw": authors,
            "full_text": text[:120],
        }
    year_match = re.search(r"\((\d{4})\)", text)
    fallback_author = (
        text.split(",")[0].split(".")[0].strip().rstrip(".;:,")
        if "," in text[:40]
        else text[:30].rstrip(".;:,")
    )
    return {
        "first_author": fallback_author,
        "year": year_match.group(1) if year_match else "????",
        "authors_raw": "",
        "full_text": text[:120],
    }


def extract_references_from_tsx(filepath: str | Path, repo_root: Path | None = None) -> list[dict]:
    """Return the parsed entries of a page's References <ol>, or [] if none."""
    content = _safe_read(filepath, repo_root or find_repo_root())
    ref_match = re.search(r">References</h2>.*?<ol[^>]*>(.*?)</ol>", content, re.DOTALL)
    if not ref_match:
        return []
    return [
        parse_reference(clean_jsx_text(li.group(1)))
        for li in re.finditer(r"<li[^>]*>(.*?)</li>", ref_match.group(1), re.DOTALL)
    ]


_DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"'<>{}]+", re.IGNORECASE)


def normalize_doi(value: str | None) -> str:
    """Lower-case bare DOI without URL prefix or trailing punctuation."""
    if not value:
        return ""
    v = html.unescape(value.strip())
    v = re.sub(r"^(https?://)?(dx\.)?doi\.org/", "", v, flags=re.IGNORECASE)
    v = re.sub(r"^doi:\s*", "", v, flags=re.IGNORECASE)
    return v.rstrip(".,;)").lower()
