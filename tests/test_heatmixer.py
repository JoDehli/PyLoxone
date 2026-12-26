"""Heatmixer against the structure file 17.3."""

from homeassistant.const import Platform

from custom_components.loxone.controls import SetupContext, build_control_entities
from tests.spec_helpers import build, loxconfig, make_control, push

UUID = "hh000000-0000-0000-ffff000000000001"
CONTROL = make_control("Heatmixer", UUID, ["tempActual", "tempTarget"], name="Floor heating mixer")


async def test_temperatures():
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    await push(list(sensors.values()), tempActual=31.5, tempTarget=33)
    assert sensors[""].native_value == 31.5
    assert sensors["target"].native_value == 33
    assert sensors[""].native_unit_of_measurement == "°C"


def test_fahrenheit_miniserver():
    cfg = {**loxconfig(CONTROL), "msInfo": {"tempUnit": 1}}
    entities = build_control_entities(Platform.SENSOR, SetupContext(None, None, None, cfg, None))
    assert {e.native_unit_of_measurement for e in entities} == {"°F"}
