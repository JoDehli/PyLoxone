"""The ``history_max_entries`` attribute: which controls have an activity log."""

from __future__ import annotations

import pytest

from custom_components.loxone import LoxoneEntity
from custom_components.loxone.binary_sensor import LoxonePresenceSensor
from custom_components.loxone.controls.base import ControlEntity
from custom_components.loxone.controls.basic import _presence
from custom_components.loxone.helpers import history_max_entries
from custom_components.loxone.switch import LoxoneIntercomSubControl, LoxoneSwitch


@pytest.mark.parametrize(
    ("details", "expected"),
    [
        ({"hasHistory": 50}, 50),
        ({"hasHistory": True}, 20),  # As the Loxone app reads it.
        ({"hasHistory": 0}, None),
        ({"hasHistory": False}, None),
        ({"hasHistory": "many"}, None),
        ({}, None),
        (None, None),
    ],
)
def test_history_max_entries(details, expected):
    assert history_max_entries(details) == expected


def _control(details: dict) -> dict:
    return {
        "uuidAction": "u",
        "name": "Hall",
        "type": "Switch",
        "room": "r",
        "cat": "c",
        "states": {"active": "u-active"},
        "details": details,
    }


@pytest.mark.parametrize("entity_class", [ControlEntity, LoxoneSwitch, LoxoneIntercomSubControl])
def test_attribute_of_a_control_entity(entity_class):
    assert entity_class(_control({"hasHistory": 30})).extra_state_attributes["history_max_entries"] == 30
    assert "history_max_entries" not in entity_class(_control({"hasHistory": 0})).extra_state_attributes


def test_attribute_of_an_entity_made_from_keywords():
    """Light and room controllers pass the control as keyword arguments."""
    assert LoxoneEntity(**_control({"hasHistory": 20})).extra_state_attributes["history_max_entries"] == 20
    assert "history_max_entries" not in LoxoneEntity(**_control({})).extra_state_attributes


@pytest.mark.parametrize(
    ("sub_controls", "expected"),
    [
        ({"u/sensors": {"type": "Tracker", "details": {"maxEntries": 50}, "states": {"entries": "u-log"}}}, 50),
        ({}, None),
        # Without the state there is no log to return.
        ({"u/sensors": {"type": "Tracker", "details": {"maxEntries": 50}}}, None),
    ],
)
def test_attribute_of_a_presence_detector(sub_controls, expected):
    """Its log is the ``Tracker`` sub-control; it has no ``hasHistory``."""
    control = _control({}) | {"type": "PresenceDetector", "subControls": sub_controls}
    # Through the factory, which changes the type of the control.
    (entity,) = _presence(control, None)
    assert isinstance(entity, LoxonePresenceSensor)
    attributes = entity.extra_state_attributes
    assert attributes.get("history_max_entries") == expected
    assert ("history_max_entries" in attributes) == (expected is not None)
