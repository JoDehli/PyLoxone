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
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.const import Platform

from .. import LoxoneEntity
from ..const import SENDDOMAIN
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
        self._attr_device_info = get_or_create_device(
            control["uuidAction"], name, model or self.type, control.get("room", "")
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


