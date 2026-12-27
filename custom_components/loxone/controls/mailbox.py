"""Parcel safe (MailBox), structure file 17.3 "MailBox" (since 10.5.1.14).

States: ``notificationsDisabledInput``, ``packetReceived``, ``mailReceived``,
``disableEndTime`` (seconds since 2009). Commands: ``confirmPacket``,
``confirmMail``, ``disableNotifications/{seconds}`` (0 cancels).

Disabling notifications for a time is only possible with a direct command;
the button sends ``disableNotifications/0`` to enable them again. Its
Tracker sub-control is built by the Tracker definition.
"""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory

from .spec import BinarySpec, ButtonSpec, SensorSpec, loxone_time, spec_controls

CONTROLS = spec_controls(
    ("MailBox",),
    binary_sensors=(
        BinarySpec(key="packet", state="packetReceived", name="Parcel received", icon="mdi:package-variant-closed"),
        BinarySpec(key="mail", state="mailReceived", name="Mail received", icon="mdi:email"),
        BinarySpec(key="notifications-disabled", state="notificationsDisabledInput",
                   name="Notifications disabled by input", category=EntityCategory.DIAGNOSTIC),
    ),
    sensors=(
        SensorSpec(key="disable-end-time", state="disableEndTime", name="Notifications disabled until",
                   device_class=SensorDeviceClass.TIMESTAMP, value=loxone_time),
    ),
    buttons=(
        ButtonSpec(key="confirm-packet", command="confirmPacket", name="Confirm parcel", icon="mdi:package-check"),
        ButtonSpec(key="confirm-mail", command="confirmMail", name="Confirm mail", icon="mdi:email-check"),
        ButtonSpec(key="enable-notifications", command="disableNotifications/0", name="Enable notifications",
                   icon="mdi:bell-ring"),
    ),
)
