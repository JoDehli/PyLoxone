"""Rename entity unique IDs that moved to the ``-`` separator, and move the
ventilation sensors to their own platforms.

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
from .controls.fans import sub_entity_platforms
from .helpers import get_all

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


def _move(registry: er.EntityRegistry, config_entry, old: er.RegistryEntry, target: str) -> None:
    """Create ``old`` again in the domain ``target`` (same object ID and settings), then remove it."""
    if registry.async_get_entity_id(target, DOMAIN, old.unique_id) is not None:
        _LOGGER.warning("Not moving %s to %s: it exists there already", old.entity_id, target)
        return
    new = registry.async_get_or_create(
        target,
        DOMAIN,
        old.unique_id,
        config_entry=config_entry,
        device_id=old.device_id,
        suggested_object_id=old.entity_id.split(".", 1)[1],
        disabled_by=old.disabled_by,
        hidden_by=old.hidden_by,
    )
    registry.async_update_entity(
        new.entity_id,
        name=old.name,
        icon=old.icon,
        area_id=old.area_id,
        labels=old.labels,
        aliases=old.aliases,
    )
    registry.async_remove(old.entity_id)
    _LOGGER.info("Moved %s to %s", old.entity_id, new.entity_id)


def move_ventilation_sensors(hass: HomeAssistant, config_entry, loxconfig: dict) -> None:
    """Move the sensors of a Ventilation from the fan platform to their own.

    Older versions created the presence, humidity, air-quality and outdoor
    temperature sensors on the fan platform, so they got ``fan.`` entity IDs.
    Home Assistant cannot change the domain of an entity ID, so the entry is
    created again in the right domain with the same object ID and the user's
    settings, and the old one is removed. The new entry is made first, so a
    failure does not lose the settings.
    """
    registry = er.async_get(hass)
    targets: dict[str, str] = {}
    for control in get_all(loxconfig or {}, ["Ventilation"]):
        targets.update({uuid: platform.value for uuid, platform in sub_entity_platforms(control).items()})
    for old in list(er.async_entries_for_config_entry(registry, config_entry.entry_id)):
        target = targets.get(old.unique_id)
        # The fan itself has the control's uuidAction as unique ID, never a state UUID.
        if old.domain != "fan" or old.platform != DOMAIN or target is None:
            continue
        _move(registry, config_entry, old, target)


AUDIO_ZONE_VOLUME_KEYS = ("default_volume", "max_volume", "alarm_volume", "bell_volume", "buzzer_volume", "tts_volume")


def move_audio_zone_volumes(hass: HomeAssistant, config_entry, loxconfig: dict) -> None:
    """Move the volume settings of an AudioZoneV2 from sensors to numbers.

    They were read-only sensors (``{uuidAction}-{key}``); now they are numbers
    with the same unique ID. Done like ``move_ventilation_sensors``.
    """
    registry = er.async_get(hass)
    targets = {f"{control['uuidAction']}-{key}" for control in get_all(loxconfig or {}, ["AudioZoneV2"])
               if control.get("uuidAction") for key in AUDIO_ZONE_VOLUME_KEYS}
    for old in list(er.async_entries_for_config_entry(registry, config_entry.entry_id)):
        if old.domain == "sensor" and old.platform == DOMAIN and old.unique_id in targets:
            _move(registry, config_entry, old, "number")
