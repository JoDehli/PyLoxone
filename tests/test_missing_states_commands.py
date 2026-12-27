"""States and commands of the structure file (17.3) that had no entity yet.

One block per control type; the commands are the ones the spec gives.
"""

from __future__ import annotations

import datetime as dt
import json
from types import SimpleNamespace

import pytest
import voluptuous as vol
from homeassistant.const import Platform
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from custom_components.loxone.controls import alarm_media, jalousie
from custom_components.loxone.controls.spec import LOXONE_EPOCH
from tests.spec_helpers import build, make_control, push

UUID = "0f000000-0000-0000-ffff00000000abcd"
UTC = dt.UTC


def _seconds_2009(moment: dt.datetime) -> int:
    return int((moment - LOXONE_EPOCH).total_seconds())


# --- Alarm --------------------------------------------------------------------


async def test_alarm_next_level_start_time_and_motion():
    control = make_control("Alarm", UUID, ["armed", "nextLevel", "nextLevelAt", "nextLevelDelayTotal",
                                           "startTime", "disabledMove", "level"])
    sensors = build(Platform.SENSOR, control)
    switches = build(Platform.SWITCH, control)
    start = dt.datetime(2026, 12, 1, 20, 0, tzinfo=UTC)
    await push([*sensors, *switches], nextLevel=2, nextLevelAt=1_800_000_000, nextLevelDelayTotal=30,
               startTime=_seconds_2009(start), disabledMove=1)
    by_key = sensors.by_key()
    assert by_key["next-level"].native_value == "acoustic"
    assert by_key["next-level-at"].native_value == dt.datetime.fromtimestamp(1_800_000_000, UTC)
    assert by_key["next-level-delay-total"].native_value == 30
    assert by_key["start-time"].native_value == start
    (motion,) = switches
    assert motion.is_on is False  # disabledMove 1: motion detection off
    await motion.async_turn_on()
    await motion.async_turn_off()
    assert switches.sent == ["dismv/1", "dismv/0"]


# --- Gate ---------------------------------------------------------------------


async def test_gate_prevent_states_and_force_commands():
    control = make_control("Gate", UUID, ["position", "active", "preventOpen", "preventClose"])
    binaries = build(Platform.BINARY_SENSOR, control)
    await push(binaries, preventOpen=1, preventClose=0)
    assert binaries.by_key()["prevent-open"].is_on is True
    assert binaries.by_key()["prevent-close"].is_on is False
    buttons = build(Platform.BUTTON, control)
    for button in buttons:
        await button.async_press()
    assert buttons.sent == ["forceOpen", "forceClose", "PartiallyOpen"]


# --- Jalousie -----------------------------------------------------------------

JALOUSIE_STATES = ["position", "shadePosition", "adjustingEndPos", "mode", "learningStep", "hasEndposition"]


async def test_jalousie_config_mode_sensors_are_disabled_diagnostics():
    control = make_control("Jalousie", UUID, JALOUSIE_STATES, details={"animation": 0})
    sensors = build(Platform.SENSOR, control).by_key()
    for key in ("end-position-outputs", "config-mode", "learning-step", "has-end-position"):
        assert sensors[key].entity_registry_enabled_default is False
    await push(sensors.values(), adjustingEndPos=2, learningStep=3)
    assert sensors["end-position-outputs"].native_value == "up"
    assert sensors["learning-step"].native_value == 3


async def test_jalousie_end_position_adjustment(monkeypatch):
    monkeypatch.setattr(jalousie, "REPEAT", 0.001)
    control = make_control("Jalousie", UUID, JALOUSIE_STATES, details={"animation": 0})
    switches = build(Platform.SWITCH, control).by_key()
    mode, up, down = switches["end-position-adjustment"], switches["end-position-up"], switches["end-position-down"]
    sent: list[str] = []
    mode.send = sent.append
    tasks = []
    hass = SimpleNamespace(async_create_background_task=lambda coro, name: tasks.append(coro) or _Done())
    for entity in (mode, up, down):
        entity.hass = hass
    assert mode.entity_registry_enabled_default is False
    with pytest.raises(HomeAssistantError):
        await up.async_turn_on()  # the mode is off
    await mode.async_turn_on()
    assert mode.is_on and up.available
    await up.async_turn_on()
    assert up.is_on and not down.is_on
    await down.async_turn_on()
    await up.async_turn_off()
    await mode.async_turn_off()
    for coro in tasks:
        coro.close()
    assert sent == ["setAdjustingEndPos/1", "endPosAdjustment/2", "endPosAdjustment/3", "endPosAdjustment/1",
                    "endPosAdjustment/0", "setAdjustingEndPos/0"]
    assert not mode.is_on and not up.available


class _Done:
    def done(self):
        return True

    def cancel(self):
        return None


def test_set_position_and_tilt_sends_one_command():
    from custom_components.loxone.cover import LoxoneJalousie

    cover = LoxoneJalousie.__new__(LoxoneJalousie)
    cover.uuidAction = UUID
    fired = []
    cover.hass = SimpleNamespace(bus=SimpleNamespace(fire=lambda domain, data: fired.append(data["value"])))
    cover.set_position_and_tilt(position=100, tilt_position=25)
    assert fired == ["manualPosBlind/0/75"]


# --- ClimateControllerUS ------------------------------------------------------


async def test_ventilation_override_until():
    control = make_control("Ventilation", UUID, ["overwriteUntil"])
    sensors = build(Platform.SENSOR, control).by_key()
    await push([sensors["overwrite_until"]], overwriteUntil=1_800_000_000)
    assert sensors["overwrite_until"].native_value == dt.datetime.fromtimestamp(1_800_000_000, UTC)
    await push([sensors["overwrite_until"]], overwriteUntil=0)
    assert sensors["overwrite_until"].native_value is None


