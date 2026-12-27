"""The operating mode schedule (Loxone document "Operating Mode Schedule" 14.4)."""

import datetime as dt
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pyloxone_api.exceptions import LoxoneCommandError

from custom_components.loxone import operating_mode_schedule as oms

D = dt.date


def _ll(control, value, code="200"):
    return json.dumps({"LL": {"control": control, "value": value, "Code": code}})


def test_reply_value_and_json_text():
    assert oms.parse_reply(_ll("dev/sps/calendargetheatperiod", "10-15/04-15"), "x") == "10-15/04-15"
    assert oms.parse_reply(_ll("dev/sps/calendargetentries", '[{"uuid": "a"}]'), "x") == [{"uuid": "a"}]
    assert oms.parse_reply(_ll("dev/sps/calendargetentries", [{"uuid": "a"}]), "x") == [{"uuid": "a"}]


def test_refused_reply_raises():
    with pytest.raises(LoxoneCommandError):
        oms.parse_reply(_ll("dev/sps/calendargetentries", "", code="403"), "calendargetentries")
    with pytest.raises(ValueError):
        oms.parse_reply("[1, 2]", "calendargetentries")


def test_reply_matcher_takes_only_the_reply_to_its_command():
    matcher = oms._reply_matcher(oms.CMD_GET_ENTRIES)
    assert matcher.match(_ll("dev/sps/calendargetentries", "[]"))
    assert matcher.match(_ll("jdev/sps/calendargetentries", "[]"))
    assert not matcher.match(_ll("dev/sps/calendargetheatperiod", ""))
    assert not matcher.match(_ll("dev/sps/io/abc/on", "1"))


async def test_request_uses_the_library_helper():
    api = SimpleNamespace(_request_bare_reply=AsyncMock(return_value=_ll("dev/sps/calendargetentries", "[]")))
    assert await oms.async_get_entries(api) == []
    command, matcher, timeout = api._request_bare_reply.await_args.args
    assert command == "jdev/sps/calendargetentries"
    assert timeout == oms.REQUEST_TIMEOUT


def test_commands():
    assert oms.entry_command("Xmas eve", 3, 0, "12/24") == "jdev/sps/calendarcreateentry/Xmas%20eve/3/0/12/24"
    assert oms.entry_command("A/B", 3, 1, "-2", uuid="u-1") == "jdev/sps/calendarupdateentry/u-1/A%2FB/3/1/-2"
    assert oms.delete_command("u-1") == "jdev/sps/calendardeleteentry/u-1"
    with pytest.raises(ValueError):
        oms.entry_command("x", 3, 6, "1")


@pytest.mark.parametrize(("mode", "given", "expected"), [
    (0, "12/24", "12/24"), (0, "12-24", "12/24"), (1, "-2", "-2"), (1, [1], "1"),
    (2, "2026/12/24", "2026/12/24"), (3, "2026 12 24 2027 1 6", "2026/12/24/2027/1/6"),
    (4, "10/15/4/15", "10/15/4/15"), (5, "13/0/1", "13/0/1"), (5, "1/6/5", "1/6/5"),
])
def test_attributes(mode, given, expected):
    assert oms.normalize_attributes(mode, given) == expected


@pytest.mark.parametrize(("mode", "given"), [
    (0, "12"), (0, "13/1"), (2, "2026/2/30"), (3, "2026/12/24/2026/12/1"), (5, "14/0/1"),
    (5, "1/7/1"), (5, "1/0/6"), (1, "x"),
])
def test_bad_attributes(mode, given):
    with pytest.raises(ValueError):
        oms.normalize_attributes(mode, given)


@pytest.mark.parametrize(("year", "easter"), [(2024, D(2024, 3, 31)), (2026, D(2026, 4, 5)), (2027, D(2027, 3, 28))])
def test_easter(year, easter):
    assert oms.easter_sunday(year) == easter


def _entry(mode, **fields):
    return {"uuid": "u", "name": "n", "operatingMode": 3, "calMode": mode, **fields}


def test_occurrences_of_each_calendar_mode():
    year = (D(2026, 1, 1), D(2027, 1, 1))
    assert oms.occurrences(_entry(0, calModeAttr="12/24"), *year) == [(D(2026, 12, 24), D(2026, 12, 25))]
    assert oms.occurrences(_entry(1, easterOffset=1), *year) == [(D(2026, 4, 6), D(2026, 4, 7))]
    assert oms.occurrences(_entry(2, calModeAttr="2026/5/1"), *year) == [(D(2026, 5, 1), D(2026, 5, 2))]
    assert oms.occurrences(_entry(2, calModeAttr="2025/5/1"), *year) == []
    assert oms.occurrences(_entry(3, calModeAttr="2026/7/20/2026/8/2"), *year) == [(D(2026, 7, 20), D(2026, 8, 3))]
    # 15 October - 15 April: the span of the previous winter reaches into the range too.
    assert oms.occurrences(_entry(4, calModeAttr="10/15/4/15"), *year) == [
        (D(2025, 10, 15), D(2026, 4, 16)), (D(2026, 10, 15), D(2027, 4, 16))]
    # The first Monday of every month, the last Friday of January.
    first_mondays = oms.occurrences(_entry(5, calModeAttr="13/0/1"), *year)
    assert len(first_mondays) == 12 and first_mondays[0] == (D(2026, 1, 5), D(2026, 1, 6))
    assert oms.occurrences(_entry(5, startMonth=1, weekDay=4, weekDayInMonth=5), *year) == [(D(2026, 1, 30), D(2026, 1, 31))]
    assert len(oms.occurrences(_entry(5, calModeAttr="2/2/0"), *year)) == 4  # every Wednesday of February


def test_unreadable_entries_have_no_occurrences():
    year = (D(2026, 1, 1), D(2027, 1, 1))
    assert oms.occurrences(_entry(9, calModeAttr="1/1"), *year) == []
    assert oms.occurrences(_entry(0), *year) == []
    assert oms.occurrences(_entry(0, calModeAttr="2/29"), *year) == []  # no 29 February in 2026


def test_operating_mode_names():
    assert oms.operating_mode_names({"operatingModes": {"3": "Holiday", "x": "bad", "11": "Vacation"}}) == {3: "Holiday", 11: "Vacation"}
    assert oms.operating_mode_names({}) == {}


def test_periods():
    period = oms.parse_period("10-15/04-15")
    assert period == ((10, 15), (4, 15))
    assert oms.in_period(period, D(2026, 12, 25)) and oms.in_period(period, D(2026, 4, 15))
    assert not oms.in_period(period, D(2026, 7, 1))
    summer = oms.parse_period("05-01/09-30")
    assert oms.in_period(summer, D(2026, 7, 1)) and not oms.in_period(summer, D(2026, 10, 1))
    assert oms.parse_period("") is None and oms.parse_period("13-01/01-01") is None
