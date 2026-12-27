"""Settings of the Miniserver itself, as diagnostic sensors.

``jdev/cfg/ntp`` (the time server), ``jdev/cfg/timezoneoffset`` and
``jdev/cfg/updatelevel`` (the firmware update channel) answer with an
``LL`` reply whose ``value`` is shown as it is. These commands come from
the community API documentation (mr-manuel/Loxone_api_documentation), not
from the Loxone documents. The sensors are on the Miniserver device and
are read every 6 hours; a command the Miniserver refuses leaves its
sensor unknown.
"""

from __future__ import annotations

import datetime as dt
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator, UpdateFailed
from pyloxone_api.exceptions import LoxoneCommandError, LoxoneConnectionError, LoxoneTimeOutError

from . import connection_state_signal
from . import operating_mode_schedule as oms
from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

    from .miniserver import MiniServer

_LOGGER = logging.getLogger(__name__)

REFRESH_INTERVAL = dt.timedelta(hours=6)
RETRY_INTERVAL = dt.timedelta(minutes=5)

SETTINGS = (
    # key, command, name, icon
    ("ntp", "jdev/cfg/ntp", "Time server", "mdi:clock-check-outline"),
    ("timezone_offset", "jdev/cfg/timezoneoffset", "Time zone offset", "mdi:map-clock-outline"),
    ("update_level", "jdev/cfg/updatelevel", "Update channel", "mdi:update"),
)


def miniserver_config_entities(hass: HomeAssistant, config_entry: ConfigEntry, miniserver: MiniServer) -> list:
    from homeassistant.config_entries import ConfigEntry

    if not isinstance(config_entry, ConfigEntry) or not (miniserver.serial or miniserver.miniserver_id):
        return []
    coordinator = MiniserverConfigCoordinator(hass, config_entry)
    return [MiniserverConfigSensor(coordinator, miniserver, key, name, icon) for key, _, name, icon in SETTINGS]


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


class MiniserverConfigCoordinator(DataUpdateCoordinator[dict[str, str | None]]):
    """Reads the settings (key -> value as text, or ``None``)."""

    def __init__(self, hass: HomeAssistant, config_entry: ConfigEntry) -> None:
        super().__init__(hass, _LOGGER, config_entry=config_entry, name="Loxone Miniserver settings",
                         update_interval=REFRESH_INTERVAL)

    @property
    def api(self):
        loxone = self.hass.data.get(DOMAIN, {}).get(self.config_entry.entry_id)
        return getattr(loxone, "api", None)

    async def _async_update_data(self) -> dict[str, str | None]:
        api = self.api
        if api is None:
            self.update_interval = RETRY_INTERVAL
            raise UpdateFailed("The Miniserver is not loaded")
        data: dict[str, str | None] = {}
        for key, command, _, _ in SETTINGS:
            try:
                data[key] = _text(await oms.async_request(api, command))
            except (LoxoneConnectionError, LoxoneTimeOutError) as err:
                self.update_interval = RETRY_INTERVAL
                raise UpdateFailed(f"Miniserver not reachable: {err}") from err
            except (LoxoneCommandError, ValueError) as err:
                _LOGGER.debug("%s refused: %s", command, err)
                data[key] = None
        self.update_interval = REFRESH_INTERVAL
        return data


class MiniserverConfigSensor(CoordinatorEntity[MiniserverConfigCoordinator], SensorEntity):
    """One setting of the Miniserver."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: MiniserverConfigCoordinator, miniserver: MiniServer, key: str, name: str,
                 icon: str) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_name = name
        self._attr_icon = icon
        identifier = miniserver.serial or miniserver.miniserver_id
        self._attr_unique_id = f"{identifier}-{key.replace('_', '-')}"
        self._attr_device_info = miniserver.device_info

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(async_dispatcher_connect(
            self.hass, connection_state_signal(self.coordinator.config_entry.entry_id),
            self._async_connection_state_changed))
        if self._key == SETTINGS[0][0]:  # one refresh for all
            self.coordinator.config_entry.async_create_background_task(
                self.hass, self.coordinator.async_refresh(), name="loxone miniserver settings")

    @callback
    def _async_connection_state_changed(self) -> None:
        if (self._key == SETTINGS[0][0] and getattr(self.coordinator.api, "is_connected", False)
                and not self.coordinator.last_update_success):
            self.coordinator.config_entry.async_create_background_task(
                self.hass, self.coordinator.async_request_refresh(), name="loxone miniserver settings")

    @property
    def native_value(self) -> str | None:
        return (self.coordinator.data or {}).get(self._key)
