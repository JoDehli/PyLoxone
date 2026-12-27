"""NFC Code Touch (NfcCodeTouch), structure file 17.3 "NFC Code Touch".

Details: ``accessOutputs`` (output names, ``q1`` ... ``q6``; unused outputs
are not listed), ``place``. States used: ``historyDate`` and ``codeDate``
(unix milliseconds of the latest history entry / code change, 0 = none),
``deviceState`` (bitmap: bit 0 offline, bit 1 dummy, bit 2 NFC unavailable),
``keyPadAuthType`` (0 2FA, 1 code or NFC, 2 NFC, 3 code, 4 OCPP).

Commands used: ``output/{1-6}`` (pulse on the output), one button per
listed access output. A secured block (``isSecured``) needs the
visualisation password for its commands, which this integration does not
send, so it gets no output buttons (as for secured Intercom outputs).

Not exposed: the history and code management (``history``,
``code/create`` ..., ``nfc/startlearn``) and ``nfcLearnResult``.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory, Platform

from .base import SetupContext
from .spec import BinarySpec, ButtonSpec, SensorSpec, SpecButton, integer, mapped, number, spec_controls, unix_time

AUTH_TYPE = {0: "two_factor", 1: "code_or_nfc", 2: "nfc", 3: "code", 4: "ocpp"}


def _unix_ms(value: Any):
    ms = number(value)
    return None if ms is None else unix_time(ms / 1000)


def _bit(bit: int, invert: bool = False):
    def is_on(value: Any) -> bool | None:
        bits = integer(value)
        if bits is None:
            return None
        return bool(bits & (1 << bit)) != invert

    return is_on


def _outputs(control: dict, ctx: SetupContext) -> list:
    if control.get("isSecured"):
        return []
    entities = []
    for key, name in ((control.get("details") or {}).get("accessOutputs") or {}).items():
        output = str(key).lower().removeprefix("q")
        if output.isdigit() and 1 <= int(output) <= 6:
            entities.append(SpecButton(control, ButtonSpec(
                key=f"output-{output}", command=f"output/{output}", name=str(name or f"Output {output}"),
                icon="mdi:door-open")))
    return entities


CONTROLS = spec_controls(
    ("NfcCodeTouch",),
    sensors=(
        SensorSpec(key="last-access", state="historyDate", name="Last access",
                   device_class=SensorDeviceClass.TIMESTAMP, value=_unix_ms, icon="mdi:history"),
        SensorSpec(key="codes-changed", state="codeDate", name="Codes changed",
                   device_class=SensorDeviceClass.TIMESTAMP, value=_unix_ms, category=EntityCategory.DIAGNOSTIC),
        SensorSpec(key="auth-type", state="keyPadAuthType", name="Authentication",
                   device_class=SensorDeviceClass.ENUM, options=tuple(AUTH_TYPE.values()),
                   value=mapped(AUTH_TYPE), category=EntityCategory.DIAGNOSTIC),
    ),
    binary_sensors=(
        BinarySpec(key="online", state="deviceState", name="Online", is_on=_bit(0, invert=True),
                   device_class=BinarySensorDeviceClass.CONNECTIVITY, category=EntityCategory.DIAGNOSTIC),
        BinarySpec(key="nfc-available", state="deviceState", name="NFC available", is_on=_bit(2, invert=True),
                   category=EntityCategory.DIAGNOSTIC, icon="mdi:nfc"),
    ),
    extra={Platform.BUTTON: _outputs},
)
