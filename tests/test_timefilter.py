"""Date-filter parsing/formatting (I-01, F-09): accept/reject table, bounds, offsets, DST."""

from __future__ import annotations

import math
import sys
import time
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pytest

from upnote_mcp.records import LocalDates
from upnote_mcp.timefilter import (
    BadTime,
    SystemLocalZone,
    format_time,
    parse_bound,
    system_zone,
)

SEOUL = ZoneInfo("Asia/Seoul")
NY = ZoneInfo("America/New_York")
# Windows cannot switch the process zone with TZ=<IANA name> (no time.tzset).
needs_tzset = pytest.mark.skipif(not hasattr(time, "tzset"), reason="time.tzset unavailable")
DAY = 86_400_000


def ms(iso: str) -> int:
    """Epoch ms of an ISO string that carries an offset (independent oracle)."""
    return round(datetime.fromisoformat(iso).timestamp() * 1000)


ACCEPTED = [
    "2024-08-21",
    "2024-08-21T09:30",
    "2024-08-21T09:30:15",
    "2024-08-21T09:30:15.5",
    "2024-08-21T09:30:15.123",
    "2024-08-21T09:30:15.123456789",
    "2024-08-21T09:30Z",
    "2024-08-21T09:30:15.123+09:00",
    "2024-08-21T09:30-05:30",
    "1970-01-01",
    "2100-12-31",
    "2024-02-29",
]
REJECTED = [
    "",
    " ",
    "2024.08.21",
    "2024/08/21",
    "20240821",
    "2024-8-21",
    "24-08-21",
    "2024-08-21 09:30",  # space separator
    "2024-08-21t09:30",
    "2024-08-21T09:30z",
    " 2024-08-21",
    "2024-08-21 ",
    "2024-08-21\n",
    "2024-08-21T09",
    "2024-08-21T24:00",
    "2024-08-21T09:60",
    "2024-08-21T09:30:60",
    "2024-08-21T09:30:15.",
    "2024-08-21T09:30:15.1234567890",
    "2024-08-21T09:30+0900",
    "2024-08-21T09:30+09",
    "2024-08-21T09:30+24:00",
    "2024-08-21T09:30+09:60",
    "2024-13-01",
    "2024-02-30",
    "2023-02-29",
    "2024-00-10",
    "1969-12-31",
    "2101-01-01",
    "0000-01-01",
    "9999-12-31",
    "２０２４-08-21",  # full-width digits
    "٢٠٢٤-08-21",  # Arabic-Indic digits
    "yesterday",
    "어제",
    "2024-08-21T09:30:15.123+09:00 ",
    "2024-08-21" + "0" * 40,  # over the length cap
    "2024-08-21T09:30:15.123456789+09:00x",
]


@pytest.mark.parametrize("value", ACCEPTED)
@pytest.mark.parametrize("is_to", [False, True])
def test_accepted_forms(value, is_to):
    assert isinstance(parse_bound(value, is_to=is_to, tz=SEOUL), int | date)


@pytest.mark.parametrize("value", REJECTED)
@pytest.mark.parametrize("is_to", [False, True])
def test_rejected_forms(value, is_to):
    with pytest.raises(BadTime):
        parse_bound(value, is_to=is_to, tz=SEOUL)


@pytest.mark.parametrize("value", [None, 20240821, 1.5, True, b"2024-08-21", ["2024-08-21"]])
def test_non_string_rejected(value):
    with pytest.raises(BadTime):
        parse_bound(value, is_to=False, tz=SEOUL)


def test_length_cap_is_40():
    ok = "2024-08-21T09:30:15." + "1" * 9 + "+09:00"  # 36 chars
    assert len(ok) <= 40 and parse_bound(ok, is_to=False, tz=SEOUL)
    with pytest.raises(BadTime):
        parse_bound(ok + "0" * 10, is_to=False, tz=SEOUL)


def test_bad_time_carries_no_input():
    with pytest.raises(BadTime) as ei:
        parse_bound("SYNTH-ECHO-7777", is_to=False, tz=SEOUL)
    assert "SYNTH" not in repr(ei.value) and str(ei.value) == ""


