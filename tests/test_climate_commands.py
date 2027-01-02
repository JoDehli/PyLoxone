"""Climate commands and states against the Loxone structure file spec."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from homeassistant.exceptions import ServiceValidationError

from custom_components.loxone.climate import (AUTO_OPERATING_MODES, ActiveMode,
                                              ActiveState, HVACMode,
                                              LoxoneRoomController,
                                              LoxoneRoomControllerV2,
                                              OperatingMode)
from custom_components.loxone.const import (IRC_SETPOINT_COMFORT_OFFSET,
                                            IRC_SETPOINT_MANUAL_OVERRIDE,
                                            PRESET_SCHEDULE)


def _room_controller_v2(sent: list, operating_mode, active_mode, **state_values):
    rc = LoxoneRoomControllerV2.__new__(LoxoneRoomControllerV2)
    rc.hass = SimpleNamespace(
        bus=SimpleNamespace(fire=lambda domain, data: sent.append(data["value"]))
    )
    rc.uuidAction = "rc-uuid"
    rc.operating_mode = operating_mode
    rc.active_state = ActiveState(mode=active_mode, value=0)
    rc._range_possible = False
    rc._states = {name: f"uuid-{name}" for name in state_values}
    rc._state_attr_values = {f"uuid-{name}": v for name, v in state_values.items()}
    rc.schedule_update_ha_state = lambda: None
    return rc


def test_irc_v2_schedule_preset_without_override_switches_to_automatic():
    """Bug: the fallback sent 'setOperationMode/0' - a typo, this command
    does not exist in the spec, so the Miniserver ignores it and the
    "Schedule" preset silently did nothing.

    Spec (Intelligent Room Controller v2): `setOperatingMode/{opMode}`,
    0 = automatic, heating and cooling allowed."""
    sent: list = []
    rc = _room_controller_v2(
        sent, OperatingMode.AUTO_HEAT_COOL, ActiveMode.COMFORT, overrideReason=0
    )
    rc._modeList = [{"id": "stop", "name": PRESET_SCHEDULE}]

    rc.set_preset_mode(PRESET_SCHEDULE)

    assert sent == ["setOperatingMode/0"]


def test_irc_v2_schedule_preset_while_overridden_stops_override():
    sent: list = []
    rc = _room_controller_v2(
        sent, OperatingMode.AUTO_HEAT_COOL, ActiveMode.COMFORT, overrideReason=3
    )
    rc._modeList = [{"id": "stop", "name": PRESET_SCHEDULE}]

    rc.set_preset_mode(PRESET_SCHEDULE)

    assert sent == ["stopOverride"]


@pytest.mark.parametrize("override_reason", [0, 3])
@pytest.mark.parametrize(
    "operating_mode",
    [
        OperatingMode.MANUAL_HEAT_COOL,
        OperatingMode.MANUAL_HEAT,
        OperatingMode.MANUAL_COOL,
    ],
)
def test_irc_v2_schedule_preset_in_manual_mode_switches_to_automatic(
    operating_mode, override_reason
):
    """Like the Loxone app: stopOverride would leave the controller manual."""
    sent: list = []
    rc = _room_controller_v2(
        sent, operating_mode, ActiveMode.COMFORT, overrideReason=override_reason
    )
    rc._modeList = [{"id": "stop", "name": PRESET_SCHEDULE}]

    rc.set_preset_mode(PRESET_SCHEDULE)

    assert sent == ["setOperatingMode/0"]


@pytest.mark.parametrize("operating_mode", list(OperatingMode))
def test_irc_v2_preset_list_does_not_change_with_an_override(operating_mode):
    """Issue #704: every short override changed the capabilities of the entity."""
    lists = []
    for override_reason in (0, 3, 0):
        rc = _room_controller_v2(
            [], operating_mode, ActiveMode.COMFORT, overrideReason=override_reason
        )
        rc._modeList = [
            {"id": 1, "name": "Comfort"},
            {"id": "stop", "name": PRESET_SCHEDULE},
        ]
        lists.append(rc.preset_modes)

    assert lists == [["Comfort", PRESET_SCHEDULE]] * 3


