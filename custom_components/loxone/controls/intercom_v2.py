"""Intercom Gen 2 (IntercomV2): one set of entities per native Intercom.

The device objects and the entity classes stay in intercom/; a device is looked
up by the control's uuidAction in the same list the platform code used before, so
filters and de-duplication are unchanged. A failing Intercom is logged and
skipped by the registry (``build_control_entities``).
"""

from __future__ import annotations

from homeassistant.const import Platform

from .base import ControlDef, SetupContext


def _device(control: dict, ctx: SetupContext):
    """Return the Intercom device of this control, or None."""
    from ..intercom.entities import devices_by_action

    # The device list is built once per platform setup, not once per control.
    devices = ctx.cached("intercom_devices", lambda: devices_by_action(ctx.hass, ctx.config_entry))
    return devices.get(control["uuidAction"])


def _identity(control: dict, ctx: SetupContext):
    """The Intercom's device key: controls that share a device create entities once."""
    device = _device(control, ctx)
    return device.key if device else None


def _binary_sensors(control: dict, ctx: SetupContext) -> list:
    from ..intercom.entities import device_binary_sensors

    device = _device(control, ctx)
    return device_binary_sensors(device) if device else []


def _sensors(control: dict, ctx: SetupContext) -> list:
    from ..intercom.entities import device_sensors

    device = _device(control, ctx)
    return device_sensors(device) if device else []


def _switches(control: dict, ctx: SetupContext) -> list:
    from ..intercom.entities import device_switches

    device = _device(control, ctx)
    return device_switches(device) if device else []


def _texts(control: dict, ctx: SetupContext) -> list:
    from ..intercom.entities import device_texts

    device = _device(control, ctx)
    return device_texts(device) if device else []


def _selects(control: dict, ctx: SetupContext) -> list:
    from ..intercom.entities import device_selects

    device = _device(control, ctx)
    return device_selects(device) if device else []


def _numbers(control: dict, ctx: SetupContext) -> list:
    from ..intercom.entities import device_numbers

    device = _device(control, ctx)
    return device_numbers(device) if device else []


def _buttons(control: dict, ctx: SetupContext) -> list:
    from ..intercom.entities import device_buttons

    device = _device(control, ctx)
    return device_buttons(ctx.hass, device, ctx.async_add_entities) if device else []


CONTROLS = (
    ControlDef(types=("IntercomV2",), platform=Platform.BINARY_SENSOR, factory=_binary_sensors, identity=_identity),
    ControlDef(types=("IntercomV2",), platform=Platform.SENSOR, factory=_sensors, identity=_identity),
    ControlDef(types=("IntercomV2",), platform=Platform.SWITCH, factory=_switches, identity=_identity),
    ControlDef(types=("IntercomV2",), platform=Platform.BUTTON, factory=_buttons, identity=_identity),
    ControlDef(types=("IntercomV2",), platform=Platform.TEXT, factory=_texts, identity=_identity),
    ControlDef(types=("IntercomV2",), platform=Platform.SELECT, factory=_selects, identity=_identity),
    ControlDef(types=("IntercomV2",), platform=Platform.NUMBER, factory=_numbers, identity=_identity),
)
