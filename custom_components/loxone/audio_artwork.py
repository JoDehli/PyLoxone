"""Safe native-player image responses; no changes to global HA rendering."""
from __future__ import annotations

from functools import cache
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image, UnidentifiedImageError
from homeassistant.helpers.aiohttp_client import async_create_clientsession, async_get_clientsession
from aiohttp import ClientRequest, DummyCookieJar
from ipaddress import ip_address
from yarl import URL
from .audio_catalogue import _private_reference
import asyncio


def _local_address(value):
    """Only ordinary private unicast, not ipaddress's wider private category."""
    address = ip_address(value)
    return address if (address.is_private and not any((
        address.is_loopback, address.is_link_local, address.is_unspecified,
        address.is_multicast, address.is_reserved,
    ))) else None


async def async_configured_local_cover_url(hass, candidate, *, origin, current):
    """Readdress one issued local reference to its trusted configured name.

    The HA connector's port-zero observation is request-local qualification,
    not physical peer authentication or pinning of the subsequent GET.
    """
    if (not current() or not isinstance(candidate, str) or not candidate
            or "\\" in candidate or "#" in candidate or "%" in urlsplit(candidate).netloc
            or any(ord(c) <= 32 or ord(c) == 127 for c in candidate)
            or _private_reference(candidate)):
        return None
    try:
        supplied, configured = urlsplit(candidate), urlsplit(origin)
        if (supplied.scheme not in ("http", "https") or supplied.scheme != configured.scheme
                or not candidate.startswith(supplied.scheme + "://")
                or supplied.username is not None or supplied.password is not None
                or supplied.port != configured.port or not configured.hostname):
            return None
        # An alternate DNS name is never resolved or admitted.
        address = _local_address(supplied.hostname)
        if address is None:
            return None
        try:
            ip_address(configured.hostname)
        except ValueError:
            pass
        else:
            return None
        expected_authority = (f"[{supplied.hostname}]" if address.version == 6 else supplied.hostname)
        if supplied.port is not None:
            expected_authority += f":{supplied.port}"
        if supplied.netloc != expected_authority:
            return None
        suffix = candidate[len(supplied.scheme + "://" + supplied.netloc):]
        rewritten = configured.scheme + "://" + configured.netloc + suffix
        encoded = URL(rewritten, encoded=True)
        if (str(encoded) != rewritten or encoded.raw_path_qs != suffix
                or urlsplit(rewritten)[:2] != configured[:2]):
            return None
        connector = async_get_clientsession(hass).connector
        try:
            resolved = await connector.async_resolve_host(configured.hostname)
        except (OSError, RuntimeError):
            return None
        if not current():
            return None
        addresses = {_local_address(row["host"]) for row in resolved}
        return rewritten if addresses == {address} else None
    except (ValueError, TypeError, KeyError, OSError):
        return None


async def _reject_cover_redirect(request, handler):
    """Reject before HA's outer SSRF middleware can resolve a Location host."""
    response = await handler(request)
    if 300 <= response.status < 400:
        response.close()
        raise ValueError("Artwork redirects are not accepted")
    return response


@cache
def music_placeholder() -> tuple[bytes, str]:
    """Load original neutral artwork from an executor, once per process."""
    return Path(__file__).with_name("music-placeholder.png").read_bytes(), "image/png"


def decoded_cover(content: bytes | None) -> tuple[bytes, str] | None:
    """Keep valid original pixels; reject empty, corrupt or excessive images."""
    if not content or len(content) > 8 * 1024 * 1024:
        return None
    try:
        with Image.open(BytesIO(content)) as image:
            if image.width * image.height > 16 * 1024 * 1024:
                return None
            content_type = Image.MIME.get(image.format)
            image.load()
            return (content, content_type) if content_type else None
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return None


def fitted_radio_cover(content: bytes) -> tuple[bytes, str] | None:
    """Fit genuine pixels in native channel2:3 geometry, with transparent bars."""
    if not content or len(content) > 8 * 1024 * 1024:
        return None
    try:
        with Image.open(BytesIO(content)) as image:
            if image.width * image.height > 16 * 1024 * 1024:
                return None
            image.load()
            width = max(2, min(512, image.width))
            width -= width % 2
            height = width * 3 // 2
            image.thumbnail((width, height), Image.Resampling.LANCZOS)
            canvas = Image.new("RGBA", (width, height))
            canvas.paste(image.convert("RGBA"), ((width - image.width) // 2, (height - image.height) // 2))
            output = BytesIO()
            canvas.save(output, format="PNG")
            return output.getvalue(), "image/png"
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return None


async def async_bounded_cover(hass, url: str, *, decodes: set, on_capacity=None,
                              configured_alias=False, current=lambda: True) -> tuple[bytes, str] | None:
    """Inert original raster, bounded streaming; never follow an image redirect."""
    parsed = urlsplit(url)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname
            or parsed.username is not None or parsed.password is not None
            or "\\" in url or any(ord(c) <= 32 or ord(c) == 127 for c in url)):
        return None
    # Middleware runs before aiohttp awaits connector acquisition.  Its
    # supported per-session request class provides the final synchronous fence
    # after that await, immediately before serialization/send; no connector edits.
    class _ConfiguredCoverRequest(ClientRequest):
        async def send(self, conn):
            if not current():
                raise ValueError("Artwork request binding changed")
            return await super().send(conn)

    session = (async_create_clientsession(
        hass, auto_cleanup=False, connector_owner=False, cookie_jar=DummyCookieJar(),
        trust_env=False, auth=None, middlewares=(_reject_cover_redirect,),
        request_class=_ConfiguredCoverRequest,
    ) if configured_alias else async_get_clientsession(hass))
    try:
        if configured_alias and not current():
            return None
        async with session.get(URL(url, encoded=True) if configured_alias else url, allow_redirects=False) as response:
            if configured_alias and not current():
                return None
            if response.status != 200 or (response.content_length is not None and response.content_length > 8 * 1024 * 1024):
                return None
            if not response.headers.get("Content-Type", "").lower().startswith("image/"):
                return None
            body = bytearray()
            async for chunk in response.content.iter_chunked(64 * 1024):
                body.extend(chunk)
                if len(body) > 8 * 1024 * 1024 or (configured_alias and not current()):
                    return None
            if len(decodes) >= 2:
                return None
            decoding = hass.async_add_executor_job(decoded_cover, bytes(body))
            decodes.add(decoding)
            def finished(future):
                decodes.discard(future)
                if not future.cancelled():
                    future.exception()  # Consume executor errors even after caller cancellation.
                if on_capacity is not None:
                    on_capacity()
            decoding.add_done_callback(finished)
            return await asyncio.shield(decoding)
    finally:
        if configured_alias:
            session.detach()


async def async_fitted_radio_cover(hass, url: str) -> tuple[bytes | None, str | None]:
    """Bound download and decode before producing an inert station derivative."""
    async with asyncio.timeout(10):
        async with async_get_clientsession(hass).get(url) as response:
            if response.status != 200 or (response.content_length is not None and response.content_length > 8 * 1024 * 1024):
                return None, None
            body = bytearray()
            async for chunk in response.content.iter_chunked(64 * 1024):
                body.extend(chunk)
                if len(body) > 8 * 1024 * 1024:
                    return None, None
            return await hass.async_add_executor_job(fitted_radio_cover, bytes(body)) or (None, None)
