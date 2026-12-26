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


async def test_climate_controller_us_stage_outdoor_and_service_mode():
    control = make_control("ClimateControllerUS", UUID, ["stage", "outdoorTempInfo", "outdoorTempMode", "thresholdH",
                                                         "thresholdC", "serviceMode", "mode"],
                           details={"connectedInputs": 0})
    sensors = {e.unique_id.removeprefix(f"{UUID}-"): e for e in build(Platform.SENSOR, control)
               if hasattr(e, "control")}
    await push(sensors.values(), stage=2, outdoorTempInfo=1, outdoorTempMode=3, thresholdH=20, thresholdC=30)
    assert sensors["stage"].native_value == "second_stage"
    assert sensors["outdoor-temp-info"].native_value == "ok"
    assert sensors["outdoor-temp-mode"].native_value == "current"
    assert sensors["threshold-heat"].native_value == 20
    assert sensors["threshold-cool"].native_value == 30
    selects = build(Platform.SELECT, control)
    service = next(e for e in selects if e.unique_id.endswith("-service-mode"))
    await service.async_select_option("Fan on")
    assert selects.sent == ["setServiceMode/4"]


# --- AudioZoneV2 --------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [(0, "00:00"), (8 * 3600 + 30 * 60, "08:30"), ("22:15", "22:15"), (-5, None), (None, None)],
)
def test_presence_simulation_time(raw, expected):
    assert alarm_media.presence_time(raw) == expected


def test_presence_simulation_time_as_loxone_time():
    moment = dt.datetime(2026, 12, 24, 18, 0, tzinfo=UTC)
    result = alarm_media.presence_time(_seconds_2009(moment))
    assert dt.datetime.fromisoformat(result) == moment


# --- Ventilation, SpotPriceOptimizer, Hourcounter, Remote ---------------------


async def test_ventilation_override_until():
    control = make_control("Ventilation", UUID, ["overwriteUntil"])
    sensors = build(Platform.SENSOR, control).by_key()
    await push([sensors["overwrite_until"]], overwriteUntil=1_800_000_000)
    assert sensors["overwrite_until"].native_value == dt.datetime.fromtimestamp(1_800_000_000, UTC)
    await push([sensors["overwrite_until"]], overwriteUntil=0)
    assert sensors["overwrite_until"].native_value is None


async def test_spot_price_forecast_time_and_hourcounter_unit():
    spot = build(Platform.SENSOR, make_control("SpotPriceOptimizer", UUID, ["forecastsTimestamp"])).by_key()
    moment = dt.datetime(2026, 12, 26, 13, 0, tzinfo=UTC)
    await push(spot.values(), forecastsTimestamp=_seconds_2009(moment))
    assert spot["forecasts-time"].native_value == moment
    counter = build(Platform.SENSOR, make_control("Hourcounter", UUID, ["stateUnit"])).by_key()
    await push(counter.values(), stateUnit=2)
    assert counter["state-unit"].native_value == "hours"


async def test_remote_timeout_attribute():
    (remote,) = build(Platform.REMOTE, make_control("Remote", UUID, ["mode", "active", "timeout"]))
    await push([remote], timeout=1500, mode=0)
    assert remote._extra_attributes()["timeout_ms"] == 1500


# --- IRoomController (v1) -----------------------------------------------------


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


async def test_alarm_clock_nightlight_settings():
    control = make_control("AlarmClock", UUID, ["deviceSettings", "deviceState"], details={"hasNightLight": True})
    numbers = build(Platform.NUMBER, control)
    switches = build(Platform.SWITCH, control)
    settings = json.dumps({"beepUsed": True, "brightInactive": 10, "brightActive": 90})
    await push([*numbers, *switches], deviceSettings=settings)
    n = numbers.by_key()
    assert n["nightlight-brightness-inactive"].native_value == 10
    assert n["nightlight-brightness-active"].native_value == 90
    beep = switches.by_key()["nightlight-beep"]
    assert beep.is_on is True
    await beep.async_turn_off()
    await n["nightlight-brightness-active"].async_set_native_value(50)
    assert switches.sent == ["setBeepOn/0"]
    assert numbers.sent == ["setBrightnessActive/50"]


def test_alarm_clock_without_nightlight_or_wired_brightness():
    plain = make_control("AlarmClock", UUID, ["deviceSettings"])
    assert "nightlight-beep" not in build(Platform.SWITCH, plain).by_key()
    wired = make_control("AlarmClock", UUID, ["deviceSettings"],
                         details={"hasNightLight": True, "brightActiveConnected": True})
    keys = build(Platform.NUMBER, wired).by_key()
    assert "nightlight-brightness-inactive" in keys and "nightlight-brightness-active" not in keys


# --- SteakThermo --------------------------------------------------------------

STEAK_STATES = ["sensorInfo", "targetYellow", "targetGreen", "availableControls", "activeControl",
                "currentTemperatures", "temperatureYellow", "temperatureGreen"]
SENSOR_INFO = json.dumps([{"name": "Brisket", "connected": True, "target": 85},
                          {"name": "Meat", "connected": False, "target": 100}])


