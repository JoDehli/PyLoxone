"""Snapshot of the commands every loaded Loxone entity sends (snapshots/controls_commands.json).

Each entity gets a fixed list of service calls for its domain. Per call the
snapshot holds the commands that reached the Miniserver mock, or the exception
type. Set ``LOXONE_UPDATE_BASELINE=1`` to rewrite it after an intended change.

Excluded, and why:
* ``update``: ``install`` could reach the network.
* ``sensor`` and ``binary_sensor``: they have no services.
* Intercom entities (unique ID starts with the device key): actors wait for
  feedback and can block until their deadline. ``test_intercom_controls.py``
  covers them.

LightControllerV2 sub-lights are created only when
``generate_lightcontroller_subcontrols`` is on, so this test turns it on.
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.loxone.const import DOMAIN

SNAPSHOT = Path(__file__).resolve().parent / "snapshots" / "controls_commands.json"
EXCLUDED_DOMAINS = {"update", "sensor", "binary_sensor"}
INTERCOM_PREFIX = "TEST-SERIAL-0001_"
# States that take a plain number (or 0/1). Enum, text and JSON states are not fed.
NUMERIC_STATES = {
    "active", "brightness", "position", "targetPosition", "shadePosition", "level", "value",
    "actual", "min", "max", "total", "totalNeg", "tempActual", "tempTarget", "on", "up", "down",
    "presence", "bri", "hue", "saturation", "red", "green", "blue", "currentPower",
}
POSITION_STATES = {"position", "targetPosition", "shadePosition", "level"}


def _calls(domain: str, attrs: dict) -> list[tuple[str, dict]]:
    """The fixed service calls for one entity, arguments from its own attributes."""
    if domain == "cover":
        return [
            ("open_cover", {}),
            ("close_cover", {}),
            ("stop_cover", {}),
            ("set_cover_position", {"position": 50}),
        ]
    if domain == "light":
        calls = [("turn_on", {}), ("turn_off", {}), ("turn_on", {"brightness": 128})]
        if attrs.get("effect_list"):
            calls.append(("turn_on", {"effect": attrs["effect_list"][0]}))
        return calls
    if domain == "switch":
        return [("turn_on", {}), ("turn_off", {})]
    if domain == "button":
        return [("press", {})]
    if domain == "number":
        return [("set_value", {"value": attrs[key]}) for key in ("min", "max") if attrs.get(key) is not None]
    if domain == "select":
        return [("select_option", {"option": option}) for option in attrs.get("options") or []]
    if domain == "climate":
        calls = []
        if attrs.get("hvac_modes"):
            calls.append(("set_hvac_mode", {"hvac_mode": attrs["hvac_modes"][0]}))
        if attrs.get("preset_modes"):
            calls.append(("set_preset_mode", {"preset_mode": attrs["preset_modes"][0]}))
        calls.append(("set_temperature", {"temperature": 21}))
        return calls
    if domain == "alarm_control_panel":
        return [("alarm_arm_home", {}), ("alarm_arm_away", {}), ("alarm_disarm", {})]
    if domain == "fan":
        return [("turn_on", {}), ("turn_off", {}), ("set_percentage", {"percentage": 50})]
    if domain == "media_player":
        return [("media_play", {}), ("media_pause", {})]
    if domain == "text":
        return [("set_value", {"value": "snapshot"})]
    return []


@pytest.mark.usefixtures("mock_connection")
async def test_entities_send_the_expected_commands(hass, mock_connection, mock_entry, freezer):
    freezer.move_to("2026-12-13 12:00:00+00:00")
    mock_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        mock_entry, options={**mock_entry.options, "generate_lightcontroller_subcontrols": True}
    )
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()

    # Home Assistant skips service calls to unavailable entities, and the mock
    # sends no states. Feed numeric-looking states of this test's own structure
    # copy (LightControllerV2 circuits sit in subControls). Enum, text and JSON
    # states are left out: feeding them a number breaks the entity.
    coordinator = hass.data[DOMAIN][mock_entry.entry_id]
    feed_values: dict[str, float] = {}

    def _collect(node) -> None:
        if isinstance(node, dict):
            for key, value in (node.get("states") or {}).items():
                if key in NUMERIC_STATES and isinstance(value, str):
                    feed_values.setdefault(value, 50 if key in POSITION_STATES else 1)
            for child in node.values():
                _collect(child)
        elif isinstance(node, list):
            for child in node:
                _collect(child)

    _collect((coordinator.miniserver.lox_config.json or {}).get("controls") or {})
    for uuid, value in sorted(feed_values.items()):
        mock_connection.feed(uuid, value)
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    entity_ids = sorted(
        entry.entity_id
        for entry in registry.entities.values()
        if entry.platform == DOMAIN
        and entry.config_entry_id == mock_entry.entry_id
        and entry.disabled_by is None
        and entry.domain not in EXCLUDED_DOMAINS
        and not entry.unique_id.startswith(INTERCOM_PREFIX)
    )

    records = []
    for entity_id in entity_ids:
        state = hass.states.get(entity_id)
        if state is None or state.state == "unavailable":
            records.append({"entity_id": entity_id, "skipped": "unavailable after feeding"})
            continue
        for service, data in _calls(state.domain, state.attributes):
            mock_connection.sent.clear()
            error = None
            try:
                await hass.services.async_call(
                    state.domain, service, {"entity_id": entity_id, **data}, blocking=True
                )
                await hass.async_block_till_done()
                # Commands are sent from a background task that block_till_done
                # does not wait for; a few loop turns let it finish.
                for _ in range(10):
                    await asyncio.sleep(0)
            except Exception as err:  # the snapshot records the type, the test does not fail on it
                error = type(err).__name__
            records.append(
                {
                    "entity_id": entity_id,
                    "service": service,
                    "data": data,
                    "error": error,
                    "sent": [[c["uuid"], c["value"], c["code"]] for c in mock_connection.sent],
                }
            )

    text = json.dumps(records, indent=2, sort_keys=True, default=str) + "\n"
    if os.environ.get("LOXONE_UPDATE_BASELINE") == "1":
        SNAPSHOT.write_text(text, encoding="utf-8")
        return
    assert SNAPSHOT.read_text(encoding="utf-8") == text
