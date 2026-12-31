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
from custom_components.loxone.const import CONF_AUTO_OPENING_CONTACTS, CONF_SENSOR_KEYWORDS, SECTION_SENSOR_KEYWORDS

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


async def test_issue_152_closed_label_maps_window_contact_states(hass, mock_connection, mock_entry):
    mock_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        mock_entry, options={**mock_entry.options, CONF_SENSOR_KEYWORDS: "fenster kontakt=window"}
    )
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("binary_sensor", "loxone", CONTACT_UUID)
    assert entity_id is not None

    for raw_value, expected_state in [(1.0, STATE_OFF), (0.0, STATE_ON)]:
        mock_connection.feed(CONTACT_UUID, raw_value)
        await hass.async_block_till_done()
        state = hass.states.get(entity_id)
        assert state.state == expected_state
        assert state.attributes["device_class"] == BinarySensorDeviceClass.WINDOW


async def test_existing_entry_keeps_the_original_contact_polarity(
    hass, mock_connection, mock_entry, setup_loxone_entry
):
    """The existing #152 template can still interpret the source value."""
    await setup_loxone_entry(mock_entry)
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("binary_sensor", "loxone", CONTACT_UUID)
    assert entity_id is not None

    mock_connection.feed(CONTACT_UUID, 1.0)
    await hass.async_block_till_done()
    state = hass.states.get(entity_id)
    assert state.state == STATE_ON
    assert "device_class" not in state.attributes
    assert mock_entry.options[CONF_AUTO_OPENING_CONTACTS] is False

    flow = hass.config_entries.options
    for enabled, expected_state, expected_class in [
        (True, STATE_OFF, BinarySensorDeviceClass.WINDOW),
        (False, STATE_ON, None),
    ]:
        form = await flow.async_init(mock_entry.entry_id)
        input_data = {
            key: value
            for key, value in mock_entry.options.items()
            if key not in {"password", CONF_AUTO_OPENING_CONTACTS, CONF_SENSOR_KEYWORDS}
        }
        input_data[SECTION_SENSOR_KEYWORDS] = {CONF_AUTO_OPENING_CONTACTS: enabled}
        result = await flow.async_configure(form["flow_id"], input_data)
        assert result["type"] == "create_entry"
        await hass.async_block_till_done()
        assert mock_entry.options[CONF_AUTO_OPENING_CONTACTS] is enabled
        assert registry.async_get_entity_id("binary_sensor", "loxone", CONTACT_UUID) == entity_id
        mock_connection.feed(CONTACT_UUID, 1.0)
        await hass.async_block_till_done()
        state = hass.states.get(entity_id)
        assert state.state == expected_state
        assert state.attributes.get("device_class") == expected_class


async def test_fresh_import_applies_later_label_changes_to_the_same_entity(hass, loxapp3, mock_connection, mock_entry):
    """Automatic interpretation still applies after Loxone gets proper labels."""
    contact = loxapp3["controls"][CONTACT_UUID]
    contact["details"]["text"] = {"on": "On", "off": "Off"}
    result = await hass.config_entries.flow.async_init(
        "loxone", context={"source": "import"}, data=dict(mock_entry.options)
    )
    assert result["type"] == "create_entry"
    entry = result["result"]
    assert entry.options.get(CONF_AUTO_OPENING_CONTACTS) is True
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("binary_sensor", "loxone", CONTACT_UUID)
    assert entity_id is not None
    mock_connection.feed(CONTACT_UUID, 1.0)
    await hass.async_block_till_done()
    state = hass.states.get(entity_id)
    assert state.state == STATE_ON
    assert "device_class" not in state.attributes

    contact["details"]["text"] = {"on": "Geschlossen", "off": "Offen"}
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert registry.async_get_entity_id("binary_sensor", "loxone", CONTACT_UUID) == entity_id
    for value, expected in [(1.0, STATE_OFF), (0.0, STATE_ON)]:
        mock_connection.feed(CONTACT_UUID, value)
        await hass.async_block_till_done()
        state = hass.states.get(entity_id)
        assert state.state == expected
        assert state.attributes["device_class"] == BinarySensorDeviceClass.WINDOW