async def test_steak_thermo_sensor_settings():
    control = make_control("SteakThermo", UUID, STEAK_STATES)
    numbers, texts = build(Platform.NUMBER, control), build(Platform.TEXT, control)
    binaries = build(Platform.BINARY_SENSOR, control).by_key()
    await push([*numbers, *texts, *binaries.values()], sensorInfo=SENSOR_INFO, targetYellow=85, targetGreen=100)
    yellow = numbers.by_key()["yellow-target-set"]
    assert yellow.native_value == 85
    await yellow.async_set_native_value(90)
    green_name = texts.by_key()["green-name"]
    assert green_name.native_value == "Meat"
    await green_name.async_set_value("Chicken")
    assert numbers.sent == ["setSensor/0/90/Brisket"]
    assert texts.sent == ["setSensor/1/100/Chicken"]
    with pytest.raises(ServiceValidationError):
        await green_name.async_set_value("a/b")
    assert binaries["yellow-connected"].is_on is True
    assert binaries["green-connected"].is_on is False


async def test_steak_thermo_active_control_and_temperatures():
    control = make_control("SteakThermo", UUID, STEAK_STATES)
    selects = build(Platform.SELECT, control)
    (select,) = selects
    assert select.available is False  # no options yet
    controls = json.dumps([{"name": "Kitchen", "uuid": "a"}, {"name": "Garden", "uuid": "b"}])
    await push(selects, availableControls=controls, activeControl=1)
    assert select.options == ["Kitchen", "Garden"]
    assert select.current_option == "Garden"
    await select.async_select_option("Kitchen")
    assert selects.sent == ["setActive/0"]
    temperatures = build(Platform.SENSOR, control).by_key()["temperatures"]
    assert temperatures.entity_registry_enabled_default is False
    await push([temperatures], currentTemperatures="[82, 148.5]")
    assert temperatures.native_value == "82, 148.5"


# --- PulseAt ------------------------------------------------------------------


async def test_pulse_at_time_one_time_pulse_and_type():
    control = make_control("PulseAt", UUID, ["startTime", "oneTimePulseDate", "type", "pulseDuration"])
    (start,) = build(Platform.TIME, control)
    sent: list[str] = []
    start.send = sent.append
    start.async_write_ha_state = lambda: None
    await push([start], startTime=8 * 3600 + 15 * 60)
    assert start.native_value == dt.time(8, 15)
    await start.async_set_value(dt.time(6, 30))
    (one_time,) = build(Platform.DATETIME, control)
    one_time.send = sent.append
    future = dt.datetime.now(UTC).replace(microsecond=0) + dt.timedelta(days=1)
    await one_time.async_set_value(future)
    with pytest.raises(ServiceValidationError):
        await one_time.async_set_value(future - dt.timedelta(days=2))
    numbers = build(Platform.NUMBER, control)
    await numbers.by_key()["type"].async_set_native_value(2)
    assert sent == ["setTime/23400", f"setOneTimePulse/{_seconds_2009(future)}"]
    assert numbers.sent == ["setType/2"]


# --- AC control ---------------------------------------------------------------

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


async def test_irrigation_zone_durations():
    control = make_control("Irrigation", UUID, ["zones", "currentZone"])
    numbers = build(Platform.NUMBER, control)
    assert len(numbers) == 8
    zones = json.dumps([{"id": 0, "name": "Lawn", "duration": 600},
                        {"id": 1, "name": "Beds", "duration": 300, "setByLogic": True}])
    await push(numbers, zones=zones)
    by_key = numbers.by_key()
    first, second, third = by_key["zone-1-duration"], by_key["zone-2-duration"], by_key["zone-3-duration"]
    assert first.available and first.native_value == 600
    assert first._extra_attributes()["zone_name"] == "Lawn"
    assert not second.available  # set by logic
    assert not third.available  # no such zone
    await first.async_set_native_value(900)
    assert numbers.sent == ["setDuration/0=900"]


async def test_touch_display_background_colour():
    control = make_control("TouchDisplayController", UUID, ["backgroundColor"])
    texts = build(Platform.TEXT, control)
    (colour,) = texts
    await push(texts, backgroundColor="#3a4e56")
    assert colour.native_value == "#3a4e56"
    await colour.async_set_value("#3a4e56")
    assert texts.sent == ["setBackgroundColor/#3A4E56"]


async def test_pool_controller_reset_and_child_lock():
    buttons = build(Platform.BUTTON, make_control("PoolController", UUID, ["error", "delayTime"]))
    keys = buttons.by_key()
    for key in ("reset", "child-lock-on", "child-lock-off"):
        await keys[key].async_press()
    assert buttons.sent[-3:] == ["reset", "disable/1", "disable/0"]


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

LOADS = json.dumps([{"id": 1, "name": "Boiler", "uuid": "load-boiler", "prio": 1},
                    {"id": 2, "name": "Car", "uuid": "load-car", "prio": 2}])


async def test_energy_manager_load_actions():
    from custom_components.loxone.controls.energy_manager2 import ACTIONS

    sensors = build(Platform.SENSOR, make_control("EnergyManager2", UUID, ["loads"]))
    loads = sensors.by_key()["loads"]
    await push([loads], loads=LOADS)
    loads.set_load("Car", "activate")
    loads.set_load("load-boiler", "automatic")
    loads.set_load_order(**vol.Schema(ACTIONS["set_energy_manager_load_order"][0])({"loads": ["Car", "1"]}))
    assert sensors.sent == ["load-car/activate", "load-boiler/automatic", "order/load-car,load-boiler"]
    with pytest.raises(ServiceValidationError):
        loads.set_load_order(["Car"])  # every load once
    with pytest.raises(ServiceValidationError):
        loads.set_load("Pool", "activate")
