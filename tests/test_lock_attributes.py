"""The attributes that tell whether a control is locked, and why.

``jLocked`` ("Locking controls" in the structure file) is read in the base
class for the main entity of every control. Automatic blinds have a lock and a
safety shutdown of their own. The ``jLocked`` text was recorded on a
Miniserver (17.3); the values of the blind follow the structure file and the
Loxone app.
"""

from __future__ import annotations

import pytest
from homeassistant.helpers import entity_registry as er

BLIND = "63746c3a-019b-9766-ffff-6a616c6f756e3000c0"
MANUAL_BLIND = "63746c3a-0172-9766-ffff-e67204a616c6000114"
WINDOW = "63746c3a-017b-9746-ffff-8656e2057696000123"
WINDOW_REASON = "36333734-017e-9336-ffff-d303137622d3000126"
LOCKED = '{"locked":1,"reason":"Test"}'
BLIND_STATES = {
    "jLocked": "lock-j",
    "locked": "lock-own",
    "safetyActive": "lock-safety",
    "autoAllowed": "lock-allowed",
    "deviceState": "lock-device",
    "infoText": "lock-info",
}


@pytest.fixture
async def loxone(hass, loxapp3, mock_connection, mock_entry, setup_loxone_entry):
    """Set up with lock states; returns a reader and a writer of values."""
    controls = loxapp3["controls"]
    for uuid, control in controls.items():
        if isinstance(control.get("states"), dict) and "jLocked" not in control["states"]:
            control["states"]["jLocked"] = f"j-{uuid}"
    controls[BLIND].setdefault("details", {})["isAutomatic"] = True
    controls[BLIND]["states"].update(BLIND_STATES)
    await setup_loxone_entry(mock_entry)

    class Loxone:
        @staticmethod
        def attributes(platform, uuid):
            entity_id = er.async_get(hass).async_get_entity_id(platform, "loxone", uuid)
            return hass.states.get(entity_id).attributes

        @staticmethod
        async def feed(**values):
            for name, value in values.items():
                mock_connection.feed(BLIND_STATES[name], value)
            await hass.async_block_till_done()

        @staticmethod
        async def feed_uuid(uuid, value):
            mock_connection.feed(uuid, value)
            await hass.async_block_till_done()

    return Loxone


PLATFORMS = ("switch", "light", "cover", "climate", "number", "text", "button", "select", "fan", "binary_sensor")


async def test_every_main_entity_shows_the_lock(hass, loxapp3, loxone):
    """Also entities that override ``event_handler`` and the attributes."""
    registry = er.async_get(hass)
    checked = set()
    for uuid, control in loxapp3["controls"].items():
        for platform in PLATFORMS:
            entity_id = registry.async_get_entity_id(platform, "loxone", uuid)
            state = hass.states.get(entity_id) if entity_id else None
            if state is None or uuid == BLIND:
                continue
            if state.state == "unavailable":
                # Without a first value an entity shows no attributes.
                first = {"active": 0.0, "deactivationDelay": 0.0, "position": 0.0, "value": 0.0, "activeMoods": "[778]"}
                for name, value in first.items():
                    if name in control["states"]:
                        await loxone.feed_uuid(control["states"][name], value)
            lock = control["states"]["jLocked"]
            await loxone.feed_uuid(lock, LOCKED)
            attributes = hass.states.get(entity_id).attributes
            assert attributes.get("locked") is True, (control["type"], platform)
            assert attributes.get("locked_reason") == "Test", (control["type"], platform)
            await loxone.feed_uuid(lock, "")
            attributes = hass.states.get(entity_id).attributes
            assert attributes["locked"] is False, (control["type"], platform)
            assert attributes["locked_reason"] is None, (control["type"], platform)
            checked.add(control["type"])
    assert {"Switch", "Dimmer", "Jalousie", "Window", "IRoomControllerV2", "LightControllerV2"} <= checked


async def test_lock_is_unknown_until_the_first_value(loxone):
    attributes = loxone.attributes("cover", MANUAL_BLIND)
    assert attributes["locked"] is None
    assert attributes["locked_reason"] is None


async def test_reason_without_lock_is_a_lock_by_logic(loxone):
    await loxone.feed_uuid(f"j-{MANUAL_BLIND}", '{"locked":0,"reason":"Logic"}')
    attributes = loxone.attributes("cover", MANUAL_BLIND)
    assert attributes["locked"] is True
    assert attributes["locked_reason"] == "Logic"


async def test_blind_without_automatic_has_no_safety_attributes(loxone):
    attributes = loxone.attributes("cover", MANUAL_BLIND)
    for name in ("safety_active", "safety_reason", "automatic_allowed", "device_online"):
        assert name not in attributes


async def test_window_keeps_its_own_reason(loxone):
    await loxone.feed_uuid(f"j-{WINDOW}", LOCKED)
    await loxone.feed_uuid(WINDOW_REASON, "Rain")
    assert loxone.attributes("cover", WINDOW)["locked_reason"] == "Rain"
    await loxone.feed_uuid(WINDOW_REASON, "")
    attributes = loxone.attributes("cover", WINDOW)
    assert attributes["locked"] is True
    assert attributes["locked_reason"] == "Test"


async def test_blind_is_unknown_first(loxone):
    attributes = loxone.attributes("cover", BLIND)
    for name in ("locked", "locked_reason", "safety_active", "safety_reason", "automatic_allowed"):
        assert attributes[name] is None
    assert "device_online" not in attributes


async def test_blind_locked_by_its_own_input(loxone):
    await loxone.feed(jLocked="", locked=1.0, safetyActive=0.0, infoText="Window cleaning")
    attributes = loxone.attributes("cover", BLIND)
    assert attributes["locked"] is True
    assert attributes["locked_reason"] == "Window cleaning"
    assert attributes["safety_active"] is False
    await loxone.feed(locked=0.0)
    attributes = loxone.attributes("cover", BLIND)
    assert attributes["locked"] is False
    # The text can stay; without lock or shutdown it is not a reason.
    assert attributes["locked_reason"] is None
    assert attributes["automatic_text"] == "Window cleaning"


async def test_blind_locked_as_a_control(loxone):
    await loxone.feed(locked=0.0, safetyActive=0.0, infoText="", jLocked=LOCKED)
    attributes = loxone.attributes("cover", BLIND)
    assert attributes["locked"] is True
    assert attributes["locked_reason"] == "Test"


@pytest.mark.parametrize(
    ("value", "reason"), [(1.0, "wind"), (2.0, "door_window"), (3.0, "wind"), (4.0, None)]
)
async def test_blind_safety_shutdown(loxone, value, reason):
    await loxone.feed(jLocked="", locked=0.0, safetyActive=value, infoText="Sensor")
    attributes = loxone.attributes("cover", BLIND)
    assert attributes["safety_active"] is True
    assert attributes["safety_reason"] == reason
    assert attributes["locked"] is False
    assert attributes["locked_reason"] == "Sensor"


@pytest.mark.parametrize(("value", "online"), [(1.0, False), (2.0, True)])
async def test_blind_device_and_automatic(loxone, value, online):
    await loxone.feed(deviceState=value, autoAllowed=1.0)
    attributes = loxone.attributes("cover", BLIND)
    assert attributes["device_online"] is online
    assert attributes["automatic_allowed"] is True
    await loxone.feed(deviceState=0.0, autoAllowed=0.0)
    attributes = loxone.attributes("cover", BLIND)
    assert "device_online" not in attributes
    assert attributes["automatic_allowed"] is False
