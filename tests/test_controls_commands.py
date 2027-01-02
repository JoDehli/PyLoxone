"""Snapshot of the commands every loaded Loxone entity sends (snapshots/controls_commands.json).

Each entity gets a fixed list of service calls for its domain. Per call the
snapshot holds the commands that reached the Miniserver mock, or the exception
type. Set ``LOXONE_UPDATE_BASELINE=1`` to rewrite it after an intended change.

Excluded, and why:
* ``update``: ``install`` could reach the network.
* ``sensor`` and ``binary_sensor`` are included, but have no services: they only
  get a state record, which guards their ``event_handler``.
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
from types import SimpleNamespace

import pytest
from homeassistant.helpers import entity_registry as er

from homeassistant.components.cover import CoverEntityFeature

from custom_components.loxone import cover as cover_module
from custom_components.loxone.const import (
    DOMAIN,
    SERVICE_DISABLE_SUN_AUTOMATION,
    SERVICE_ENABLE_SUN_AUTOMATION,
    SERVICE_QUICK_SHADE,
    SERVICE_WINDOW_SLIGHTLY_OPEN,
    SUPPORT_QUICK_SHADE,
    SUPPORT_SLIGHTLY_OPEN,
    SUPPORT_SUN_AUTOMATION,
)

SNAPSHOT = Path(__file__).resolve().parent / "snapshots" / "controls_commands.json"
EXCLUDED_DOMAINS = {"update"}
INTERCOM_PREFIX = "TEST-SERIAL-0001_"
# States that take a plain number (or 0/1). Enum, text and JSON states are not fed.
NUMERIC_STATES = {
    "active", "brightness", "position", "targetPosition", "shadePosition", "level", "value",
    "actual", "min", "max", "total", "totalNeg", "tempActual", "tempTarget", "on", "up", "down",
    "presence", "bri", "hue", "saturation", "red", "green", "blue", "currentPower",
    "deactivationDelay", "deactivationDelayTotal",
}
# Further states by control type. They are fed per type, because the same state
# names can be text or an enum elsewhere. A state fed above keeps its value.
TYPE_VALUES = {
    "Wallbox2": {"enabled": 1, "connected": 1, "loadshed": 0, "phaseSwitching": 1, "mode": 3, "limit": 7.5},
    "LoadManager": {
        "peakOverloadPower": 4.5, "availablePower": 6.5, "availablePowerPeak": 8.5, "maxPower": 11.5,
        "maxTp": 22.5, "maxPowerExceeded": 1, "lockedLoads": 1, "statusLoads": 2, "reducedLoads": 1,
    },
    "SmokeAlarm": {"alarmCause": 3},
    "WindowMonitor": {"windowStates": "2", "numOpen": 1},
    "Daytimer": {"modeList": '0:mode=0;name="Holiday",3:mode=3;name="Monday"', "mode": 3, "override": 0},
    "Hourcounter": {"overdue": 0, "maintenanceInterval": 360000, "remaining": 1800, "overdueSince": 0},
    "Sequential": {"activeSequence": 4},
    "StatusMonitor": {"numState0": 2, "numState1": 1, "numState2": 1, "numDef": 0, "inputStates": "0,2,0,1"},
    "SpotPriceOptimizer": {"currentPriceCategory": 2, "demand": 3, "period": 12, "cycleFrom": 0, "cycleUntil": 0},
    "AlarmClock": {
        "isEnabled": 1, "isAlarmActive": 0, "confirmationNeeded": 0, "currentEntry": -1, "nextEntry": 1,
        "nextEntryTime": 567324000, "ringingTime": 0, "snoozeTime": 0,
        "ringDuration": 300, "prepareDuration": 600, "snoozeDuration": 360,
        "entryList": '{"1": {"name": "Workday", "isActive": true, "alarmTime": 23400, "modes": [3, 4]}}',
        "wakeAlarmSoundSettings": '{"sound": 1, "volume": 40, "isSloping": true}',
    },
}
OWN_UUID_TYPES = {"IntercomSubControl", "InfoOnlyDigital", "InfoOnlyAnalog"}
POSITION_STATES = {"position", "targetPosition", "shadePosition", "level"}
# The "color" state of a light colour picker is text, so it is fed by picker type.
COLOR_VALUES = {"Rgb": "hsv(120,50,80)", "Lumitech": "hsv(120,50,80)", "TunableWhite": "temp(80,3000)"}


# Loxone entity services of covers, gated by the feature bit that advertises them.
COVER_LOXONE_SERVICES = (
    (SUPPORT_SUN_AUTOMATION, SERVICE_ENABLE_SUN_AUTOMATION),
    (SUPPORT_SUN_AUTOMATION, SERVICE_DISABLE_SUN_AUTOMATION),
    (SUPPORT_QUICK_SHADE, SERVICE_QUICK_SHADE),
    (SUPPORT_SLIGHTLY_OPEN, SERVICE_WINDOW_SLIGHTLY_OPEN),
)


def _calls(domain: str, attrs: dict) -> list[tuple[str, str, dict]]:
    """The fixed service calls for one entity as (service domain, service, data).

    Arguments come from the entity's own attributes; feature bits decide which
    optional services are called.
    """
    if domain == "cover":
        features = attrs.get("supported_features", 0)
        calls = [
            ("cover", "open_cover", {}),
            ("cover", "close_cover", {}),
            ("cover", "stop_cover", {}),
            ("cover", "set_cover_position", {"position": 50}),
        ]
        if features & CoverEntityFeature.OPEN_TILT:
            calls.append(("cover", "open_cover_tilt", {}))
        if features & CoverEntityFeature.CLOSE_TILT:
            calls.append(("cover", "close_cover_tilt", {}))
        if features & CoverEntityFeature.STOP_TILT:
            calls.append(("cover", "stop_cover_tilt", {}))
        if features & CoverEntityFeature.SET_TILT_POSITION:
            calls.append(("cover", "set_cover_tilt_position", {"tilt_position": 50}))
        for flag, service in COVER_LOXONE_SERVICES:
            if features & flag:
                calls.append((DOMAIN, service, {}))
        return calls
    if domain == "light":
        calls = [("light", "turn_on", {}), ("light", "turn_off", {}), ("light", "turn_on", {"brightness": 128})]
        if attrs.get("effect_list"):
            calls.append(("light", "turn_on", {"effect": attrs["effect_list"][0]}))
        modes = attrs.get("supported_color_modes") or []
        if "hs" in modes:
            calls.append(("light", "turn_on", {"hs_color": [120, 50]}))
        if "color_temp" in modes:
            calls.append(("light", "turn_on", {"color_temp_kelvin": 3000}))
        return calls
    if domain == "switch":
        # The second turn_on covers switches that are already on after feeding:
        # their first turn_on sends nothing.
        return [("switch", "turn_on", {}), ("switch", "turn_off", {}), ("switch", "turn_on", {})]
    if domain == "button":
        return [("button", "press", {})]
    if domain == "number":
        return [("number", "set_value", {"value": attrs[key]}) for key in ("min", "max") if attrs.get(key) is not None]
    if domain == "select":
        return [("select", "select_option", {"option": option}) for option in attrs.get("options") or []]
    if domain == "climate":
        calls = []
        if attrs.get("hvac_modes"):
            calls.append(("climate", "set_hvac_mode", {"hvac_mode": attrs["hvac_modes"][0]}))
        if attrs.get("preset_modes"):
            calls.append(("climate", "set_preset_mode", {"preset_mode": attrs["preset_modes"][0]}))
        calls.append(("climate", "set_temperature", {"temperature": 21}))
        return calls
    if domain == "alarm_control_panel":
        return [
            ("alarm_control_panel", "alarm_arm_home", {}),
            ("alarm_control_panel", "alarm_arm_away", {}),
            ("alarm_control_panel", "alarm_disarm", {}),
        ]
    if domain == "fan":
        return [
            ("fan", "turn_on", {}),
            ("fan", "turn_off", {}),
            ("fan", "set_percentage", {"percentage": 50}),
        ]
    if domain == "media_player":
        return [("media_player", "media_play", {}), ("media_player", "media_pause", {})]
    if domain == "text":
        return [("text", "set_value", {"value": "snapshot"})]
    return []


@pytest.mark.usefixtures("mock_connection")
async def test_entities_send_the_expected_commands(hass, mock_connection, mock_entry, freezer, monkeypatch):
    freezer.move_to("2026-12-13 12:00:00+00:00")
    # Tilt commands add a random offset of up to 0.009 so Loxone sees a change.
    # Use the midpoint so the snapshot is reproducible.
    monkeypatch.setattr(
        cover_module, "random", SimpleNamespace(uniform=lambda low, high: (low + high) / 2)
    )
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
            # These controls listen on their own UUID, not on a state: the
            # intercom sub-switch ("on" is ignored) and the info-only sensors.
            if node.get("type") in OWN_UUID_TYPES:
                feed_values.setdefault(node["uuidAction"], 1)
            for key, value in TYPE_VALUES.get(node.get("type"), {}).items():
                uuid = (node.get("states") or {}).get(key)
                if uuid:
                    feed_values.setdefault(uuid, value)
            if node.get("type") == "ColorPickerV2":
                picker_type = (node.get("details") or {}).get("pickerType")
                color_uuid = (node.get("states") or {}).get("color")
                if color_uuid and picker_type in COLOR_VALUES:
                    feed_values.setdefault(color_uuid, COLOR_VALUES[picker_type])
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
        # The state after feeding, so a change in what an entity shows is caught too.
        records.append(
            {
                "entity_id": entity_id,
                "state": state.state,
                "attributes": dict(state.attributes),
            }
        )
        for call_domain, service, data in _calls(state.domain, state.attributes):
            mock_connection.sent.clear()
            error = None
            # HA-domain calls keep their plain name, so existing records stay as they are.
            record_service = service if call_domain == state.domain else f"{call_domain}.{service}"
            try:
                await hass.services.async_call(
                    call_domain, service, {"entity_id": entity_id, **data}, blocking=True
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
                    "service": record_service,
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