def test_date_bound_is_a_calendar_date_not_an_instant():
    for is_to in (False, True):
        assert parse_bound("2024-08-21", is_to=is_to, tz=SEOUL) == date(2024, 8, 21)
        assert parse_bound("2024-08-21", is_to=is_to, tz=None) == date(2024, 8, 21)


def test_time_from_is_instant_and_to_is_instant_plus_1ms():
    t = "2024-08-21T09:30:15.123+09:00"
    assert parse_bound(t, is_to=False, tz=NY) == ms(t)
    assert parse_bound(t, is_to=True, tz=NY) == ms(t) + 1


def test_fraction_is_cut_to_ms_not_rounded():
    base = ms("2024-08-21T09:30:15+00:00")
    assert parse_bound("2024-08-21T09:30:15.9999999Z", is_to=False, tz=SEOUL) == base + 999
    assert parse_bound("2024-08-21T09:30:15.5Z", is_to=False, tz=SEOUL) == base + 500
    assert parse_bound("2024-08-21T09:30Z", is_to=False, tz=SEOUL) == base - 15_000


def test_offsets_and_z_are_the_same_instant():
    z = parse_bound("2024-08-21T00:00Z", is_to=False, tz=NY)
    assert z == parse_bound("2024-08-21T09:00+09:00", is_to=False, tz=NY)
    assert z == parse_bound("2024-08-20T19:00-05:00", is_to=False, tz=SEOUL)
    assert parse_bound("2024-08-21T05:30+05:30", is_to=False, tz=NY) == z


def test_naive_time_uses_given_zone_but_explicit_offset_does_not():
    naive_seoul = parse_bound("2024-08-21T09:00", is_to=False, tz=SEOUL)
    naive_ny = parse_bound("2024-08-21T09:00", is_to=False, tz=NY)
    assert naive_seoul == ms("2024-08-21T09:00+09:00")
    assert naive_ny == ms("2024-08-21T09:00-04:00")
    z = "2024-08-21T09:00Z"
    assert parse_bound(z, is_to=False, tz=SEOUL) == parse_bound(z, is_to=False, tz=NY)


def test_year_limits_inclusive():
    assert parse_bound("1970-01-01", is_to=False, tz=UTC) == date(1970, 1, 1)
    assert parse_bound("2100-12-31", is_to=True, tz=UTC) == date(2100, 12, 31)
    assert parse_bound("1970-01-01T00:00Z", is_to=False, tz=UTC) == 0


# ------------------------------------------------------------------------------- DST


def _day_len_hours(day: str, tz) -> float:
    """Hours of local date ``day`` counted with LocalDates.contains, minute by minute."""
    d = date.fromisoformat(day)
    rng = LocalDates(d, d, tz)
    start = ms(f"{day}T00:00:00+00:00") - 14 * 3_600_000  # earliest local-midnight instant
    return sum(rng.contains(start + m * 60_000) for m in range(0, 52 * 60)) / 60


def test_dst_days_are_23_and_25_hours_by_local_date():
    assert _day_len_hours("2024-03-10", NY) == 23
    assert _day_len_hours("2024-11-03", NY) == 25
    assert _day_len_hours("2024-08-21", NY) == 24


def test_half_hour_dst_days_and_lord_howe():
    lh = ZoneInfo("Australia/Lord_Howe")  # 30-minute DST step
    assert _day_len_hours("2024-04-07", lh) == 24.5
    assert _day_len_hours("2024-10-06", lh) == 23.5


def test_st_johns_midnight_rollback_makes_a_non_contiguous_day():
    sj = ZoneInfo("America/St_Johns")  # 2010-11-07 00:01 NDT -> 23:01 NST (previous date)
    nov6 = LocalDates(date(2010, 11, 6), date(2010, 11, 6), sj)
    nov7 = LocalDates(date(2010, 11, 7), date(2010, 11, 7), sj)
    first_pass = ms("2010-11-06T23:30:00-02:30")  # 02:00Z, Nov 6
    midnight = ms("2010-11-07T00:00:00-02:30")  # 02:30Z, Nov 7 in between
    second_pass = ms("2010-11-06T23:30:00-03:30")  # 03:00Z, Nov 6 again
    assert [nov6.contains(t) for t in (first_pass, midnight, second_pass)] == [True, False, True]
    assert [nov7.contains(t) for t in (first_pass, midnight, second_pass)] == [False, True, False]


