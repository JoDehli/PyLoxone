# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""The files of the icons that controls were given in Loxone Config."""

from __future__ import annotations

import asyncio
import re
from typing import Any

# A byte order mark, XML declaration, comments and doctype (with entities, as
# Adobe Illustrator writes them) may come first. ``(?>…)*+`` never goes back:
# otherwise many comments in a file that is no SVG would take exponential time.
_SVG = re.compile(
    rb"(?:\xef\xbb\xbf)?(?>\s+|<\?.*?\?>|<!--.*?-->|<!DOCTYPE[^>\[]*(?:\[[^\]]*\]\s*)?>)*+<svg[\s>]",
    re.DOTALL,
)


def icon_content_type(data: bytes) -> str | None:
    """The type of an icon by its content, ``None`` if it is not a picture."""
    if _SVG.match(data):
        return "image/svg+xml"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    return None


class IconStore:
    """The icons of one Miniserver, each loaded once.

    An icon keeps its name as long as it is the same picture (Loxone,
    "Communicating with the Miniserver"), so it never has to be loaded again.
    """

    def __init__(self) -> None:
        self._icons: dict[str, tuple[str, bytes]] = {}
        self._lock = asyncio.Lock()

    async def async_get(self, api: Any, path: str) -> tuple[str, bytes]:
        """The content type and content. Raises what ``api.get_file`` raises."""
        # The library loads one file at a time anyway. With the lock, entities
        # with the same icon wait for the first request instead of repeating it.
        async with self._lock:
            if path not in self._icons:
                data = await api.get_file(path)
                content_type = icon_content_type(data)
                if content_type is None:
                    raise ValueError("The file is not an SVG, PNG or JPEG picture")
                self._icons[path] = (content_type, data)
            return self._icons[path]