@pytest.mark.parametrize(
    ("states", "requested", "command"),
    [
        # Issue #544: comfort 24 °C, 24.5 °C requested. The absolute value
        # sent before ended up as a target of 24 + 24.5 = 48.5 °C.
        (
            {"comfortTemperature": 24.0, "comfortTemperatureOffset": 0, "tempTarget": 24.0},
            24.5,
            "setComfortModeTemp/0.5",
        ),
        # Same temperature again: the offset stays 0 (was 48.0 °C).
        (
            {"comfortTemperature": 24.0, "comfortTemperatureOffset": 0, "tempTarget": 24.0},
            24.0,
            "setComfortModeTemp/0.0",
        ),
        # An offset that is already adopted is replaced, not added twice.
        (
            {"comfortTemperature": 24.0, "comfortTemperatureOffset": 0.5, "tempTarget": 24.5},
            23.0,
            "setComfortModeTemp/-1.0",
        ),
        # Economy: the target is below the comfort temperature.
        (
            {"comfortTemperature": 22.0, "comfortTemperatureOffset": 0, "tempTarget": 19.0},
            20.0,
            "setComfortModeTemp/1.0",
        ),
        # No offset state (yet): counts as 0.
        ({"comfortTemperature": 21.0, "tempTarget": 21.0}, 22.0, "setComfortModeTemp/1.0"),
        # No target state yet: the comfort temperature is the reference.
        ({"comfortTemperature": 21.0}, 22.0, "setComfortModeTemp/1.0"),
    ],
)
def test_comfort_mode_temp_is_the_comfort_temperature_offset(states, requested, command):
    """The Miniserver takes the argument of setComfortModeTemp as the new
    comfortTemperatureOffset (issue #544), not as an absolute temperature."""
    sent: list = []
    rc = _room_controller_v2(sent, OperatingMode.AUTO_HEAT, ActiveMode.COMFORT, **states)
    rc.set_temperature(temperature=requested)
    assert sent == [command]


def test_comfort_mode_temp_is_not_sent_without_a_reference():
    sent: list = []
    rc = _room_controller_v2(sent, OperatingMode.AUTO_HEAT, ActiveMode.COMFORT)
    rc.set_temperature(temperature=22.0)
    assert sent == []


def _room_controller_v1(sent: list, details=None, **state_values):
    rc = LoxoneRoomController.__new__(LoxoneRoomController)
    rc.hass = SimpleNamespace(
        bus=SimpleNamespace(fire=lambda domain, data: sent.append(data["value"]))
    )
    rc.uuidAction = "irc-uuid"
    rc._attr_name = "Room"
    rc.details = details or {}
    rc._stateAttribUuids = {name: f"uuid-{name}" for name in state_values}
    rc._stateAttribValues = {f"uuid-{name}": v for name, v in state_values.items()}
    rc.schedule_update_ha_state = lambda: None
    return rc


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        (0, HVACMode.AUTO),
        (1, HVACMode.AUTO),  # automatic, currently heating
        (2, HVACMode.AUTO),  # automatic, currently cooling
        (3, HVACMode.HEAT),
        (4, HVACMode.COOL),  # was shown as OFF
        (5, HVACMode.HEAT),  # manual heating, was shown as OFF
        (6, HVACMode.COOL),  # manual cooling, was shown as OFF
    ],
)
def test_irc_mode_states(mode, expected):
    assert _room_controller_v1([], mode=mode, serviceMode=0).hvac_mode == expected


def test_irc_service_mode_heating_cooling_off_is_off():
    assert _room_controller_v1([], mode=3, serviceMode=1).hvac_mode == HVACMode.OFF


@pytest.mark.parametrize(
    ("hvac_mode", "command"),
    [(HVACMode.AUTO, "mode/0"), (HVACMode.HEAT, "mode/3"), (HVACMode.COOL, "mode/4")],
)
def test_irc_set_mode_uses_the_mode_command(hvac_mode, command):
    sent: list = []
    _room_controller_v1(sent, mode=0, serviceMode=0).set_hvac_mode(hvac_mode)
    assert sent == [command]


