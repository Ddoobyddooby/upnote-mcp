"""Date-filter input parsing and local-offset time formatting (I-01, F-09).

Accepted input (anything else is ``invalid_argument``; nothing is echoed back):
- ``YYYY-MM-DD``: the whole local day.
- ``YYYY-MM-DDTHH:MM[:SS[.f{1,9}]]`` with an optional ``Z`` or ``+HH:MM``/``-HH:MM`` suffix.
  A time without a suffix is interpreted in the server's local time zone. Fractions are cut
  to milliseconds. At most 40 characters, ASCII digits only, years 1970-2100.

Conversion to a half-open ``TimeRange`` (``start <= t < end``):
- ``*_from``: a date is that day's local 00:00; a time is that instant.
- ``*_to``: a date is the NEXT day's local 00:00 (excluded); a time is that instant + 1 ms
  (excluded), so both ends of a given instant/day are inclusive for the user.
- start >= end is rejected by the caller.

DST rule (PEP 495, ``fold=0``), applied to every local wall time without an offset:
- A wall time that does not exist (spring-forward gap) is read with the offset in force
  before the jump, i.e. it lands on the same instant as the wall time one gap-length later
  (02:30 on a 02:00->03:00 jump is 03:30).
- A wall time that occurs twice (fall-back overlap) means its FIRST occurrence.
- Whole-day ranges are therefore 23, 24 or 25 hours long; a date range never skips or
  repeats an instant.
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, time, timedelta, timezone, tzinfo

MIN_YEAR = 1970
MAX_YEAR = 2100
MAX_INPUT_LEN = 40

_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_DATETIME = re.compile(
    r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2})"
    r"(?::([0-9]{2})(?:\.([0-9]{1,9}))?)?(Z|[+-][0-9]{2}:[0-9]{2})?"
)
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_SECOND = timedelta(seconds=1)


class BadTime(ValueError):
    """Input is not an accepted date/time. Carries no input text on purpose."""


def time_ms(ms: float | None) -> int | None:
    """Integer milliseconds, or None for None, NaN, +/-inf and out-of-range values."""
    if ms is None:
        return None
    try:
        value = int(round(ms))
        datetime.fromtimestamp(value // 1000, tz=UTC)
    except (OverflowError, OSError, ValueError):
        return None
    return value


def format_time(ms: float | None, tz: tzinfo | None) -> str | None:
    """ISO 8601 with milliseconds and the local UTC offset (``+09:00``); None when invalid."""
    value = time_ms(ms)
    if value is None:
        return None
    try:
        dt = datetime.fromtimestamp(value // 1000, tz)  # tz=None: system local, naive
        if dt.tzinfo is None:
            dt = dt.astimezone()
        offset = dt.utcoffset()
        text = dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{value % 1000:03d}"
        if offset is None or dt.year < 1000:
            return None
    except (OverflowError, OSError, ValueError):
        return None
    total = int(offset.total_seconds()) // 60
    sign = "+" if total >= 0 else "-"
    hours, minutes = divmod(abs(total), 60)
    return f"{text}{sign}{hours:02d}:{minutes:02d}"


def _wall_seconds(naive: datetime, tz: tzinfo | None) -> int:
    """Epoch seconds of a local wall time (``fold=0`` rule, see module docstring)."""
    try:
        if tz is None:
            return int(naive.timestamp())
        return (naive.replace(tzinfo=tz) - _EPOCH) // _SECOND
    except (OverflowError, OSError, ValueError):
        raise BadTime from None


def parse_bound(value: object, *, is_to: bool, tz: tzinfo | None) -> int:
    """One ``*_from``/``*_to`` argument to epoch milliseconds (inclusive start / exclusive end)."""
    if not isinstance(value, str) or not 0 < len(value) <= MAX_INPUT_LEN:
        raise BadTime
    try:
        if _DATE.fullmatch(value):
            day = date.fromisoformat(value)
            _check_year(day.year)
            if is_to:
                day += timedelta(days=1)
            return _wall_seconds(datetime.combine(day, time()), tz) * 1000
        m = _DATETIME.fullmatch(value)
        if m is None:
            raise BadTime
        y, mo, d, hh, mi, ss, frac, zone = m.groups()
        _check_year(int(y))
        naive = datetime(int(y), int(mo), int(d), int(hh), int(mi), int(ss or 0))
        millis = int(((frac or "") + "000")[:3])
        if zone is None:
            seconds = _wall_seconds(naive, tz)
        else:
            seconds = (naive.replace(tzinfo=_zone(zone)) - _EPOCH) // _SECOND
    except (ValueError, OverflowError):  # BadTime is a ValueError too
        raise BadTime from None
    return seconds * 1000 + millis + (1 if is_to else 0)


def _check_year(year: int) -> None:
    if not MIN_YEAR <= year <= MAX_YEAR:
        raise BadTime


def _zone(text: str) -> tzinfo:
    if text == "Z":
        return UTC
    hours, minutes = int(text[1:3]), int(text[4:6])
    if hours > 23 or minutes > 59:
        raise BadTime
    delta = timedelta(hours=hours, minutes=minutes)
    return timezone(-delta if text[0] == "-" else delta)
