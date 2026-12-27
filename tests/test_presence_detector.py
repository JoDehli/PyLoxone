"""PresenceDetector against the structure file 17.3: all its states."""

import datetime as dt

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "pd000000-0000-0000-ffff000000000002"
STATES = ["active", "activeSince", "locked", "infoText", "time"]


def _detector(details=None):
    return make_control("PresenceDetector", UUID, STATES, details=details or {"maxEntries": 40},
                        name="Hallway presence")


async def test_all_states_are_shown():
    control = _detector()
    binary = build(Platform.BINARY_SENSOR, control).by_key()
    sensors = build(Platform.SENSOR, control).by_key()
    built_numbers = build(Platform.NUMBER, control)
    numbers = built_numbers.by_key()
    main = next(e for e in binary.values() if e.unique_id == UUID)
    assert main.device_class == BinarySensorDeviceClass.MOTION
    assert main.extra_state_attributes["max_entries"] == 40
    assert set(sensors) == {"active-since", "info-text"}
    await push([*binary.values(), *sensors.values(), *numbers.values()],
               active=1, activeSince=86400, locked=1, infoText="Locked by the alarm system", time=300)
    assert main.is_on is True
    assert binary["locked"].is_on is True
    assert sensors["active-since"].native_value == dt.datetime(2009, 1, 2, tzinfo=dt.UTC)
    assert sensors["info-text"].native_value == "Locked by the alarm system"
    assert numbers["time"].native_value == 300
    await numbers["time"].async_set_native_value(600)
    assert built_numbers.sent == ["time/600"]


async def test_active_until_and_locked_until_are_timestamps():
    # Not in the structure file 17.3; both real structure files carry them.
    control = make_control("PresenceDetector", UUID, [*STATES, "activeUntil", "lockedUntil"], details={})
    sensors = build(Platform.SENSOR, control).by_key()
    assert {"active-until", "locked-until"} <= set(sensors)
    assert sensors["active-until"].device_class == SensorDeviceClass.TIMESTAMP
    await push(list(sensors.values()), activeUntil=86400 + 300, lockedUntil=2 * 86400)
    assert sensors["active-until"].native_value == dt.datetime(2009, 1, 2, 0, 5, tzinfo=dt.UTC)
    assert sensors["locked-until"].native_value == dt.datetime(2009, 1, 3, tzinfo=dt.UTC)
    await push(list(sensors.values()), activeUntil=0, lockedUntil=0)
    assert sensors["active-until"].native_value is None
    assert sensors["locked-until"].native_value is None


def test_overrun_time_set_by_the_logic_is_read_only():
    control = _detector({"parameterConnections": 1})
    assert "time" not in build(Platform.NUMBER, control).by_key()
    assert "time" in build(Platform.SENSOR, control).by_key()
    main = next(e for e in build(Platform.BINARY_SENSOR, control) if e.unique_id == UUID)
    assert "max_entries" not in main.extra_state_attributes