def test_irc_off_switches_heating_and_cooling_off():
    """There is no "off" mode; mode 4 would be automatic cooling."""
    sent: list = []
    _room_controller_v1(sent, mode=3, serviceMode=0).set_hvac_mode(HVACMode.OFF)
    assert sent == ["service/1"]


def test_irc_leaving_off_ends_the_service_mode():
    sent: list = []
    _room_controller_v1(sent, mode=3, serviceMode=1).set_hvac_mode(HVACMode.HEAT)
    assert sent == ["service/0", "mode/3"]


def test_irc_settemp_uses_cooling_index_in_cooling_modes():
    sent: list = []
    rc = _room_controller_v1(sent, mode=4, currHeatTempIx=1, currCoolTempIx=2)
    rc.set_temperature(temperature=24.0)
    assert sent == ["settemp/2/24.0"]


def test_irc_hvac_modes_respect_restricted_to_mode():
    assert HVACMode.COOL not in _room_controller_v1([], {"restrictedToMode": 2}).hvac_modes
    assert HVACMode.HEAT not in _room_controller_v1([], {"restrictedToMode": 1}).hvac_modes
    assert HVACMode.HEAT_COOL not in _room_controller_v1([]).hvac_modes


@pytest.mark.parametrize(
    "states",
    [
        {},  # nothing received yet
        {"comfortTemperature": 21.0},  # offsets missing
        {"absentMinOffset": 2.0, "absentMaxOffset": 2.0},  # no comfortTemperatureCool (< 12.1)
    ],
)
def test_economy_range_with_missing_states_is_unknown(states):
    rc = _room_controller_v2([], OperatingMode.AUTO_HEAT_COOL, ActiveMode.ECONOMY, **states)
    assert rc.native_target_temperature_high is None
    assert rc.native_target_temperature_low is None


def test_economy_range_from_comfort_and_offsets():
    rc = _room_controller_v2(
        [],
        OperatingMode.AUTO_HEAT_COOL,
        ActiveMode.ECONOMY,
        comfortTemperature=21.0,
        comfortTemperatureCool=24.0,
        absentMinOffset=2.0,
        absentMaxOffset=3.0,
    )
    assert rc.native_target_temperature_low == 19.0
    assert rc.native_target_temperature_high == 27.0


@pytest.mark.parametrize(
    ("format_str", "expected"),
    [("%.1f°F", "°F"), ("%.1f°C", "°C"), ("%.1f", "°C"), (None, "°C")],
)
def test_ac_control_temperature_unit(format_str, expected):
    from custom_components.loxone.climate import LoxoneAcControl, UnitOfTemperature

    ac = LoxoneAcControl.__new__(LoxoneAcControl)
    ac.details = {} if format_str is None else {"format": format_str}
    unit = UnitOfTemperature.FAHRENHEIT if expected == "°F" else UnitOfTemperature.CELSIUS
    assert ac.native_temperature_unit == unit


@pytest.mark.parametrize(
    "kwargs, commands",
    [
        ({"target_temp_low": 8.0}, ["setecoplusmintemperature/8.0"]),
        ({"target_temp_high": 35.0}, ["setecoplusmaxtemperature/35.0"]),
        (
            {"target_temp_low": 8.0, "target_temp_high": 35.0},
            ["setecoplusmaxtemperature/35.0", "setecoplusmintemperature/8.0"],
        ),
        # Unchanged values are compared with the protection temperatures,
        # not with the comfort temperatures.
        ({"target_temp_low": 5.0, "target_temp_high": 92.0}, []),
        ({"target_temp_low": 21.0, "target_temp_high": 24.0},
         ["setecoplusmaxtemperature/24.0", "setecoplusmintemperature/21.0"]),
    ],
)
def test_irc_v2_building_protection_range_uses_the_undocumented_commands(kwargs, commands):
    """setecoplus{min,max}temperature: not in the structure file, accepted by the Miniserver."""
    sent: list = []
    rc = _room_controller_v2(
        sent,
        OperatingMode.AUTO_HEAT_COOL,
        ActiveMode.BUILDING_PROTECT,
        comfortTemperature=21.0,
        comfortTemperatureCool=24.0,
        frostProtectTemperature=5.0,
        heatProtectTemperature=92.0,
    )
    rc._range_possible = True

    rc.set_temperature(**kwargs)

    assert sent == commands


