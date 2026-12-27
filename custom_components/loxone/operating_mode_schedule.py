"""Operating mode schedule of the Miniserver.

Loxone document "Operating Mode Schedule" (14.4): a list of entries, each
switching an operating mode (holiday, vacation, ...) on at certain dates.
The names of the operating modes are in the structure file
(``operatingModes``: id -> name).

Commands (the reply is an ``LL`` envelope with ``value`` and ``Code``):

- ``jdev/sps/calendargetentries``: all entries (JSON array). Admin users only.
- ``jdev/sps/calendarcreateentry/<name>/<opMode>/<calMode>/<calModeAttr>``,
  ``jdev/sps/calendarupdateentry/<calUUID>/<name>/<opMode>/<calMode>/<calModeAttr>``,
  ``jdev/sps/calendardeleteentry/<calUUID>``: change the entries. Admin only.
- ``jdev/sps/calendargetheatperiod``, ``jdev/sps/calendargetcoolperiod``: the
  heating / cooling period as ``MM-DD/MM-DD`` (start / end). Any user.

pyloxone-api 0.7.3 has no call for these commands. They are sent with the
library's request helper that the activity log (``get_control_history``)
uses, which waits for the reply to one command at a time.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from enum import IntEnum
from typing import Any
from urllib.parse import quote

from pyloxone_api.exceptions import LoxoneCommandError

REQUEST_TIMEOUT = 10.0

CMD_GET_ENTRIES = "jdev/sps/calendargetentries"
CMD_CREATE_ENTRY = "jdev/sps/calendarcreateentry/{name}/{op_mode}/{cal_mode}/{attributes}"
CMD_UPDATE_ENTRY = "jdev/sps/calendarupdateentry/{uuid}/{name}/{op_mode}/{cal_mode}/{attributes}"
CMD_DELETE_ENTRY = "jdev/sps/calendardeleteentry/{uuid}"
CMD_HEAT_PERIOD = "jdev/sps/calendargetheatperiod"
CMD_COOL_PERIOD = "jdev/sps/calendargetcoolperiod"


class CalendarMode(IntEnum):
    """``calMode`` of an entry: when it is active."""

    YEARLY_DATE = 0  # <startMonth>/<startDay>
    EASTER = 1  # <easterOffset>: days before (< 0) or after (> 0) Easter Sunday
    SPECIFIC_DATE = 2  # <startYear>/<startMonth>/<startDay>
    SPECIFIC_TIMESPAN = 3  # <startYear>/<startMonth>/<startDay>/<endYear>/<endMonth>/<endDay>
    YEARLY_TIMESPAN = 4  # four numbers, see YEARLY_TIMESPAN_FIELDS
    WEEKDAY = 5  # <startMonth>/<weekDay>/<weekDayInMonth>


# The document gives the attributes of a yearly timespan as
# "<startYear>/<startMonth>/<endYear>/<endMonth>". A timespan that repeats
# every year has no year, so the four numbers are read as start month / day
# and end month / day, like the heating period ("10-15/04-15").
YEARLY_TIMESPAN_FIELDS = ("startMonth", "startDay", "endMonth", "endDay")

ATTRIBUTE_FIELDS: dict[CalendarMode, tuple[str, ...]] = {
    CalendarMode.YEARLY_DATE: ("startMonth", "startDay"),
    CalendarMode.EASTER: ("easterOffset",),
    CalendarMode.SPECIFIC_DATE: ("startYear", "startMonth", "startDay"),
    CalendarMode.SPECIFIC_TIMESPAN: ("startYear", "startMonth", "startDay", "endYear", "endMonth", "endDay"),
    CalendarMode.YEARLY_TIMESPAN: YEARLY_TIMESPAN_FIELDS,
    CalendarMode.WEEKDAY: ("startMonth", "weekDay", "weekDayInMonth"),
}

EVERY_MONTH = 13  # startMonth of a weekday entry
EVERY_OCCURRENCE = 0  # weekDayInMonth: every such weekday of the month
LAST_OCCURRENCE = 5  # weekDayInMonth: the last such weekday of the month


def _reply_matcher(command: str) -> re.Pattern:
    """The ``LL`` reply to ``command`` (``control`` echoes the command).

    ``jdev/sps/...`` and ``jdev/cfg/...`` commands.
    """
    parts = command.split("/")
    group, name = parts[1], parts[2]
    return re.compile(
        r'\s*\{\s*"LL"\s*:.*?"control"\s*:\s*"j?dev/' + re.escape(group) + "/" + re.escape(name), re.S
    )


def parse_reply(body: str | bytes, name: str) -> Any:
    """``value`` of an ``LL`` reply; a JSON text in it is decoded.

    Raises ``LoxoneCommandError`` for a code other than 200 and
    ``ValueError`` for a reply that is no ``LL`` envelope.
    """
    if isinstance(body, (bytes, bytearray)):
        body = body.decode("utf-8")
    try:
        envelope = json.loads(body)["LL"]
    except (ValueError, KeyError, TypeError) as err:
        raise ValueError(f"Invalid reply to {name}") from err
    code = envelope.get("Code", envelope.get("code"))
    try:
        code = int(code)
    except (TypeError, ValueError):
        code = 0
    if code != 200:
        raise LoxoneCommandError(code, f"{name} failed")
    value = envelope.get("value")
    if isinstance(value, str) and value.lstrip()[:1] in ("[", "{"):
        try:
            return json.loads(value)
        except ValueError:
            pass
    return value


async def async_request(api: Any, command: str, timeout: float = REQUEST_TIMEOUT) -> Any:
    """Send ``command`` and return the ``value`` of the reply.

    Raises the library's ``LoxoneConnectionError`` (not connected),
    ``LoxoneTimeOutError`` (no reply), ``LoxoneCommandError`` (refused, for
    example 401/403 for a user without admin rights) or ``ValueError``.
    """
    name = command.split("/")[2]
    body = await api._request_bare_reply(command, _reply_matcher(command), timeout)  # noqa: SLF001
    return parse_reply(body, name)


async def async_get_entries(api: Any) -> list[dict]:
    """All entries of the schedule."""
    value = await async_request(api, CMD_GET_ENTRIES)
    if value in (None, ""):
        return []
    if not isinstance(value, list):
        raise ValueError("calendargetentries: the reply is no list")
    return [entry for entry in value if isinstance(entry, dict)]


def entry_command(
    name: str,
    operating_mode: int,
    calendar_mode: int,
    attributes: str,
    uuid: str | None = None,
) -> str:
    """The create command, or with ``uuid`` the update command, of an entry."""
    values = {
        "name": quote(str(name), safe=""),
        "op_mode": int(operating_mode),
        "cal_mode": int(CalendarMode(int(calendar_mode))),
        "attributes": attributes,
    }
    if uuid is None:
        return CMD_CREATE_ENTRY.format(**values)
    return CMD_UPDATE_ENTRY.format(uuid=quote(str(uuid), safe=""), **values)


def delete_command(uuid: str) -> str:
    return CMD_DELETE_ENTRY.format(uuid=quote(str(uuid), safe=""))


def normalize_attributes(calendar_mode: int, attributes: object) -> str:
    """``calModeAttr`` as ``a/b/c``, checked against the calendar mode.

    Accepts a text (``"12/24"``, ``"12-24"``, ``"12 24"``) or a list of
    numbers. Raises ``ValueError`` if the count or a value does not fit.
    """
    mode = CalendarMode(int(calendar_mode))
    if isinstance(attributes, (list, tuple)):
        parts = [str(part).strip() for part in attributes]
    else:
        parts = [part for part in re.split(r"[/\s,;]+|(?<=\d)-", str(attributes or "").strip()) if part]
    fields = ATTRIBUTE_FIELDS[mode]
    if len(parts) != len(fields):
        raise ValueError(f"{mode.name.lower()} needs {len(fields)} values: " + "/".join(f"<{f}>" for f in fields))
    try:
        numbers = [int(part) for part in parts]
    except ValueError as err:
        raise ValueError("the attributes must be whole numbers") from err
    values = dict(zip(fields, numbers))
    _check_fields(mode, values)
    return "/".join(str(n) for n in numbers)


def _check_fields(mode: CalendarMode, values: dict[str, int]) -> None:
    for field, value in values.items():
        if field == "weekDayInMonth":
            if not 0 <= value <= LAST_OCCURRENCE:
                raise ValueError("weekDayInMonth must be 0 (every) .. 5 (last)")
        elif field == "weekDay":
            if not 0 <= value <= 6:
                raise ValueError("weekDay must be 0 (Monday) .. 6 (Sunday)")
        elif field.endswith("Month"):
            top = EVERY_MONTH if mode is CalendarMode.WEEKDAY else 12
            if not 1 <= value <= top:
                raise ValueError(f"{field} must be 1..{top}")
        elif field.endswith("Day"):
            if not 1 <= value <= 31:
                raise ValueError(f"{field} must be 1..31")
    if mode is CalendarMode.SPECIFIC_DATE:
        dt.date(values["startYear"], values["startMonth"], values["startDay"])
    if mode is CalendarMode.SPECIFIC_TIMESPAN:
        start = dt.date(values["startYear"], values["startMonth"], values["startDay"])
        end = dt.date(values["endYear"], values["endMonth"], values["endDay"])
        if end < start:
            raise ValueError("the timespan ends before it starts")


def entry_fields(entry: dict) -> dict[str, int] | None:
    """The date fields of an entry, ``None`` if they cannot be read.

    Named fields (``startMonth``, ``easterOffset``, ...) are used when the
    entry has them, otherwise the positional ``calModeAttr``.
    """
    try:
        mode = CalendarMode(int(entry.get("calMode")))
    except (TypeError, ValueError):
        return None
    fields = ATTRIBUTE_FIELDS[mode]
    named = {f: entry[f] for f in fields if f in entry}
    if len(named) != len(fields):
        raw = entry.get("calModeAttr", entry.get("calModeAttributes"))
        if raw is None:
            return None
        parts = raw if isinstance(raw, (list, tuple)) else str(raw).split("/")
        if len(parts) != len(fields):
            return None
        named = dict(zip(fields, parts))
    try:
        return {f: int(float(v)) for f, v in named.items()}
    except (TypeError, ValueError):
        return None


def easter_sunday(year: int) -> dt.date:
    """Easter Sunday (Gregorian calendar, anonymous algorithm)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return dt.date(year, month, day + 1)


