"""The calendar "Schedule" of an alarm clock: its alarms as events."""

import datetime as dt
from types import SimpleNamespace

from homeassistant.const import Platform
from homeassistant.util import dt as dt_util

from custom_components.loxone.controls import SetupContext, build_control_entities
from custom_components.loxone.controls.daytimer import OPERATING_MODE_SCHEDULE
from tests.spec_helpers import loxconfig, make_control, push

UUID = "ac000000-0000-0000-ffff000000000001"
HOLIDAY = 0
ENTRIES = (
    '{"1": {"name": "Work", "isActive": true, "alarmTime": 23400, "modes": [3, 4, 5, 6, 7]},'
    ' "2": {"name": "Weekend", "isActive": true, "alarmTime": 32400, "modes": [8, 9, 0]},'
    ' "3": {"name": "Medicine", "isActive": true, "alarmTime": 72000, "daily": true},'
    ' "4": {"name": "Off", "isActive": false, "alarmTime": 25200, "modes": [3, 4, 5, 6, 7]}}'
)


def _calendar(schedule=None):
    control = make_control("AlarmClock", UUID, ["isEnabled", "entryList", "ringDuration"], name="Bedroom alarm")
    ctx = SetupContext(None, None, None, loxconfig(control), None)
    ctx.cache[OPERATING_MODE_SCHEDULE] = schedule
    (calendar,) = build_control_entities(Platform.CALENDAR, ctx)
    calendar.async_write_ha_state = lambda: None
    return calendar


def _local(year, month, day, hour=0, minute=0):
    return dt.datetime(year, month, day, hour, minute, tzinfo=dt_util.get_default_time_zone())


async def _events(calendar, first, after_last):
    return await calendar.async_get_events(None, _local(*first), _local(*after_last))


async def test_alarms_are_events_with_the_alarm_clock_name():
    calendar = _calendar()
    assert calendar.name == "Bedroom alarm Schedule"
    await push([calendar], entryList=ENTRIES, isEnabled=1, ringDuration=600)
    # Friday 18 and Saturday 19 December 2026.
    events = await _events(calendar, (2026, 12, 18), (2026, 12, 20))
    assert [(e.summary, e.start, e.end) for e in events] == [
        ("Bedroom alarm: Work", _local(2026, 12, 18, 6, 30), _local(2026, 12, 18, 6, 40)),
        ("Bedroom alarm: Medicine", _local(2026, 12, 18, 20), _local(2026, 12, 18, 20, 10)),
        ("Bedroom alarm: Weekend", _local(2026, 12, 19, 9), _local(2026, 12, 19, 9, 10)),
        ("Bedroom alarm: Medicine", _local(2026, 12, 19, 20), _local(2026, 12, 19, 20, 10)),
    ]
    assert events[0].description == (
        "Operating mode: Friday\nRings on: Monday, Tuesday, Wednesday, Thursday, Friday\nEntry 1"
    )
    assert events[1].description == "Every day\nEntry 3"


async def test_a_holiday_uses_the_alarms_of_the_holiday():
    """Christmas (Friday 25 December) is a holiday: "Weekend" rings, not "Work"."""
    schedule = SimpleNamespace(data=[
        {"uuid": "e1", "name": "Christmas", "operatingMode": HOLIDAY, "calMode": 0, "calModeAttr": "12/25"}])
    calendar = _calendar(schedule)
    await push([calendar], entryList=ENTRIES)
    events = await _events(calendar, (2026, 12, 25), (2026, 12, 26))
    assert [e.summary for e in events] == ["Bedroom alarm: Weekend", "Bedroom alarm: Medicine"]
    # Without a ring duration an alarm lasts a minute.
    assert events[0].end - events[0].start == dt.timedelta(minutes=1)


async def test_switched_off_alarm_clock_has_no_events():
    calendar = _calendar()
    await push([calendar], entryList=ENTRIES, isEnabled=0)
    assert await _events(calendar, (2026, 12, 18), (2026, 12, 20)) == []


def test_no_entry_list_no_calendar():
    control = make_control("AlarmClock", UUID, ["isEnabled"])
    ctx = SetupContext(None, None, None, loxconfig(control), None)
    assert build_control_entities(Platform.CALENDAR, ctx) == []
