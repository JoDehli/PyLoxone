"""The calendar "Schedule" of a daytimer: its entries as events per day."""

import datetime as dt
from types import SimpleNamespace

from homeassistant.const import Platform
from homeassistant.util import dt as dt_util

from custom_components.loxone.const import DOMAIN
from custom_components.loxone.controls import SetupContext, build_control_entities
from custom_components.loxone.controls.daytimer import (
    OPERATING_MODE_SCHEDULE, day_mode, mode_order_from_list)
from tests.spec_helpers import loxconfig, make_control, push

IRC = "ds000000-0000-0000-ffff000000000001"
UUID = "ds000000-0000-0000-ffff000000000002"
MONDAY, FRIDAY, SATURDAY = 3, 7, 8
HOLIDAY, VACATION = 0, 1
MODES = '0:mode=0;name=\\"Holiday\\",1:mode=1;name=\\"Vacation\\"'


def _calendar(control, schedule=None, operating_modes=None):
    structure = loxconfig(control)
    if operating_modes:
        structure["operatingModes"] = operating_modes
    ctx = SetupContext(None, None, None, structure, None)
    ctx.cache[OPERATING_MODE_SCHEDULE] = schedule
    entities = build_control_entities(Platform.CALENDAR, ctx)
    for entity in entities:
        entity.async_write_ha_state = lambda: None
    return next(e for e in entities if e.unique_id.endswith("-calendar"))


def _room_controller():
    sub = {"name": "Heating and Cooling", "type": "IRCV2Daytimer", "uuidAction": f"{IRC}/daytimer",
           "details": {"analog": True, "format": "%.1f °"},
           "states": {"value": "s-value", "mode": "s-mode", "entriesAndDefaultValue": "s-entries",
                      "modeList": "s-modes"}}
    return make_control("IRoomControllerV2", IRC, ["tempActual"], name="Office", subControls={sub["uuidAction"]: sub})


def _local(year, month, day, hour=0, minute=0):
    return dt.datetime(year, month, day, hour, minute, tzinfo=dt_util.get_default_time_zone())


async def _events(calendar, first, after_last):
    return await calendar.async_get_events(None, _local(*first), _local(*after_last))


TABLE = {"default_value": 0.0, "entries": [
    {"mode": FRIDAY, "from": 360, "to": 1320, "need_activate": False, "value": 1.0},
    {"mode": SATURDAY, "from": 480, "to": 1440, "need_activate": False, "value": 57648.0},
    {"mode": HOLIDAY, "from": 0, "to": 1440, "need_activate": True, "value": 2.0},
]}


async def test_weekday_entries_are_events(freezer):
    freezer.move_to("2026-12-01 12:00:00+00:00")
    calendar = _calendar(_room_controller(), operating_modes={"7": "Friday", "8": "Saturday"})
    assert calendar.name == "Office Heating and Cooling Schedule"
    await push([calendar], entries=TABLE, modes=MODES)
    events = await _events(calendar, (2026, 12, 18), (2026, 12, 20))
    assert [(e.summary, e.start, e.end) for e in events] == [
        ("Office Heating and Cooling: Comfort temperature", _local(2026, 12, 18, 6), _local(2026, 12, 18, 22)),
        ("Office Heating and Cooling: 22.5 °C (heating)", _local(2026, 12, 19, 8), _local(2026, 12, 20)),
    ]
    assert events[0].description == "Operating mode: Friday"


async def test_operating_mode_schedule_switches_the_day(freezer):
    """Christmas (Friday 25 December) is a holiday: the holiday entries apply."""
    freezer.move_to("2026-12-01 12:00:00+00:00")
    schedule = SimpleNamespace(data=[
        {"uuid": "e1", "name": "Christmas", "operatingMode": HOLIDAY, "calMode": 0, "calModeAttr": "12/25"},
        # Vacation has no entries in this schedule: the weekday stays.
        {"uuid": "e2", "name": "Winter", "operatingMode": VACATION, "calMode": 3,
         "calModeAttr": "2026/12/26/2026/12/26"},
    ])
    calendar = _calendar(_room_controller(), schedule)
    await push([calendar], entries=TABLE, modes=MODES)
    events = await _events(calendar, (2026, 12, 25), (2026, 12, 27))
    assert [(e.summary, e.start, e.end) for e in events] == [
        ("Office Heating and Cooling: Building protection", _local(2026, 12, 25), _local(2026, 12, 26)),
        ("Office Heating and Cooling: 22.5 °C (heating)", _local(2026, 12, 26, 8), _local(2026, 12, 27)),
    ]
    assert events[0].description == "Operating mode: Holiday; Needs activation"