def _safe_date(year: int, month: int, day: int) -> dt.date | None:
    try:
        return dt.date(year, month, day)
    except ValueError:
        return None  # 29 February in a common year, 31 April, ...


def _weekdays_in_month(year: int, month: int, weekday: int, which: int) -> list[dt.date]:
    first = dt.date(year, month, 1)
    day = first + dt.timedelta(days=(weekday - first.weekday()) % 7)
    days = []
    while day.month == month:
        days.append(day)
        day += dt.timedelta(days=7)
    if which == EVERY_OCCURRENCE:
        return days
    if which == LAST_OCCURRENCE:
        return days[-1:]
    return days[which - 1 : which]


def occurrences(entry: dict, start: dt.date, end: dt.date) -> list[tuple[dt.date, dt.date]]:
    """When the entry is active between ``start`` and ``end`` (exclusive).

    Each item is (first day, day after the last day), as all-day events
    have them. An entry that cannot be read has none.
    """
    values = entry_fields(entry)
    if values is None or end <= start:
        return []
    mode = CalendarMode(int(entry["calMode"]))
    spans: list[tuple[dt.date, dt.date]] = []
    one_day = dt.timedelta(days=1)
    years = range(start.year - 1, end.year + 1)
    if mode is CalendarMode.YEARLY_DATE:
        for year in years:
            if day := _safe_date(year, values["startMonth"], values["startDay"]):
                spans.append((day, day + one_day))
    elif mode is CalendarMode.EASTER:
        for year in years:
            day = easter_sunday(year) + dt.timedelta(days=values["easterOffset"])
            spans.append((day, day + one_day))
    elif mode is CalendarMode.SPECIFIC_DATE:
        if day := _safe_date(values["startYear"], values["startMonth"], values["startDay"]):
            spans.append((day, day + one_day))
    elif mode is CalendarMode.SPECIFIC_TIMESPAN:
        first = _safe_date(values["startYear"], values["startMonth"], values["startDay"])
        last = _safe_date(values["endYear"], values["endMonth"], values["endDay"])
        if first and last and last >= first:
            spans.append((first, last + one_day))
    elif mode is CalendarMode.YEARLY_TIMESPAN:
        for year in years:
            first = _safe_date(year, values["startMonth"], values["startDay"])
            # A span such as 15 October - 15 April ends in the next year.
            wraps = (values["endMonth"], values["endDay"]) < (values["startMonth"], values["startDay"])
            last = _safe_date(year + wraps, values["endMonth"], values["endDay"])
            if first and last:
                spans.append((first, last + one_day))
    elif mode is CalendarMode.WEEKDAY:
        months = range(1, 13) if values["startMonth"] == EVERY_MONTH else (values["startMonth"],)
        for year in years:
            for month in months:
                for day in _weekdays_in_month(year, month, values["weekDay"], values["weekDayInMonth"]):
                    spans.append((day, day + one_day))
    return sorted({(a, b) for a, b in spans if a < end and b > start})


