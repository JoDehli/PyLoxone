"""Platform dispatcher callbacks must be removed when the entry unloads."""
from types import SimpleNamespace
from unittest.mock import Mock

from custom_components.loxone.coordinator import LoxoneCoordinator


async def test_miniserver_dispatcher_listeners_are_removed():
    listeners = [Mock(side_effect=RuntimeError("gone")), Mock(), Mock()]
    saved = list(listeners)
    coordinator = SimpleNamespace(
        listeners=[], miniserver=SimpleNamespace(listeners=listeners), api=None,
    )
    await LoxoneCoordinator.async_cleanup(coordinator)
    assert not coordinator.miniserver.listeners
    for listener in saved:
        listener.assert_called_once()
