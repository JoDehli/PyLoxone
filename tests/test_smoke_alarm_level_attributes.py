"""SmokeAlarm: level and causes as attributes (structure file 17.3)."""

from types import SimpleNamespace

import pytest
from homeassistant.const import Platform

from custom_components.loxone.binary_sensor import smoke_alarm_causes
from custom_components.loxone.controls import SetupContext, build_control_entities


def _alarm():
    uuid = "sl000000-0000-0000-ffff000000000001"
    control = {"name": "Kitchen smoke", "type": "SmokeAlarm", "uuidAction": uuid, "room": "", "cat": "",
               "details": {}, "states": {"level": "s-level", "alarmCause": "s-cause"}}
    ctx = SetupContext(None, None, None, {"controls": {uuid: control}, "rooms": {}, "cats": {}}, None)
    (sensor,) = build_control_entities(Platform.BINARY_SENSOR, ctx)
    sensor.async_schedule_update_ha_state = lambda *a, **k: None
    return sensor


@pytest.mark.parametrize(("value", "causes"), [(0, []), (1, ["smoke"]), (6, ["water", "temperature"]),
                                               (8.0, ["arc_fault"]), ("x", None)])
def test_causes(value, causes):
    assert smoke_alarm_causes(value) == causes


async def test_pre_alarm_and_main_alarm_are_told_apart():
    sensor = _alarm()
    await sensor.event_handler(SimpleNamespace(data={"s-level": 1, "s-cause": 1}))
    assert sensor.is_on is True
    assert sensor.extra_state_attributes["alarm_level"] == "pre_alarm"
    assert sensor.extra_state_attributes["alarm_causes"] == ["smoke"]
    await sensor.event_handler(SimpleNamespace(data={"s-level": 2}))
    assert sensor.extra_state_attributes["alarm_level"] == "main_alarm"
    await sensor.event_handler(SimpleNamespace(data={"s-level": 0, "s-cause": 0}))
    assert sensor.is_on is False
    assert sensor.extra_state_attributes["alarm_level"] == "none"
    assert sensor.extra_state_attributes["alarm_causes"] == []
