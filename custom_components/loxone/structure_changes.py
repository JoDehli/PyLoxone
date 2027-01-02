# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Follow changes of the Miniserver's structure file (#595).

The entities are built once from the structure file, so a change in Loxone
needs a reload of the config entry. A change arrives in one of two ways:

* The connection drops and the reconnect reads the new structure file. This
  is the case after saving in Loxone Config and, measured on a Miniserver,
  after renaming a control in the Loxone app (close code 4010).
* The connection stays up and the Miniserver sends the changed parts as a
  text state (``globalStates.modifications``). Loxone documents this for
  changes made via the API; it has not been seen on a device yet.

``StructureWatcher`` reloads the entry for both, but only for a change the
integration uses. After a reconnect it does so at once, while the entities are
still unavailable, so that they go away only once. The setup after it moves devices along with their control's room and lists devices whose
control is gone as a repair issue.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .issues import update_removed_controls_issue

_LOGGER = logging.getLogger(__name__)

# Seconds without another announced change before the entry is reloaded. Only
# for changes that leave the connection up.
STRUCTURE_RELOAD_DELAY = 10

_MEMORY_KEY = f"{DOMAIN}_structure_memory"

# A Loxone uuid has 16 digits at the end, one in the usual notation 4-12.
_UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-(?:[0-9a-f]{4}-[0-9a-f]{12}|[0-9a-f]{16})"
_UUID_RE = re.compile(_UUID, re.IGNORECASE)
# A control, or an output of a lighting controller (``<uuid>/AI1``).
_CONTROL_RE = re.compile(rf"{_UUID}(?:/AI\d+(?![\w/]))?", re.IGNORECASE)

# Sections whose content the integration uses. ``None``: everything in it,
# otherwise only these fields of each of its entries.
_SECTIONS: dict[str, tuple[str, ...] | None] = {
    "controls": None,
    "rooms": ("name",),
    "cats": ("name",),
    "messageCenter": None,
    "globalStates": None,
    "operatingModes": None,
}
# Only of interest to the Loxone app.
_COSMETIC_FIELDS = frozenset({"isFavorite", "defaultRating"})


def _without_cosmetics(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _without_cosmetics(v) for k, v in value.items() if k not in _COSMETIC_FIELDS}
    if isinstance(value, list):
        return [_without_cosmetics(v) for v in value]
    return value


def _used_content(structure: dict) -> dict[str, dict]:
    """The sections of ``structure`` reduced to what the integration uses."""
    used: dict[str, dict] = {}
    for section, fields in _SECTIONS.items():
        entries = structure.get(section)
        if not isinstance(entries, dict):
            continue
        if fields is None:
            used[section] = _without_cosmetics(entries)
        else:
            used[section] = {
                key: {f: entry[f] for f in fields if f in entry} if isinstance(entry, dict) else entry
                for key, entry in entries.items()
            }
    return used


def is_relevant_modification(modification: dict) -> bool:
    """Whether a ``modifications`` state changes anything the integration uses.

    It has the sections of the structure file, but only the changed fields of
    the changed entries. ``None`` stands for a removed entry.
    """
    return any(entry != {} for entries in _used_content(modification).values() for entry in entries.values())


def _room_uuids(structure: dict) -> dict[str, str]:
    """Room uuid by the uuid of each control, subcontrol and window contact."""
    rooms: dict[str, str] = {}

    def _add(uuid: Any, room: str) -> None:
        if isinstance(uuid, str) and uuid:
            rooms.setdefault(uuid, room)

    controls = [(k, c) for k, c in (structure.get("controls") or {}).items() if isinstance(c, dict)]
    for key, control in controls:
        room = control.get("room") or ""
        _add(key, room)
        _add(control.get("uuidAction"), room)
    # Afterwards: a window contact that is a control itself keeps its own room.
    for _, control in controls:
        room = control.get("room") or ""
        for sub_key, sub in (control.get("subControls") or {}).items():
            if isinstance(sub, dict):
                _add(sub_key, sub.get("room") or room)
                _add(sub.get("uuidAction"), sub.get("room") or room)
        details = control.get("details")
        if isinstance(details, dict):
            # The device of an Intercom is named after its hardware.
            _add(details.get("deviceUuid"), room)
            windows = details.get("windows")
            for window in windows if isinstance(windows, list) else ():
                if isinstance(window, dict):
                    _add(window.get("uuid"), window.get("room") or room)
    return rooms


