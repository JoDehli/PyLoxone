"""The options form is grouped into sections; the stored options stay flat."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

TRANSLATIONS = Path(__file__).resolve().parents[1] / "custom_components" / "loxone" / "translations"

STORED = {
    "host": "miniserver.test",
    "port": 8081,
    "username": "someone",
    "verify_ssl": False,
    "generate_scenes": False,
    "generate_scenes_delay": 7,
    "generate_lightcontroller_subcontrols": True,
    "irc_setpoint_mode": "manual_override",
    "irc_override_hours": 2.5,
    "audio_provider": "external",
    "inverted_contacts": ["some-uuid"],
    "sensor_device_class_keywords": "keller/raumklima=humidity",
}


async def _open_form(hass, entry):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == "form"
    return result


def _fields(result):
    """{section: {field: value shown}} of the form."""
    return {
        str(name): {
            str(key): (key.description or {}).get("suggested_value", key.default()) for key in group.schema.schema
        }
        for name, group in result["data_schema"].schema.items()
    }


async def test_form_shows_the_stored_values_in_sections(hass, mock_entry, enable_custom_integrations):
    mock_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(mock_entry, options=STORED)
    result = await _open_form(hass, mock_entry)
    fields = _fields(result)
    assert list(fields) == ["connection", "lights", "room_controller", "audio", "contacts", "sensor_device_classes"]
    assert {key: value for group in fields.values() for key, value in group.items()} == STORED
    collapsed = {str(name): group.options["collapsed"] for name, group in result["data_schema"].schema.items()}
    assert collapsed == {
        "connection": False,
        "lights": True,
        "room_controller": True,
        "audio": True,
        "contacts": True,
        "sensor_device_classes": True,
    }


async def test_untouched_form_keeps_every_option(hass, mock_entry, enable_custom_integrations):
    mock_entry.add_to_hass(hass)
    # A password still waiting for the first login is not in the form.
    hass.config_entries.async_update_entry(mock_entry, options={**STORED, "password": "secret"})
    result = await _open_form(hass, mock_entry)
    result = await hass.config_entries.options.async_configure(result["flow_id"], user_input=_fields(result))
    assert result["type"] == "create_entry"
    assert mock_entry.options == {**STORED, "password": "secret"}


async def test_changed_values_are_stored_flat(hass, mock_entry, enable_custom_integrations):
    mock_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(mock_entry, options=STORED)
    result = await _open_form(hass, mock_entry)
    user_input = _fields(result)
    user_input["connection"]["port"] = 443.0  # the number selector sends floats
    user_input["lights"]["generate_scenes"] = True
    await hass.config_entries.options.async_configure(result["flow_id"], user_input=user_input)
    assert mock_entry.options == {**STORED, "port": 443, "generate_scenes": True}
    assert isinstance(mock_entry.options["port"], int)


async def test_invalid_username_shows_the_form_again(hass, mock_entry, enable_custom_integrations):
    mock_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(mock_entry, options=STORED)
    result = await _open_form(hass, mock_entry)
    user_input = _fields(result)
    user_input["connection"]["username"] = "名"
    result = await hass.config_entries.options.async_configure(result["flow_id"], user_input=user_input)
    assert result["type"] == "form"
    assert result["errors"]
    assert mock_entry.options == STORED


@pytest.mark.parametrize("language", ["en", "de"])
async def test_every_field_has_a_label(hass, mock_entry, enable_custom_integrations, language):
    mock_entry.add_to_hass(hass)
    fields = _fields(await _open_form(hass, mock_entry))
    step = json.loads((TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8"))["options"]["step"]["init"]
    assert {name: set(group["data"]) for name, group in step["sections"].items()} == {
        name: set(group) for name, group in fields.items()
    }
    assert all(group["name"] for group in step["sections"].values())
