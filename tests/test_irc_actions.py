"""Actions of the room controller V2: the commands match what the Loxone web
interface sends (captured on a Miniserver)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
import voluptuous as vol
from homeassistant.exceptions import ServiceValidationError
from test_climate_commands import _room_controller_v2

from custom_components.loxone.climate import ActiveMode, OperatingMode
from custom_components.loxone.irc_actions import (ACTIONS, async_handle_action)

# 2026-11-25 14:00 UTC; the Miniserver counts seconds since 2009-01-01 UTC.
UNTIL = datetime(2026, 11, 25, 15, 0, 0, tzinfo=timezone.utc)
UNTIL_SECONDS = int((UNTIL.replace(tzinfo=None) - datetime(2009, 1, 1)).total_seconds())


def _rc(sent, operating=OperatingMode.AUTO_HEAT, active=ActiveMode.COMFORT, **states):
    rc = _room_controller_v2(sent, operating, active, **states)
    rc.entity_id = "climate.room"
    # min_temp and max_temp come from the Miniserver's temperature unit (Celsius here).
    rc.details = {"format": "%.1f°C"}
    return rc


@pytest.mark.parametrize(("mode", "number"), [("eco", 0), ("comfort", 1), ("building_protection", 2)])
def test_temperature_mode(mode, number):
    sent: list = []
    _rc(sent).set_temperature_mode(mode, UNTIL)
    assert sent == [f"override/{number}/{UNTIL_SECONDS}/NaN"]


def test_end_time_counts_from_utc_not_local_time():
    sent: list = []
    local = UNTIL.astimezone(timezone(timedelta(hours=1)))
    _rc(sent).set_temperature_mode("eco", local)
    assert sent == [f"override/0/{UNTIL_SECONDS}/NaN"]


@pytest.mark.parametrize(
    "operating",
    [OperatingMode.OFF, OperatingMode.MANUAL_HEAT, OperatingMode.MANUAL_COOL, OperatingMode.MANUAL_HEAT_COOL],
)
def test_temperature_mode_needs_an_automatic_mode(operating):
    sent: list = []
    with pytest.raises(ServiceValidationError):
        _rc(sent, operating).set_temperature_mode("eco", UNTIL)
    assert sent == []


# --- end of the running override ---------------------------------------------

ENTRIES = '[{"start":1,"end":2,"reason":11,"level":-1,"isTimer":true,"source":null}]'


def test_override_end_of_a_temperature_mode():
    sent: list = []
    _rc(sent, active=ActiveMode.ECONOMY, overrideEntries=ENTRIES, activeMode=0).set_override_end(UNTIL)
    assert sent == [f"override/0/{UNTIL_SECONDS}/NaN"]


def test_override_end_of_a_fixed_setpoint_keeps_its_temperature():
    sent: list = []
    # 22.5 heating and cooling: round(22.5*10)*256 + 16 + 32 + 64
    code = 225 * 256 + 112
    _rc(sent, overrideEntries=ENTRIES, activeMode=code).set_override_end(UNTIL)
    assert sent == [f"override/{code}/{UNTIL_SECONDS}/22.500000"]


def test_override_end_of_a_manual_override_keeps_the_target():
    sent: list = []
    _rc(sent, active=ActiveMode.MANUAL, overrideEntries=ENTRIES, activeMode=3, tempTarget=21.0).set_override_end(UNTIL)
    assert sent == [f"override/3/{UNTIL_SECONDS}/21.000000"]


def test_override_end_without_a_running_override():
    sent: list = []
    with pytest.raises(ServiceValidationError):
        _rc(sent, overrideEntries="[]", activeMode=1).set_override_end(UNTIL)
    assert sent == []


# --- fixed setpoint ----------------------------------------------------------


@pytest.mark.parametrize(
    ("operating", "flags"),
    [
        (OperatingMode.AUTO_HEAT_COOL, 16 + 32 + 64),
        (OperatingMode.AUTO_HEAT, 16 + 32),
        (OperatingMode.AUTO_COOL, 16 + 64),
    ],
)
def test_fixed_setpoint_with_end_time(operating, flags):
    sent: list = []
    _rc(sent, operating).set_fixed_setpoint(22.5, UNTIL)
    assert sent == [f"override/{225 * 256 + flags}/{UNTIL_SECONDS}/22.500000"]


@pytest.mark.parametrize(
    ("operating", "manual"),
    [
        (OperatingMode.AUTO_HEAT_COOL, 3),
        (OperatingMode.AUTO_HEAT, 4),
        (OperatingMode.AUTO_COOL, 5),
    ],
)
def test_unlimited_fixed_setpoint_switches_to_the_manual_mode(operating, manual):
    sent: list = []
    _rc(sent, operating).set_fixed_setpoint(21.0)
    assert sent == [f"setOperatingMode/{manual}", "setManualTemperature/21.000000"]


def test_unlimited_fixed_setpoint_in_a_manual_mode_only_sets_the_temperature():
    sent: list = []
    _rc(sent, OperatingMode.MANUAL_HEAT).set_fixed_setpoint(21.0)
    assert sent == ["setManualTemperature/21.000000"]


def test_fixed_setpoint_with_end_time_needs_an_automatic_mode():
    sent: list = []
    with pytest.raises(ServiceValidationError):
        _rc(sent, OperatingMode.MANUAL_HEAT).set_fixed_setpoint(21.0, UNTIL)
    assert sent == []


@pytest.mark.parametrize("temperature", [4.5, 40.5])
def test_fixed_setpoint_outside_the_limits(temperature):
    sent: list = []
    with pytest.raises(ServiceValidationError):
        _rc(sent).set_fixed_setpoint(temperature)
    assert sent == []


def test_fixed_setpoint_when_off():
    sent: list = []
    with pytest.raises(ServiceValidationError):
        _rc(sent, OperatingMode.OFF).set_fixed_setpoint(21.0)
    assert sent == []


# --- schedule, steps, stored temperatures ------------------------------------


@pytest.mark.parametrize("operating", [OperatingMode.AUTO_HEAT_COOL, OperatingMode.AUTO_HEAT, OperatingMode.AUTO_COOL])
def test_return_to_schedule_from_an_automatic_mode_stops_the_override(operating):
    sent: list = []
    _rc(sent, operating).return_to_schedule()
    assert sent == ["stopOverride"]


@pytest.mark.parametrize(
    "operating", [OperatingMode.MANUAL_HEAT_COOL, OperatingMode.MANUAL_HEAT, OperatingMode.MANUAL_COOL]
)
def test_return_to_schedule_from_a_manual_mode_switches_to_automatic(operating):
    sent: list = []
    _rc(sent, operating).return_to_schedule()
    assert sent == ["setOperatingMode/0"]


@pytest.mark.parametrize(("step", "command"), [(0.5, "increasetemperature/0.500000"), (-0.5, "decreasetemperature/0.500000")])
def test_step_temperature(step, command):
    sent: list = []
    _rc(sent).step_temperature(step)
    assert sent == [command]


def test_step_temperature_rejects_zero_and_off():
    sent: list = []
    with pytest.raises(ServiceValidationError):
        _rc(sent).step_temperature(0)
    with pytest.raises(ServiceValidationError):
        _rc(sent, OperatingMode.OFF).step_temperature(0.5)
    assert sent == []


@pytest.mark.parametrize(
    ("setting", "command"),
    [
        ("comfort_heating", "setComfortTemperature"),
        ("comfort_cooling", "setComfortTemperatureCool"),
        ("eco_heating_offset", "setAbsentMinTemperature"),
        ("eco_cooling_offset", "setAbsentMaxTemperature"),
        ("frost_protection", "setecoplusmintemperature"),
        ("heat_protection", "setecoplusmaxtemperature"),
        ("shading_cooling", "setshadingtemperaturecool"),
        ("shading_heating", "setshadingtemperatureheat"),
        ("comfort_tolerance", "setComfortTolerance"),
    ],
)
def test_temperature_settings(setting, command):
    sent: list = []
    _rc(sent).set_temperature_setting(setting, 2.5)
    assert sent == [f"{command}/2.500000"]


@pytest.mark.parametrize("setting", ["eco_heating_offset", "eco_cooling_offset"])
def test_eco_offset_is_at_least_half_a_degree(setting):
    sent: list = []
    with pytest.raises(ServiceValidationError):
        _rc(sent).set_temperature_setting(setting, 0.0)
    assert sent == []
    _rc(sent).set_temperature_setting(setting, 0.5)
    assert len(sent) == 1


# --- schema and handler ------------------------------------------------------


def test_the_end_time_must_be_in_the_future():
    schema = vol.Schema(ACTIONS["set_temperature_mode"][0])
    schema({"mode": "eco", "until": datetime.now(timezone.utc) + timedelta(hours=1)})
    with pytest.raises(vol.Invalid):
        schema({"mode": "eco", "until": datetime.now(timezone.utc) - timedelta(minutes=1)})


def test_schema_rejects_unknown_values():
    with pytest.raises(vol.Invalid):
        vol.Schema(ACTIONS["set_temperature_setting"][0])({"setting": "unknown", "value": 1})
    with pytest.raises(vol.Invalid):
        vol.Schema(ACTIONS["step_temperature"][0])({"step": 50})


async def test_handler_calls_the_method_with_the_fields():
    sent: list = []
    rc = _rc(sent)
    call = SimpleNamespace(data={"entity_id": ["climate.room"], "setting": "frost_protection", "value": 6.0})
    await async_handle_action(rc, call, method="set_temperature_setting", fields=["setting", "value"])
    assert sent == ["setecoplusmintemperature/6.000000"]


async def test_handler_rejects_other_climates():
    other = SimpleNamespace(entity_id="climate.legacy")
    with pytest.raises(ServiceValidationError):
        await async_handle_action(other, SimpleNamespace(data={}), method="return_to_schedule", fields=[])


@pytest.mark.parametrize(("mode", "number"), [("auto", 0), ("heating", 1), ("cooling", 2), ("off", -1)])
def test_operating_mode(mode, number):
    sent: list = []
    _rc(sent).set_operating_mode(mode)
    assert sent == [f"setOperatingMode/{number}"]


def test_operating_mode_rejects_unknown_values():
    with pytest.raises(vol.Invalid):
        vol.Schema(ACTIONS["set_operating_mode"][0])({"mode": "manual"})


@pytest.mark.parametrize("value", [0.4, 3.1])
def test_comfort_tolerance_is_limited(value):
    sent: list = []
    with pytest.raises(ServiceValidationError):
        _rc(sent).set_temperature_setting("comfort_tolerance", value)
    assert sent == []


def test_activate_presence_schedule():
    sent: list = []
    _rc(sent).activate_presence_schedule()
    assert sent == ["activatePresenceSchedule"]
