"""
Loxone control types handled outside the classic platform modules.

Each module in this package covers one group of control types from the
Loxone structure file spec and registers a builder per Home Assistant
platform::

    @register(Platform.SENSOR, "Hourcounter")
    def _sensors(ctx: SetupContext, control: dict) -> list[Entity]:
        ...

The platform modules call :func:`async_setup_controls` once from their
``async_setup_entry``. The control modules are imported by name at the end
of this file: a new module is added there, the platforms stay untouched.
"""

from __future__ import annotations

import copy
import logging
from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from ..helpers import add_room_and_cat_to_value_values

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class SetupContext:
    """What a builder may need besides the control itself."""

    hass: HomeAssistant
    config_entry: ConfigEntry
    loxconfig: dict
    async_add_entities: AddEntitiesCallback


Builder = Callable[[SetupContext, dict], list[Entity]]


_BUILDERS: dict[str, list[tuple[frozenset[str], Builder]]] = {}


def register(platform: str, *control_types: str) -> Callable[[Builder], Builder]:
    """Register ``builder`` for ``control_types`` on ``platform``."""

    def decorator(builder: Builder) -> Builder:
        _BUILDERS.setdefault(str(platform), []).append((frozenset(control_types), builder))
        return builder

    return decorator


def reset_registrations() -> None:
    """Drop everything registered after the import of this package (for tests)."""
    _BUILDERS.clear()
    _BUILDERS.update({platform: list(builders) for platform, builders in _BUILTIN_BUILDERS.items()})


def handled_types(platform: str | None = None) -> set[str]:
    """Control types this package builds entities for."""
    platforms = [str(platform)] if platform else list(_BUILDERS)
    return {control_type for name in platforms for types, _ in _BUILDERS.get(name, []) for control_type in types}


def build_entities(platform: str, ctx: SetupContext) -> list[Entity]:
    """All entities of ``platform`` for the controls in ``ctx.loxconfig``."""
    builders = _BUILDERS.get(str(platform), [])
    entities: list[Entity] = []
    for control in ctx.loxconfig.get("controls", {}).values():
        control_type = control.get("type")
        for types, builder in builders:
            if control_type not in types:
                continue
            # A copy: builders may enrich it, the structure stays pristine.
            prepared = add_room_and_cat_to_value_values(ctx.loxconfig, copy.deepcopy(control))
            try:
                entities.extend(builder(ctx, prepared))
            except Exception:
                # One odd control must not take down the whole platform.
                _LOGGER.exception("Skipping %s control %s", control_type, control.get("name"))
    return entities


def async_setup_controls(
    platform: str,
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    loxconfig: dict,
    async_add_entities: AddEntitiesCallback,
) -> list[Entity]:
    """Build the entities of ``platform`` from the registered builders."""
    return build_entities(platform, SetupContext(hass, config_entry, loxconfig, async_add_entities))


__all__ = [
    "SetupContext",
    "async_setup_controls",
    "build_entities",
    "handled_types",
    "register",
    "reset_registrations",
]


# Import the control modules here, at the end: they need ``register`` from
# above, and Home Assistant imports this package in its import executor, so
# no import runs in the event loop. One line per module.
from . import central  # noqa: E402, F401

# What ``reset_registrations`` goes back to.
_BUILTIN_BUILDERS = {platform: list(builders) for platform, builders in _BUILDERS.items()}
