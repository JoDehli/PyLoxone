# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Persistent cache for the Miniserver's ``LoxAPP3.json`` structure file.

Passed to pyloxone-api as ``structure_cache``. It stores the last structure
file per config entry in Home Assistant's ``.storage`` directory, so a restart
or reload does not download an unchanged file again. The library calls
``load`` and ``save`` in the executor and decides whether the file is current.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)


def structure_cache_path(hass: HomeAssistant, entry_id: str) -> Path:
    """Return the cache file path for ``entry_id`` under ``.storage``."""
    return Path(hass.config.path(".storage", f"loxone.structure.{entry_id}"))


class FileStructureCache:
    """``pyloxone_api.StructureCache`` for a single Miniserver, backed by a file."""

    def __init__(self, path: Path) -> None:
        self._path = Path(path)

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> dict[str, Any] | None:
        """Read and parse the cached structure file, or return ``None``."""
        try:
            raw = self._path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        except OSError as err:
            _LOGGER.warning(
                "Could not read cached structure file %s: %s", self._path, err
            )
            return None

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as err:
            _LOGGER.warning(
                "Cached structure file %s is corrupt: %s", self._path, err
            )
            return None

        if not isinstance(data, dict):
            _LOGGER.warning(
                "Cached structure file %s is not a JSON object", self._path
            )
            return None

        return data

    def save(self, structure: dict[str, Any]) -> None:
        """Atomically persist ``structure`` to disk. Errors are logged only."""
        tmp_path: str | None = None
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_path = tempfile.mkstemp(
                dir=self._path.parent,
                prefix=f".{self._path.name}.",
                suffix=".tmp",
            )
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(structure, handle)
            os.replace(tmp_path, self._path)
            tmp_path = None
        except Exception as err:  # noqa: BLE001 - cache must never break connect
            _LOGGER.warning(
                "Could not save cached structure file %s: %s", self._path, err
            )
        finally:
            if tmp_path is not None:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    def remove(self) -> None:
        """Remove the cached structure file if it exists."""
        try:
            self._path.unlink(missing_ok=True)
        except OSError as err:
            _LOGGER.warning(
                "Could not remove cached structure file %s: %s",
                self._path,
                err,
            )


async def async_remove_structure_cache(
    hass: HomeAssistant, entry_id: str
) -> None:
    """Remove the cached structure file for ``entry_id`` off the event loop."""
    try:
        path = structure_cache_path(hass, entry_id)
    except Exception as err:  # noqa: BLE001 - cleanup must not block removal
        _LOGGER.warning(
            "Could not resolve structure cache path for entry %s: %s",
            entry_id,
            err,
        )
        return
    await hass.async_add_executor_job(FileStructureCache(path).remove)