def test_irc_v2_demand_event_without_value_does_not_raise():
    sent: list = []
    rc = _room_controller_v2(sent, OperatingMode.AUTO_HEAT_COOL, ActiveMode.COMFORT)

    rc.climate_handler(SimpleNamespace(data={"uuid": "rc-uuid"}))

    assert rc._demand == 0


def test_irc_v2_demand_event_stores_the_value():
    sent: list = []
    rc = _room_controller_v2(sent, OperatingMode.AUTO_HEAT_COOL, ActiveMode.COMFORT)

    rc.climate_handler(SimpleNamespace(data={"uuid": "rc-uuid", "value": 1}))

    assert rc._demand == 1



# --- option "manual override" (irc_setpoint_mode) ----------------------------
# Structure file (IRoomControllerV2): ``override/{modeId}/[until]/[temp]``,
# modeId 3 = manual, ``until`` in seconds since 2009. With this option a
# single target temperature in an automatic operating mode starts the manual
# override timer ("fixed setpoint"), as voice bridges such as 1Home do,
# instead of adjusting the comfort temperature.

NOW = datetime(2026, 11, 25, 14, 0, 0, tzinfo=timezone.utc)


def _until(hours):
    end = datetime(2026, 11, 25, 14, 0, 0) + timedelta(hours=hours)
    return int((end - datetime(2009, 1, 1)).total_seconds())


@pytest.fixture
def fixed_now(monkeypatch):
    from custom_components.loxone import climate

    monkeypatch.setattr(climate.dt_util, "utcnow", lambda: NOW)
    # Local time in Europe/Berlin (UTC+1) is one hour ahead of UTC; the
    # override end must still be based on UTC.
    monkeypatch.setattr(
        climate.dt_util, "now", lambda: NOW.astimezone(timezone(timedelta(hours=1)))
    )


def _override_rc(sent, operating_mode, active_mode, hours=4, **states):
    rc = _room_controller_v2(sent, operating_mode, active_mode, **states)
    rc._setpoint_mode = IRC_SETPOINT_MANUAL_OVERRIDE
    rc._override_hours = hours
    return rc


@pytest.mark.parametrize(
    "operating_mode",
    [OperatingMode.AUTO_HEAT, OperatingMode.AUTO_COOL, OperatingMode.AUTO_HEAT_COOL],
)
@pytest.mark.parametrize("active_mode", [ActiveMode.COMFORT, ActiveMode.ECONOMY])
def test_manual_override_option_starts_the_override_timer(
    fixed_now, operating_mode, active_mode
):
    sent: list = []
    rc = _override_rc(
        sent, operating_mode, active_mode, comfortTemperature=21.0, tempTarget=21.0
    )
    rc.set_temperature(temperature=22.0)
    assert sent == [f"override/3/{_until(4)}/22.0"]


def test_manual_override_option_replaces_a_running_override(fixed_now):
    """activeMode 3 in an automatic operating mode is a running override (as
    1Home leaves it): a new temperature replaces the override instead of
    changing the manual temperature parameter."""
    sent: list = []
    rc = _override_rc(sent, OperatingMode.AUTO_HEAT_COOL, ActiveMode.MANUAL, overrideReason=3)
    rc.set_temperature(temperature=20.5)
    assert sent == [f"override/3/{_until(4)}/20.5"]


@pytest.mark.parametrize("hours", [0.5, 1.5, 24])
def test_manual_override_option_sends_the_configured_end(fixed_now, hours):
    sent: list = []
    rc = _override_rc(sent, OperatingMode.AUTO_HEAT, ActiveMode.COMFORT, hours=hours)
    rc.set_temperature(temperature=22.0)
    assert sent == [f"override/3/{_until(hours)}/22.0"]


