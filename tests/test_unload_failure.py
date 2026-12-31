"""A failed HA platform unload must not destroy the live coordinator."""
from types import SimpleNamespace
from unittest.mock import AsyncMock

from custom_components.loxone import async_unload_entry
from custom_components.loxone.const import DOMAIN


async def test_failed_platform_unload_keeps_coordinator():
    entry = SimpleNamespace(entry_id="entry")
    coordinator = SimpleNamespace(
        config_entry=entry, _listening_task=None, async_cleanup=AsyncMock(),
    )
    hass = SimpleNamespace(
        data={DOMAIN: {"entry": coordinator}},
        config_entries=SimpleNamespace(async_unload_platforms=AsyncMock(return_value=False)),
    )
    assert await async_unload_entry(hass, entry) is False
    assert hass.data[DOMAIN]["entry"] is coordinator
    coordinator.async_cleanup.assert_not_awaited()
