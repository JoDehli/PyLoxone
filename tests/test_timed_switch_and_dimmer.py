"""Turning on a running TimedSwitch, and dimmers at their lowest level."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from custom_components.loxone.helpers import hass_to_lox_position, lox2hass_mapped
from custom_components.loxone.lights.dimmer import LoxoneDimmer
from custom_components.loxone.lights.lightcontroller import LoxoneLightControllerV2
from custom_components.loxone.switch import LoxoneTimedSwitch


def _record(entity) -> list:
    sent = []

    def fire(_domain, data):
        sent.append(data["value"])

    entity.hass = SimpleNamespace(bus=SimpleNamespace(fire=fire, async_fire=fire))
    entity.schedule_update_ha_state = lambda *_: None
    entity.async_schedule_update_ha_state = lambda *_: None
    return sent


def _timed_switch(details: dict) -> LoxoneTimedSwitch:
    return LoxoneTimedSwitch(
        {
            "name": "Timer",
            "uuidAction": "timed-switch",
            "type": "TimedSwitch",
            "room": "",
            "cat": "",
            "details": details,
            "states": {"deactivationDelay": "delay", "deactivationDelayTotal": "total"},
        }
    )


@pytest.mark.parametrize(
    ("details", "delay", "expected"),
    [
        ({"isStairwayLs": False}, 0.0, ["pulse"]),
        # A pulse would turn a running comfort switch off.
        ({"isStairwayLs": False}, 120.0, []),
        ({"isStairwayLs": False}, -1.0, []),
        ({}, 120.0, []),
        # A pulse restarts the countdown of a stairwell light switch.
        ({"isStairwayLs": True}, 0.0, ["pulse"]),
        ({"isStairwayLs": True}, 120.0, ["pulse"]),
    ],
)
async def test_timed_switch_turn_on(details, delay, expected) -> None:
    switch = _timed_switch(details)
    sent = _record(switch)
    await switch.event_handler(SimpleNamespace(data={"delay": delay, "total": 300.0}))
    switch.turn_on()
    assert sent == expected
    assert switch.is_on is True


async def test_timed_switch_second_turn_on_before_the_report() -> None:
    switch = _timed_switch({"isStairwayLs": False})
    sent = _record(switch)
    await switch.event_handler(SimpleNamespace(data={"delay": 0.0, "total": 300.0}))
    switch.turn_on()
    switch.turn_on()
    switch.turn_off()
    switch.turn_on()
    assert sent == ["pulse", "off", "pulse"]


@pytest.mark.parametrize(("level", "position"), [(0, 0), (1, 1), (2, 1), (3, 1), (128, 50), (255, 100)])
def test_hass_to_lox_position(level, position) -> None:
    assert hass_to_lox_position(level) == position


@pytest.mark.parametrize(("position", "level"), [(0, 0), (10, 25.5), (50, 127.5), (80, 204), (100, 204)])
def test_lox2hass_mapped_caps_at_max(position, level) -> None:
    assert lox2hass_mapped(position, 80) == pytest.approx(level)


async def test_dimmer_lowest_level() -> None:
    dimmer = LoxoneDimmer(
        {
            "name": "Dimmer",
            "uuidAction": "dimmer",
            "type": "Dimmer",
            "room": "",
            "cat": "",
            "details": {},
            "states": {"position": "pos", "min": "min", "max": "max", "step": "step"},
            "async_add_devices": None,
        }
    )
    sent = _record(dimmer)
    await dimmer.async_turn_on(brightness=1)
    assert sent == [1]

    await dimmer.event_handler(SimpleNamespace(data={"min": 10.0, "max": 100.0, "pos": 10.0}))
    assert dimmer.is_on is True
    assert dimmer.brightness == pytest.approx(25.5)
    await dimmer.event_handler(SimpleNamespace(data={"pos": 0.0}))
    assert dimmer.is_on is False


async def test_light_controller_master_lowest_level() -> None:
    controller = object.__new__(LoxoneLightControllerV2)
    controller._master_value_uuid = "master"
    sent = _record(controller)
    await controller.async_turn_on(brightness=1)
    assert sent == [1]
