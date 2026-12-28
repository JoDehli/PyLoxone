"""States that both real structure files carry and that had no entity yet.

The values follow the structure file 17.3; the shapes (which states a block
has, what ``actualEfmState`` holds) come from the anonymised real files in
``fixtures/LoxAPP3_real_shapes*.json``.
"""

import asyncio
import datetime
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from homeassistant.const import EntityCategory, Platform

from custom_components.loxone.controls.spec import LOXONE_EPOCH
from custom_components.loxone.switch import LoxoneSwitch
from tests.spec_helpers import build, make_control, push

FIXTURES = Path(__file__).parent / "fixtures"
REAL = ("LoxAPP3_real_shapes.json", "LoxAPP3_real_shapes_2.json")


def _real_controls(name: str, control_type: str) -> list[dict]:
    structure = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return [dict(c, uuidAction=uuid) for uuid, c in structure["controls"].items() if c["type"] == control_type]


@pytest.mark.parametrize("name", REAL)
def test_efm_root_nodes_name_their_state_by_uuid(name):
    # The spec calls actualEfmState the name of the state; the real files
    # carry the state's uuid. Every root node gets its sensor.
    (control,) = _real_controls(name, "EFM")
    by_uuid = {uuid: state for state, uuid in control["states"].items()}
    nodes = [n for n in control["details"]["nodes"] if n.get("actualEfmState")]
    assert nodes and all(n["actualEfmState"] in by_uuid for n in nodes)
    sensors = build(Platform.SENSOR, control).by_key()
    for node in nodes:
        state = by_uuid[node["actualEfmState"]]
        assert sensors[state.lower()].name == f"{control['name']} {node['title']}"


async def test_efm_node_with_a_state_uuid_reads_that_state():
    control = make_control("EFM", "ee000000-0000-0000-ffff000000000010", ["Ppwr", "actual0", "actual1"],
                           details={"actualFormat": "%.1f kW", "nodes": [
                               {"uuid": "n1", "title": "Grid", "actualEfmState": "s-actual1"},
                               {"uuid": "n2", "title": "Unknown", "actualEfmState": "no-such-state"}]})
    sensors = build(Platform.SENSOR, control).by_key()
    assert "actual0" not in sensors
    await push(list(sensors.values()), actual1=3.5)
    assert sensors["actual1"].native_value == 3.5
    assert sensors["actual1"].name == "EFM Grid"


@pytest.mark.parametrize("name", REAL)
def test_meter_period_totals_are_sensors_disabled_by_default(name):
    for control in _real_controls(name, "Meter"):
        sensors = {s.uuidAction: s for s in build(Platform.SENSOR, control)}
        for state in ("totalDay", "totalWeek", "totalMonth", "totalYear",
                      "totalNegDay", "totalNegWeek", "totalNegMonth", "totalNegYear"):
            uuid = control["states"].get(state)
            if uuid is None:
                continue
            assert sensors[uuid].entity_registry_enabled_default is False
        if control["details"].get("type") == "unidirectional":
            assert "totalNegDay" not in control["states"]
        for state in ("actual", "total"):
            assert sensors[control["states"][state]].entity_registry_enabled_default is True


def _switch(states):
    switch = LoxoneSwitch({"uuidAction": "sw-1", "name": "Switch", "type": "Switch", "room": "", "cat": "",
                           "states": states, "details": {}})
    switch.schedule_update_ha_state = lambda: None
    switch.async_schedule_update_ha_state = lambda: None
    return switch


def test_switch_locked_on_is_an_attribute():
    switch = _switch({"active": "s-active", "lockedOn": "s-lockedOn"})
    assert "locked_on" not in switch.extra_state_attributes
    asyncio.run(switch.event_handler(SimpleNamespace(data={"s-lockedOn": 1.0, "s-active": 1.0})))
    assert switch.extra_state_attributes["locked_on"] is True
    assert switch.is_on
    asyncio.run(switch.event_handler(SimpleNamespace(data={"s-lockedOn": 0.0})))
    assert switch.extra_state_attributes["locked_on"] is False


def test_switch_without_locked_on_has_no_attribute():
    switch = _switch({"active": "s-active"})
    asyncio.run(switch.event_handler(SimpleNamespace(data={"s-active": 1.0})))
    assert "locked_on" not in switch.extra_state_attributes


async def test_switch_locked_on_is_a_diagnostic_binary_sensor():
    control = make_control("Switch", "sw000000-0000-0000-ffff000000000001", ["active", "lockedOn"])
    sensors = build(Platform.BINARY_SENSOR, control).by_key()
    locked = sensors["locked-on"]
    assert locked.entity_category == EntityCategory.DIAGNOSTIC
    assert locked.name == "Switch Locked on"
    await push([locked], lockedOn=1)
    assert locked.is_on is True
    await push([locked], lockedOn=0)
    assert locked.is_on is False


def test_switch_without_locked_on_has_no_binary_sensor():
    control = make_control("Switch", "sw000000-0000-0000-ffff000000000002", ["active"])
    assert build(Platform.BINARY_SENSOR, control).by_key() == {}


VENTILATION_STATES = ["speed", "ventReason", "controlInfo", "mode", "presence"]


async def test_ventilation_control_info():
    control = make_control("Ventilation", "ve000000-0000-0000-ffff000000000001", VENTILATION_STATES,
                           details={"hasPresence": False})
    info = build(Platform.SENSOR, control).by_key()["control_info"]
    assert info.options == ["ok", "error", "warning", "info"]
    await push([info], controlInfo=json.dumps({
        "level": 1, "title": "Error", "desc": "Ventilation left offline", "link": "https://example.com/help",
        "action": {"name": "Acknowledge", "cmd": "cancelAlarm"}}))
    assert info.native_value == "error"
    assert info.extra_state_attributes["title"] == "Error"
    assert info.extra_state_attributes["description"] == "Ventilation left offline"
    assert info.extra_state_attributes["link"] == "https://example.com/help"
    assert info.extra_state_attributes["action"] == "Acknowledge"
    await push([info], controlInfo='{"level": 0, "desc": ""}')
    assert info.native_value == "ok"
    assert info.extra_state_attributes["title"] is None
    await push([info], controlInfo="not json")
    assert info.native_value is None


STEAK_STATES = ["temperatureYellow", "temperatureGreen", "sensorAlarms", "timerAlarm", "deviceState"]


async def test_steak_thermo_alarm_events():
    control = make_control("SteakThermo", "st000000-0000-0000-ffff000000000001", STEAK_STATES)
    sensors = build(Platform.SENSOR, control).by_key()
    alarms, timer = sensors["sensor-alarms"], sensors["timer-alarm-at"]
    seconds = 563_000_000
    at = LOXONE_EPOCH + datetime.timedelta(seconds=seconds)
    await push([alarms, timer], sensorAlarms=json.dumps([
        {"text": "Target temperature reached", "time": seconds, "ringing": True},
        {"text": "Target temperature reached", "time": seconds - 60, "ringing": False}]),
        timerAlarm=json.dumps({"text": "Timer started", "time": seconds, "ringing": True}))
    assert alarms.native_value == 1
    listed = alarms.extra_state_attributes["alarms"]
    assert [a["ringing"] for a in listed] == [True, False]
    assert datetime.datetime.fromisoformat(listed[0]["time"]) == at
    assert timer.native_value == at
    assert timer.extra_state_attributes["text"] == "Timer started"
    assert timer.extra_state_attributes["ringing"] is True
    await push([alarms, timer], sensorAlarms="[]", timerAlarm='{"text": "", "time": 0, "ringing": false}')
    assert alarms.native_value == 0
    assert timer.native_value is None
