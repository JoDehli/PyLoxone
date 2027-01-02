"""IRoomControllerV2 override reasons follow overrideEntries.reason (spec)."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from custom_components.loxone.sensor import LoxoneRoomControllerOverrideSensor


def _reason(code: int) -> str:
    sensor = LoxoneRoomControllerOverrideSensor("Override", "uuid-reason", {}, "rc")
    sensor.async_schedule_update_ha_state = lambda: None
    asyncio.run(sensor.event_handler(SimpleNamespace(data={"uuid-reason": code})))
    return sensor._attr_native_value


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        (2, "window_open"),
        (9, "cooling_forbidden"),
        (14, "low_request"),  # was "Fixed"
        (15, "pause_timer"),  # was clamped to 14
        (20, "different_mode_than_central"),  # was clamped to 14
        (24, "heating_outdoor_temperature_limit"),
        (25, "cooling_outdoor_temperature_limit"),
        (28, "ac_silent_mode"),
    ],
)
def test_override_reason_states(code, expected):
    assert _reason(code) == expected


def test_unknown_override_reason_keeps_its_number():
    assert _reason(99) == "unknown_99"
