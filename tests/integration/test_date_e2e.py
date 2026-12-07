"""Date-filter end-to-end over a REAL stdio subprocess and a synthetic DB (I-01, AC-09).

The server runs with a fixed ``TZ`` so "local time" is deterministic.
"""

from __future__ import annotations

import sqlite3
import sys
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from tests.fixtures.synthetic_db import (
    ALLOWED_NONE,
    DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED,
    DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED,
    build_synthetic_db,
    default_protected_markers,
)
from tests.integration.conftest import StdioSession, _env

# Only tests that pin an IANA zone through TZ; zone-free checks run everywhere (see the end).
needs_tz_env = pytest.mark.skipif(
    sys.platform == "win32", reason="Windows ignores TZ=<IANA name>; zone logic is unit-tested"
)

SEOUL = ZoneInfo("Asia/Seoul")
VISIBLE = sorted(DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED[ALLOWED_NONE])
HIDDEN = sorted(DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED[ALLOWED_NONE])


def _ms(iso: str) -> float:
    return datetime.fromisoformat(iso).timestamp() * 1000


# id -> (createdAt, updatedAt) around 2024-08-21 Seoul; every other note stays in 2025
PLAN = {
    VISIBLE[0]: ("2024-08-21T00:00:00+09:00", "2024-08-21T00:00:00+09:00"),  # first instant
    VISIBLE[1]: ("2024-08-21T23:59:59.999+09:00", "2024-08-21T23:59:59.999+09:00"),  # last
    VISIBLE[2]: ("2024-08-20T23:59:59.999+09:00", "2024-08-20T23:59:59.999+09:00"),  # before
    VISIBLE[3]: ("2024-08-22T00:00:00+09:00", "2024-08-22T00:00:00+09:00"),  # next midnight
    VISIBLE[4]: ("2024-01-01T00:00:00+09:00", "2024-08-21T12:00:00+09:00"),  # edited that day
}


@pytest.fixture
def date_db(tmp_path: Path) -> Path:
    path = build_synthetic_db(tmp_path / "date.sqlite3")
    con = sqlite3.connect(path)
    for nid, (created, updated) in PLAN.items():
        con.execute(
            "UPDATE notes SET createdAt = ?, updatedAt = ? WHERE id = ?",
            (_ms(created), _ms(updated), nid),
        )
    for nid in HIDDEN:  # protected notes on the very same day must stay invisible
        con.execute(
            "UPDATE notes SET createdAt = ?, updatedAt = ? WHERE id = ?",
            (_ms("2024-08-21T10:00:00+09:00"),) * 2 + (nid,),
        )
    con.commit()
    con.close()
    return path


def _session(db: Path, tz: str) -> StdioSession:
    env = _env(db, None)
    env["TZ"] = tz
    return StdioSession(env)


@pytest.fixture
def seoul(date_db: Path) -> Iterator[StdioSession]:
    s = _session(date_db, "Asia/Seoul")
    yield s
    s.close()


@pytest.fixture
def new_york(date_db: Path) -> Iterator[StdioSession]:
    s = _session(date_db, "America/New_York")
    yield s
    s.close()


def _ids(page: dict) -> list[str]:
    return [i["id"] for i in page["items"]]


@needs_tz_env
def test_one_day_created_in_local_time_with_offset_output(seoul: StdioSession) -> None:
    err, page, text = seoul.call(
        "list_notes", {"created_from": "2024-08-21", "created_to": "2024-08-21"}
    )
    assert not err and sorted(_ids(page)) == sorted([VISIBLE[0], VISIBLE[1]])
    assert page["total"] == 2 and not page["hasMore"]
    by_id = {i["id"]: i for i in page["items"]}
    assert by_id[VISIBLE[0]]["createdAt"] == "2024-08-21T00:00:00.000+09:00"
    assert by_id[VISIBLE[1]]["updatedAt"] == "2024-08-21T23:59:59.999+09:00"
    assert 'Z"' not in text
    for marker in default_protected_markers().values():
        assert marker not in text


@needs_tz_env
def test_updated_range_keyword_and_created_updated_combination(seoul: StdioSession) -> None:
    _, edited, _ = seoul.call(
        "list_notes", {"updated_from": "2024-08-21T12:00", "updated_to": "2024-08-21T12:00"}
    )
    assert _ids(edited) == [VISIBLE[4]]
    _, both, _ = seoul.call(
        "list_notes",
        {"created_to": "2024-06-30", "updated_from": "2024-08-21", "updated_to": "2024-08-21"},
    )
    assert _ids(both) == [VISIBLE[4]]
    _, open_end, _ = seoul.call("list_notes", {"created_to": "2024-08-21", "limit": 100})
    assert set(_ids(open_end)) == {VISIBLE[0], VISIBLE[1], VISIBLE[2], VISIBLE[4]}
    title = {i["id"]: i["title"] for i in open_end["items"]}[VISIBLE[0]]
    _, hit, _ = seoul.call(
        "search_notes", {"query": title, "created_from": "2024-08-21", "created_to": "2024-08-21"}
    )
    assert VISIBLE[0] in _ids(hit) and VISIBLE[2] not in _ids(hit)