@dataclass(frozen=True)
class StructureSnapshot:
    """What is remembered of the structure file the entities were built from."""

    fingerprint: str
    last_modified: str
    uuids: frozenset[str]
    control_rooms: dict[str, str]
    room_names: dict[str, str]

    def room_of(self, key: str) -> str | None:
        """Room uuid for a device identifier or unique id, ``None`` if unknown."""
        if key in self.control_rooms:
            return self.control_rooms[key]
        for pattern in (_CONTROL_RE, _UUID_RE):
            if (match := pattern.search(key)) and match.group() in self.control_rooms:
                return self.control_rooms[match.group()]
        return None

    def lacks(self, key: str) -> bool:
        """Whether the control behind a device identifier is gone.

        Identifiers without a uuid (the Miniserver itself) never count.
        """
        match = _CONTROL_RE.search(key)
        return match is not None and match.group().lower() not in self.uuids


def _fingerprint(structure: dict) -> str:
    used: dict[str, Any] = _used_content(structure)
    used["tempUnit"] = (structure.get("msInfo") or {}).get("tempUnit")
    # Decides about cover features and is shown by the version sensor.
    used["softwareVersion"] = structure.get("softwareVersion")
    return hashlib.sha256(json.dumps(used, sort_keys=True).encode()).hexdigest()


def take_snapshot(structure: dict) -> StructureSnapshot:
    """Read ``structure``. Call it in the executor, before the platforms change it."""
    return StructureSnapshot(
        fingerprint=_fingerprint(structure),
        last_modified=str(structure.get("lastModified") or ""),
        uuids=frozenset(uuid.lower() for uuid in _all_uuids(json.dumps(structure))),
        control_rooms=_room_uuids(structure),
        room_names={
            uuid: room.get("name") or ""
            for uuid, room in (structure.get("rooms") or {}).items()
            if isinstance(room, dict)
        },
    )


def _all_uuids(text: str) -> set[str]:
    found = set(_CONTROL_RE.findall(text))
    return found | set(_UUID_RE.findall(text))


@dataclass
class _Memory:
    """Kept in ``hass.data`` across reloads of one entry."""

    snapshot: StructureSnapshot | None = None
    # ``lastModified`` of the last modification that caused a reload.
    reloaded_for: str = ""


def _memory(hass: HomeAssistant, entry_id: str) -> _Memory:
    return hass.data.setdefault(_MEMORY_KEY, {}).setdefault(entry_id, _Memory())


def forget_structure(hass: HomeAssistant, entry_id: str) -> None:
    """Drop what is remembered of a removed entry."""
    hass.data.get(_MEMORY_KEY, {}).pop(entry_id, None)


def device_keys(device: dr.DeviceEntry) -> list[str]:
    return [identifier[1] for identifier in device.identifiers if identifier[0] == DOMAIN]


def _move_to_new_rooms(
    hass: HomeAssistant, entry: ConfigEntry, old: StructureSnapshot, new: StructureSnapshot
) -> None:
    """Move devices and entities whose control was moved to another room.

    Only those still in the area of the old room: any other area was chosen by
    the user. Rooms are compared by uuid, so a renamed room moves nothing.
    """
    areas = ar.async_get(hass)

    def _target(key: str, area_id: str | None) -> str | None:
        old_room, new_room = old.room_of(key), new.room_of(key)
        if old_room is None or not new_room or old_room == new_room:
            return None
        new_name = new.room_names.get(new_room)
        if not new_name:
            return None
        old_name = old.room_names.get(old_room)
        old_area = areas.async_get_area_by_name(old_name) if old_name else None
        if area_id != (old_area.id if old_area else None):
            return None
        return areas.async_get_or_create(new_name).id

    devices = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
        for key in device_keys(device):
            if target := _target(key, device.area_id):
                devices.async_update_device(device.id, area_id=target)
                break

    entities = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(entities, entry.entry_id):
        # Without an area of its own an entity follows its device.
        if entity.area_id and (target := _target(entity.unique_id, entity.area_id)):
            entities.async_update_entity(entity.entity_id, area_id=target)


@callback
def _update_removed_controls(hass: HomeAssistant, entry: ConfigEntry, snapshot: StructureSnapshot) -> None:
    removed = []
    for device in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id):
        keys = device_keys(device)
        if keys and device.disabled_by is None and all(snapshot.lacks(key) for key in keys):
            removed.append(device.name_by_user or device.name or keys[0])
    update_removed_controls_issue(hass, entry, sorted(removed, key=str.casefold))


