"""Declarative description of a Loxone control type, and shared entity base.

A control module exports ``CONTROLS``: a tuple of :class:`ControlDef`. Each
definition names the Loxone control types it handles, the HA platform it
belongs to and the ``factory`` that creates its entities.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.const import Platform

from .. import LoxoneEntity
from ..const import SENDDOMAIN
from ..helpers import get_or_create_device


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
        parent = control.get("parent") or {}
        device_name = name
        if parent.get("name") and not name.startswith(parent["name"]):
            device_name = f"{parent['name']} {name}".strip()
        self._attr_device_info = get_or_create_device(
            control["uuidAction"],
            device_name,
            model or self.type,
            control.get("room", ""),
            via_device=parent.get("uuidAction") or None,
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


