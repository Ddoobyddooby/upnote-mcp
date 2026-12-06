"""Date-filter parsing/formatting (I-01, F-09): accept/reject table, bounds, offsets, DST."""

from __future__ import annotations

import math
import time
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest

from upnote_mcp.timefilter import BadTime, format_time, parse_bound

SEOUL = ZoneInfo("Asia/Seoul")
NY = ZoneInfo("America/New_York")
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
    assert isinstance(parse_bound(value, is_to=is_to, tz=SEOUL), int)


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


def test_date_from_to_is_whole_local_day():
    lo = parse_bound("2024-08-21", is_to=False, tz=SEOUL)
    hi = parse_bound("2024-08-21", is_to=True, tz=SEOUL)
    assert lo == ms("2024-08-21T00:00:00+09:00")
    assert hi == ms("2024-08-22T00:00:00+09:00") and hi - lo == DAY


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
    assert parse_bound("1970-01-02", is_to=False, tz=UTC) == DAY
    assert parse_bound("2100-12-31", is_to=True, tz=UTC) == ms("2101-01-01T00:00:00+00:00")


# ------------------------------------------------------------------------------- DST


def test_spring_forward_whole_day_is_23_hours():
    lo = parse_bound("2024-03-10", is_to=False, tz=NY)
    hi = parse_bound("2024-03-10", is_to=True, tz=NY)
    assert (hi - lo) == 23 * 3_600_000
    assert lo == ms("2024-03-10T00:00:00-05:00") and hi == ms("2024-03-11T00:00:00-04:00")


def test_fall_back_whole_day_is_25_hours():
    lo = parse_bound("2024-11-03", is_to=False, tz=NY)
    hi = parse_bound("2024-11-03", is_to=True, tz=NY)
    assert (hi - lo) == 25 * 3_600_000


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
        lo = parse_bound("2024-11-03", is_to=False, tz=None)
        assert parse_bound("2024-11-03", is_to=True, tz=None) - lo == 25 * 3_600_000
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
    assert format_time(253_402_300_799_999, UTC) == "9999-12-31T23:59:59.999+00:00"
    assert format_time(253_402_300_799_999, SEOUL) is None  # +09:00 would pass year 9999
