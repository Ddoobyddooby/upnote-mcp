"""Date-filter input parsing and local-offset time formatting (I-01, F-09).

Accepted input (anything else is ``invalid_argument``; nothing is echoed back):
- ``YYYY-MM-DD``: a local calendar date.
- ``YYYY-MM-DDTHH:MM[:SS[.f{1,9}]]`` with an optional ``Z`` or ``+HH:MM``/``-HH:MM`` suffix.
  A time without a suffix is interpreted in the server's local time zone. Fractions are cut
  to milliseconds. At most 40 characters, ASCII digits only, years 1970-2100.

Meaning of a bound (``parse_bound`` returns a ``date`` or epoch milliseconds):
- A DATE bound is matched by the note's own local calendar date, inclusive at both ends
  (``LocalDates``): ``*_from=2024-08-21`` means local date >= 2024-08-21 and ``*_to`` means
  local date <= that date. A day is therefore not assumed to be one UTC interval, so days
  of 23, 23.5, 24.5 or 25 hours and midnight DST changes work. A date that never existed in
  the zone (e.g. Apia 2011-12-30) is not an error; it simply matches nothing.
- A TIME bound is an instant: ``*_from`` is that instant, ``*_to`` is that instant + 1 ms
  excluded (``TimeRange``). Both times given: start >= end is ``invalid_argument``.
- A date and a time on the two sides of one pair are both applied (AND) with no cross check;
  an impossible combination just returns an empty result. Two dates: first > last is invalid.

DST rule (PEP 495, ``fold=0``) applies ONLY to a local time without an offset:
- A wall time that does not exist (spring-forward gap) is read with the offset in force
  before the jump (02:30 on a 02:00->03:00 jump is the instant of 03:30).
- A wall time that occurs twice (fall-back overlap) means its FIRST occurrence; add an
  explicit ``+HH:MM`` to pick the other.

Output times: ISO 8601 with milliseconds and the local UTC offset. An offset that is not a
whole number of minutes (e.g. Africa/Monrovia before 1972, -00:44:30) cannot be written in
``+HH:MM`` without moving the instant, so such a time is written in UTC (``+00:00``); only
then can the printed calendar date differ from the one the ``LocalDates`` match used.
"""

from __future__ import annotations

import re
import sys
from datetime import UTC, date, datetime, timedelta, timezone, tzinfo

MIN_YEAR = 1970
MAX_YEAR = 2100
MAX_INPUT_LEN = 40

_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_DATETIME = re.compile(
    r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2})"
    r"(?::([0-9]{2})(?:\.([0-9]{1,9}))?)?(Z|[+-][0-9]{2}:[0-9]{2})?"
)
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_NAIVE_EPOCH = datetime(1970, 1, 1)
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
        if offset.total_seconds() % 60:  # not expressible as +HH:MM: keep the instant, use UTC
            dt = datetime.fromtimestamp(value // 1000, UTC)
            offset = dt.utcoffset()
            text = dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{value % 1000:03d}"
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


def system_zone() -> tzinfo | None:
    """The zone used for ``tz=None``: Windows gets ``SystemLocalZone``; elsewhere ``None``
    (the C library converts every instant)."""
    return SystemLocalZone() if sys.platform == "win32" else None


class SystemLocalZone(tzinfo):
    """The OS local zone as a tzinfo, for Windows, whose localtime() rejects instants before
    1970-01-01T00:00Z (so local times early on 1970-01-01/02 failed east of UTC).

    Offsets come from the OS for each instant; wall times follow PEP 495 (``fold``) exactly
    like ``datetime.timestamp()``. shortcut: instants before the epoch use the offset at the
    epoch (inputs start at 1970, no zone changed its offset in those hours); model pre-1970
    history only if older data must be shown with historical offsets.
    """

    def _offset(self, u: int) -> int:
        u = max(u, 0)
        return (datetime.fromtimestamp(u) - _NAIVE_EPOCH) // _SECOND - u

    def _utc_seconds(self, t: int, fold: int) -> int:
        # Solve local(u) = t for u, choosing like CPython's datetime._mktime (PEP 495).
        a = self._offset(t)
        u1 = t - a
        t1 = u1 + self._offset(u1)
        if t1 == t:
            u2 = u1 + (86_400 if fold else -86_400)
            b = self._offset(u2)
            if a == b:
                return u1
        else:
            b = t1 - u1
        u2 = t - b
        if u2 + self._offset(u2) == t:
            return u2
        if t1 == t:
            return u1
        return min(u1, u2) if fold else max(u1, u2)  # in a gap

    def utcoffset(self, dt: datetime | None) -> timedelta | None:
        if dt is None:
            return None
        t = (dt.replace(tzinfo=None, fold=0) - _NAIVE_EPOCH) // _SECOND
        return timedelta(seconds=t - self._utc_seconds(t, dt.fold))

    def dst(self, dt: datetime | None) -> timedelta | None:
        return None

    def tzname(self, dt: datetime | None) -> str | None:
        return None

    def fromutc(self, dt: datetime) -> datetime:
        u = (dt.replace(tzinfo=None) - _NAIVE_EPOCH) // _SECOND
        offset = self._offset(u)
        local = dt + timedelta(seconds=offset)
        if self.utcoffset(local.replace(fold=0)) != timedelta(seconds=offset):
            local = local.replace(fold=1)  # second occurrence of a repeated wall time
        return local

    def __eq__(self, other: object) -> bool:
        return isinstance(other, SystemLocalZone)

    def __hash__(self) -> int:
        return hash(SystemLocalZone)


def parse_bound(value: object, *, is_to: bool, tz: tzinfo | None) -> date | int:
    """One ``*_from``/``*_to`` argument: a ``date`` (local calendar date, inclusive) or epoch
    milliseconds (``from`` inclusive start / ``to`` exclusive end = instant + 1 ms)."""
    if not isinstance(value, str) or not 0 < len(value) <= MAX_INPUT_LEN:
        raise BadTime
    try:
        if _DATE.fullmatch(value):
            day = date.fromisoformat(value)
            _check_year(day.year)
            return day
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
