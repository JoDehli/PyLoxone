"""Registry of Loxone control types.

``MODULES`` lists every control module explicitly. ``INDEX`` is built once
from them and is read-only. There is no global mutable state and no
registration by import side effect.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType, ModuleType

from homeassistant.const import Platform

from .base import CommandSpec, ControlDef, StateSpec

__all__ = [
    "CommandSpec",
    "ControlDef",
    "INDEX",
    "MODULES",
    "StateSpec",
    "build_index",
]

# Control modules are added here as they are implemented, e.g. ``(central,)``.
MODULES: tuple[ModuleType, ...] = ()


def build_index(
    modules: Iterable[ModuleType],
) -> Mapping[tuple[Platform, str], ControlDef]:
    """Map ``(platform, control type)`` to its definition.

    Raises ``ValueError`` if two definitions claim the same pair.
    """
    index: dict[tuple[Platform, str], ControlDef] = {}
    for module in modules:
        for definition in getattr(module, "CONTROLS", ()):
            for control_type in definition.types:
                key = (definition.platform, control_type)
                if key in index:
                    raise ValueError(
                        f"Control type {control_type!r} for {definition.platform} "
                        f"is defined twice ({module.__name__})"
                    )
                index[key] = definition
    return MappingProxyType(index)


INDEX: Mapping[tuple[Platform, str], ControlDef] = build_index(MODULES)
