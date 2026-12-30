"""Daytimer (Schedule block): output sensor, override and activate services.

Uses the two Daytimers of the harness structure (one analog, one digital).
"""

from __future__ import annotations

import asyncio

import pytest
import voluptuous as vol
from homeassistant.const import STATE_UNKNOWN
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er

from custom_components.loxone.controls.daytimer import LoxoneDaytimerSensor

ANALOG = "Heating Schedule"
DIGITAL = "Light Schedule"
MODE_LIST = '0:mode=0;name=\\"Feiertag\\",1:mode=1;name=\\"Urlaub\\",3:mode=3;name=\\"Montag\\"'


@pytest.fixture
def controls(loxapp3):
    return {c["name"]: c for c in loxapp3["controls"].values() if c["type"] == "Daytimer"}


@pytest.fixture
async def setup(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    return mock_connection


def _entity_id(hass, domain, unique_id):
    return er.async_get(hass).async_get_entity_id(domain, "loxone", unique_id)


async def _call(hass, domain, service, data):
    await hass.services.async_call(domain, service, data, blocking=True)
    await hass.async_block_till_done()
    # Commands are sent from a background task block_till_done does not wait for.
    for _ in range(10):
        await asyncio.sleep(0)


def test_override_countdown_is_not_recorded():
    assert "override_remaining" in LoxoneDaytimerSensor._unrecorded_attributes  # noqa: SLF001


async def test_analog_daytimer(hass, setup, controls):
    control = controls[ANALOG]
    sensor = _entity_id(hass, "sensor", control["uuidAction"])
    assert hass.states.get(sensor).state == STATE_UNKNOWN
    assert hass.states.get(sensor).attributes["override_active"] is None

    for name, value in (
        ("modeList", MODE_LIST), ("mode", 3.0), ("value", 21.5), ("override", 600.0), ("needsActivation", 1.0),
    ):
        setup.feed(control["states"][name], value)
    await hass.async_block_till_done()
    state = hass.states.get(sensor)
    assert state.state == "21.5"
    assert state.attributes["unit_of_measurement"] == "°C"
    assert state.attributes["mode"] == "Montag"
    assert state.attributes["mode_id"] == 3
    assert state.attributes["override_active"] is True
    assert state.attributes["override_remaining"] == 600.0
    assert state.attributes["needs_activation"] is True


async def test_digital_daytimer(hass, setup, controls):
    control = controls[DIGITAL]
    sensor = _entity_id(hass, "sensor", control["uuidAction"])
    for value, expected, text in ((1.0, "on", "Lights on"), (0.0, "off", "Lights off")):
        setup.feed(control["states"]["value"], value)
        await hass.async_block_till_done()
        state = hass.states.get(sensor)
        assert state.state == expected
        assert state.attributes["value_text"] == text


async def test_override_services(hass, setup, controls):
    analog, digital = controls[ANALOG]["uuidAction"], controls[DIGITAL]["uuidAction"]
    analog_id, digital_id = _entity_id(hass, "sensor", analog), _entity_id(hass, "sensor", digital)
    await _call(
        hass, "loxone", "daytimer_start_override", {"entity_id": analog_id, "value": 23.5, "duration": "01:00:00"}
    )
    await _call(hass, "loxone", "daytimer_start_override", {"entity_id": digital_id, "value": 1, "duration": 60})
    await _call(hass, "loxone", "daytimer_stop_override", {"entity_id": analog_id})
    assert [(c["uuid"], c["value"]) for c in setup.sent] == [
        (analog, "startOverride/23.5/3600"),
        (digital, "startOverride/1/60"),
        (analog, "stopOverride"),
    ]


async def test_override_needs_at_least_one_second(hass, setup, controls):
    sensor = _entity_id(hass, "sensor", controls[ANALOG]["uuidAction"])
    with pytest.raises(vol.Invalid):
        await _call(hass, "loxone", "daytimer_start_override", {"entity_id": sensor, "value": 1, "duration": 0})
    assert setup.sent == []


async def test_override_service_skips_other_sensors(hass, setup, controls):
    """Only daytimers advertise the override feature."""
    await _call(hass, "loxone", "daytimer_stop_override", {"entity_id": "all"})
    assert sorted(c["uuid"] for c in setup.sent) == sorted(c["uuidAction"] for c in controls.values())


@pytest.mark.parametrize("value", ["nan", "inf", "-inf", 1e12])
async def test_override_rejects_unusable_values(hass, setup, controls, value):
    sensor = _entity_id(hass, "sensor", controls[ANALOG]["uuidAction"])
    with pytest.raises(vol.Invalid):
        await _call(hass, "loxone", "daytimer_start_override", {"entity_id": sensor, "value": value, "duration": 60})
    assert setup.sent == []


@pytest.mark.parametrize("value", [0.4, 2, -1])
async def test_digital_override_accepts_only_0_and_1(hass, setup, controls, value):
    sensor = _entity_id(hass, "sensor", controls[DIGITAL]["uuidAction"])
    with pytest.raises(ServiceValidationError):
        await _call(hass, "loxone", "daytimer_start_override", {"entity_id": sensor, "value": value, "duration": 60})
    assert setup.sent == []


async def test_activate_only_with_needs_activation(hass, setup, controls):
    analog, digital = controls[ANALOG]["uuidAction"], controls[DIGITAL]["uuidAction"]
    await _call(hass, "loxone", "daytimer_activate", {"entity_id": _entity_id(hass, "sensor", analog)})
    assert setup.sent == [{"uuid": analog, "value": "pulse", "code": None}]
    with pytest.raises(ServiceValidationError):
        await _call(hass, "loxone", "daytimer_activate", {"entity_id": _entity_id(hass, "sensor", digital)})
    assert len(setup.sent) == 1


async def test_daytimer_has_only_one_entity(hass, setup, controls):
    for control in controls.values():
        entities = [e for e in er.async_get(hass).entities.values() if e.unique_id.startswith(control["uuidAction"])]
        assert [e.domain for e in entities] == ["sensor"]
