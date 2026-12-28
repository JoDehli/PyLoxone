"""Tests for the HA-side LoxAPP3.json structure file cache (#591)."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.loxone import async_remove_entry
from custom_components.loxone.coordinator import _CachedLoxoneConnection
from custom_components.loxone.structure_cache import (
    FileStructureCache,
    async_remove_structure_cache,
    structure_cache_path,
)
from pyloxone_api.connection import LoxoneConnection


SAMPLE_STRUCTURE = {
    "lastModified": "2026-12-01 12:00:00",
    "msInfo": {"msName": "TestMS"},
    "controls": {},
}

NEWER_STRUCTURE = {
    "lastModified": "2026-12-02 08:30:00",
    "msInfo": {"msName": "TestMS"},
    "controls": {"c1": {"name": "New"}},
}


def _fake_hass(tmp_path: Path):
    async def _run_job(func, *args):
        return func(*args)

    return SimpleNamespace(
        config=SimpleNamespace(path=lambda *parts: str(tmp_path.joinpath(*parts))),
        async_add_executor_job=_run_job,
        data={},
    )


def _make_connection(cache: FileStructureCache) -> _CachedLoxoneConnection:
    conn = _CachedLoxoneConnection(
        host="miniserver.test",
        port=8080,
        username="admin",
        password="secret",
        structure_cache=cache,
    )
    conn.miniserver_version = [17, 3, 11, 23]
    return conn


# --- FileStructureCache --------------------------------------------------------


def test_structure_cache_path(tmp_path):
    hass = _fake_hass(tmp_path)
    path = structure_cache_path(hass, "entry-123")
    assert path == tmp_path / ".storage" / "loxone.structure.entry-123"


def test_cache_save_and_load_roundtrip(tmp_path):
    cache = FileStructureCache(tmp_path / ".storage" / "loxone.structure.e1")
    cache.save(SAMPLE_STRUCTURE)
    assert cache.path.exists()
    assert cache.load() == SAMPLE_STRUCTURE


def test_cache_load_missing_returns_none(tmp_path):
    cache = FileStructureCache(tmp_path / ".storage" / "missing")
    assert cache.load() is None


def test_cache_load_corrupt_json_returns_none_and_warns(tmp_path, caplog):
    path = tmp_path / ".storage" / "loxone.structure.corrupt"
    path.parent.mkdir(parents=True)
    path.write_text("{not valid json", encoding="utf-8")

    cache = FileStructureCache(path)
    with caplog.at_level(logging.WARNING):
        assert cache.load() is None
    assert any("corrupt" in r.getMessage() for r in caplog.records)


def test_cache_load_non_dict_returns_none(tmp_path, caplog):
    path = tmp_path / ".storage" / "loxone.structure.list"
    path.parent.mkdir(parents=True)
    path.write_text("[1, 2, 3]", encoding="utf-8")

    cache = FileStructureCache(path)
    with caplog.at_level(logging.WARNING):
        assert cache.load() is None
    assert any("not a JSON object" in r.getMessage() for r in caplog.records)


def test_cache_remove_is_idempotent(tmp_path):
    cache = FileStructureCache(tmp_path / ".storage" / "loxone.structure.e1")
    cache.save(SAMPLE_STRUCTURE)
    assert cache.path.exists()
    cache.remove()
    assert not cache.path.exists()
    cache.remove()  # no error when already missing


# --- _CachedLoxoneConnection ---------------------------------------------------


async def test_cache_hit_skips_download(tmp_path):
    cache = FileStructureCache(tmp_path / ".storage" / "loxone.structure.e1")
    cache.save(SAMPLE_STRUCTURE)
    conn = _make_connection(cache)

    with (
        patch.object(
            conn, "_fetch_structure_version", new=AsyncMock(return_value="2026-12-01 12:00:00")
        ),
        patch.object(
            LoxoneConnection, "_download_structure_file", new=AsyncMock()
        ) as super_download,
    ):
        await conn._download_structure_file()  # noqa: SLF001

    super_download.assert_not_awaited()
    assert conn.structure_file["lastModified"] == "2026-12-01 12:00:00"
    assert conn.structure_file["softwareVersion"] == [17, 3, 11, 23]


async def test_cache_miss_downloads_and_saves(tmp_path):
    cache = FileStructureCache(tmp_path / ".storage" / "loxone.structure.e1")
    conn = _make_connection(cache)

    async def _fake_download(self):
        self.structure_file = dict(SAMPLE_STRUCTURE)

    with (
        patch.object(conn, "_fetch_structure_version", new=AsyncMock()) as fetch_ver,
        patch.object(
            LoxoneConnection, "_download_structure_file", new=_fake_download
        ),
    ):
        await conn._download_structure_file()  # noqa: SLF001

    fetch_ver.assert_not_awaited()
    assert conn.structure_file == SAMPLE_STRUCTURE
    assert cache.load() == SAMPLE_STRUCTURE


async def test_cache_stale_downloads_and_overwrites(tmp_path):
    cache = FileStructureCache(tmp_path / ".storage" / "loxone.structure.e1")
    cache.save(SAMPLE_STRUCTURE)
    conn = _make_connection(cache)

    async def _fake_download(self):
        self.structure_file = dict(NEWER_STRUCTURE)

    with (
        patch.object(
            conn, "_fetch_structure_version", new=AsyncMock(return_value="2026-12-02 08:30:00")
        ),
        patch.object(
            LoxoneConnection, "_download_structure_file", new=_fake_download
        ),
    ):
        await conn._download_structure_file()  # noqa: SLF001

    assert conn.structure_file == NEWER_STRUCTURE
    assert cache.load() == NEWER_STRUCTURE


async def test_cache_corrupt_falls_back_to_download(tmp_path):
    path = tmp_path / ".storage" / "loxone.structure.e1"
    path.parent.mkdir(parents=True)
    path.write_text("{{broken", encoding="utf-8")
    cache = FileStructureCache(path)
    conn = _make_connection(cache)

    async def _fake_download(self):
        self.structure_file = dict(SAMPLE_STRUCTURE)

    with (
        patch.object(conn, "_fetch_structure_version", new=AsyncMock()) as fetch_ver,
        patch.object(
            LoxoneConnection, "_download_structure_file", new=_fake_download
        ),
    ):
        await conn._download_structure_file()  # noqa: SLF001

    fetch_ver.assert_not_awaited()
    assert cache.load() == SAMPLE_STRUCTURE


async def test_version_check_failure_falls_back_to_download(tmp_path):
    cache = FileStructureCache(tmp_path / ".storage" / "loxone.structure.e1")
    cache.save(SAMPLE_STRUCTURE)
    conn = _make_connection(cache)

    async def _fake_download(self):
        self.structure_file = dict(NEWER_STRUCTURE)

    with (
        patch.object(
            conn, "_fetch_structure_version", new=AsyncMock(return_value=None)
        ),
        patch.object(
            LoxoneConnection, "_download_structure_file", new=_fake_download
        ),
    ):
        await conn._download_structure_file()  # noqa: SLF001

    assert conn.structure_file == NEWER_STRUCTURE
    assert cache.load() == NEWER_STRUCTURE


async def test_fetch_structure_version_parses_ll_reply(tmp_path):
    cache = FileStructureCache(tmp_path / ".storage" / "loxone.structure.e1")
    conn = _make_connection(cache)

    async def _send_reply(cmd, encrypted=False):
        assert cmd == "jdev/sps/LoxAPPversion3"
        assert encrypted is False
        waiter, _name, pattern = conn._bare_waiter  # noqa: SLF001
        reply = json.dumps(
            {
                "LL": {
                    "control": "jdev/sps/LoxAPPversion3",
                    "value": "2026-12-01 12:00:00",
                    "Code": "200",
                }
            }
        )
        assert pattern.match(reply)
        waiter.set_result(reply)

    with patch.object(conn, "_send_text_command", new=_send_reply):
        version = await conn._fetch_structure_version()  # noqa: SLF001

    assert version == "2026-12-01 12:00:00"
    assert conn._bare_waiter is None  # noqa: SLF001


# --- entry removal -------------------------------------------------------------


async def test_async_remove_structure_cache(tmp_path):
    hass = _fake_hass(tmp_path)
    cache = FileStructureCache(structure_cache_path(hass, "entry-1"))
    cache.save(SAMPLE_STRUCTURE)
    assert cache.path.exists()

    await async_remove_structure_cache(hass, "entry-1")
    assert not cache.path.exists()


async def test_async_remove_entry_deletes_structure_cache(tmp_path):
    hass = _fake_hass(tmp_path)
    entry = SimpleNamespace(entry_id="entry-remove")
    cache = FileStructureCache(structure_cache_path(hass, entry.entry_id))
    cache.save(SAMPLE_STRUCTURE)
    assert cache.path.exists()

    with patch("custom_components.loxone.delete_all_issues"):
        await async_remove_entry(hass, entry)

    assert not cache.path.exists()