def operating_mode_names(structure_file: dict | None) -> dict[int, str]:
    """``operatingModes`` of the structure file, by id."""
    names: dict[int, str] = {}
    for key, name in ((structure_file or {}).get("operatingModes") or {}).items():
        try:
            names[int(key)] = str(name)
        except (TypeError, ValueError):
            continue
    return names


def parse_period(value: object) -> tuple[tuple[int, int], tuple[int, int]] | None:
    """A heating / cooling period ``MM-DD/MM-DD`` as ((month, day), (month, day))."""
    match = re.fullmatch(r"\s*(\d{1,2})-(\d{1,2})\s*/\s*(\d{1,2})-(\d{1,2})\s*", str(value or ""))
    if not match:
        return None
    sm, sd, em, ed = (int(g) for g in match.groups())
    if not (1 <= sm <= 12 and 1 <= em <= 12 and 1 <= sd <= 31 and 1 <= ed <= 31):
        return None
    return (sm, sd), (em, ed)


def in_period(period: tuple[tuple[int, int], tuple[int, int]], day: dt.date) -> bool:
    """Whether ``day`` lies in the period (both days included; it can span New Year)."""
    start, end = period
    today = (day.month, day.day)
    if start <= end:
        return start <= today <= end
    return today >= start or today <= end
