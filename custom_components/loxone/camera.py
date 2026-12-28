"""
Loxone cameras

For more details about this component, please refer to the documentation at
https://github.com/JoDehli/PyLoxone
"""

from __future__ import annotations

import logging
import re
from urllib.parse import urlsplit

import aiohttp
from homeassistant.components.camera import Camera
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_aiohttp_proxy_web, async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN

from .controls import SetupContext, build_control_entities
from .controls.base import ControlEntity
from .controls.intercoms import first_jpeg, stream_url
from .miniserver import get_miniserver_from_hass

_LOGGER = logging.getLogger(__name__)

SECURED_DETAILS_TIMEOUT = 15
IMAGE_TIMEOUT = 10
MAX_FRAME = 4 * 1024 * 1024


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up entry."""
    miniserver = get_miniserver_from_hass(hass, config_entry)
    loxconfig = miniserver.lox_config.json
    async_add_entities(
        build_control_entities(
            Platform.CAMERA,
            SetupContext(hass, config_entry, miniserver, loxconfig, async_add_entities),
        )
    )


class LoxoneIntercomCamera(ControlEntity, Camera):
    """The camera of an Intercom (V1), from its secured details."""

    _attr_icon = "mdi:doorbell-video"

    def __init__(self, control: dict) -> None:
        super().__init__(control, key="camera", suffix="Camera")
        Camera.__init__(self)
        self._url: str | None = None
        self._auth: aiohttp.BasicAuth | None = None
        self._mjpeg: bool | None = None

    @property
    def available(self) -> bool:
        return super().available and self._url is not None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        entry = getattr(self, "registry_entry", None)
        if entry is not None and entry.config_entry_id:
            self.async_on_remove(async_dispatcher_connect(
                self.hass, f"{DOMAIN}_connection_state_{entry.config_entry_id}", self._connection_changed))
        self._schedule_details()

    @callback
    def _connection_changed(self) -> None:
        if self._url is None:
            self._schedule_details()

    @callback
    def _schedule_details(self) -> None:
        self.hass.async_create_background_task(self._async_load_details(), name="loxone intercom details")

    def _api(self):
        entry = getattr(self, "registry_entry", None)
        loxone = self.hass.data.get(DOMAIN, {}).get(entry.config_entry_id if entry else None)
        return getattr(loxone, "api", None)

    async def _async_load_details(self) -> None:
        from . import operating_mode_schedule as oms

        api = self._api()
        if api is None or not getattr(api, "is_connected", False):
            return
        uuid = self.control["uuidAction"]
        command = f"jdev/sps/io/{uuid}/securedDetails"
        matcher = re.compile(r'\s*\{\s*"LL"\s*:.*?"control"\s*:\s*"j?dev/sps/io/' + re.escape(uuid)
                             + r"/securedDetails", re.S)
        try:
            body = await api._request_bare_reply(command, matcher, SECURED_DETAILS_TIMEOUT)  # noqa: SLF001
            details = oms.parse_reply(body, "securedDetails")
        except Exception as err:  # noqa: BLE001 - connection, timeout or a refused request
            _LOGGER.debug("No secured details for %s: %s", self.entity_id, type(err).__name__)
            return
        video = details.get("videoInfo") if isinstance(details, dict) else None
        url = video.get("streamUrl") if isinstance(video, dict) else None
        if not url:
            _LOGGER.debug("%s has no video stream", self.entity_id)
            return
        host = urlsplit(f"//{api.url}")
        self._url = stream_url(str(url), host.hostname or "", host.port)
        user, password = video.get("user"), video.get("pass")
        self._auth = aiohttp.BasicAuth(str(user), str(password or "")) if user else None
        self._mjpeg = None
        self.async_write_ha_state()

    async def async_camera_image(self, width: int | None = None, height: int | None = None) -> bytes | None:
        if self._url is None:
            return None
        session = async_get_clientsession(self.hass, verify_ssl=False)
        try:
            async with session.get(self._url, auth=self._auth,
                                   timeout=aiohttp.ClientTimeout(total=IMAGE_TIMEOUT)) as response:
                if response.status != 200:
                    _LOGGER.debug("%s: image request answered %s", self.entity_id, response.status)
                    return None
                self._mjpeg = response.content_type.startswith("multipart")
                if not self._mjpeg:
                    return await response.read()
                buffer = b""
                async for chunk in response.content.iter_chunked(16384):
                    buffer += chunk
                    if (frame := first_jpeg(buffer)) is not None:
                        return frame
                    if len(buffer) > MAX_FRAME:
                        break
        except (aiohttp.ClientError, TimeoutError) as err:
            _LOGGER.debug("%s: no image: %s", self.entity_id, err)
        return None

    async def handle_async_mjpeg_stream(self, request):
        if self._url is None or self._mjpeg is False:
            return await super().handle_async_mjpeg_stream(request)
        session = async_get_clientsession(self.hass, verify_ssl=False)
        return await async_aiohttp_proxy_web(self.hass, request, session.get(self._url, auth=self._auth))
