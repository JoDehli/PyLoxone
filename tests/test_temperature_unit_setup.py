"""The temperature unit of room controllers, from the setup through the registry.

A Miniserver set to Fahrenheit sends a bare degree sign in the format string of
its room controllers (``%.1f °``). The unit then comes from ``msInfo.tempUnit``,
which the control factories in ``controls/hvac.py`` hand to the entities.
"""

from __future__ import annotations

from homeassistant.components.climate import DATA_COMPONENT
from homeassistant.const import UnitOfTemperature

ROOM_CONTROLLER = "climate.bedroom_bedroom_controller"
AC_CONTROL = "climate.hall_ac_hallway"
COMFORT_SENSOR = "sensor.bedroom_bedroom_controller_comfort_temperature"


async def test_a_fahrenheit_miniserver_gives_fahrenheit_entities(
    hass, loxapp3, monkeypatch, mock_connection, mock_entry, setup_loxone_entry
):
    monkeypatch.setitem(loxapp3["msInfo"], "tempUnit", 1)
    await setup_loxone_entry(mock_entry)

    climates = hass.data[DATA_COMPONENT]
    assert climates.get_entity(ROOM_CONTROLLER).temperature_unit == UnitOfTemperature.FAHRENHEIT
    assert climates.get_entity(AC_CONTROL).temperature_unit == UnitOfTemperature.FAHRENHEIT
    # Home Assistant shows the state in its own unit system; the native unit is on the entity.
    sensor = hass.data["sensor"].get_entity(COMFORT_SENSOR)
    assert sensor.native_unit_of_measurement == UnitOfTemperature.FAHRENHEIT


async def test_a_celsius_miniserver_stays_in_celsius(
    hass, loxapp3, monkeypatch, mock_connection, mock_entry, setup_loxone_entry
):
    monkeypatch.setitem(loxapp3["msInfo"], "tempUnit", 0)
    await setup_loxone_entry(mock_entry)

    climates = hass.data[DATA_COMPONENT]
    assert climates.get_entity(ROOM_CONTROLLER).temperature_unit == UnitOfTemperature.CELSIUS
    assert climates.get_entity(AC_CONTROL).temperature_unit == UnitOfTemperature.CELSIUS
    sensor = hass.data["sensor"].get_entity(COMFORT_SENSOR)
    assert sensor.native_unit_of_measurement == UnitOfTemperature.CELSIUS
