#!/usr/bin/env python3
"""
Validate bibliography page references against the Zotero library.

Thin wrapper kept so existing workflows and docs keep working. The logic lives
in scripts/zotero/validate.py; equivalent to `python -m scripts.zotero validate`.

Usage:
  python scripts/validate-bibliography-references.py                # cloud API (CI)
  python scripts/validate-bibliography-references.py --local        # local Zotero desktop
  python scripts/validate-bibliography-references.py --dry-run      # extract refs, skip Zotero
  python scripts/validate-bibliography-references.py --verbose / -v # show all pages

Exit codes: 0 clean, 1 unmatched references (non-blocking), 2 script error.
See scripts/zotero/validate.py for environment variables.
"""

import sys
from pathlib import Path

# Import the package from the repo root regardless of the caller's cwd.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.zotero.validate import main

if __name__ == "__main__":
    sys.exit(main())
