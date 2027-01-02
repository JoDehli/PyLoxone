# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Registry of Loxone control types.

``MODULES`` lists every control module explicitly. ``INDEX`` is built once
from them and is read-only. There is no global mutable state and no
registration by import side effect.
"""

from __future__ import annotations

import copy
import logging
from collections.abc import Iterable, Mapping
from types import MappingProxyType, ModuleType
from typing import Any

from homeassistant.const import Platform

from ..helpers import add_room_and_cat_to_value_values, get_all
from . import alarm_clock, alarm_media, basic, central, covers, daytimer, dimmers, energy_flow_monitor, fans, hourcounter, hvac, intercom_v2, intercoms, lights, load_manager, meters, radio, sequential, spot_price_optimizer, status_monitor, up_down, wallbox2, window_monitor
from .base import ControlDef, SetupContext

__all__ = [
    "INDEX",
    "MODULES",
    "ControlDef",
    "SetupContext",
    "build_control_entities",
    "build_index",
]

_LOGGER = logging.getLogger(__name__)

# Control modules, listed explicitly. Add a module here when it is implemented.
MODULES: tuple[ModuleType, ...] = (
    alarm_clock, alarm_media, basic, central, covers, daytimer, dimmers, energy_flow_monitor, fans, hourcounter, hvac, intercom_v2, intercoms, lights, load_manager, meters, radio,
    sequential, spot_price_optimizer, status_monitor, up_down, wallbox2, window_monitor,
)


def build_index(
    modules: Iterable[ModuleType],
) -> Mapping[tuple[Platform, str], ControlDef]:
    """Map ``(platform, control type)`` to its definition.

    Raises ``ValueError`` if two definitions claim the same pair.
    """
    index: dict[tuple[Platform, str], ControlDef] = {}
    for module in modules:
        for definition in getattr(module, "CONTROLS", ()):
            if definition.factory is None:
                # Without a factory nothing would be created, silently. Refuse it.
                raise ValueError(f"{module.__name__}: control {definition.types} has no factory")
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


def build_control_entities(platform: Platform, ctx: SetupContext) -> list[Any]:
    """Create entities for all controls of ``platform`` that have a factory.

    Each control is deep-copied before use, so the shared structure dict is
    never mutated. A control whose factory raises is logged and skipped; the
    other controls of the platform are still created.
    """
    entities: list[Any] = []
    seen: set[int] = set()
    for (plat, _), definition in INDEX.items():
        if plat is not platform or definition.factory is None or id(definition) in seen:
            continue
        seen.add(id(definition))
        identities: set[Any] = set()
        for raw in get_all(ctx.loxconfig, list(definition.types)):
            try:
                control = add_room_and_cat_to_value_values(ctx.loxconfig, copy.deepcopy(raw))
                if definition.identity is not None:
                    identity = definition.identity(control, ctx)
                    if identity is None or identity in identities:
                        continue
                    identities.add(identity)
                entities.extend(definition.factory(control, ctx))
            except Exception:
                _LOGGER.exception(
                    "Skipping %s control %s (%s)",
                    raw.get("type", "?"),
                    raw.get("name", "?"),
                    raw.get("uuidAction", "?"),
                )
    return entities
