"""All sub-entities of a Ventilation block (structure file 17.3)."""

from types import SimpleNamespace

import pytest
from homeassistant.const import Platform

from custom_components.loxone.controls import SetupContext, build_control_entities

STATES = ["ventReason", "temperatureSupport", "activeTimerProfile", "stoppedBy", "overwriteUntil", "controlInfo",
          "speed", "mode", "presenceMin", "presenceMax", "absenceMin", "absenceMax", "humidityIndoor", "presence",
          "frostTemp", "humidityMax", "airQualityMax", "airQualityIndoor", "temperatureIndoor",
          "temperatureOutdoor", "temperatureTarget"]


def _build(details, n):
    uuid = f"0f000000-0000-0000-ffff00000000000{n}"
    control = {"name": "Living ventilation", "type": "Ventilation", "uuidAction": uuid, "room": "", "cat": "",
               "details": details, "states": {s: f"{uuid}-{s}" for s in STATES}}
    loxconfig = {"controls": {uuid: control}, "rooms": {}, "cats": {}, "msInfo": {"tempUnit": 0}}
    ctx = SetupContext(None, None, SimpleNamespace(temp_unit=0), loxconfig, None)
    return {platform: {e.name for e in build_control_entities(platform, ctx)}
            for platform in (Platform.FAN, Platform.BINARY_SENSOR, Platform.SENSOR, Platform.NUMBER, Platform.BUTTON)}


# The 17.3 structure: humidity flag "hasIndorHumidity", no "hasAirQuality".
SPEC_DETAILS = {"hasPresence": True, "hasIndorHumidity": True, "hasAbsenceMin": False, "hasAbsenceMax": False,
                "hasPresenceMin": True, "hasPresenceMax": False, "hasHumidityMax": False,
                "modes": [{"name": "Heat exchanger", "id": 2}, {"name": "Exhaust", "id": 1}], "type": 0}


def test_every_sub_entity_of_a_17_3_structure():
    entities = _build(SPEC_DETAILS, 1)
    assert entities[Platform.FAN] == {"Living ventilation"}
    assert entities[Platform.BINARY_SENSOR] == {"Living ventilation - Presence"}
    assert entities[Platform.SENSOR] == {
        "Living ventilation - Humidity", "Living ventilation - Air Quality", "Living ventilation - Temperature",
        "Living ventilation Indoor temperature", "Living ventilation Target temperature",
        "Living ventilation Speed", "Living ventilation Ventilation reason", "Living ventilation Override until",
        "Living ventilation Temperature support", "Living ventilation Maximum humidity",
        "Living ventilation Maximum air quality", "Living ventilation Frost protection temperature",
        "Living ventilation Stopped by", "Living ventilation Control info",
        # Connected to logic: shown, not settable.
        "Living ventilation Minimum speed with presence",
    }
    assert entities[Platform.NUMBER] == {
        "Living ventilation Maximum speed with presence", "Living ventilation Minimum speed without presence",
        "Living ventilation Maximum speed without presence",
    }
    assert entities[Platform.BUTTON] == {"Living ventilation Acknowledge filter change"}


@pytest.mark.parametrize(("details", "missing"), [
    ({"hasPresence": False, "hasIndoorHumidity": False, "hasAirQuality": False},
     {"Living ventilation - Presence", "Living ventilation - Humidity", "Living ventilation - Air Quality"}),
    ({"hasPresence": True, "hasIndorHumidity": False}, {"Living ventilation - Humidity"}),
])
def test_flags_that_switch_sub_entities_off(details, missing):
    entities = _build(details, 2 if "hasAirQuality" in details else 3)
    names = entities[Platform.BINARY_SENSOR] | entities[Platform.SENSOR]
    assert not names & missing
    assert "Living ventilation Indoor temperature" in names
