# Zotero toolkit (`scripts/zotero/`)

One shared Python module for every Zotero job. Run from the repository root.

| Command                                 | What it does                                                                    | Writes to Zotero?        |
| --------------------------------------- | ------------------------------------------------------------------------------- | ------------------------ |
| `python -m scripts.zotero smoke`        | Read-only connectivity check                                                    | No                       |
| `python -m scripts.zotero collections`  | Find or create the "Website Citations" tree (`--dry-run` to preview)            | Creates only             |
| `python -m scripts.zotero validate`     | Bibliography pages vs Zotero (same flags and exit codes as before)              | No                       |
| `python -m scripts.zotero bibliography` | Writes `src/data/bibliography.json` with APA 7 strings from Zotero's CSL engine | No                       |
| `python -m scripts.zotero dedup`        | Duplicate report (same DOI, or near-identical title in the same year)           | No (see `--apply` below) |

Add `--local` to any command to use the Zotero desktop app (`localhost:23119`) instead of the cloud API.
Cloud mode reads `ZOTERO_API_KEY`, `ZOTERO_USER_ID` and optional `ZOTERO_BASE_URL`.

`scripts/validate-bibliography-references.py` is kept as a thin wrapper around `validate`.

## Modules

- `client.py`: client construction, retries with backoff, explicit start/limit paging (works with the local API, see #1901)
- `collections.py`: collection lookup and find-or-create of the Website Citations tree
- `references.py`: reference parsing from bibliography TSX (refuses symlinks and paths outside the repo)
- `validate.py`, `bibliography.py`, `dedup.py`: the jobs
- `tests/`: pytest with a fake client, no network (`python -m pytest scripts/zotero/tests`)

## Workflows

- `zotero-api-smoke.yml`: curl smoke test (unchanged)
- `zotero-create-collections.yml`: `collections`, dispatch only
- `validate-bibliography-zotero.yml`: `validate` on bibliography PRs
- `zotero-bibliography-sync.yml`: weekly `bibliography`, opens a data PR via `format-and-pr`
- `zotero-dedup-report.yml`: `dedup`, dispatch only, report as a 30-day artifact
- `zotero-tests.yml`: unit tests on PRs

## Dedup `--apply`

Manual runs only; refused when `CI` is set. It adds a `tabs:duplicate-of:<KEY>` tag to each
non-canonical copy so you can merge them in Zotero desktop's Duplicate Items view, which keeps
attachments, notes and collection membership. The script never deletes or merges items.
