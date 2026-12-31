# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Polarity of opening contacts exposed as InfoOnlyDigital."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.helpers import entity_registry as er

from custom_components.loxone.binary_sensor import LoxoneDigitalSensor

CONTACT_UUID = "11111111-2222-3333-ffff555555555555"


@pytest.fixture
def loxapp3(loxapp3):
    """Recreate the relevant structure from issue #152 with a synthetic UUID."""
    room = next(iter(loxapp3["rooms"]))
    category = next(iter(loxapp3["cats"]))
    return {
        **loxapp3,
        "controls": {
            CONTACT_UUID: {
                "name": "Fenster Kontakt",
                "type": "InfoOnlyDigital",
                "uuidAction": CONTACT_UUID,
                "room": room,
                "cat": category,
                "details": {"text": {"off": "Offen", "on": "Geschlossen"}},
                "states": {"active": CONTACT_UUID},
            }
        },
    }


async def test_issue_152_closed_label_maps_window_contact_states(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("binary_sensor", "loxone", CONTACT_UUID)
    assert entity_id is not None

    for raw_value, expected_state in [(1.0, STATE_OFF), (0.0, STATE_ON)]:
        mock_connection.feed(CONTACT_UUID, raw_value)
        await hass.async_block_till_done()
        state = hass.states.get(entity_id)
        assert state.state == expected_state
        assert state.attributes["device_class"] == BinarySensorDeviceClass.WINDOW


@pytest.mark.parametrize(
    ("name", "control_type", "text", "device_class", "expected_on_for_one"),
    [
        ("Front Door", "digital", {"on": " CLoseD "}, BinarySensorDeviceClass.DOOR, False),
        ("Haustür", "digital", {"on": "Zu"}, BinarySensorDeviceClass.DOOR, False),
        ("Gäste-Fensterkontakt", "digital", {"on": "Geschlossen"}, BinarySensorDeviceClass.WINDOW, False),
        ("Pokoj Okno", "digital", {"on": "Zavřeno"}, BinarySensorDeviceClass.WINDOW, False),
        ("Garage Door Contact", "digital", {"on": "Closed"}, BinarySensorDeviceClass.GARAGE_DOOR, False),
        ("Gate Contact", "digital", {"on": "Closed"}, BinarySensorDeviceClass.OPENING, False),
        ("Front Door", "digital", {"on": "Open"}, BinarySensorDeviceClass.DOOR, True),
        ("Front Door", "digital", {}, BinarySensorDeviceClass.DOOR, True),
        ("Front Door", "digital", "Closed", BinarySensorDeviceClass.DOOR, True),
        ("Front Door", "digital", {"on": 1}, BinarySensorDeviceClass.DOOR, True),
        ("Outdoor Light", "digital", {"on": "Closed"}, None, True),
        ("Doorbell", "digital", {"on": "Closed"}, None, True),
        ("Valve", "digital", {"on": "Closed"}, None, True),
        ("Front Door", "presence", {"on": "Closed"}, BinarySensorDeviceClass.PRESENCE, True),
        ("Front Door", "smoke", {"on": "Closed"}, BinarySensorDeviceClass.SMOKE, True),
    ],
)
async def test_closed_label_requires_an_opening_contact(name, control_type, text, device_class, expected_on_for_one):
    sensor = LoxoneDigitalSensor(
        {
            "name": name,
            "type": control_type,
            "uuidAction": CONTACT_UUID,
            "room": "Hall",
            "cat": "Sensors",
            "details": {"text": text},
            "states": {"active": CONTACT_UUID, "level": CONTACT_UUID},
        }
    )
    sensor.async_schedule_update_ha_state = Mock()
    assert sensor.device_class == device_class

    await sensor.event_handler(SimpleNamespace(data={CONTACT_UUID: 1.0}))
    assert sensor.is_on is expected_on_for_one
    await sensor.event_handler(SimpleNamespace(data={CONTACT_UUID: 0.0}))
    assert sensor.is_on is (not expected_on_for_one)