@pytest.mark.parametrize(
    "case",
    [
        ("Contact 1", "Windows", True, "", "Closed", None, STATE_ON),
        ("Batterie schwach", "Fenster", True, "", "Low", None, STATE_ON),
        ("Garage Door", "Windows", True, "", "Closed", "garage_door", STATE_OFF),
        ("Contact 1", "Surveillance", False, "contact 1=door", "Closed", "door", STATE_OFF),
        ("Contact 1", "Surveillance", False, "veillance=window", "Closed", "window", STATE_OFF),
        ("Contact 1", "Surveillance", False, "cellar*/surv*ce=window", "Closed", "window", STATE_OFF),
        ("Contact 1", "Surveillance", False, "cellar*/contact=opening", "Closed", "opening", STATE_OFF),
        ("Contact 1", "Surveillance", True, "cellar/contact=window", "Closed", None, STATE_ON),
        ("Contact 1", "Surveillance", False, "cellar*/*=window", "Closed", "window", STATE_OFF),
        ("Front Door", "Surveillance", True, "front=opening, front=window", "Closed", "opening", STATE_OFF),
        ("Front Door", "Surveillance", True, "front=humidity", "Closed", "door", STATE_OFF),
        ("Contact 1", "Surveillance", False, "surveillance=window", "Open", "window", STATE_ON),
        ("Contact 1", "Surveillance", False, "surveillance=window", "", "window", STATE_ON),
    ],
)
async def test_opening_contact_rules_at_setup(hass, loxapp3, mock_connection, mock_entry, case):
    name, category, automatic, rules, on_label, device_class, state_for_one = case
    control = loxapp3["controls"][CONTACT_UUID]
    control["name"] = name
    control["details"]["text"] = {"on": on_label, "off": "Open"}
    loxapp3["rooms"] = {control["room"]: {"name": "Cellar North"}}
    loxapp3["cats"] = {control["cat"]: {"name": category}}
    mock_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        mock_entry,
        options={
            **mock_entry.options,
            CONF_AUTO_OPENING_CONTACTS: automatic,
            CONF_SENSOR_KEYWORDS: rules,
        },
    )
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("binary_sensor", "loxone", CONTACT_UUID)
    assert entity_id is not None
    for value, expected in [(1.0, state_for_one), (0.0, STATE_OFF if state_for_one == STATE_ON else STATE_ON)]:
        mock_connection.feed(CONTACT_UUID, value)
        await hass.async_block_till_done()
        state = hass.states.get(entity_id)
        assert state.attributes.get("device_class") == device_class
        assert state.state == expected


@pytest.mark.parametrize(
    ("name", "control_type", "text", "device_class", "expected_on_for_one"),
    [
        ("Front Door", "digital", {"on": " CLoseD ", "off": "Open"}, BinarySensorDeviceClass.DOOR, False),
        ("Haustür", "digital", {"on": "Zu", "off": "Auf"}, BinarySensorDeviceClass.DOOR, False),
        (
            "Gäste-Fensterkontakt",
            "digital",
            {"on": "Geschlossen", "off": "Offen"},
            BinarySensorDeviceClass.WINDOW,
            False,
        ),
        ("Pokoj Okno", "digital", {"on": "Zavřeno", "off": "Otevřeno"}, BinarySensorDeviceClass.WINDOW, False),
        ("Garage Door Contact", "digital", {"on": "Closed", "off": "Open"}, BinarySensorDeviceClass.GARAGE_DOOR, False),
        ("Gate Contact", "digital", {"on": "Closed", "off": "Open"}, BinarySensorDeviceClass.OPENING, False),
        ("Porte", "digital", {"on": "Fermée", "off": "Ouverte"}, BinarySensorDeviceClass.DOOR, False),
        ("Front Door", "digital", {"on": "Open", "off": "Closed"}, BinarySensorDeviceClass.DOOR, True),
        ("Front Door", "digital", {"on": "Closed"}, None, True),
        ("Front Door", "digital", {"off": "Open"}, None, True),
        ("Front Door", "digital", {"on": "Closed", "off": "Closed"}, None, True),
        ("Front Door", "digital", {"on": "Closed", "off": "Disabled"}, None, True),
        ("Front Door", "digital", {"on": "Closed", "off": 0}, None, True),
        ("Front Door", "digital", {}, None, True),
        ("Front Door", "digital", "Closed", None, True),
        ("Front Door", "digital", {"on": 1}, None, True),
        ("Outdoor Light", "digital", {"on": "Closed", "off": "Open"}, None, True),
        ("Alle Fenster zu", "digital", {"on": "Yes", "off": "No"}, None, True),
        ("Haustür verriegelt", "digital", {"on": "Verriegelt", "off": "Entriegelt"}, None, True),
        ("Doorbell", "digital", {"on": "Closed", "off": "Open"}, None, True),
        ("Valve", "digital", {"on": "Closed", "off": "Open"}, None, True),
        ("Front Door", "presence", {"on": "Closed", "off": "Open"}, BinarySensorDeviceClass.PRESENCE, True),
        ("Front Door", "smoke", {"on": "Closed", "off": "Open"}, BinarySensorDeviceClass.SMOKE, True),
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
    if control_type == "digital":
        sensor.classify_opening_contact(automatic=True)
    sensor.async_schedule_update_ha_state = Mock()
    assert sensor.device_class == device_class

    await sensor.event_handler(SimpleNamespace(data={CONTACT_UUID: 1.0}))
    assert sensor.is_on is expected_on_for_one
    await sensor.event_handler(SimpleNamespace(data={CONTACT_UUID: 0.0}))
    assert sensor.is_on is (not expected_on_for_one)
