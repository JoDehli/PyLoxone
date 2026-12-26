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
# One module per line, sorted, so parallel changes touch different lines.
from . import (
    aal_emergency,
    aal_smart_alarm,
    ac_control,
    alarm_chain,
    alarm_clock,
    alarm_media,
    audio_zone_v1,
    basic,
    car_charger,
    central,
    central_objects,
    climate_controller,
    covers,
    daytimer,
    dimmers,
    energy_flow_monitor,
    energy_manager,
    energy_manager2,
    fans,
    fronius,
    heatmixer,
    hourcounter,
    hvac,
    info,
    intercom_v2,
    intercoms,
    irrigation,
    jalousie,
    light_controller_v1,
    lights,
    lightscene_rgb,
    load_manager,
    mailbox,
    meters,
    nfc_code_touch,
    pool_controller,
    power_unit,
    presence_detector,
    pulse_at,
    pv_production_forecast,
    radio,
    remote,
    sauna,
    sequential,
    smoke_alarm,
    solar_pump_controller,
    spot_price_optimizer,
    status_monitor,
    steak_thermo,
    touch_display_controller,
    tracker,
    up_down_left_right,
    wall_display_controller,
    wallbox2,
    wallbox_manager,
    window_monitor,
)
from .base import ControlDef, SetupContext, sub_control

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
    aal_emergency,
    aal_smart_alarm,
    ac_control,
    alarm_chain,
    alarm_clock,
    alarm_media,
    audio_zone_v1,
    basic,
    car_charger,
    central,
    central_objects,
    climate_controller,
    covers,
    daytimer,
    dimmers,
    energy_flow_monitor,
    energy_manager,
    energy_manager2,
    fans,
    fronius,
    heatmixer,
    hourcounter,
    hvac,
    info,
    intercom_v2,
    intercoms,
    irrigation,
    jalousie,
    light_controller_v1,
    lights,
    lightscene_rgb,
    load_manager,
    mailbox,
    meters,
    nfc_code_touch,
    pool_controller,
    power_unit,
    presence_detector,
    pulse_at,
    pv_production_forecast,
    radio,
    remote,
    sauna,
    sequential,
    smoke_alarm,
    solar_pump_controller,
    spot_price_optimizer,
    status_monitor,
    steak_thermo,
    touch_display_controller,
    tracker,
    up_down_left_right,
    wall_display_controller,
    wallbox2,
    wallbox_manager,
    window_monitor,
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
        candidates = [(raw, None) for raw in get_all(ctx.loxconfig, list(definition.types))]
        if definition.subcontrols:
            candidates.extend(_sub_controls(ctx.loxconfig, definition.types))
        for raw, parent in candidates:
            try:
                control = add_room_and_cat_to_value_values(ctx.loxconfig, copy.deepcopy(raw))
                if parent is not None:
                    parent = add_room_and_cat_to_value_values(ctx.loxconfig, copy.deepcopy(parent))
                    control = sub_control(control, parent)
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


def _sub_controls(loxconfig: dict, types: Iterable[str]) -> list[tuple[dict, dict]]:
    """``(sub-control, parent)`` for every sub-control of one of ``types``.

    Walks the sub-controls of all controls, at any depth. The parent is the
    control that directly contains the sub-control.
    """
    wanted = set(types)
    found: list[tuple[dict, dict]] = []
    stack = [
        control
        for control in ((loxconfig or {}).get("controls") or {}).values()
        if isinstance(control, dict)
    ]
    while stack:
        parent = stack.pop(0)
        for sub in (parent.get("subControls") or {}).values():
            if not isinstance(sub, dict):
                continue
            if sub.get("type") in wanted:
                found.append((sub, parent))
            stack.append(sub)
    return found
