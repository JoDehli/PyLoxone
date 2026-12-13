"""Rename entity unique IDs that moved to the ``-`` separator.

Entities that were created with ``_`` (or with no separator) keep their
entity_id, history and user settings when the registry renames their unique
ID, so the rename runs before the platforms are set up. Once an ID has been
renamed the old one is no longer found, so the migration can run on every
start without changing anything twice.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

OVERRIDE_SUFFIX = "_override"


def _rename(registry: er.EntityRegistry, domain: str, old: str, new: str) -> None:
    """Rename one registry entry from ``old`` to ``new``, if it exists."""
    entity_id = registry.async_get_entity_id(domain, DOMAIN, old)
    if entity_id is None:
        return
    if registry.async_get_entity_id(domain, DOMAIN, new) is not None:
        _LOGGER.warning("Not renaming unique ID %s to %s: %s exists already", old, new, new)
        return
    registry.async_update_entity(entity_id, new_unique_id=new)
    _LOGGER.info("Renamed unique ID %s to %s (%s)", old, new, entity_id)


def migrate_config_entry(hass: HomeAssistant, config_entry, intercom_device_keys: Iterable[str]) -> None:
    """Rename the override switches and Intercom entities of one config entry.

    ``intercom_device_keys`` are the ``device.key`` values of the Intercoms of
    this Miniserver. Their entities used ``{device.key}_{key}``, now
    ``{device.key}-{key}``. The device key itself does not change.
    """
    registry = er.async_get(hass)
    keys = list(intercom_device_keys)
    for entry in er.async_entries_for_config_entry(registry, config_entry.entry_id):
        old = entry.unique_id
        new = old
        if entry.domain == "switch" and old.endswith(OVERRIDE_SUFFIX):
            new = old[: -len(OVERRIDE_SUFFIX)] + "-override"
        else:
            for key in keys:
                if old.startswith(f"{key}_"):
                    rest = old[len(key) + 1 :]
                    # Action buttons were keyed "{uuid}_output", now "{uuid}-output".
                    if rest.endswith("_output"):
                        rest = rest[: -len("_output")] + "-output"
                    new = f"{key}-{rest}"
                    break
        if new != old:
            _rename(registry, entry.domain, old, new)


def rename_yaml_sensor(hass: HomeAssistant, uuid_action: str, name: str) -> None:
    """Rename a YAML sensor from ``uuidAction + name`` to ``uuidAction-name``."""
    _rename(er.async_get(hass), "sensor", f"{uuid_action}{name}", f"{uuid_action}-{name}")
