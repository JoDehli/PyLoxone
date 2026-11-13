"""
Loxone Miniserver firmware update check.

Tells whether Loxone has published a newer Miniserver firmware than the one
installed. Notify only: nothing is installed from Home Assistant, so there is
no "Update now" button.

For more details about this component, please refer to the documentation at
https://github.com/JoDehli/PyLoxone
"""

from __future__ import annotations

import asyncio
import logging
import xml.etree.ElementTree as ET
from datetime import timedelta
from typing import TYPE_CHECKING

import aiohttp
from homeassistant.components.update import (
    UpdateDeviceClass,
    UpdateEntity,
    UpdateEntityFeature,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
)

from . import connection_state_signal
from .const import DOMAIN
from .helpers import get_miniserver_type
from .miniserver import get_miniserver_from_hass

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .miniserver import MiniServer

_LOGGER = logging.getLogger(__name__)

# Loxone's own update check, the file the Miniserver and the apps ask for.
# The serial number and version that Loxone's apps append are only used for
# logging on their side, so nothing identifying is sent.
UPDATE_CHECK_URL = "https://update.loxone.com/updatecheck.xml"
# Loxone publishes the Miniserver's release notes with Loxone Config's.
CHANGELOG_URL = "https://www.loxone.com/enen/support/changelog-config/"

# The check has one <update> entry per kind of Miniserver. Loxone does not
# document them, but most probably "ms" stands for the Gen 1 Miniservers, "ms2"
# for Gen 2 Miniservers, and "msc" for the Miniserver Compact, with the Go
# variants sharing the entry of their generation. The Miniserver reports its own
# type as ``msInfo.miniserverType`` (see ``helpers.get_miniserver_type``).
# Should the assumption be wrong, the entries carry the same version today and
# the lowest-of-all fallback in ``parse_latest_version`` still applies for any
# type that is not mapped.
MINISERVER_UPDATE_TYPES = ("ms", "ms2", "msc")
UPDATE_TYPE_BY_MINISERVER_TYPE = {
    0: "ms",  # Miniserver (Gen 1)
    1: "ms",  # Miniserver Go (Gen 1)
    2: "ms2",  # Miniserver (Gen 2)
    3: "ms2",  # Miniserver Go (Gen 2)
    4: "msc",  # Miniserver Compact
}

REFRESH_INTERVAL = timedelta(hours=6)
RETRY_INTERVAL = timedelta(minutes=15)
FETCH_TIMEOUT = 20  # seconds
MAX_XML_BYTES = 5_000_000
READ_CHUNK_BYTES = 65_536
VERSION_DIGITS = 8  # Loxone encodes a version as four two-digit parts


def decode_version(raw: str | None) -> str | None:
    """
    Turn Loxone's integer version into a dotted one.

    ``17031110`` -> ``17.3.11.10`` (two digits per part). An already dotted
    version is kept; anything else gives ``None``.
    """
    if not raw:
        return None
    raw = raw.strip()
    if "." in raw:
        return raw if all(part.isdigit() for part in raw.split(".")) else None
    if not raw.isdigit() or len(raw) > VERSION_DIGITS:
        return None
    raw = raw.zfill(VERSION_DIGITS)
    return ".".join(str(int(raw[i : i + 2])) for i in range(0, VERSION_DIGITS, 2))