def test_manual_override_option_always_sends_an_end_time(fixed_now):
    """The Miniserver ignores an override without an end time, so a missing
    length (e.g. an older stored 0) falls back to the default."""
    sent: list = []
    rc = _override_rc(sent, OperatingMode.AUTO_HEAT, ActiveMode.COMFORT, hours=0)
    rc.set_temperature(temperature=22.0)
    assert sent == [f"override/3/{_until(4)}/22.0"]


def test_manual_override_option_keeps_manual_operating_modes():
    """Manual operating modes keep setting the manual temperature."""
    sent: list = []
    rc = _override_rc(sent, OperatingMode.MANUAL_HEAT, ActiveMode.MANUAL)
    rc.set_temperature(temperature=22.0)
    assert sent == ["setManualTemperature/22.0"]


def test_manual_override_option_ignores_ranges():
    """Heat/cool ranges still adjust the comfort temperatures."""
    sent: list = []
    rc = _override_rc(
        sent,
        OperatingMode.AUTO_HEAT_COOL,
        ActiveMode.COMFORT,
        comfortTemperature=21.0,
        comfortTemperatureCool=24.0,
    )
    rc._range_possible = True
    rc.set_temperature(target_temp_low=22.0, target_temp_high=24.0)
    assert sent == ["setComfortTemperature/22.0"]


def test_comfort_offset_stays_the_default():
    sent: list = []
    rc = _room_controller_v2(
        sent, OperatingMode.AUTO_HEAT, ActiveMode.COMFORT,
        comfortTemperature=21.0, tempTarget=21.0,
    )
    assert rc._setpoint_mode == IRC_SETPOINT_COMFORT_OFFSET
    rc.set_temperature(temperature=22.0)
    assert sent == ["setComfortModeTemp/1.0"]


def test_manual_override_end_is_based_on_utc_not_local_time(fixed_now):
    """Regression: the Miniserver reads ``until`` as UTC. With the local clock
    one hour ahead (Europe/Berlin), the end must not move by that hour."""
    sent: list = []
    rc = _override_rc(sent, OperatingMode.AUTO_HEAT, ActiveMode.COMFORT, hours=0.5)
    rc.set_temperature(temperature=22.0)
    assert sent == [f"override/3/{_until(0.5)}/22.0"]



# --- service loxone.set_temporary_temperature --------------------------------


def _service_rc(sent, operating_mode, active_mode=ActiveMode.COMFORT, hours=4):
    rc = _override_rc(sent, operating_mode, active_mode, hours=hours)
    # The service works regardless of the "set temperature as" option.
    rc._setpoint_mode = IRC_SETPOINT_COMFORT_OFFSET
    rc.entity_id = "climate.kitchen"
    # min_temp/max_temp (5-40 °C) follow the controller's unit.
    rc.details = {"format": "%.1f°C"}
    return rc


@pytest.mark.parametrize("operating_mode", list(AUTO_OPERATING_MODES))
def test_temporary_temperature_starts_override_for_duration(fixed_now, operating_mode):
    """The Miniserver's override timer returns the controller to its
    schedule at ``until``; nothing has to run in HA at that time."""
    sent: list = []
    rc = _service_rc(sent, operating_mode)
    rc.set_temporary_temperature(23.5, timedelta(hours=1, minutes=30))
    assert sent == [f"override/3/{_until(1.5)}/23.5"]


def test_temporary_temperature_accepts_24_hours(fixed_now):
    sent: list = []
    rc = _service_rc(sent, OperatingMode.AUTO_HEAT)
    rc.set_temporary_temperature(22.0, timedelta(hours=24))
    assert sent == [f"override/3/{_until(24)}/22.0"]