@callback
def apply_structure(hass: HomeAssistant, entry: ConfigEntry, snapshot: StructureSnapshot) -> None:
    """Bring the registries in line with ``snapshot`` once the platforms are set up."""
    memory = _memory(hass, entry.entry_id)
    if memory.snapshot is not None:
        _move_to_new_rooms(hass, entry, memory.snapshot, snapshot)
    memory.snapshot = snapshot

    _update_removed_controls(hass, entry, snapshot)

    @callback
    def _device_removed(event) -> None:
        if event.data["action"] == "remove":
            _update_removed_controls(hass, entry, snapshot)

    entry.async_on_unload(hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, _device_removed))


class StructureWatcher:
    """Reloads the entry after a change of the structure file."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        structure: dict,
        snapshot: StructureSnapshot,
        on_unchanged: Callable[[], None],
    ) -> None:
        self._hass = hass
        self._entry = entry
        # Called after ``connected`` returned ``True`` and no reload is needed.
        self._on_unchanged = on_unchanged
        # The file last compared with ``snapshot``, and the latest one.
        self._checked = structure
        self._structure = structure
        self._snapshot = snapshot
        # ``lastModified`` of a relevant change announced by the Miniserver.
        self._announced = ""
        self._task: asyncio.Task | None = None
        self._comparing = False
        # The setup after the reload has a watcher of its own.
        self._reloading = False

    @callback
    def connected(self, structure: dict | None) -> bool:
        """The connection is up; ``structure`` is the file it uses.

        Returns ``True`` if the entities should stay unavailable: the file is
        new, and either the entry is reloaded or ``on_unchanged`` is called.
        """
        if self._reloading:
            # It reads the latest file, whatever was changed meanwhile.
            return True
        if not structure:
            return False
        self._structure = structure
        if structure is self._checked:
            return False
        self._cancel_task()
        self._comparing = True
        self._start(self._compare(structure))
        # The task starts at once and may even be done already.
        return self._comparing or self._reloading

    @callback
    def disconnected(self) -> None:
        """The next connection reads the structure file again."""
        self._announced = ""
        self._cancel_task()

    @callback
    def message(self, message: Any) -> None:
        """Look for changes announced by the Miniserver in a state message."""
        states = self._structure.get("globalStates")
        uuid = states.get("modifications") if isinstance(states, dict) else None
        text = message.get(uuid) if uuid and isinstance(message, dict) else None
        if not text or not isinstance(text, str) or self._reloading:
            return
        try:
            modification = json.loads(text)
        except ValueError:
            _LOGGER.debug("Unreadable structure modification ignored")
            return
        if not isinstance(modification, dict):
            return
        # The state may hold an old change, e.g. after each connection. Dates
        # look like "2026-12-31 23:59:59". One change never reloads twice.
        changed = str(modification.get("lastModified") or "")
        reloaded_for = _memory(self._hass, self._entry.entry_id).reloaded_for
        known = max(str(self._structure.get("lastModified") or ""), reloaded_for)
        if changed <= known or not is_relevant_modification(modification):
            return
        self._announced = max(self._announced, changed)
        # A running comparison takes it into account when it is done.
        if not self._comparing:
            self._cancel_task()
            self._start(self._reload_after_delay())

    @callback
    def _cancel_task(self) -> None:
        self._comparing = False
        if self._task is not None:
            self._task.cancel()
            self._task = None

    @callback
    def _start(self, job: Coroutine[Any, Any, None]) -> None:
        # Entry background task: cancelled when the entry is unloaded.
        self._task = self._entry.async_create_background_task(
            self._hass, job, name=f"loxone structure check {self._entry.entry_id}"
        )

    async def _compare(self, structure: dict) -> None:
        try:
            fingerprint = await self._hass.async_add_executor_job(_fingerprint, structure)
            changed = fingerprint != self._snapshot.fingerprint
        except Exception:  # the entities must not stay unavailable
            _LOGGER.exception("Could not compare the new structure file")
            changed = False
        self._comparing = False
        if changed or self._announced:
            self._reload()
            return
        _LOGGER.debug("New structure file without a relevant change")
        self._checked = structure
        self._on_unchanged()

    async def _reload_after_delay(self) -> None:
        await asyncio.sleep(STRUCTURE_RELOAD_DELAY)
        self._reload()

    @callback
    def _reload(self) -> None:
        self._reloading = True
        if self._announced:
            _memory(self._hass, self._entry.entry_id).reloaded_for = self._announced
        _LOGGER.info("The configuration of the Miniserver was changed, reloading %s", self._entry.title)
        self._hass.config_entries.async_schedule_reload(self._entry.entry_id)