def _as_tuple(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def parse_latest_version(xml_bytes: bytes, update_type: str | None = None) -> str | None:
    """
    Return the latest release version for a Miniserver.

    With ``update_type`` ("ms", "ms2" or "msc") that is the version of the
    matching entry. If the type is unknown, or the check has no readable entry
    for it, the lowest latest release of all Miniserver entries is returned:
    never an update the Miniserver cannot get, and, should the entries differ,
    at worst a newer version is reported late.

    ``None`` if the check has no readable Miniserver entry at all.
    """
    root = ET.fromstring(xml_bytes)  # noqa: S314 - Loxone's own HTTPS endpoint
    versions: dict[str, str] = {}
    for update in root.findall("update"):
        kind = update.get("type")
        if kind not in MINISERVER_UPDATE_TYPES:
            continue
        entry = update.find("LatestRelease")
        version = decode_version(entry.get("Version")) if entry is not None else None
        if version:
            versions[kind] = version
    if update_type in versions:
        return versions[update_type]
    return min(versions.values(), key=_as_tuple) if versions else None


async def _read_limited(response: aiohttp.ClientResponse) -> bytes:
    """
    Read the whole body, but refuse an absurdly large one.

    ``response.content.read(n)`` is not enough: it returns whatever has arrived
    so far (up to ``n`` bytes), and the answer comes in many pieces.
    """
    body = bytearray()
    async for chunk in response.content.iter_chunked(READ_CHUNK_BYTES):
        body += chunk
        if len(body) > MAX_XML_BYTES:
            msg = "the update check answer is too large"
            raise ValueError(msg)
    return bytes(body)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Miniserver firmware entity."""
    miniserver = get_miniserver_from_hass(hass, config_entry)
    if not (miniserver.serial or miniserver.miniserver_id):
        _LOGGER.debug("Miniserver has neither serial number nor unique id; no firmware entity")
        return
    coordinator = LoxoneFirmwareCoordinator(hass, config_entry, miniserver)
    async_add_entities([LoxoneMiniserverFirmwareUpdate(coordinator, miniserver)])


class LoxoneFirmwareCoordinator(DataUpdateCoordinator[str | None]):
    """Looks up the newest published Miniserver firmware."""

    def __init__(self, hass: HomeAssistant, config_entry: ConfigEntry, miniserver: MiniServer) -> None:
        """Initialise the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name="Loxone firmware update check",
            update_interval=REFRESH_INTERVAL,
        )
        self._miniserver = miniserver
        self._failures = 0

    async def _async_update_data(self) -> str | None:
        """
        Fetch the newest version; keep the last known one if that fails.

        Loxone's server being unreachable is nothing the user has to act on, so
        a failed check is a single warning, never an error or an unavailable
        entity, and the next try comes sooner.
        """
        try:
            latest = await self._async_fetch_latest()
        except (TimeoutError, aiohttp.ClientError, ET.ParseError, ValueError) as err:
            self._failures += 1
            log = _LOGGER.warning if self._failures == 1 else _LOGGER.debug
            log("Could not check for Loxone firmware updates (%s); retrying in %s", err, RETRY_INTERVAL)
            self.update_interval = RETRY_INTERVAL
            return self.data
        self._failures = 0
        self.update_interval = REFRESH_INTERVAL
        return latest

    async def _async_fetch_latest(self) -> str:
        session = async_get_clientsession(self.hass)
        async with (
            asyncio.timeout(FETCH_TIMEOUT),
            session.get(UPDATE_CHECK_URL) as response,
        ):
            response.raise_for_status()
            body = await _read_limited(response)
        update_type = UPDATE_TYPE_BY_MINISERVER_TYPE.get(self._miniserver.miniserver_type)
        latest = await self.hass.async_add_executor_job(parse_latest_version, body, update_type)
        if latest is None:
            msg = "no Miniserver entry in the update check"
            raise ValueError(msg)
        return latest


class LoxoneMiniserverFirmwareUpdate(CoordinatorEntity[LoxoneFirmwareCoordinator], UpdateEntity):
    """Tell whether a newer Miniserver firmware is published than the installed one."""

    _attr_has_entity_name = True
    _attr_name = "Firmware"
    _attr_title = "Loxone Miniserver"
    _attr_device_class = UpdateDeviceClass.FIRMWARE
    _attr_supported_features = UpdateEntityFeature(0)  # notify only
    _attr_release_url = CHANGELOG_URL

    def __init__(self, coordinator: LoxoneFirmwareCoordinator, miniserver: MiniServer) -> None:
        """Initialise the entity on the Miniserver's device."""
        super().__init__(coordinator)
        self._miniserver = miniserver
        identifier = miniserver.serial or miniserver.miniserver_id
        self._attr_unique_id = f"{identifier}-firmware-update"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, identifier)},
            name=miniserver.name,
            manufacturer="Loxone",
            model=get_miniserver_type(miniserver.miniserver_type),
        )

    @property
    def installed_version(self) -> str | None:
        """Firmware as read from the Miniserver, kept current across reconnects."""
        return self._miniserver.software_version or None

    @property
    def latest_version(self) -> str | None:
        """Newest published firmware; ``None`` until the first check succeeded."""
        return self.coordinator.data

    def version_is_newer(self, latest_version: str, installed_version: str) -> bool:
        """Compare part by part (a Miniserver on beta is not behind the release)."""
        try:
            return _as_tuple(latest_version) > _as_tuple(installed_version)
        except ValueError:
            return latest_version != installed_version

    async def async_added_to_hass(self) -> None:
        """Follow the connection and make the first check."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                # Sent after a (re)connect, when the Miniserver may be on a new firmware.
                connection_state_signal(self.coordinator.config_entry.entry_id),
                self._async_connection_state_changed,
            )
        )
        # Only reached for an enabled entity, so a disabled one never contacts
        # Loxone. In the background: a slow server must not delay the setup.
        self.coordinator.config_entry.async_create_background_task(
            self.hass,
            self.coordinator.async_refresh(),
            name="loxone firmware update check",
        )

    @callback
    def _async_connection_state_changed(self) -> None:
        self.async_write_ha_state()