def test_temporary_temperature_defaults_to_configured_length(fixed_now):
    sent: list = []
    rc = _service_rc(sent, OperatingMode.AUTO_HEAT, hours=2)
    rc.set_temporary_temperature(21.0)
    assert sent == [f"override/3/{_until(2)}/21.0"]


def test_temporary_temperature_replaces_running_override(fixed_now):
    sent: list = []
    rc = _service_rc(sent, OperatingMode.AUTO_HEAT, ActiveMode.MANUAL)
    rc.set_temporary_temperature(19.0, timedelta(minutes=20))
    assert sent == [f"override/3/{_until(20 / 60)}/19.0"]


@pytest.mark.parametrize(
    "operating_mode",
    [
        OperatingMode.OFF,
        OperatingMode.MANUAL_HEAT,
        OperatingMode.MANUAL_COOL,
        OperatingMode.MANUAL_HEAT_COOL,
    ],
)
def test_temporary_temperature_needs_an_automatic_mode(operating_mode):
    """Without a schedule there is nothing to return to."""
    sent: list = []
    rc = _service_rc(sent, operating_mode)
    with pytest.raises(ServiceValidationError):
        rc.set_temporary_temperature(22.0, timedelta(hours=1))
    assert sent == []


@pytest.mark.parametrize(
    ("temperature", "duration"),
    [
        (4.5, timedelta(hours=1)),
        (40.5, timedelta(hours=1)),
        (22.0, timedelta(seconds=30)),
        (22.0, timedelta(hours=24, minutes=1)),
    ],
)
def test_temporary_temperature_rejects_invalid_values(temperature, duration):
    sent: list = []
    rc = _service_rc(sent, OperatingMode.AUTO_HEAT)
    with pytest.raises(ServiceValidationError):
        rc.set_temporary_temperature(temperature, duration)
    assert sent == []


async def test_temporary_temperature_service_rejects_other_climates():
    from custom_components.loxone.climate import _async_set_temporary_temperature

    other = LoxoneRoomController.__new__(LoxoneRoomController)
    other.entity_id = "climate.legacy"
    call = SimpleNamespace(data={"temperature": 22.0})
    with pytest.raises(ServiceValidationError):
        await _async_set_temporary_temperature(other, call)


async def test_temporary_temperature_service_calls_the_entity(fixed_now):
    from custom_components.loxone.climate import _async_set_temporary_temperature

    sent: list = []
    rc = _service_rc(sent, OperatingMode.AUTO_HEAT)
    call = SimpleNamespace(data={"temperature": 22.0, "duration": timedelta(hours=3)})
    await _async_set_temporary_temperature(rc, call)
    assert sent == [f"override/3/{_until(3)}/22.0"]

# --- override end time from the state "overrideEntries" ----------------------
# Real value from a Miniserver (Europe/Berlin, UTC+1): one running timer
# (reason 11, end 19:22:55 UTC) and one entry without a timer (reason 13).

OVERRIDE_ENTRIES = (
    '[{"start":565296777,"end":565298575,"reason":11,"level":-1,"isTimer":true,"source":null},'
    '{"start":0,"end":0,"reason":13,"level":1,"severity":3,"isTimer":false,"source":null}]'
)


def test_override_end_is_read_from_the_running_timer():
    from custom_components.loxone.climate import override_end_from_entries

    end = override_end_from_entries(OVERRIDE_ENTRIES)
    assert end == datetime(2026, 11, 30, 19, 22, 55, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "",
        "not json",
        '{"end": 565298575}',
        '[{"start":0,"end":0,"reason":13,"isTimer":false}]',
        '[{"start":565296777,"end":565298575,"reason":11,"isTimer":false}]',
    ],
)
def test_override_end_is_none_without_a_running_timer(raw):
    from custom_components.loxone.climate import override_end_from_entries

    assert override_end_from_entries(raw) is None


def test_override_until_attribute_shows_the_end_of_the_timer():
    sent: list = []
    rc = _room_controller_v2(
        sent, OperatingMode.AUTO_HEAT_COOL, ActiveMode.MANUAL,
        overrideReason=11, overrideEntries=OVERRIDE_ENTRIES,
    )
    rc._attr_extra_state_attributes = {}
    rc._demand = 0
    until = rc.extra_state_attributes["override_until"]
    assert datetime.fromisoformat(until) == datetime(2026, 11, 30, 19, 22, 55, tzinfo=timezone.utc)