def test_apia_skipped_date_matches_nothing_and_is_not_an_error():
    apia = ZoneInfo("Pacific/Apia")  # 2011-12-30 never happened
    skipped = LocalDates(date(2011, 12, 30), date(2011, 12, 30), apia)
    assert not any(
        skipped.contains(ms(f"2011-12-{d}T{h:02d}:00:00+00:00"))
        for d in (29, 30, 31)
        for h in range(24)
    )
    assert parse_bound("2011-12-30", is_to=False, tz=apia) == date(2011, 12, 30)


def test_nonexistent_local_time_uses_offset_before_the_jump():
    # 02:30 does not exist on 2024-03-10 in New York; it is read as 02:30-05:00 = 03:30-04:00.
    got = parse_bound("2024-03-10T02:30", is_to=False, tz=NY)
    assert got == ms("2024-03-10T02:30:00-05:00") == ms("2024-03-10T03:30:00-04:00")


def test_ambiguous_local_time_means_first_occurrence():
    # 01:30 occurs twice on 2024-11-03; the first one is still daylight time (-04:00).
    got = parse_bound("2024-11-03T01:30", is_to=False, tz=NY)
    assert got == ms("2024-11-03T01:30:00-04:00")
    assert got != ms("2024-11-03T01:30:00-05:00")


def test_explicit_offset_reaches_the_second_ambiguous_occurrence():
    got = parse_bound("2024-11-03T01:30-05:00", is_to=False, tz=NY)
    assert got == ms("2024-11-03T01:30:00-05:00")


def _host_offset_at_epoch() -> int:
    return int((datetime.fromtimestamp(86_400) - datetime(1970, 1, 1)).total_seconds()) - 86_400


