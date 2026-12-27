"""The members of the central objects as connected devices.

Structure file 17.3 "Central Objects": a ``CentralAlarm``,
``CentralAudioZone``, ``CentralGate``, ``CentralJalousie``,
``CentralLightController``, ``CentralWindow`` or ``CentralPresence`` lists
its members in ``details.controls`` (``uuid``, ``id``).

After the platforms are set up, the device of every member is put below
the device of its central object (``via_device_id``), so the central
object's device lists them as connected devices. A member whose device
already has a parent (a sub-control) keeps it, and a member of several
central objects sits below the first one (structure order). The device of
a central object without entities (``CentralPresence``) is created here.

The zones of an audio group (``AudioZoneV2`` ``details.groupObjects``) are
put below the first zone of the group the same way (``link_audio_groups``).
"""

from __future__ import annotations

from typing import Any

from homeassistant.helpers import device_registry as dr

from .const import DOMAIN
from .helpers import get_room_name_from_room_uuid

CENTRAL_TYPES = frozenset({
    "CentralAlarm", "CentralAudioZone", "CentralGate", "CentralJalousie",
    "CentralLightController", "CentralWindow", "CentralPresence",
})


def central_objects(loxconfig: Any) -> list[dict]:
    """Every central object of the structure, in structure order."""
    controls = (loxconfig or {}).get("controls") if isinstance(loxconfig, dict) else None
    if not isinstance(controls, dict):
        return []
    return [c for c in controls.values() if isinstance(c, dict) and c.get("type") in CENTRAL_TYPES]


def member_uuids(control: dict) -> list[str]:
    """The uuids of a central object's members (``details.controls``)."""
    uuids = []
    for member in (control.get("details") or {}).get("controls") or []:
        uuid = member.get("uuid") if isinstance(member, dict) else None
        if isinstance(uuid, str) and uuid and uuid not in uuids:
            uuids.append(uuid)
    return uuids


def member_names(loxconfig: Any, control: dict) -> list[str]:
    """The names of a central object's members, as the structure names them."""
    controls = (loxconfig or {}).get("controls") or {} if isinstance(loxconfig, dict) else {}
    names = []
    for uuid in member_uuids(control):
        member = controls.get(uuid)
        name = member.get("name") if isinstance(member, dict) else None
        names.append(name if isinstance(name, str) and name else uuid)
    return names


def link_central_members(hass, config_entry, loxconfig: Any) -> int:
    """Put the member devices below their central object's device.

    Returns how many member devices were linked.
    """
    registry = dr.async_get(hass)
    entry_id = config_entry.entry_id
    linked = 0
    for control in central_objects(loxconfig):
        uuid = control.get("uuidAction")
        members = member_uuids(control)
        if not isinstance(uuid, str) or not uuid or not members:
            continue
        central = registry.async_get_device_by_identifier((DOMAIN, uuid), entry_id)
        if central is None:
            central = registry.async_get_or_create(
                config_entry_id=entry_id,
                identifiers={(DOMAIN, uuid)},
                name=control.get("name") or None,
                manufacturer="Loxone",
                model=control.get("type"),
                suggested_area=get_room_name_from_room_uuid(loxconfig, control.get("room", "")) or None,
            )
        for member_uuid in members:
            device = registry.async_get_device_by_identifier((DOMAIN, member_uuid), entry_id)
            if device is None or device.id == central.id or device.via_device_id is not None:
                continue
            registry.async_update_device(device.id, via_device_id=central.id)
            linked += 1
    return linked


AUDIO_ZONE_TYPE = "AudioZoneV2"


def link_audio_groups(hass, config_entry, loxconfig: Any) -> int:
    """Put the zones of an audio group below the zone that lists them.

    An ``AudioZoneV2`` in a group lists its linked zones in
    ``details.groupObjects``. The first zone of a group (structure order)
    becomes the parent of the others: a zone that already has a parent, or
    that is this zone's own parent, is left as it is. Returns how many
    zone devices were linked.
    """
    controls = (loxconfig or {}).get("controls") if isinstance(loxconfig, dict) else None
    if not isinstance(controls, dict):
        return 0
    registry = dr.async_get(hass)
    entry_id = config_entry.entry_id
    linked = 0
    for control in controls.values():
        if not isinstance(control, dict) or control.get("type") != AUDIO_ZONE_TYPE:
            continue
        uuid = control.get("uuidAction")
        group = (control.get("details") or {}).get("groupObjects")
        if not isinstance(uuid, str) or not isinstance(group, list):
            continue
        zone = registry.async_get_device_by_identifier((DOMAIN, uuid), entry_id)
        if zone is None:
            continue
        for item in group:
            member_uuid = item.get("uuid") if isinstance(item, dict) else None
            if not isinstance(member_uuid, str) or member_uuid == uuid:
                continue
            device = registry.async_get_device_by_identifier((DOMAIN, member_uuid), entry_id)
            if device is None or device.via_device_id is not None or zone.via_device_id == device.id:
                continue
            registry.async_update_device(device.id, via_device_id=zone.id)
            linked += 1
    return linked