def test_override_until_attribute_is_none_without_override():
    sent: list = []
    rc = _room_controller_v2(
        sent, OperatingMode.AUTO_HEAT_COOL, ActiveMode.COMFORT,
        overrideReason=0, overrideEntries="[]",
    )
    rc._attr_extra_state_attributes = {}
    rc._demand = 0
    assert rc.extra_state_attributes["override_until"] is None


@pytest.mark.parametrize("active_mode", [ActiveMode.COMFORT, ActiveMode.ECONOMY])
def test_single_target_controller_in_heat_cool_mode_shows_its_target(active_mode):
    """A heating-only controller reports operating mode 0 (automatic heating
    and cooling) but has no range: its target is tempTarget, not unknown."""
    rc = _room_controller_v2([], OperatingMode.AUTO_HEAT_COOL, active_mode, tempTarget=21.5)
    assert rc.native_target_temperature == 21.5


def test_range_controller_in_heat_cool_mode_keeps_its_range():
    rc = _room_controller_v2(
        [], OperatingMode.AUTO_HEAT_COOL, ActiveMode.COMFORT,
        tempTarget=21.5, comfortTemperature=21.0, comfortTemperatureCool=24.0,
    )
    rc._range_possible = True
    assert rc.native_target_temperature is None
    assert rc.native_target_temperature_low == 21.0
    assert rc.native_target_temperature_high == 24.0


def _attributes_of(**states):
    """extra_state_attributes of a controller built without __init__."""
    controller = _room_controller_v2([], operating_mode=0, active_mode=1, **states)
    controller._attr_extra_state_attributes = {}
    controller._demand = 0
    return controller.extra_state_attributes


def test_irc_v2_temperature_settings_are_attributes():
    attrs = _attributes_of(
        comfortTemperature=22.0,
        comfortTemperatureCool=31.5,
        absentMinOffset=0.5,
        absentMaxOffset=0.0,
        frostProtectTemperature=5.0,
        heatProtectTemperature=92.0,
    )
    assert attrs["comfort_temperature"] == 22.0
    assert attrs["comfort_temperature_cool"] == 31.5
    assert attrs["absent_min_offset"] == 0.5
    assert attrs["absent_max_offset"] == 0.0
    assert attrs["frost_protect_temperature"] == 5.0
    assert attrs["heat_protect_temperature"] == 92.0


def test_irc_v2_missing_temperature_settings_are_left_out():
    attrs = _attributes_of(comfortTemperature=22.0)
    assert attrs["comfort_temperature"] == 22.0
    assert "comfort_temperature_cool" not in attrs
    assert "frost_protect_temperature" not in attrs


def _hass_with_unit(unit):
    return SimpleNamespace(config=SimpleNamespace(units=SimpleNamespace(temperature_unit=unit)))


@pytest.mark.parametrize(
    ("format_str", "ha_unit", "expected"),
    [
        # A bare degree sign is what room controllers on a °F Miniserver send.
        ("%.1f°", "°F", "°F"),
        ("%.1f°", "°C", "°C"),
        ("%.1f", "°F", "°F"),
        (None, "°F", "°F"),
        # An explicit unit in the format string wins over HA's unit system.
        ("%.1f°F", "°C", "°F"),
        ("%.1f°C", "°F", "°C"),
    ],
)
@pytest.mark.parametrize("cls_name", ["LoxoneRoomController", "LoxoneRoomControllerV2", "LoxoneAcControl"])
def test_bare_degree_format_uses_ha_unit_system(cls_name, format_str, ha_unit, expected):
    from custom_components.loxone import climate

    entity = getattr(climate, cls_name).__new__(getattr(climate, cls_name))
    entity.hass = _hass_with_unit(ha_unit)
    entity.details = {} if format_str is None else {"format": format_str}
    assert entity.native_temperature_unit == expected