def test_room_controller_v1_attributes():
    from custom_components.loxone.climate import LoxoneRoomController

    rc = LoxoneRoomController.__new__(LoxoneRoomController)
    rc._attr_extra_state_attributes = {}
    rc._stateAttribUuids = {"manualMode": "m", "overrideTotal": "o", "error": "e", "stop": "s", "temperatures": "t"}
    rc._stateAttribValues = {"m": 3, "o": 600, "e": 0, "s": 1, "t": "[21, 18]"}
    attributes = rc.extra_state_attributes
    assert attributes["manual_mode"] == "timer"
    assert attributes["override_total"] == 600
    assert attributes["outputs_stopped"] == 1
    assert attributes["temperatures"] == "[21, 18]"


# --- AlarmClock ---------------------------------------------------------------


AC_STATES = ["status", "mode", "fan", "ventMode", "fanspeeds", "airflows", "pauseUntil", "pauseReason", "pauseTime",
             "Override", "settings", "defaultFan", "silentMode", "temperature", "targetTemperature"]
FAN_SPEEDS = json.dumps([{"id": 1, "name": "Auto"}, {"id": 2, "name": "Low"}, {"id": 3, "name": "High"}])
AIRFLOWS = json.dumps([{"id": 1, "name": "Auto"}, {"id": 2, "name": "Swing"}])
SETTINGS = json.dumps({"SilentMode": 1, "DefaultAirflow": 0, "DefaultFanspeed": 3, "DefaultTargetTemp": -1,
                       "AutomaticModeFanspeed": 1})


@pytest.mark.parametrize("control_type", ["AcControl", "ACControl"])
async def test_ac_control_states(control_type):
    control = make_control(control_type, UUID, AC_STATES, details={"format": "%.1f°C"})
    sensors = build(Platform.SENSOR, control).by_key()
    await push(sensors.values(), pauseUntil=-1, pauseReason=0x02 | 0x08, pauseTime=600,
               Override=json.dumps({"mode": 2, "fanspeed": 3, "airflow": 0, "target": 22, "until": 1_800_000_000}))
    assert sensors["pause-until"].native_value is None
    assert sensors["pause-reason"].native_value == "door_window, silent_mode"
    assert sensors["override-until"].native_value == dt.datetime.fromtimestamp(1_800_000_000, UTC)
    assert sensors["override-until"]._extra_attributes()["target"] == 22
    buttons = build(Platform.BUTTON, control)
    for button in buttons:
        await button.async_press()
    assert buttons.sent == ["toggle", "cancelpause", "setoverride/0"]
    from custom_components.loxone.controls import INDEX

    assert (Platform.CLIMATE, control_type) in INDEX


async def test_ac_control_settings():
    control = make_control("ACControl", UUID, AC_STATES)
    selects = build(Platform.SELECT, control)
    numbers = build(Platform.NUMBER, control)
    await push([*selects, *numbers], settings=SETTINGS, fanspeeds=FAN_SPEEDS, airflows=AIRFLOWS)
    s = selects.by_key()
    assert s["default-fan-speed"].current_option == "High"
    assert s["default-airflow"].current_option == "Retain last value"
    assert s["default-airflow"].options == ["Retain last value", "Auto", "Swing"]
    await s["default-airflow"].async_select_option("Swing")
    await s["automatic-fan-speed"].async_select_option("Low")
    n = numbers.by_key()
    assert n["default-target"].native_value == -1
    await n["default-target"].async_set_native_value(21.5)
    await n["silent-mode-setting"].async_set_native_value(0)
    assert selects.sent == ["setdefaultairflow/2", "SetAutomaticModeFanSpeed/2"]
    assert numbers.sent == ["setdefaulttargettemp/21.5", "setsilentmode/0"]


def test_ac_control_actions():
    from custom_components.loxone.climate import AC_ACTIONS, LoxoneAcControl

    ac = LoxoneAcControl.__new__(LoxoneAcControl)
    ac.uuidAction = UUID
    fired = []
    ac.hass = SimpleNamespace(bus=SimpleNamespace(fire=lambda domain, data: fired.append(data["value"])))
    ac.start_pause(duration=1800)
    ac.set_override(**vol.Schema(AC_ACTIONS["ac_set_override"][0])({"duration": 3600, "fan_speed": 2,
                                                                     "temperature": 23.5}))
    ac.rename(kind="airflow", id=2, name="Swing")
    assert fired == ["startpause/1800", "setoverride/3600/0/2/0/23.5", "setairflowname/2/Swing"]
    with pytest.raises(vol.Invalid):
        vol.Schema(AC_ACTIONS["ac_rename"][0])({"kind": "mode", "id": 1, "name": "a/b"})


# --- Irrigation, TouchDisplayController, PoolController, PresenceDetector ----


async def test_presence_detector_presence_for_a_duration():
    control = make_control("PresenceDetector", "0f000000-0000-0000-ffff00000000abce", ["active", "time"])
    numbers = build(Platform.NUMBER, control)
    duration = numbers.by_key()["presence-duration"]
    assert duration.native_value == 300
    await duration.async_set_native_value(900)
    buttons = build(Platform.BUTTON, control)
    for button in buttons:
        await button.async_press()
    assert buttons.sent == ["presence/900", "deactivate/900"]


# --- EnergyManager2 -----------------------------------------------------------

