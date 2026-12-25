"""ControlEntity: the shared entity base for control modules."""

import pytest

from custom_components.loxone import helpers
from custom_components.loxone.controls.base import ControlEntity
from tests.device_info import field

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


@pytest.fixture
def empty_device_cache(monkeypatch):
    # The device cache is module-wide and the first writer wins.
    monkeypatch.setattr(helpers, "device_registry", {})


def test_device_model_defaults_to_the_control_type(empty_device_cache):
    entity = ControlEntity(CONTROL)

    assert field(entity.device_info, "model") == "Example"


def test_model_changes_the_device_only(empty_device_cache):
    entity = ControlEntity(CONTROL, model="Other")

    assert field(entity.device_info, "model") == "Other"
    assert entity.type == "Example"
    assert entity.extra_state_attributes["device_type"] == "Example"
