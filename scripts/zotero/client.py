"""Zotero client construction, retries and paging shared by every job."""

from __future__ import annotations

import os
import time
from collections.abc import Callable, Iterable
from typing import Any

LOCAL_ENDPOINT = "http://localhost:23119/api"
PAGE_SIZE = 100

# Exceptions worth retrying: rate limiting, server errors, network blips.
# Matched by class name so this module does not import pyzotero at load time
# (tests run without it).
_RETRYABLE = {
    "TooManyRequestsError",
    "TooManyRetriesError",
    "HTTPError",
    "CouldNotReachURLError",
    "ConnectError",
    "ReadTimeout",
    "ConnectTimeout",
    "RemoteProtocolError",
}


def get_client(local: bool = False):
    """Return a pyzotero client for the cloud API (CI) or the local desktop app.

    Raises RuntimeError with an actionable message when pyzotero is missing or
    the cloud credentials are not set.
    """
    try:
        from pyzotero import zotero
    except ImportError as exc:
        raise RuntimeError(
            "pyzotero not installed — run: pip install -r scripts/zotero/requirements.txt"
        ) from exc

    if local:
        zot = zotero.Zotero(0, "user")
        zot.endpoint = LOCAL_ENDPOINT
        return zot

    user_id = os.environ.get("ZOTERO_USER_ID")
    api_key = os.environ.get("ZOTERO_API_KEY")
    missing = [
        name
        for name, val in (("ZOTERO_USER_ID", user_id), ("ZOTERO_API_KEY", api_key))
        if not val
    ]
    if missing:
        raise RuntimeError(
            f"Required environment variable(s) not set: {', '.join(missing)}"
        )

    zot = zotero.Zotero(int(user_id), "user", api_key)
    base_url = os.environ.get("ZOTERO_BASE_URL")
    if base_url:
        zot.endpoint = base_url.rstrip("/")
    return zot


def with_retries(
    fn: Callable[..., Any],
    *args: Any,
    attempts: int = 4,
    base_delay: float = 2.0,
    sleep: Callable[[float], None] = time.sleep,
    **kwargs: Any,
) -> Any:
    """Call ``fn`` and retry transient failures with exponential backoff.

    pyzotero already honours the server's Backoff/Retry-After headers before
    the next request; this adds retries for the request that hit the limit and
    for 5xx/network errors. Auth and not-found errors are raised immediately.
    """
    for attempt in range(1, attempts + 1):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            if type(exc).__name__ not in _RETRYABLE or attempt == attempts:
                raise
            delay = base_delay * (2 ** (attempt - 1))
            print(
                f"  Zotero call failed ({type(exc).__name__}); "
                f"retry {attempt}/{attempts - 1} in {delay:.0f}s"
            )
            sleep(delay)
    raise AssertionError("unreachable")  # pragma: no cover


def fetch_all(
    method: Callable[..., list],
    *args: Any,
    page_size: int = PAGE_SIZE,
    **kwargs: Any,
) -> list:
    """Fetch every page of a pyzotero list call using explicit start/limit.

    Avoids ``zot.everything()``, whose Link-header paging breaks against the
    local desktop API (it produces ``/api/api/...`` URLs; see #1901).
    """
    results: list = []
    start = 0
    while True:
        batch = with_retries(method, *args, limit=page_size, start=start, **kwargs)
        if not batch:
            break
        results.extend(batch)
        if len(batch) < page_size:
            break
        start += page_size
    return results


def item_key(item: dict) -> str:
    """Zotero exposes the key at the top level; fall back to data.key."""
    return item.get("key") or item.get("data", {}).get("key", "")


def is_regular_item(item: dict) -> bool:
    """True for bibliographic items (not attachments or notes)."""
    return item.get("data", {}).get("itemType") not in ("attachment", "note", "annotation")


def regular_items(items: Iterable[dict]) -> list[dict]:
    return [i for i in items if is_regular_item(i)]