@pytest.mark.parametrize(
    ("cls_name", "limits_c", "limits_f"),
    [
        ("LoxoneRoomController", (7.0, 35.0), (44.6, 95.0)),
        ("LoxoneRoomControllerV2", (5.0, 40.0), (41.0, 104.0)),
    ],
)
def test_room_controller_limits_follow_the_unit(cls_name, limits_c, limits_f):
    """The limits are defined in °C; on a °F controller a 70 °F setpoint must be allowed."""
    from custom_components.loxone import climate

    for fmt, (low, high) in (("%.1f°C", limits_c), ("%.1f°F", limits_f)):
        entity = getattr(climate, cls_name).__new__(getattr(climate, cls_name))
        entity.hass = _hass_with_unit("°C")
        entity.details = {"format": fmt}
        assert entity.min_temp == pytest.approx(low)
        assert entity.max_temp == pytest.approx(high)


@pytest.mark.parametrize(
    ("format_str", "ha_unit", "expected"),
    [("%.1f°", "°F", "°F"), ("%.1f°", "°C", "°C"), ("%.1f°F", "°C", "°F"), (None, "°F", "°F")],
)
def test_irc_v2_comfort_temperature_sensor_unit(format_str, ha_unit, expected):
    """Was hardcoded to °C, so a 70 °F comfort temperature read as 70 °C."""
    from custom_components.loxone.sensor import LoxoneRoomControllerTemperatureSensor

    sensor = LoxoneRoomControllerTemperatureSensor(
        name="Room Comfort Temperature",
        uuid="uuid-comfort",
        device_info=None,
        parent_uuid="rc-uuid",
        format_str=format_str,
    )
    sensor.hass = _hass_with_unit(ha_unit)
    assert sensor.native_unit_of_measurement == expected


@pytest.mark.parametrize(
    ("format_str", "ms_temp_unit", "ha_unit", "expected"),
    [
        # msInfo.tempUnit beats HA's unit system for a bare degree sign...
        ("%.1f°", 1, "°C", "°F"),
        ("%.1f°", 0, "°F", "°C"),
        (None, 1, "°C", "°F"),
        # ...but an explicit unit in the format string still wins.
        ("%.1f°C", 1, "°F", "°C"),
        ("%.1f°F", 0, "°C", "°F"),
        # Unknown value: fall back to HA's unit system.
        ("%.1f°", 7, "°F", "°F"),
    ],
)
@pytest.mark.parametrize("cls_name", ["LoxoneRoomController", "LoxoneRoomControllerV2", "LoxoneAcControl"])
def test_miniserver_temp_unit_is_used_for_bare_degree(cls_name, format_str, ms_temp_unit, ha_unit, expected):
    from custom_components.loxone import climate

    entity = getattr(climate, cls_name).__new__(getattr(climate, cls_name))
    entity.hass = _hass_with_unit(ha_unit)
    entity.ms_temp_unit = ms_temp_unit
    entity.details = {} if format_str is None else {"format": format_str}
    assert entity.native_temperature_unit == expected


def test_irc_v2_comfort_temperature_sensor_uses_miniserver_unit():
    from custom_components.loxone.sensor import LoxoneRoomControllerTemperatureSensor

    sensor = LoxoneRoomControllerTemperatureSensor(
        name="Room Comfort Temperature",
        uuid="uuid-comfort",
        device_info=None,
        parent_uuid="rc-uuid",
        format_str="%.1f°",
        ms_temp_unit=1,
    )
    sensor.hass = _hass_with_unit("°C")
    assert sensor.native_unit_of_measurement == "°F"


@pytest.mark.parametrize(("ms_info", "expected"), [({"tempUnit": 1}, 1), ({"tempUnit": 0}, 0), ({}, None)])
def test_miniserver_temp_unit(ms_info, expected):
    from custom_components.loxone.miniserver import MiniServer

    ms = MiniServer(None, {"msInfo": ms_info}, None)
    assert ms.temp_unit == expected
