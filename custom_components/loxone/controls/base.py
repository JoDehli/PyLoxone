"""Declarative description of a Loxone control type, and shared entity base.

A control module exports ``CONTROLS``: a tuple of :class:`ControlDef`. Each
definition names the Loxone control types it handles, the HA platform it
belongs to and the ``factory`` that creates its entities.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.const import Platform

from .. import LoxoneEntity
from ..const import DOMAIN, SENDDOMAIN
from ..helpers import get_or_create_device


def _strings(value: Any) -> Iterator[str]:
    """Every string in a nested structure of dicts, lists and tuples."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _strings(item)


def collect_uuids(control: dict) -> set[str]:
    """Return every UUID the structure file assigns to one control.

    That is the control's ``uuidAction``, all values of its ``states`` (also
    when nested in lists or dicts) and, recursively, the same for its
    ``subControls``. Empty strings are dropped: a state the Miniserver leaves
    empty has no UUID.

    Not included: references that are no value states, such as ``room``,
    ``cat``, ``lightcontroller_id`` and ``links``. A message router that
    delivers by this set needs ``tests/test_handler_subscription.py`` to show
    that no handler reacts to anything outside it.
    """
    uuids = {control["uuidAction"]} if control.get("uuidAction") else set()
    uuids |= {value for value in _strings(control.get("states") or {}) if value}
    for sub_control in (control.get("subControls") or {}).values():
        uuids |= collect_uuids(sub_control)
    return uuids


@dataclass(frozen=True)
class SetupContext:
    """What a platform's ``async_setup_entry`` has, handed to control factories."""

    hass: HomeAssistant
    config_entry: ConfigEntry
    miniserver: Any
    loxconfig: dict
    async_add_entities: AddEntitiesCallback
    # Values computed once per platform setup, see ``cached``.
    cache: dict[str, Any] = field(default_factory=dict, compare=False, repr=False)

    def cached(self, key: str, compute: Callable[[], Any]) -> Any:
        """Return ``compute()``, computed once per platform setup.

        For lookups over the whole structure that every control of a type
        needs, so they are not repeated per control.
        """
        if key not in self.cache:
            self.cache[key] = compute()
        return self.cache[key]


@dataclass(frozen=True)
class ControlDef:
    """Describes how one or more Loxone control types map to HA entities."""

    types: tuple[str, ...]
    platform: Platform
    # factory(control, ctx) -> entities; ctx is a SetupContext.
    factory: Callable[[dict, SetupContext], Sequence[Any]] | None = field(default=None, compare=False)
    # identity(control, ctx) -> hashable. Controls with the same identity create
    # entities once (the first one wins); None skips the control. For controls
    # that share one device, e.g. a duplicated structure entry.
    identity: Callable[[dict, SetupContext], Any] | None = field(default=None, compare=False)
    # Also create entities for controls of these types that are sub-controls
    # of another control (for example a Tracker below an Alarm), whatever the
    # parent's type. The factory gets the sub-control with a ``parent`` entry,
    # see ``sub_control``. The parent's own definition must not handle them too.
    subcontrols: bool = False


def sub_control(sub: dict, parent: dict) -> dict:
    """A copy of ``sub`` prepared like a top-level control.

    Room and category come from the parent when the sub-control has none
    (sub-controls usually have none). ``parent`` holds the parent's uuid, name
    and type; ``ControlEntity`` uses it to give the sub-control its own device
    (model = the sub-control's type) below the parent's device.
    """
    control = dict(sub)
    for key in ("room", "cat"):
        if not control.get(key) and parent.get(key):
            control[key] = parent[key]
    control["parent"] = {
        "uuidAction": parent.get("uuidAction", ""),
        "name": parent.get("name", ""),
        "type": parent.get("type", ""),
    }
    return control