def _suffix(offset: int) -> str:
    hours, minutes = divmod(abs(offset) // 60, 60)
    return f"{'+' if offset >= 0 else '-'}{hours:02d}:{minutes:02d}"


def test_system_zone_is_the_tzinfo_only_on_windows():
    assert isinstance(system_zone(), SystemLocalZone) == (sys.platform == "win32")


def test_system_local_zone_matches_the_c_library_for_ordinary_times():
    z = SystemLocalZone()
    for iso in ("2024-01-15T08:00", "2024-03-10T02:30", "2024-07-01T12:00", "2024-11-03T01:30"):
        expected = int(datetime.fromisoformat(iso).timestamp()) * 1000
        assert parse_bound(iso, is_to=False, tz=z) == expected
    for s in range(1_700_000_000, 1_700_000_000 + 3 * 86_400, 3_600):
        assert datetime.fromtimestamp(s, z).replace(tzinfo=None) == datetime.fromtimestamp(s)


def test_system_local_zone_reads_the_start_of_1970():
    # W-01 review: Windows localtime() rejects instants before 1970-01-01T00:00Z (UTC+N).
    z, off = SystemLocalZone(), _host_offset_at_epoch()
    assert parse_bound("1970-01-01T00:00", is_to=False, tz=z) == -off * 1000
    assert parse_bound("1970-01-02T00:00", is_to=False, tz=z) == (86_400 - off) * 1000
    assert format_time(-off * 1000, z) == f"1970-01-01T00:00:00.000{_suffix(off)}"
    assert LocalDates(date(1970, 1, 1), date(1970, 1, 1), z).contains(-off * 1000)


@needs_tzset
def test_system_local_zone_follows_dst_like_zoneinfo(monkeypatch):
    monkeypatch.setenv("TZ", "America/New_York")
    time.tzset()
    try:
        z = SystemLocalZone()
        for iso in ("2024-03-10T02:30", "2024-11-03T01:30", "2024-11-03T00:59", "2024-07-04T12:00"):
            assert parse_bound(iso, is_to=False, tz=z) == parse_bound(iso, is_to=False, tz=NY)
        start = ms("2024-11-03T04:00:00+00:00")  # the repeated 01:xx hour is in this window
        for t in range(start, start + 4 * 3_600_000, 900_000):
            assert format_time(t, z) == format_time(t, NY)
    finally:
        monkeypatch.undo()
        time.tzset()


@needs_tzset
def test_system_local_zone_east_of_utc_at_the_epoch(monkeypatch):
    monkeypatch.setenv("TZ", "Asia/Seoul")
    time.tzset()
    try:
        z = SystemLocalZone()
        assert parse_bound("1970-01-01T00:00", is_to=False, tz=z) == -9 * 3_600_000
        assert format_time(-9 * 3_600_000, z) == "1970-01-01T00:00:00.000+09:00"
    finally:
        monkeypatch.undo()
        time.tzset()


@needs_tzset
def test_system_local_zone_follows_the_same_rules(monkeypatch):
    monkeypatch.setenv("TZ", "America/New_York")
    time.tzset()
    try:
        assert parse_bound("2024-03-10T02:30", is_to=False, tz=None) == parse_bound(
            "2024-03-10T02:30", is_to=False, tz=NY
        )
        assert parse_bound("2024-11-03T01:30", is_to=False, tz=None) == ms(
            "2024-11-03T01:30:00-04:00"
        )
        assert _day_len_hours("2024-11-03", None) == 25
        assert format_time(ms("2024-08-21T00:00:00+00:00"), None) == "2024-08-20T20:00:00.000-04:00"
    finally:
        monkeypatch.undo()
        time.tzset()


# ---------------------------------------------------------------------------- format


def test_format_uses_local_offset_not_z():
    t = ms("2023-11-14T22:15:23.456+00:00")
    assert format_time(t, SEOUL) == "2023-11-15T07:15:23.456+09:00"
    assert format_time(t, NY) == "2023-11-14T17:15:23.456-05:00"
    assert format_time(t, UTC) == "2023-11-14T22:15:23.456+00:00"


def test_format_half_hour_offset_and_round_trip():
    kolkata = ZoneInfo("Asia/Kolkata")
    t = ms("2024-08-21T00:00:00+00:00")
    text = format_time(t, kolkata)
    assert text == "2024-08-21T05:30:00.000+05:30"
    assert ms(text) == t


@needs_tzset
def test_format_default_zone_is_system_local(monkeypatch):
    monkeypatch.setenv("TZ", "Asia/Seoul")
    time.tzset()
    try:
        assert format_time(ms("2023-11-14T22:15:23.456+00:00"), None).endswith("+09:00")
    finally:
        monkeypatch.undo()
        time.tzset()


def test_format_negative_epoch_and_milliseconds_pad():
    assert format_time(-1, UTC) == "1969-12-31T23:59:59.999+00:00"
    assert format_time(5, UTC) == "1970-01-01T00:00:00.005+00:00"


@pytest.mark.parametrize(
    "bad", [None, math.nan, math.inf, -math.inf, 1e300, -1e300, 253_402_300_800_000.0 * 100]
)
def test_format_bad_values_are_null(bad):
    assert format_time(bad, SEOUL) is None


def test_format_end_of_range_never_raises():
    if sys.platform == "win32":  # beyond Windows' epoch conversion range: fail closed to None
        assert format_time(253_402_300_799_999, UTC) is None
        return
    assert format_time(253_402_300_799_999, UTC) == "9999-12-31T23:59:59.999+00:00"
    assert format_time(253_402_300_799_999, SEOUL) is None  # +09:00 would pass year 9999


def test_second_precision_offset_keeps_the_instant_by_using_utc():
    monrovia = ZoneInfo("Africa/Monrovia")  # -00:44:30 before 1972
    t = 0  # 1970-01-01T00:00:00Z, local 1969-12-31T23:15:30-00:44:30
    text = format_time(t, monrovia)
    assert text == "1970-01-01T00:00:00.000+00:00"
    assert ms(text) == t
    assert format_time(ms("2024-08-21T00:00:00+00:00"), monrovia) == (
        "2024-08-21T00:00:00.000+00:00"  # modern Monrovia is +00:00 anyway
    )


def test_whole_minute_offsets_are_unchanged():
    assert format_time(0, ZoneInfo("Asia/Kolkata")) == "1970-01-01T05:30:00.000+05:30"
    assert format_time(0, ZoneInfo("America/St_Johns")) == "1969-12-31T20:30:00.000-03:30"
    assert format_time(0, ZoneInfo("Asia/Kathmandu")) == "1970-01-01T05:30:00.000+05:30"
    assert format_time(0, SEOUL) == "1970-01-01T09:00:00.000+09:00"
