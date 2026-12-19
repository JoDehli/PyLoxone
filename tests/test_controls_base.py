"""ControlEntity: the shared entity base for control modules."""

from custom_components.loxone.controls.base import ControlEntity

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
