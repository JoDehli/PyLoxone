"""Characterization baseline: what the integration creates from the fixture.

Every control migration into the registry must leave this file unchanged.
The baseline records, per loxone entity: domain, unique ID, entity ID, name,
enabled flag, device identifiers and state attributes.

To regenerate after an intended change, run with ``LOXONE_UPDATE_BASELINE=1``
and review the diff of ``tests/snapshots/controls_baseline.json``.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

BASELINE = Path(__file__).resolve().parent / "snapshots" / "controls_baseline.json"
_VOLATILE_ATTRIBUTES = frozenset()


def _attribute_value(key: str, value):
    """``entity_picture`` of a media player carries a random token and cover hash."""
    if key == "entity_picture" and isinstance(value, str) and value.startswith("/api/media_player_proxy/"):
        return value.split("?", 1)[0] + "?<token>"
    return value


def _state_value(state) -> str | None:
    """The state, with timestamps replaced: they change on every run."""
    if state is None:
        return None
    try:
        datetime.fromisoformat(state.state)
    except ValueError:
        return state.state
    return "<timestamp>"


def _device_fields(device, via) -> dict:
    """Device fields the integration sets. ``via_device`` is shown by its identifiers."""
    if device is None:
        return {}
    return {
        "name": device.name,
        "manufacturer": device.manufacturer,
        "model": device.model,
        "model_id": device.model_id,
        "hw_version": device.hw_version,
        "sw_version": device.sw_version,
        "entry_type": str(device.entry_type),
        "suggested_area": getattr(device, "_suggested_area", None),
        "via_device": sorted(sorted(map(str, i)) for i in via.identifiers) if via else None,
    }


def _collect(hass) -> list[dict]:
    registry = er.async_get(hass)
    devices = dr.async_get(hass)
    records = []
    for entry in registry.entities.values():
        if entry.platform != "loxone":
            continue
        device = devices.async_get(entry.device_id) if entry.device_id else None
        state = hass.states.get(entry.entity_id)
        attributes = {
            key: _attribute_value(key, value)
            for key, value in (state.attributes.items() if state else [])
            if key not in _VOLATILE_ATTRIBUTES
        }
        via = devices.async_get(device.via_device_id) if device and device.via_device_id else None
        records.append(
            {
                "domain": entry.domain,
                # Entry-level entities (the switch "Audio diagnostics") carry the
                # random config entry id; the snapshot keeps a placeholder.
                "unique_id": entry.unique_id.replace(entry.config_entry_id or "\0", "<entry_id>"),
                "entity_id": entry.entity_id,
                "original_name": entry.original_name,
                "disabled": entry.disabled_by is not None,
                "state": _state_value(state),
                "registry": {
                    "entity_category": str(entry.entity_category),
                    "original_device_class": entry.original_device_class,
                    "original_icon": entry.original_icon,
                    "has_entity_name": entry.has_entity_name,
                    "translation_key": entry.translation_key,
                    "capabilities": entry.capabilities,
                    "supported_features": entry.supported_features,
                    "unit_of_measurement": entry.unit_of_measurement,
                },
                "device_identifiers": sorted(sorted(map(str, i)) for i in device.identifiers) if device else [],
                "device": _device_fields(device, via),
                "attributes": attributes,
            }
        )
    return sorted(records, key=lambda r: (r["domain"], r["unique_id"]))


async def test_entities_match_baseline(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    records = _collect(hass)
    assert records, "the fixture created no loxone entities"
    text = json.dumps(records, indent=2, sort_keys=True, default=str) + "\n"

    if os.environ.get("LOXONE_UPDATE_BASELINE") == "1":
        BASELINE.write_text(text, encoding="utf-8")
        return

    assert BASELINE.exists(), "no baseline yet: run with LOXONE_UPDATE_BASELINE=1"
    assert BASELINE.read_text(encoding="utf-8") == text


BASELINE_SUBCONTROLS = BASELINE.with_name("controls_baseline_subcontrols.json")


async def test_entities_match_baseline_with_lightcontroller_subcontrols(hass, mock_connection, mock_entry):
    """The same record with ``generate_lightcontroller_subcontrols`` on.

    The sub-lights of a light controller are disabled by default, so the first
    baseline cannot show their enabled flag, state and attributes.
    """
    mock_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        mock_entry, options={**mock_entry.options, "generate_lightcontroller_subcontrols": True,
                             "generate_schedule_calendars": True}
    )
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    text = json.dumps(_collect(hass), indent=2, sort_keys=True, default=str) + "\n"

    if os.environ.get("LOXONE_UPDATE_BASELINE") == "1":
        BASELINE_SUBCONTROLS.write_text(text, encoding="utf-8")
        return

    assert BASELINE_SUBCONTROLS.exists(), "no baseline yet: run with LOXONE_UPDATE_BASELINE=1"
    assert BASELINE_SUBCONTROLS.read_text(encoding="utf-8") == text


_DUPLICATE_MARKERS = (
    "does not generate unique IDs",
    "Entity id already exists - ignoring",
)


async def test_no_duplicate_entities_are_dropped(
    hass, mock_connection, mock_entry, setup_loxone_entry, caplog
):
    """HA keeps the first entity per unique ID and drops later ones with an
    error log. The baseline cannot see that, so check the log as well."""
    caplog.set_level(logging.ERROR)
    await setup_loxone_entry(mock_entry)
    # The message is logged by the platform's component logger (e.g. homeassistant.components.button).
    duplicates = [
        record.getMessage()
        for record in caplog.records
        if record.levelno >= logging.ERROR and any(marker in record.getMessage() for marker in _DUPLICATE_MARKERS)
    ]
    assert not duplicates, "entities were dropped as duplicates:\n" + "\n".join(duplicates)
