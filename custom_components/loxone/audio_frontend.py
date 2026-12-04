"""Integration-owned, optional delivery of the bundled audio management module.

Uses HA's all-panel module API; never creates or modifies a user dashboard.
Static routing lasts for the HTTP server lifetime. Removing a module URL affects
future page loads, not JavaScript already executed in an open browser.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import hashlib
import json
import logging
from pathlib import Path

from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from .const import CONF_AUDIOSERVER_HOST, CONF_AUDIOSERVER_PLAYBACK

DATA_OWNER = "loxone_audio_frontend_owner"
_LOGGER = logging.getLogger(__name__)
_ASSETS = Path(__file__).parent / "frontend"
# Exact accepted private deployment URL (Line-In472/finite_after476.py).
# No prefix, basename or query-string inference: other registrations are user-owned.
_LEGACY_MODULE_URLS = frozenset({
    "/local/pyloxone-audio/group-control-card-linein-04b6d8939d9703d0.js"
})


def _asset() -> tuple[str, str]:
    """Validate the shipped asset before exposing its immutable URL."""
    record = json.loads((_ASSETS / "assets.json").read_text(encoding="utf-8"))
    digest = record.get("sha256")
    if (
        record.get("module") != "group-control-card.js"
        or type(digest) is not str
        or len(digest) != 64
        or any(char not in "0123456789abcdef" for char in digest)
    ):
        raise ValueError("Invalid bundled audio frontend manifest")
    path = _ASSETS / "group-control-card.js"
    data = path.read_bytes()
    if (
        type(record.get("bytes")) is not int
        or len(data) != record["bytes"]
        or hashlib.sha256(data).hexdigest() != digest
    ):
        raise ValueError("Bundled audio frontend digest mismatch")
    return f"/loxone-audio-static/{digest}/group-control-card.js", str(path)


@dataclass
class _ResourceProjection:
    """Reversible exact-row suppression, without loading or writing user data.

    HA has no public read-projection hook. This deliberately narrow instance
    binding is qualified against its actual collection/WebSocket contract.
    Keep saved legacy registrations intact for removal/downgrade recovery.
    """

    collection: object
    original: object
    projected: object
    had_instance_method: bool

    @classmethod
    def bind(cls, hass: HomeAssistant) -> _ResourceProjection:
        from homeassistant.components.lovelace import LOVELACE_DATA
        from homeassistant.components.lovelace.resources import (
            ResourceStorageCollection,
            ResourceYAMLCollection,
        )

        resources = hass.data[LOVELACE_DATA].resources
        if type(resources) not in (ResourceStorageCollection, ResourceYAMLCollection):
            raise RuntimeError("Unsupported resource collection")
        original = resources.async_items
        if not callable(original) or not hasattr(resources, "__dict__"):
            raise RuntimeError("Unsupported resource projection")

        def projected():
            return [
                row for row in original()
                if not (
                    row.get("type") == "module"
                    and row.get("url") in _LEGACY_MODULE_URLS
                )
            ]

        binding = cls(resources, original, projected, "async_items" in vars(resources))
        resources.async_items = projected
        return binding

    def restore(self) -> None:
        # Never overwrite a later extension's ownership of this instance.
        if self.collection.async_items is self.projected:
            if self.had_instance_method:
                self.collection.async_items = self.original
            else:
                del self.collection.async_items


@dataclass
class _Owner:
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    entries: set[str] = field(default_factory=set)
    url: str | None = None
    module_added: bool = False
    legacy_modules: set[str] = field(default_factory=set)
    resources: _ResourceProjection | None = None

    async def acquire(self, hass: HomeAssistant, entry_id: str) -> None:
        async with self.lock:
            if entry_id in self.entries:
                return
            if not await async_setup_component(hass, "frontend", {}):
                raise RuntimeError("Frontend setup unavailable")
            if self.url is None:
                url, path = await hass.async_add_executor_job(_asset)
                await hass.http.async_register_static_paths(
                    [StaticPathConfig(url, path, cache_headers=True)]
                )
                # There is no public static-route removal API. Remember the
                # successfully registered route even after the final release.
                self.url = url
            if not self.entries:
                self.resources = _ResourceProjection.bind(hass)
                removed = set()
                try:
                    for legacy in _LEGACY_MODULE_URLS & hass.data[frontend.DATA_EXTRA_MODULE_URL].urls:
                        frontend.remove_extra_js_url(hass, legacy)
                        removed.add(legacy)
                    if self.url not in hass.data[frontend.DATA_EXTRA_MODULE_URL].urls:
                        frontend.add_extra_js_url(hass, self.url)
                        self.module_added = True
                except Exception:
                    for legacy in removed:
                        frontend.add_extra_js_url(hass, legacy)
                    self.resources.restore()
                    self.resources = None
                    raise
                self.legacy_modules.update(removed)
            self.entries.add(entry_id)

    async def release(self, hass: HomeAssistant, entry_id: str) -> None:
        async with self.lock:
            self.entries.discard(entry_id)
            if not self.entries:
                if self.module_added:
                    frontend.remove_extra_js_url(hass, self.url)
                    self.module_added = False
                for legacy in self.legacy_modules:
                    frontend.add_extra_js_url(hass, legacy)
                self.legacy_modules.clear()
                if self.resources is not None:
                    self.resources.restore()
                    self.resources = None


async def async_acquire(hass: HomeAssistant, entry) -> None:
    """Enable delivery for an explicitly enabled Audio Server config entry."""
    if (
        not entry.options.get(CONF_AUDIOSERVER_HOST)
        or entry.options.get(CONF_AUDIOSERVER_PLAYBACK) is not True
    ):
        return
    owner = hass.data.setdefault(DATA_OWNER, _Owner())
    try:
        await owner.acquire(hass, entry.entry_id)
        from .audio_support import async_setup as async_setup_support

        await async_setup_support(hass)
    except Exception:  # UI delivery must not disable ordinary native controls.
        _LOGGER.warning(
            "Bundled Audioserver Management UI unavailable; native controls retained"
        )


async def async_release(hass: HomeAssistant, entry) -> None:
    """Release only this entry's owned module registration, never user data."""
    if (owner := hass.data.get(DATA_OWNER)) is not None:
        await owner.release(hass, entry.entry_id)
