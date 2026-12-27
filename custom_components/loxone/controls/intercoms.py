"""Intercom (V1), structure file 17.3 "Intercom".

One switch per sub-control, named "<intercom> - <sub-control>"; each
output gets a device with its own type below the Intercom's device (the
entity class stays in switch.py; the factory imports it lazily).

States: binary sensor ``bell`` (ringing), sensors ``lastBellTimestamp``
(when the bell last rang; ``YYYYMMDDHHMMSS`` in the Miniserver's time,
read in Home Assistant's time zone), ``lastBellEvents`` (the number of
missed rings, their times in the attribute ``events``) and ``version``
(diagnostic). Button ``answer`` (dismiss the ringing).

Camera: an Intercom with ``securedDetails`` gets a camera from
``jdev/sps/io/{uuid}/securedDetails`` (an encrypted request): its
``videoInfo.streamUrl`` is an MJPEG stream or a JPEG image, with
``user`` / ``pass`` (HTTP basic authentication). A host ``cloudDNS`` is
replaced with the Miniserver's host, ``remoteConnect`` with the
Miniserver's host and port over https. The details are read when the
camera is added and after a reconnect, never written to the log or the
attributes.

IntercomV2 is handled separately (intercom/ package); the structure file
does not describe its video.
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory, Platform
from homeassistant.util import dt as dt_util

from ..helpers import add_room_and_cat_to_value_values
from .base import ControlDef, SetupContext, sub_control
from .spec import BinarySpec, ButtonSpec, SensorSpec, spec_controls, text

JPEG_START, JPEG_END = b"\xff\xd8", b"\xff\xd9"


def _intercom(control: dict, ctx: SetupContext) -> list:
    from ..switch import LoxoneIntercomSubControl

    entities = []
    if "subControls" in control:
        for sub_name in control["subControls"]:
            subcontrol = control["subControls"][sub_name]
            sub = add_room_and_cat_to_value_values(ctx.loxconfig, subcontrol)
            sub.update({"name": "{} - {}".format(control["name"], subcontrol["name"])})
            # Below the Intercom's device; the name already starts with it.
            sub = sub_control(sub, add_room_and_cat_to_value_values(ctx.loxconfig, control))
            entities.append(LoxoneIntercomSubControl(sub))
    return entities


def bell_time(value: Any) -> dt.datetime | None:
    """``YYYYMMDDHHMMSS`` (Miniserver time, taken as Home Assistant's time zone)."""
    raw = str(value or "").strip()
    if not re.fullmatch(r"\d{14}", raw):
        return None
    try:
        naive = dt.datetime.strptime(raw, "%Y%m%d%H%M%S")
    except ValueError:
        return None
    return naive.replace(tzinfo=dt_util.get_default_time_zone())


def bell_events(value: Any) -> list[dt.datetime]:
    return [t for t in (bell_time(part) for part in str(value or "").split("|")) if t is not None]


def stream_url(url: str, host: str, port: int | None) -> str:
    """``streamUrl`` with ``cloudDNS`` / ``remoteConnect`` replaced (structure file 17.3)."""
    parts = urlsplit(url)
    hostname = (parts.hostname or "").lower()
    if hostname == "clouddns":
        netloc = host if parts.port is None else f"{host}:{parts.port}"
        return urlunsplit(parts._replace(netloc=netloc))
    if hostname == "remoteconnect":
        netloc = host if port is None else f"{host}:{port}"
        return urlunsplit(parts._replace(scheme="https", netloc=netloc))
    return url


def first_jpeg(data: bytes) -> bytes | None:
    start = data.find(JPEG_START)
    if start < 0:
        return None
    end = data.find(JPEG_END, start + 2)
    return None if end < 0 else data[start:end + 2]


def _camera(control: dict, ctx: SetupContext) -> list:
    if not control.get("securedDetails"):
        return []
    from ..camera import LoxoneIntercomCamera

    return [LoxoneIntercomCamera(control)]


def _bell_events_attributes(raw: Any, control: dict) -> dict:
    return {"events": [t.isoformat() for t in bell_events(raw)]}


CONTROLS = (
    ControlDef(types=("Intercom",), platform=Platform.SWITCH, factory=_intercom),
) + spec_controls(
    ("Intercom",),
    extra={Platform.CAMERA: _camera},
    binary_sensors=(BinarySpec(key="bell", state="bell", name="Bell", icon="mdi:bell-ring"),),
    sensors=(
        SensorSpec(key="last-bell", state="lastBellTimestamp", name="Last bell",
                   device_class=SensorDeviceClass.TIMESTAMP, value=bell_time, icon="mdi:bell-badge"),
        SensorSpec(key="missed-bells", state="lastBellEvents", name="Missed bells",
                   value=lambda v: len(bell_events(v)), attributes=_bell_events_attributes,
                   icon="mdi:bell-alert"),
        SensorSpec(key="version", state="version", name="Firmware", value=text, category=EntityCategory.DIAGNOSTIC),
    ),
    buttons=(ButtonSpec(key="answer", command="answer", name="Dismiss ringing", state="bell",
                        icon="mdi:bell-cancel"),),
)
