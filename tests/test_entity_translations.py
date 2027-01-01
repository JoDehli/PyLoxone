"""Every attribute an entity shows has a translated name in en.json.

``test_contracts.py`` checks that the other languages have the same keys.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import async_get_platforms

ENTITY_TEXTS = json.loads(
    (Path(__file__).parent.parent / "custom_components/loxone/translations/en.json").read_text(encoding="utf-8")
)["entity"]


async def test_every_attribute_has_a_translated_name(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    entities = [
        (platform.domain, entity)
        for platform in async_get_platforms(hass, "loxone")
        if platform.domain != "update"  # no attributes of its own
        for entity in platform.entities.values()
    ]
    assert entities

    missing = set()
    for domain, entity in entities:
        names = ENTITY_TEXTS.get(domain, {}).get(entity.translation_key, {}).get("state_attributes", {})
        missing |= {
            (domain, type(entity).__name__, entity.translation_key, attribute)
            for attribute in entity.extra_state_attributes or {}
            if "name" not in names.get(attribute, {})
        }
    assert missing == set()

    # The states of an enum sensor; the options of a select are names from Loxone.
    for domain, entity in entities:
        if domain == "sensor" and entity.device_class == "enum":
            states = ENTITY_TEXTS[domain][entity.translation_key].get("state", {})
            assert set(entity.options) <= states.keys(), type(entity).__name__


@pytest.mark.parametrize(
    ("language", "names"),
    [
        ("en", {"window_state": "State", "window_monitor_open": "Open"}),
        ("de", {"window_state": "Zustand", "window_monitor_open": "Offen"}),
        ("cs", {"window_state": "Stav", "window_monitor_open": "Otevřeno"}),
    ],
)
async def test_names_follow_the_language(
    hass, mock_connection, mock_entry, setup_loxone_entry, language, names
):
    hass.config.language = language
    await setup_loxone_entry(mock_entry)
    found = {
        entry.translation_key: entry.original_name
        for entry in er.async_get(hass).entities.values()
        if entry.platform == "loxone" and entry.translation_key in names
    }
    assert found == names


def test_every_key_names_the_optional_common_attributes():
    """``LoxoneEntity`` only adds these if the control has them, so the test
    structure does not show them on every entity."""
    optional = {"loxone_icon", "locked", "locked_reason", "history_max_entries"}
    missing = {
        (domain, key): absent
        for domain, keys in ENTITY_TEXTS.items()
        for key, texts in keys.items()
        if not key.startswith("intercom_")  # not a LoxoneEntity
        and (absent := optional - texts["state_attributes"].keys())
    }
    assert missing == {}
