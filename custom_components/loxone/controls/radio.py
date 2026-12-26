"""Radio blocks (one output selected at a time), shown as a select entity.

The select is built in select.py (radio_entities). On the same device also:

- the sensor "Active output": the name of ``activeOutput`` (the all-off name
  for 0, when the block has a non-empty ``allOff``), an enum of the select's options,
  with the attribute ``output_id``;
- the buttons "All off" (``reset``, only when the block has a non-empty
  ``allOff``, the same rule as the select; empty means all off is not an
  option), "Next output" (``next``) and "Previous output"
  (``prev``; both since 13.3.1.10, they respect the Sk0 parameter).
"""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import Platform

from .base import ControlDef, SetupContext
from .spec import ButtonSpec, SensorSpec, SpecButton, SpecSensor, build_spec_entities, integer

BUTTONS = (
    ButtonSpec(key="next", command="next", name="Next output", icon="mdi:skip-next"),
    ButtonSpec(key="prev", command="prev", name="Previous output", icon="mdi:skip-previous"),
)
ALL_OFF = ButtonSpec(key="all-off", command="reset", name="All off", icon="mdi:power-off")


def _radio(control: dict, ctx: SetupContext) -> list:
    from ..select import radio_entities

    return radio_entities(control)


def _options(control: dict):
    from ..select import build_option_maps

    return build_option_maps(control.get("details") or {})


def _sensors(control: dict, ctx: SetupContext) -> list:
    options, num_to_option, _, _ = _options(control)
    if not options:
        return []
    spec = SensorSpec(key="active-output", state="activeOutput", name="Active output",
                      device_class=SensorDeviceClass.ENUM, options=options,
                      value=lambda v: num_to_option.get(integer(v)),
                      attributes=lambda v, c: {"output_id": integer(v)}, icon="mdi:radiobox-marked")
    return build_spec_entities(control, (spec,), SpecSensor)


def _buttons(control: dict, ctx: SetupContext) -> list:
    options, _, _, all_off = _options(control)
    if not options:
        return []
    specs = ((ALL_OFF,) if all_off is not None else ()) + BUTTONS
    return build_spec_entities(control, specs, SpecButton)


CONTROLS = (
    ControlDef(types=("Radio",), platform=Platform.SELECT, factory=_radio),
    ControlDef(types=("Radio",), platform=Platform.SENSOR, factory=_sensors),
    ControlDef(types=("Radio",), platform=Platform.BUTTON, factory=_buttons),
)
