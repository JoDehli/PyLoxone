"""ControlEntity and ControlButton: the shared entity base for control modules."""

import asyncio
from unittest.mock import MagicMock

from custom_components.loxone.const import SENDDOMAIN
from custom_components.loxone.controls.base import ControlButton, ControlEntity

CONTROL = {
    "type": "Example",
    "uuidAction": "ctrl",
    "name": "Example",
    "room": "Kitchen",
    "cat": "Lights",
    "details": {"format": "%.1f"},
}


def test_main_entity_uses_the_plain_uuid_action():
    entity = ControlEntity(CONTROL)

    assert entity.unique_id == "ctrl"
    assert entity.name == "Example"
    assert entity.details == {"format": "%.1f"}


def test_key_and_suffix_make_a_sub_entity():
    entity = ControlEntity(CONTROL, key="extra", suffix="Extra", icon="mdi:star")

    assert entity.unique_id == "ctrl-extra"
    assert entity.name == "Example Extra"
    assert entity.icon == "mdi:star"


def test_attributes_include_room_category_and_device_type():
    attributes = ControlEntity(CONTROL).extra_state_attributes

    assert attributes["room"] == "Kitchen"
    assert attributes["category"] == "Lights"
    assert attributes["device_type"] == "Example"


def test_button_press_sends_its_command_to_the_control():
    button = ControlButton(CONTROL, "on", "On")
    button.hass = MagicMock()

    asyncio.run(button.async_press())

    assert button.unique_id == "ctrl-cmd-on"
    assert button.name == "Example On"
    button.hass.bus.async_fire.assert_called_once_with(SENDDOMAIN, {"uuid": "ctrl", "value": "on"})
