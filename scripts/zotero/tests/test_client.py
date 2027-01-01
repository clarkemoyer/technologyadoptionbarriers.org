import pytest

from scripts.zotero.client import fetch_all, is_regular_item, with_retries


class TooManyRequestsError(Exception):
    pass


class UserNotAuthorisedError(Exception):
    pass


def test_fetch_all_pages_until_short_page():
    rows = list(range(250))
    seen = []

    def method(limit, start):
        seen.append(start)
        return rows[start : start + limit]

    assert fetch_all(method) == rows
    assert seen == [0, 100, 200]


def test_fetch_all_stops_on_empty_page():
    assert fetch_all(lambda limit, start: list(range(100)) if start == 0 else []) == list(range(100))


def test_with_retries_retries_transient_errors():
    calls = {"n": 0}
    sleeps = []

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise TooManyRequestsError("slow down")
        return "ok"

    assert with_retries(flaky, sleep=sleeps.append) == "ok"
    assert sleeps == [2.0, 4.0]


def test_with_retries_does_not_retry_auth_errors():
    sleeps = []

    def denied():
        raise UserNotAuthorisedError("bad key")

    with pytest.raises(UserNotAuthorisedError):
        with_retries(denied, sleep=sleeps.append)
    assert sleeps == []


def test_with_retries_gives_up():
    def always():
        raise TooManyRequestsError("no")

    with pytest.raises(TooManyRequestsError):
        with_retries(always, attempts=2, sleep=lambda _: None)


def test_is_regular_item():
    assert is_regular_item({"data": {"itemType": "book"}})
    assert not is_regular_item({"data": {"itemType": "attachment"}})
    assert not is_regular_item({"data": {"itemType": "note"}})