class ControlEntity(LoxoneEntity):
    """Base for all entities of one control.

    ``key`` makes the unique ID ``{uuidAction}-{key}``; without it the unique ID
    is the plain ``uuidAction`` (the main entity of a control).

    ``model`` is the device model shown in Home Assistant. It defaults to the
    control type and does not change ``self.type`` (and so ``device_type``).
    """

    _attr_should_poll = False

    def __init__(
        self,
        control: dict,
        *,
        key: str | None = None,
        suffix: str | None = None,
        icon: str | None = None,
        model: str | None = None,
    ) -> None:
        name = control.get("name", "")
        parent = control.get("parent") or {}
        # A sub-control is named after its parent too ("Alarm Sensors" of
        # "Home Alarm" -> "Home Alarm Alarm Sensors"): its device carries
        # that name, and Home Assistant puts the device name in front of an
        # entity name that does not start with it.
        if parent.get("name") and not name.startswith(parent["name"]):
            name = f"{parent['name']} {name}".strip()
        super().__init__(
            uuidAction=control["uuidAction"],
            name=f"{name} {suffix}" if suffix else name,
            room=control.get("room", ""),
            cat=control.get("cat", ""),
        )
        self.control = control
        self.type = control.get("type", "")
        self._attr_unique_id = control["uuidAction"] if key is None else f"{control['uuidAction']}-{key}"
        if icon:
            self._attr_icon = icon
        self._attr_device_info = get_or_create_device(
            control["uuidAction"],
            name,
            model or self.type,
            control.get("room", ""),
            via_device=parent.get("uuidAction") or None,
        )

    def add_to_platform_start(self, hass, platform, parallel_updates) -> None:
        """Make sure the parent's device exists before this sub-control's device.

        Home Assistant resolves ``via_device`` when it creates the device. The
        parent's own entities may be on a platform that is set up later, so
        the parent device is created here (fields as ``get_or_create_device``
        sets them; the parent's entities fill in the same values).
        """
        super().add_to_platform_start(hass, platform, parallel_updates)
        # ``device_parent``: a sub-control that keeps its own naming but whose
        # device sits below the parent (the light circuits of a light controller).
        parent = self.control.get("parent") or self.control.get("device_parent") or {}
        config_entry = getattr(platform, "config_entry", None)
        if not parent.get("uuidAction") or config_entry is None:
            return
        registry = dr.async_get(hass)
        # Made already (by the parent's own entities, or another sub-control):
        # leave it, so a platform set up later does not overwrite its model.
        if registry.async_get_device(identifiers={(DOMAIN, parent["uuidAction"])}) is not None:
            return
        registry.async_get_or_create(
            config_entry_id=config_entry.entry_id,
            identifiers={(DOMAIN, parent["uuidAction"])},
            name=parent.get("name") or None,
            manufacturer="Loxone",
            model=parent.get("type") or None,
            suggested_area=self.control.get("room") or None,
        )

    @property
    def unique_id(self) -> str | None:
        # LoxoneEntity overrides unique_id with the plain uuidAction; restore
        # Home Assistant's default of reading _attr_unique_id.
        return self._attr_unique_id

    @property
    def details(self) -> dict:
        return self.control.get("details") or {}

    def send(self, command: str) -> None:
        """Send ``command`` to the control (``jdev/sps/io/{uuid}/{command}``)."""
        self.hass.bus.async_fire(SENDDOMAIN, {"uuid": self.uuidAction, "value": command})

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            **self._attr_extra_state_attributes,
            "device_type": self.type,
            **self._extra_attributes(),
        }

    def _extra_attributes(self) -> dict[str, Any]:
        return {}




class MultiStateEntity(ControlEntity):
    """A control entity that reads several states (``_uses``) into ``_values``."""

    _uses: tuple[str, ...] = ()

    def __init__(self, control: dict, *, key: str, name: str, icon: str | None = None,
                 uses: tuple[str, ...] | None = None) -> None:
        super().__init__(control, key=key, suffix=name, icon=icon)
        if uses is not None:
            self._uses = uses
        states = control.get("states") or {}
        self._uuids = {states[state]: state for state in self._uses if states.get(state)}
        self._values: dict[str, Any] = {}

    async def event_handler(self, e) -> None:
        changed = False
        for uuid, state in self._uuids.items():
            if uuid in e.data:
                self._values[state] = e.data[uuid]
                changed = True
        if changed:
            self.async_write_ha_state()
