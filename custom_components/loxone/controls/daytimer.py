"""Schedules (Daytimer and its variants), structure file 17.3 "Daytimer".

* ``Daytimer``: the Schedule block (standalone).
* ``IRCDaytimer``, ``IRCV2Daytimer``: the schedules inside the intelligent
  room controllers; ``PoolDaytimer``: the schedule of the pool controller.
  They inherit states and details from the Daytimer and only exist as
  sub-controls. They get their own device (model = their type) below the
  parent's device and are disabled by default.

Details: ``analog`` (analog or digital output), ``format`` (analog),
``text.on``/``text.off`` (digital). States used: ``value``, ``mode``
(current operating mode), ``override`` (remaining override time),
``resetActive``, ``needsActivation``. Commands used: ``pulse`` (activate
an entry that needs activation), ``stopOverride``.

Not exposed: editing entries (``set``), ``startOverride``, ``default``; the
``entriesAndDefaultValue`` and ``modeList`` states. The IRCV2Daytimer custom
temperature encoding of entry values is not decoded.
"""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory, UnitOfTime

from .spec import BinarySpec, ButtonSpec, SensorSpec, integer, spec_controls, unit_from_format


def _analog(control: dict) -> bool:
    return bool((control.get("details") or {}).get("analog"))


def _specs(enabled: bool) -> dict:
    return {
        "sensors": (
            SensorSpec(key="", state="value", name="", unit_fn=unit_from_format("format"), when=_analog,
                       enabled=enabled, icon="mdi:calendar-clock"),
            SensorSpec(key="mode", state="mode", name="Operating mode", value=integer, enabled=enabled,
                       category=EntityCategory.DIAGNOSTIC),
            SensorSpec(key="override", state="override", name="Override remaining",
                       device_class=SensorDeviceClass.DURATION, unit=UnitOfTime.SECONDS, enabled=enabled),
        ),
        "binary_sensors": (
            BinarySpec(key="", state="value", name="", when=lambda c: not _analog(c), enabled=enabled,
                       icon="mdi:calendar-clock"),
            BinarySpec(key="reset", state="resetActive", name="Reset active", enabled=enabled,
                       category=EntityCategory.DIAGNOSTIC),
            BinarySpec(key="needs-activation", state="needsActivation", name="Needs activation",
                       enabled=enabled),
        ),
        "buttons": (
            ButtonSpec(key="activate", command="pulse", name="Activate", state="needsActivation",
                       enabled=enabled, icon="mdi:play"),
            ButtonSpec(key="stop-override", command="stopOverride", name="Stop override", state="override",
                       enabled=enabled, icon="mdi:timer-off"),
        ),
    }


CONTROLS = (
    *spec_controls(("Daytimer",), subcontrols=True, **_specs(enabled=True)),
    *spec_controls(("IRCDaytimer", "IRCV2Daytimer", "PoolDaytimer"), subcontrols=True, **_specs(enabled=False)),
)
