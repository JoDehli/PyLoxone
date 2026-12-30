"""A Jalousie or Gate without the "animation" detail must not raise."""

from __future__ import annotations

import pytest
from homeassistant.components.cover import CoverDeviceClass

from custom_components.loxone.cover import LoxoneGate, LoxoneJalousie


@pytest.mark.parametrize(
    ("entity_class", "details", "expected"),
    [
        (LoxoneJalousie, {}, None),
        (LoxoneJalousie, {"animation": 0}, CoverDeviceClass.BLIND),
        (LoxoneGate, {}, CoverDeviceClass.GATE),
        (LoxoneGate, {"animation": 0}, CoverDeviceClass.GARAGE),
    ],
)
def test_device_class(entity_class, details, expected):
    control = {
        "name": "Cover",
        "uuidAction": f"uuid-{entity_class.__name__}-{len(details)}",
        "room": "",
        "cat": "",
        "type": "Cover",
        "states": {"position": "uuid-position"},
        "details": details,
    }
    cover = entity_class(control, hass=None)

    assert cover.device_class == expected
    assert cover.supported_features