async def test_today_follows_the_mode_of_the_miniserver(freezer):
    """The Miniserver reports Saturday's mode on Friday: today uses it."""
    freezer.move_to("2026-12-18 07:00:00+00:00")
    calendar = _calendar(_room_controller())
    await push([calendar], entries=TABLE, modes=MODES, mode=SATURDAY)
    today = dt_util.now().date()
    events = await calendar.async_get_events(
        None, dt_util.start_of_local_day(today), dt_util.start_of_local_day(today + dt.timedelta(days=1)))
    assert [e.summary for e in events] == ["Office Heating and Cooling: 22.5 °C (heating)"]


async def test_current_or_next_event(freezer):
    freezer.move_to("2026-12-18 12:00:00+00:00")
    control = make_control("Daytimer", UUID, ["value", "entriesAndDefaultValue"],
                           details={"analog": False, "text": {"on": "Open", "off": "Closed"}}, name="Gate")
    calendar = _calendar(control)
    assert calendar.event is None
    await push([calendar], entriesAndDefaultValue={"default_value": 0.0, "entries": [
        {"mode": MONDAY, "from": 450, "to": 480, "need_activate": False, "value": 0.0}]})
    event = calendar.event
    assert event.summary == "Gate: Open"
    assert dt_util.as_local(event.start).date() == dt.date(2026, 12, 21)
    assert dt_util.as_local(event.start).time() == dt.time(7, 30)


def test_day_mode_priority():
    friday = dt.date(2026, 12, 25)
    assert day_mode(friday, [], {HOLIDAY}, []) == FRIDAY
    assert day_mode(friday, [VACATION, HOLIDAY], {HOLIDAY, VACATION}, [VACATION, HOLIDAY]) == VACATION
    assert day_mode(friday, [VACATION, HOLIDAY], {HOLIDAY, VACATION}, []) == HOLIDAY
    assert day_mode(friday, [VACATION], {HOLIDAY}, [VACATION]) == FRIDAY
    assert mode_order_from_list('1:mode=5;name=\\"B\\",0:mode=9;name=\\"A\\"') == [9, 5]


async def test_schedule_calendars_are_off_by_default(hass, mock_connection, mock_entry, setup_loxone_entry):
    """Without the option only the operating mode schedule is a calendar; an
    earlier schedule calendar is removed from the entity registry."""
    from homeassistant.helpers import entity_registry as er

    mock_entry.add_to_hass(hass)
    registry = er.async_get(hass)
    stale = registry.async_get_or_create("calendar", DOMAIN, f"{IRC}/daytimer-calendar", config_entry=mock_entry)
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    calendars = hass.data["entity_components"]["calendar"].entities
    assert [e.unique_id for e in calendars] == ["TEST-SERIAL-0001-operating-mode-schedule"]
    assert registry.async_get(stale.entity_id) is None


async def test_schedule_calendars_are_set_up(hass, mock_connection, mock_entry, setup_loxone_entry):
    mock_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        mock_entry, options={**mock_entry.options, "generate_schedule_calendars": True})
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    calendars = hass.data["entity_components"]["calendar"].entities
    schedule = next(e for e in calendars if e.unique_id.endswith("-calendar"))
    assert hass.states.get(schedule.entity_id) is not None
    coordinator = next(e for e in calendars if e.unique_id.endswith("-operating-mode-schedule")).coordinator
    assert schedule._schedule is coordinator  # noqa: SLF001
    assert hass.data[DOMAIN][mock_entry.entry_id].api.forward_daytimer_weather is True



def test_calendar_option_in_the_setup_and_options_forms():
    from custom_components.loxone.config_flow import DATA_SCHEMA_OPTIONS, DATA_SCHEMA_SETUP

    for schema in (DATA_SCHEMA_SETUP, DATA_SCHEMA_OPTIONS):
        (key,) = [key for key in schema.schema if key == "generate_schedule_calendars"]
        assert key.default() is False
