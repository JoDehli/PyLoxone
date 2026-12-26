"""Deliver Miniserver messages to the entities that care about them.

Without a router every entity listens to every ``loxone_event`` and checks
itself whether one of its UUIDs is in the message. With a few hundred entities
that is a task per entity and message, almost all of them for nothing.

The router keeps a table ``uuid -> entities``. A message is looked up once per
UUID in it, and each entity that has a hit is called **once** with the whole
message, so a handler that watches several UUIDs of one frame still runs once.

An entity subscribes with the UUIDs the structure file assigns to its control
(``collect_uuids``). ``tests/test_handler_subscription.py`` shows that no
handler reacts to anything outside that set. Entities that cannot be routed
(no control of their own, or a handler that reads keys outside the structure)
keep their ``loxone_event`` bus listener.
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import CALLBACK_TYPE, Event, HassJob, HomeAssistant, callback

from .const import EVENT

_LOGGER = logging.getLogger(__name__)


def build_subscription_index(structure_file: dict) -> dict[str, frozenset[str]]:
    """Map the ``uuidAction`` of each control and sub-control to its UUIDs.

    Duplicated structure entries can share a ``uuidAction``: their sets are
    merged, so a merged entity never misses a state.
    """
    # Imported here: ``controls.base`` imports ``LoxoneEntity`` from the package,
    # and the package imports the coordinator, which imports this module.
    from .controls.base import collect_uuids  # noqa: PLC0415

    index: dict[str, set[str]] = {}

    def add(control: dict) -> None:
        if not isinstance(control, dict):
            return
        action = control.get("uuidAction")
        if action:
            index.setdefault(action, set()).update(collect_uuids(control))
        for sub_control in (control.get("subControls") or {}).values():
            add(sub_control)

    for control in (structure_file.get("controls") or {}).values():
        add(control)
    return {action: frozenset(uuids) for action, uuids in index.items()}


class MessageRouter:
    """The ``uuid -> entities`` table of one config entry."""

    def __init__(self, hass: HomeAssistant, structure_file: dict) -> None:
        """Build the index from the structure file the entities are made from.

        The index is not rebuilt when a reconnect brings a newer structure
        file: the entities keep the UUIDs they were created with, and the
        router has to match them.
        """
        self._hass = hass
        self._index = build_subscription_index(structure_file or {})
        self._by_uuid: dict[str, dict[Any, HassJob]] = {}
        self._subscribed: dict[Any, frozenset[str]] = {}

    def uuids_for(self, uuid_action: str | None) -> frozenset[str] | None:
        """Return the UUIDs for a control, or ``None`` if it is not routable."""
        if not uuid_action:
            return None
        return self._index.get(uuid_action)

    @property
    def subscribers(self) -> list[Any]:
        """The entities that are delivered to by this router."""
        return list(self._subscribed)

    def subscribed_uuids(self, entity: Any) -> frozenset[str]:
        """Return the UUIDs ``entity`` is subscribed to (empty if it is not)."""
        return self._subscribed.get(entity, frozenset())

    @callback
    def subscribe(self, entity: Any, uuids: frozenset[str]) -> CALLBACK_TYPE:
        """Deliver messages that contain one of ``uuids`` to ``entity.event_handler``.

        Returns the function that removes the subscription.
        """
        job = HassJob(entity.event_handler, f"loxone message {type(entity).__name__}")
        self._subscribed[entity] = uuids
        for uuid in uuids:
            self._by_uuid.setdefault(uuid, {})[entity] = job

        @callback
        def unsubscribe() -> None:
            if self._subscribed.pop(entity, None) is None:
                return
            for uuid in uuids:
                entities = self._by_uuid.get(uuid)
                if entities is None:
                    continue
                entities.pop(entity, None)
                if not entities:
                    del self._by_uuid[uuid]

        return unsubscribe

    @callback
    def dispatch(self, message: dict) -> None:
        """Call every entity that has a UUID in ``message``, once each."""
        hits: dict[Any, HassJob] = {}
        for uuid in message:
            entities = self._by_uuid.get(uuid)
            if entities:
                hits.update(entities)
        if not hits:
            return
        # One event object per frame, like the bus builds one for its listeners.
        event = Event(EVENT, message)
        for entity, job in hits.items():
            try:
                self._hass.async_run_hass_job(job, event)
            except Exception:  # one entity must not stop the others
                _LOGGER.exception("Error delivering a Miniserver message to %s", entity)


__all__ = ["MessageRouter", "build_subscription_index"]
