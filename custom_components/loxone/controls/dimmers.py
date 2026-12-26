"""Top-level dimmers (Dimmer, EIBDimmer), structure file 17.3 "Dimmer".

The lights of dimmers that belong to a light controller (circuits of a
LightControllerV2) are still created by light.py from the controller's
subControls. Their number and sensors are made here too, on the circuit's
own device (the light's), and follow the option
``generate_lightcontroller_subcontrols`` like the light. The controller's
master brightness (``details.masterValue``, a light on the controller's
device) gets them on the controller's device, named "{controller} Master
brightness ...", enabled like that light. The entity classes stay in
lights/dimmer.py.

The light: ``on`` (the last position), ``off``, ``{pos}`` (the brightness
as 0-100; the Miniserver keeps it between ``min`` and ``max``); attributes
``position``, ``min``, ``max``, ``step``. On the dimmer's device also the
number "Position" (``{pos}``, 0-100) and the
diagnostic sensors "Position" (the ``position`` state), "Minimum position",
"Maximum position" and "Step". The
EIBDimmer is not in the structure file; it gets what its states allow.
"""

from __future__ import annotations

from homeassistant.components.number import NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory, Platform

from .base import ControlDef, SetupContext
from .spec import NumberSpec, SensorSpec, SpecNumber, SpecSensor, build_spec_entities, number, spec_controls

_DIAG = {"category": EntityCategory.DIAGNOSTIC}

SENSORS = (
    SensorSpec(key="position-state", state="position", name="Position", unit=PERCENTAGE, value=number,
               icon="mdi:brightness-percent", **_DIAG),
    SensorSpec(key="min", state="min", name="Minimum position", unit=PERCENTAGE, value=number, **_DIAG),
    SensorSpec(key="max", state="max", name="Maximum position", unit=PERCENTAGE, value=number, **_DIAG),
    SensorSpec(key="step", state="step", name="Step", unit=PERCENTAGE, value=number, **_DIAG),
)
NUMBERS = (
    NumberSpec(key="position", state="position", name="Position", command="{value}", min=0, max=100, step=1,
               unit=PERCENTAGE, mode=NumberMode.SLIDER, icon="mdi:brightness-percent"),
)


def _with_light_model(control: dict) -> dict:
    # The light gives both dimmer types the device model "Dimmer"; the
    # platforms are set up in parallel, so all entities must use it.
    return {**control, "device_model": "Dimmer"}


def _is_master(control: dict, parent: dict, ctx: SetupContext) -> bool:
    """The master brightness of its light controller (``details.masterValue``,
    else the key text in the uuid, as ``lights.master_uuids``)."""
    controller = ((ctx.loxconfig or {}).get("controls") or {}).get(parent.get("uuidAction")) or {}
    master = (controller.get("details") or {}).get("masterValue")
    return control["uuidAction"] == master or "masterValue" in control["uuidAction"]


def _circuit_of(control: dict) -> dict | None:
    """The LightControllerV2 a dimmer is a circuit of; None for a standalone
    dimmer. Raises LookupError for a dimmer that gets no entities here."""
    parent = control.get("parent")
    if not parent:
        return None
    if parent.get("type") != "LightControllerV2" or "masterColor" in control["uuidAction"]:
        raise LookupError
    return parent


def _master(control: dict, parent: dict, entities: list) -> list:
    """The master brightness's entities on the controller's device, like its light."""
    from ..helpers import get_or_create_device
    from .lights import MASTER_NAMES

    controller = parent.get("name", "")
    device = get_or_create_device(parent.get("uuidAction"), controller, "LightControllerV2",
                                  control.get("room", ""))
    name = f"{controller} {MASTER_NAMES['masterValue']}".strip()
    for entity in entities:
        entity._attr_name = f"{name} {entity.spec.name}"  # noqa: SLF001
        entity._attr_device_info = device  # noqa: SLF001
    return entities


def _build(control: dict, ctx: SetupContext, specs, cls) -> list:
    try:
        parent = _circuit_of(control)
    except LookupError:
        return []
    entities = build_spec_entities(_with_light_model(control), specs, cls)
    if parent is not None and _is_master(control, parent, ctx):
        return _master(control, parent, entities)
    if parent is not None:
        from ..helpers import light_circuit_device

        # The light's device: named "{controller}-{circuit}" like the light.
        name = f"{parent.get('name', '')}-{control.get('name', '')}"
        device = light_circuit_device({**control, "lightcontroller_id": parent.get("uuidAction")}, name,
                                      control.get("room", ""))
        enabled = bool(ctx.config_entry.options.get("generate_lightcontroller_subcontrols", False)) \
            if ctx.config_entry is not None else True
        # ControlEntity names a sub-control "{controller} {circuit} ..."; the
        # device is "{controller}-{circuit}", so use that as the prefix (or
        # Home Assistant puts the device name in front once more).
        prefix = control.get("name", "")
        if parent.get("name") and not prefix.startswith(parent["name"]):
            prefix = f"{parent['name']} {prefix}".strip()
        for entity in entities:
            if entity._attr_name and entity._attr_name.startswith(prefix):  # noqa: SLF001
                entity._attr_name = name + entity._attr_name[len(prefix):]  # noqa: SLF001
            entity._attr_device_info = device  # noqa: SLF001
            if not enabled:
                entity._attr_entity_registry_enabled_default = False  # noqa: SLF001
    return entities


def _sensors(control: dict, ctx: SetupContext) -> list:
    return _build(control, ctx, SENSORS, SpecSensor)


def _numbers(control: dict, ctx: SetupContext) -> list:
    return _build(control, ctx, NUMBERS, SpecNumber)


def _dimmer(control: dict, ctx: SetupContext) -> list:
    from ..lights.dimmer import EIBDimmer, LoxoneDimmer

    cls = EIBDimmer if control["type"] == "EIBDimmer" else LoxoneDimmer
    return [cls({**control, "async_add_devices": ctx.async_add_entities})]


CONTROLS = (
    ControlDef(types=("Dimmer", "EIBDimmer"), platform=Platform.LIGHT, factory=_dimmer),
) + spec_controls(
    ("Dimmer", "EIBDimmer"),
    extra={Platform.SENSOR: _sensors, Platform.NUMBER: _numbers},
    subcontrols=True,
)
