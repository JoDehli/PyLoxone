"""Tests for the HA-side LoxAPP3.json structure file cache (#591)."""

from __future__ import annotations

import logging
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from custom_components.loxone import async_remove_entry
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


def _fake_hass(tmp_path: Path):
    async def _run_job(func, *args):
        return func(*args)

    return SimpleNamespace(
        config=SimpleNamespace(path=lambda *parts: str(tmp_path.joinpath(*parts))),
        async_add_executor_job=_run_job,
        data={},
    )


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


# --- connection ----------------------------------------------------------------


async def test_connection_gets_the_cache_of_its_entry(
    hass, mock_connection, mock_entry, setup_loxone_entry, monkeypatch
):
    captured = {}
    original = LoxoneConnection.__init__

    def _init(self, *args, **kwargs):
        captured.update(kwargs)
        original(self, *args, **kwargs)

    monkeypatch.setattr(LoxoneConnection, "__init__", _init)
    await setup_loxone_entry(mock_entry)

    cache = captured["structure_cache"]
    assert isinstance(cache, FileStructureCache)
    assert cache.path == structure_cache_path(hass, mock_entry.entry_id)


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
