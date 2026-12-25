"""Types and values of the Ventilation fan and the presence detectors
against the structure file 17.3 ("Ventilation", "PresenceDetector") and
Home Assistant's device classes."""

from __future__ import annotations

from types import SimpleNamespace

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.const import Platform

from custom_components.loxone.controls import SetupContext, build_control_entities
from custom_components.loxone.fan import LoxoneVentilation, ventilation_modes
from tests.device_info import field

MODES = [{"name": "Heat exchanger", "id": 2}, {"name": "Exhaust", "id": 1}, {"name": "Supply air", "id": 0}]
STATES = {"speed": "s-speed", "mode": "s-mode", "activeTimerProfile": "s-timer", "presence": "s-presence",
          "temperatureOutdoor": "s-outdoor"}


def _structure(*controls, temp_unit=0):
    return SetupContext(
        hass=None,
        config_entry=SimpleNamespace(options={}, data={}, entry_id="e"),
        miniserver=SimpleNamespace(temp_unit=temp_unit),
        loxconfig={"controls": {c["uuidAction"]: c for c in controls}, "rooms": {}, "cats": {}},
        async_add_entities=lambda *a, **k: None,
    )


def _ventilation(uuid="ve000000-0000-0000-ffff000000000001", modes=MODES):
    details = {"hasPresence": True, "hasIndoorHumidity": False, "hasAirQuality": False}
    if modes is not None:
        details["modes"] = modes
    return {"name": "Hall ventilation", "type": "Ventilation", "uuidAction": uuid, "room": "", "cat": "",
            "details": details, "states": dict(STATES)}


class _Fan:
    """A Ventilation fan with recorded commands and pushed state values."""

    def __init__(self, control):
        (self.entity,) = build_control_entities(Platform.FAN, _structure(control))
        self.sent = []
        self.entity.hass = SimpleNamespace(bus=SimpleNamespace(fire=lambda _e, data: self.sent.append(data["value"])))

    def push(self, **values):
        self.entity._stateAttribValues.update({STATES[k]: v for k, v in values.items()})


def test_fan_reports_the_loxone_type():
    fan = _Fan(_ventilation()).entity
    assert isinstance(fan, LoxoneVentilation)
    assert fan.extra_state_attributes["device_type"] == "Ventilation"
    assert field(fan.device_info, "model") == "Ventilation"


def test_modes_come_from_the_structure_file():
    assert ventilation_modes({"modes": MODES}) == {2: "Heat exchanger", 1: "Exhaust", 0: "Supply air"}
    assert ventilation_modes({"modes": [{"id": "x"}, "bad", {"name": "", "id": 3}]}) == {}
    fan = _Fan(_ventilation("ve000000-0000-0000-ffff000000000002"))
    assert fan.entity.preset_modes == ["Automatic", "Heat exchanger", "Exhaust", "Supply air"]
    fan.push(mode=1, activeTimerProfile=-1, speed=40)
    assert fan.entity.preset_mode == "Exhaust"
    fan.push(activeTimerProfile=-2)
    assert fan.entity.preset_mode == "Automatic"


def test_commands_are_set_timer_as_in_the_structure_file():
    fan = _Fan(_ventilation("ve000000-0000-0000-ffff000000000003"))
    fan.push(mode=2, activeTimerProfile=-1, speed=40)
    fan.entity.set_preset_mode("Exhaust")
    fan.entity.set_percentage(70)
    fan.entity.set_preset_mode("Automatic")
    assert fan.sent == ["setTimer/3600/40/1/-1", "setTimer/3600/70/2/-1", "setTimer/0"]
    fan.sent.clear()
    import asyncio

    asyncio.run(fan.entity.async_turn_off())
    assert fan.sent == ["setTimer/3600/0/2/-1"]
    assert not any(command.startswith("setMode") for command in fan.sent)


def test_structure_without_modes_keeps_the_old_profiles():
    fan = _Fan(_ventilation("ve000000-0000-0000-ffff000000000004", modes=None))
    assert fan.entity.preset_modes == ["Low", "Medium", "High", "Auto", "Away"]


def test_ventilation_presence_is_presence():
    control = _ventilation("ve000000-0000-0000-ffff000000000005")
    (presence,) = build_control_entities(Platform.BINARY_SENSOR, _structure(control))
    assert presence.device_class == BinarySensorDeviceClass.PRESENCE


def test_ventilation_outdoor_temperature_follows_the_miniserver_unit():
    def outdoor(control, **kwargs):
        # The ventilation has more sensors (speed, ...); this test is about the outdoor temperature.
        sensors = build_control_entities(Platform.SENSOR, _structure(control, **kwargs))
        return next(s for s in sensors if s.name.endswith("- Temperature"))

    celsius = outdoor(_ventilation("ve000000-0000-0000-ffff000000000006"))
    assert celsius.native_unit_of_measurement == "°C"
    fahrenheit = outdoor(_ventilation("ve000000-0000-0000-ffff000000000007"), temp_unit=1)
    assert fahrenheit.native_unit_of_measurement == "°F"


def test_presence_detector_is_presence_with_its_own_model():
    control = {"name": "Hallway presence", "type": "PresenceDetector", "uuidAction": "pd000000-0000-0000-ffff000000000001",
               "room": "", "cat": "", "details": {}, "states": {"active": "s-active", "time": "s-time"}}
    (sensor,) = build_control_entities(Platform.BINARY_SENSOR, _structure(control))
    assert sensor.device_class == BinarySensorDeviceClass.PRESENCE
    assert field(sensor.device_info, "model") == "PresenceDetector"
