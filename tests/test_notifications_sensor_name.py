"""Display name of the Message Center notifications sensor."""

from __future__ import annotations

from types import SimpleNamespace

from custom_components.loxone.sensor import LoxoneNotificationsSensor


def test_notifications_sensor_name_is_spelled_correctly() -> None:
    """The sensor is named "Loxone Notifications" (not "Notificaitons")."""
    miniserver = SimpleNamespace(device_info=None)
    sensor = LoxoneNotificationsSensor("serial", "notifications-uuid", miniserver)  # type: ignore[arg-type]

    assert sensor.name == "Loxone Notifications"
