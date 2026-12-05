"""Intercom Gen 2 (IntercomV2): one set of entities per native Intercom.

The device objects and the entity classes stay in intercom/; a device is looked
up by the control's uuidAction in the same list the platform code used before, so
filters and de-duplication are unchanged. A failing Intercom is logged and
skipped, as before.
"""

from __future__ import annotations

import logging

from homeassistant.const import Platform

from .base import ControlDef, SetupContext

_LOGGER = logging.getLogger(__name__)


def _device(control: dict, ctx: SetupContext):
    from ..intercom.entities import device_for

    return device_for(ctx.hass, ctx.config_entry, control["uuidAction"])


def _identity(control: dict, ctx: SetupContext):
    """The Intercom's device key: controls that share a device create entities once."""
    device = _device(control, ctx)
    return device.key if device else None


def _binary_sensors(control: dict, ctx: SetupContext) -> list:
    from ..intercom.entities import device_binary_sensors

    try:
        device = _device(control, ctx)
        return device_binary_sensors(device) if device else []
    except Exception:
        _LOGGER.exception("Skipping IntercomV2 controls")
        return []


def _sensors(control: dict, ctx: SetupContext) -> list:
    from ..intercom.entities import device_sensors

    try:
        device = _device(control, ctx)
        return device_sensors(device) if device else []
    except Exception:
        _LOGGER.exception("Skipping IntercomV2 controls")
        return []


def _switches(control: dict, ctx: SetupContext) -> list:
    from ..intercom.entities import device_switches

    try:
        device = _device(control, ctx)
        return device_switches(device) if device else []
    except Exception:
        _LOGGER.exception("Skipping IntercomV2 controls")
        return []


def _buttons(control: dict, ctx: SetupContext) -> list:
    from ..intercom.entities import device_buttons

    try:
        device = _device(control, ctx)
        return device_buttons(ctx.hass, device, ctx.async_add_entities) if device else []
    except Exception:
        _LOGGER.exception("Skipping IntercomV2 controls")
        return []


CONTROLS = (
    ControlDef(types=("IntercomV2",), platform=Platform.BINARY_SENSOR, factory=_binary_sensors, identity=_identity),
    ControlDef(types=("IntercomV2",), platform=Platform.SENSOR, factory=_sensors, identity=_identity),
    ControlDef(types=("IntercomV2",), platform=Platform.SWITCH, factory=_switches, identity=_identity),
    ControlDef(types=("IntercomV2",), platform=Platform.BUTTON, factory=_buttons, identity=_identity),
)
