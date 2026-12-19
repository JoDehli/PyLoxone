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
from pathlib import Path

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

BASELINE = Path(__file__).resolve().parent / "snapshots" / "controls_baseline.json"
_VOLATILE_ATTRIBUTES = frozenset()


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
            key: value
            for key, value in (state.attributes.items() if state else [])
            if key not in _VOLATILE_ATTRIBUTES
        }
        records.append(
            {
                "domain": entry.domain,
                "unique_id": entry.unique_id,
                "entity_id": entry.entity_id,
                "original_name": entry.original_name,
                "disabled": entry.disabled_by is not None,
                "device_identifiers": sorted(sorted(map(str, i)) for i in device.identifiers) if device else [],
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