@needs_tz_env
def test_same_data_other_zone_means_a_different_day(new_york: StdioSession) -> None:
    # 2024-08-21 in New York (UTC-4) is 13:00 on the 21st to 13:00 on the 22nd in Seoul.
    err, page, _ = new_york.call(
        "list_notes", {"created_from": "2024-08-21", "created_to": "2024-08-21", "limit": 100}
    )
    assert not err and set(_ids(page)) == {VISIBLE[1], VISIBLE[3]}
    item = {i["id"]: i for i in page["items"]}[VISIBLE[1]]
    assert item["createdAt"] == "2024-08-21T10:59:59.999-04:00"  # same instant, local offset
    _, explicit, _ = new_york.call(
        "list_notes",
        {"created_from": "2024-08-21T00:00+09:00", "created_to": "2024-08-21T23:59:59.999+09:00"},
    )
    assert set(_ids(explicit)) == {VISIBLE[0], VISIBLE[1]}  # offset overrides local zone


@needs_tz_env
def test_bad_dates_are_rejected_without_echo_and_paging_is_consistent(seoul: StdioSession) -> None:
    for args in (
        {"created_from": "2024-09-01", "created_to": "2024-08-01T23:59:59+09:00"},
        {"updated_from": "2024-08-22T00:00:00+09:00", "updated_to": "2024-08-21"},
    ):
        err, body, text = seoul.call("list_notes", args)
        assert err and body["code"] == "invalid_argument" and "2024" not in body["message"]
    mark = "SYNTH-DATE-ECHO-4242"
    for args in (
        {"created_from": mark},
        {"updated_to": "2024.08.21"},
        {"created_from": "2024-08-22", "created_to": "2024-08-21"},
    ):
        err, body, text = seoul.call("list_notes", args)
        assert err and body["code"] == "invalid_argument" and mark not in text
    got: list[str] = []
    offset = 0
    while True:
        _, page, _ = seoul.call(
            "list_notes",
            {
                "created_from": "2024-08-01",
                "created_to": "2024-08-31",
                "limit": 2,
                "offset": offset,
            },
        )
        got += _ids(page)
        assert page["total"] == 4  # created in 2024-08: VISIBLE[0..3]; VISIBLE[4] is January
        if not page["hasMore"]:
            break
        offset = page["nextOffset"]
    assert sorted(got) == sorted(VISIBLE[:4])


def _set_times(db: Path, times: dict[str, str]) -> None:
    con = sqlite3.connect(db)
    for nid, iso in times.items():
        con.execute(
            "UPDATE notes SET createdAt = ?, updatedAt = ? WHERE id = ?", (_ms(iso), _ms(iso), nid)
        )
    con.commit()
    con.close()


@needs_tz_env
def test_st_johns_midnight_rollback_date_matches_both_passes(date_db: Path) -> None:
    """2010-11-07 00:01 NDT turns back to 23:01 NST (Nov 6): Nov 6 is not one UTC interval."""
    first, mid, second = VISIBLE[5], VISIBLE[6], VISIBLE[7]
    _set_times(
        date_db,
        {
            first: "2010-11-06T23:30:00-02:30",
            mid: "2010-11-07T00:00:00-02:30",
            second: "2010-11-06T23:30:00-03:30",
        },
    )
    s = _session(date_db, "America/St_Johns")
    try:
        _, nov6, _ = s.call(
            "list_notes", {"created_from": "2010-11-06", "created_to": "2010-11-06"}
        )
        _, nov7, _ = s.call(
            "list_notes", {"created_from": "2010-11-07", "created_to": "2010-11-07"}
        )
        assert sorted(_ids(nov6)) == sorted([first, second]) and nov6["total"] == 2
        assert _ids(nov7) == [mid] and nov7["total"] == 1
        shown = {i["id"]: i["createdAt"] for i in nov6["items"]}
        assert shown[first] == "2010-11-06T23:30:00.000-02:30"
        assert shown[second] == "2010-11-06T23:30:00.000-03:30"
    finally:
        s.close()


@needs_tz_env
def test_newest_first_order_is_by_instant_across_the_new_york_dst_end(date_db: Path) -> None:
    earlier, later = VISIBLE[8], VISIBLE[9]  # 01:30 EDT (05:30Z) then 01:10 EST (06:10Z)
    _set_times(date_db, {earlier: "2025-11-02T01:30:00-04:00", later: "2025-11-02T01:10:00-05:00"})
    s = _session(date_db, "America/New_York")
    try:
        _, page, _ = s.call(
            "list_notes", {"updated_from": "2025-11-02", "updated_to": "2025-11-02"}
        )
        assert _ids(page) == [later, earlier]  # by instant, newest first
        texts = [i["updatedAt"] for i in page["items"]]
        assert texts == ["2025-11-02T01:10:00.000-05:00", "2025-11-02T01:30:00.000-04:00"]
        assert texts != sorted(texts, reverse=True)  # plain string order would be wrong here
    finally:
        s.close()


@needs_tz_env
def test_st_johns_mixed_ranges_across_the_midnight_rollback_are_valid(date_db: Path) -> None:
    """2009-11-01 00:01 NDT -> 23:01 NST: a date/time pair that looks reversed is satisfiable."""
    a, b = VISIBLE[5], VISIBLE[6]
    _set_times(date_db, {a: "2009-11-01T02:30:30+00:00", b: "2009-11-01T03:00:00+00:00"})
    s = _session(date_db, "America/St_Johns")
    try:
        err, one, _ = s.call(
            "list_notes", {"created_from": "2009-11-01", "created_to": "2009-11-01T03:00Z"}
        )
        assert not err and _ids(one) == [a] and one["total"] == 1
        err, two, _ = s.call(
            "list_notes", {"created_from": "2009-11-01T02:30Z", "created_to": "2009-10-31"}
        )
        assert not err and _ids(two) == [b] and two["total"] == 1
    finally:
        s.close()


def test_host_local_zone_dates_and_rejections_on_every_os(date_db: Path) -> None:
    """No TZ override: the server uses the host zone, so expectations come from the host."""
    s = StdioSession(_env(date_db, None))  # inherits the test process's zone
    try:
        created = datetime.fromtimestamp(_ms(PLAN[VISIBLE[0]][0]) / 1000).astimezone()
        day = created.date().isoformat()
        err, page, text = s.call("list_notes", {"created_from": day, "created_to": day})
        assert not err and VISIBLE[0] in _ids(page)
        item = {i["id"]: i for i in page["items"]}[VISIBLE[0]]
        assert item["createdAt"] == created.isoformat(timespec="milliseconds")
        for marker in default_protected_markers().values():
            assert marker not in text
        mark = "SYNTH-DATE-ECHO-4242"
        for args in (  # invalid in every zone
            {"created_from": mark},
            {"updated_to": "2024.08.21"},
            {"created_from": "2024-08-22", "created_to": "2024-08-21"},
            {"created_from": "2024-09-01", "created_to": "2024-08-01T23:59:59+09:00"},
        ):
            err, body, text = s.call("list_notes", args)
            assert err and body["code"] == "invalid_argument" and mark not in text
            assert "2024" not in body["message"]
        # VISIBLE[0..3] fall in 2024-08 in every zone; VISIBLE[4] was created in January.
        _, month, _ = s.call(
            "list_notes", {"created_from": "2024-08-01", "created_to": "2024-08-31", "limit": 100}
        )
        assert sorted(_ids(month)) == sorted(VISIBLE[:4])
    finally:
        s.close()


def test_host_zone_start_of_1970_dates_times_offsets_and_reversed_range(date_db: Path) -> None:
    """W-01 re-review: on Windows east of UTC these went through localtime() before 1970."""
    off = int((datetime.fromtimestamp(86_400) - datetime(1970, 1, 1)).total_seconds()) - 86_400
    early = {VISIBLE[0]: -off, VISIBLE[1]: 39_600 - off}  # local 00:00 and 11:00, 1970-01-01
    con = sqlite3.connect(date_db)
    for nid, seconds in early.items():
        con.execute(
            "UPDATE notes SET createdAt = ?, updatedAt = ? WHERE id = ?",
            (seconds * 1000.0, seconds * 1000.0, nid),
        )
    con.commit()
    con.close()
    s = StdioSession(_env(date_db, None))
    try:
        err, by_date, _ = s.call(
            "list_notes", {"created_from": "1970-01-01", "created_to": "1970-01-01"}
        )
        _, by_time, _ = s.call(
            "list_notes",
            {"created_from": "1970-01-01T00:00:00", "created_to": "1970-01-01T23:59:59"},
        )
        assert not err and sorted(_ids(by_date)) == sorted(_ids(by_time)) == sorted(early)
        hours, minutes = divmod(abs(off) // 60, 60)
        suffix = f"{'+' if off >= 0 else '-'}{hours:02d}:{minutes:02d}"
        item = {i["id"]: i for i in by_date["items"]}[VISIBLE[0]]
        assert item["createdAt"] == f"1970-01-01T00:00:00.000{suffix}"
        err, body, _ = s.call(
            "list_notes", {"created_from": "1970-01-02", "created_to": "1970-01-01T23:59:59"}
        )
        assert err and body["code"] == "invalid_argument"
    finally:
        s.close()
